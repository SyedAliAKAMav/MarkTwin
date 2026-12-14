"""Repeatable synthetic client deployment. Shared SQL runs on SQLite or Spark."""
import argparse
import csv
import json
import random
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
AS_OF = '2026-12-01'
START = '2025-12-01'
PRODUCTS = ['Pumps', 'Valves', 'Filtration']
REGIONS = ['UK & Ireland', 'DACH', 'Nordics', 'Benelux', 'France']
PROB = {'qualification': 20, 'proposal': 50, 'negotiation': 80}
FX = {'EUR': 10000, 'GBP': 11700, 'SEK': 870}  # fictional fixed rates, EUR basis points
COLUMNS = {'accounts': ['account_id','name','region','owner'], 'erp': ['invoice_id','account_id','product','invoice_date','eur_cents'], 'crm': ['opportunity_id','account_id','product','stage','eur_cents','probability'], 'market': ['account_id','product','potential_cents']}


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


def generate(out):
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(42)
    accounts=[]; aliases=[]; erp=[]; crm=[]; market=[]
    for i in range(1,51):
        aid=f'A{i:03}'; region=REGIONS[(i-1)%5]
        accounts.append(dict(account_id=aid,name=f'{["Atlas","Cobalt","Meridian","Orion","Northstar"][i%5]} Industrial {i:02}',region=region,owner=f'Team {(i-1)%5+1}'))
        ids={s:f'{s}-{i:04}' for s in ['erp','crm','market']}
        aliases.extend(dict(source=s,source_id=v,account_id=aid) for s,v in ids.items())
        for p in PRODUCTS:
            potential=rng.randint(80_000,750_000)*100
            market.append(dict(customer=ids['market'],product=p,annual_potential_cents=potential))
            penetration=rng.uniform(.12,.82); annual=int(potential*penetration)
            currency='GBP' if region=='UK & Ireland' else 'SEK' if region=='Nordics' else 'EUR'
            for m in range(12):
                d=date(2025,12,15)+timedelta(days=30*m)
                amount=int(annual/12*rng.uniform(.65,1.35)*10000/FX[currency])
                erp.append(dict(invoice_id=f'I{len(erp)+1:05}',customer=ids['erp'].upper() if m%3==0 else ' '+ids['erp']+' ',product=p.lower() if m%2==0 else p,invoice_date=d.isoformat(),currency=currency,amount_minor=amount))
            if rng.random()<.8:
                crm.append(dict(opportunity_id=f'O{len(crm)+1:04}',customer=ids['crm'],product=p,stage=rng.choice(list(PROB)),currency='EUR',amount_minor=int(potential*rng.uniform(.08,.32))))
    erp.append(erp[0].copy())  # exact source duplicate
    erp.append(dict(erp[1],invoice_id='BAD-UNMAPPED',customer='unknown'))
    erp.append(dict(erp[2],invoice_id='BAD-CURRENCY',currency='XYZ'))
    erp.append(dict(erp[3],invoice_id='CREDIT-1',amount_minor=-500000))
    erp.append(dict(erp[4],invoice_id='OLD-1',invoice_date='2025-01-01'))
    crm.append(dict(crm[0],opportunity_id='CLOSED-1',stage='won'))
    crm.append(dict(crm[1],opportunity_id='BAD-AMOUNT',amount_minor='not a number'))
    market.append(market[0].copy())
    for name, rows in [('accounts',accounts),('aliases',aliases),('erp',erp),('crm',crm),('market',market)]: write_csv(out/f'{name}.csv', rows)


def read_csv(path):
    with path.open(encoding='utf-8', newline='') as f: return list(csv.DictReader(f))


def normalize(raw):
    accounts=read_csv(raw/'accounts.csv'); valid={a['account_id'] for a in accounts}
    if len(valid)!=len(accounts): raise ValueError('Duplicate master account')
    aliases={}
    for r in read_csv(raw/'aliases.csv'):
        key=(r['source'],r['source_id'].strip().lower())
        if r['account_id'] not in valid or (key in aliases and aliases[key]!=r['account_id']): raise ValueError('Invalid or ambiguous account crosswalk')
        aliases[key]=r['account_id']
    out={'accounts':accounts,'erp':[],'crm':[],'market':[]}; rejects=[]; audit={}
    for source in ['erp','crm','market']:
        rows=read_csv(raw/f'{source}.csv'); counts=Counter(input=len(rows)); seen={}
        for r in rows:
            key=r.get('invoice_id') or r.get('opportunity_id') or (r['customer'].strip().lower()+'|'+r['product'].strip().lower())
            if key in seen:
                if r != seen[key]: raise ValueError(f'Conflicting duplicate {source}: {key}')
                counts['duplicate']+=1; continue
            seen[key]=r
            try:
                aid=aliases[(source,r['customer'].strip().lower())]
                p=next((p for p in PRODUCTS if p.lower()==r['product'].strip().lower()),None)
                if not p: raise ValueError('unknown product')
                if source=='erp':
                    day=date.fromisoformat(r['invoice_date']).isoformat()
                    cents=int(r['amount_minor'])*FX[r['currency']]//10000
                    if not START<=day<AS_OF: counts['out_of_scope']+=1; continue
                    rec=dict(invoice_id=key,account_id=aid,product=p,invoice_date=day,eur_cents=cents)
                elif source=='crm':
                    stage=r['stage'].strip().lower()
                    cents=int(r['amount_minor'])*FX[r['currency']]//10000
                    if cents<0: raise ValueError('negative opportunity')
                    if stage in ('won','lost'): counts['out_of_scope']+=1; continue
                    if stage not in PROB: raise ValueError('unknown stage')
                    rec=dict(opportunity_id=key,account_id=aid,product=p,stage=stage,eur_cents=cents,probability=PROB[stage])
                else:
                    cents=int(r['annual_potential_cents'])
                    if cents<=0: raise ValueError('nonpositive potential')
                    rec=dict(account_id=aid,product=p,potential_cents=cents)
                out[source].append(rec); counts['accepted']+=1
            except (ValueError,KeyError) as exc:
                rejects.append(dict(source=source,record_key=key,reason=str(exc))); counts['rejected']+=1
        assert counts['input']==sum(counts[k] for k in ['accepted','duplicate','out_of_scope','rejected'])
        audit[source]={k:counts[k] for k in ['input','accepted','duplicate','out_of_scope','rejected']}
    # uniqueness of market grain after canonicalization is essential to prevent join fanout
    keys=[(r['account_id'],r['product']) for r in out['market']]
    if len(keys)!=len(set(keys)): raise ValueError('Duplicate canonical market grain')
    return out,audit,rejects


def sqlite_model(tables, db_path):
    with closing(sqlite3.connect(db_path)) as db, db:
        db.row_factory=sqlite3.Row
        for name, cols in COLUMNS.items():
            db.execute(f'DROP TABLE IF EXISTS {name}')
            db.execute(f'CREATE TABLE {name} ({", ".join(c+" INTEGER" if c.endswith("_cents") or c=="probability" else c+" TEXT" for c in cols)})')
            db.executemany(f'INSERT INTO {name} VALUES ({",".join("?" for _ in cols)})', [tuple(r[c] for c in cols) for r in tables[name]])
        db.execute('DROP TABLE IF EXISTS commercial_twin')
        db.execute('CREATE TABLE commercial_twin AS '+(ROOT/'sql/twin.sql').read_text())
        return [dict(r) for r in db.execute('SELECT * FROM commercial_twin ORDER BY whitespace_cents DESC, account_id, product')]


def spark_model(tables, out):
    from pyspark.sql import SparkSession, types as T
    spark=SparkSession.builder.appName('MarketTwin').master('local[2]').config('spark.sql.shuffle.partitions','4').getOrCreate()
    try:
        for name, cols in COLUMNS.items():
            schema=T.StructType([T.StructField(c,T.LongType() if c.endswith('_cents') or c=='probability' else T.StringType(),False) for c in cols])
            df=spark.createDataFrame([tuple(r[c] for c in cols) for r in tables[name]],schema)
            df.write.mode('overwrite').parquet(str(out/'silver'/name))
            spark.read.parquet(str(out/'silver'/name)).createOrReplaceTempView(name)
        twin=spark.sql((ROOT/'sql/twin.sql').read_text())
        twin.write.mode('overwrite').parquet(str(out/'gold'/'commercial_twin'))
        # Dashboard sample is intentionally small; distributed data stays in Parquet.
        return [r.asDict() for r in twin.orderBy('whitespace_cents',ascending=False).limit(10000).collect()]
    finally: spark.stop()


def run(out, engine='sqlite'):
    out.mkdir(parents=True,exist_ok=True); raw=out/'raw'; generate(raw)
    tables,audit,rejects=normalize(raw)
    rows=spark_model(tables,out) if engine=='spark' else sqlite_model(tables,out/'commercial.sqlite3')
    expected={(r['account_id'],r['product']) for r in tables['market']}
    actual={(r['account_id'],r['product']) for r in rows}
    assert len(rows)==len(actual) and actual==expected, 'Market grain reconciliation failed'
    # ERP totals must reconcile; fail rather than silently lose sales without market data.
    assert sum(r['revenue_cents'] for r in rows)==sum(r['eur_cents'] for r in tables['erp']), 'ERP total reconciliation failed'
    assert sum(r['open_pipeline_cents'] for r in rows)==sum(r['eur_cents'] for r in tables['crm']), 'CRM total reconciliation failed'
    result=dict(as_of=AS_OF,start=START,engine=engine,synthetic=True,audit=audit,rejects=rejects,rows=rows)
    (out/'snapshot.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--engine',choices=['sqlite','spark'],default='sqlite'); p.add_argument('--out',type=Path,default=ROOT/'output'); args=p.parse_args(); result=run(args.out,args.engine); print(json.dumps({'engine':result['engine'],'rows':len(result['rows']),'audit':result['audit']},indent=2))

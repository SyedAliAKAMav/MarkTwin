import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import urlopen
from pipeline import run, normalize, generate, read_csv, write_csv
from assistant import priorities, briefing
from server import make_server

class DeploymentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(); cls.root=Path(cls.tmp.name); cls.snapshot=run(cls.root)
    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()
    def test_grain(self):
        rows=self.snapshot['rows']; self.assertEqual(len(rows),150); self.assertEqual(len({(r['account_id'],r['product']) for r in rows}),150)
    def test_reconciliation(self):
        for a in self.snapshot['audit'].values(): self.assertEqual(a['input'],sum(a[k] for k in ['accepted','duplicate','out_of_scope','rejected']))
        self.assertEqual(len(self.snapshot['rejects']),3)
    def test_credit_and_currency(self):
        tables,_,_=normalize(self.root/'raw'); self.assertTrue(any(r['eur_cents']<0 for r in tables['erp'])); raw=read_csv(self.root/'raw'/'erp.csv')[0]; self.assertEqual(tables['erp'][0]['eur_cents'],int(raw['amount_minor'])*11700//10000)
    def test_no_fanout(self):
        tables,_,_=normalize(self.root/'raw'); self.assertEqual(sum(r['eur_cents'] for r in tables['erp']),sum(r['revenue_cents'] for r in self.snapshot['rows']))
        self.assertEqual(sum(r['eur_cents'] for r in tables['crm']),sum(r['open_pipeline_cents'] for r in self.snapshot['rows']))
    def test_gap_math(self):
        for r in self.snapshot['rows']:
            self.assertEqual(r['whitespace_cents'],max(0,r['potential_cents']-r['revenue_cents'])); self.assertEqual(r['uncovered_cents'],max(0,r['whitespace_cents']-r['weighted_pipeline_cents']))
    def test_repeatable(self): self.assertEqual(self.snapshot,run(self.root))
    def test_conflicting_duplicates_fail(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); generate(p); rows=read_csv(p/'erp.csv'); rows.append(dict(rows[0],amount_minor='42')); write_csv(p/'erp.csv',rows)
            with self.assertRaises(ValueError): normalize(p)
    def test_priorities(self):
        rows=priorities(self.snapshot,region='DACH',product='Pumps'); self.assertEqual(len(rows),5); self.assertTrue(all(r['region']=='DACH' and r['product']=='Pumps' for r in rows)); self.assertEqual([r['uncovered_cents'] for r in rows], sorted([r['uncovered_cents'] for r in rows],reverse=True))
    def test_tool_scope(self):
        self.assertEqual(briefing(self.snapshot,'quality')['evidence'],self.snapshot['audit']); self.assertEqual(len(briefing(self.snapshot,'territories')['evidence']),5)
        with self.assertRaises(ValueError): briefing(self.snapshot,'drop table')
    def test_http(self):
        s=make_server(self.snapshot,0); t=threading.Thread(target=s.serve_forever,daemon=True); t.start()
        try:
            base='http://127.0.0.1:'+str(s.server_port)
            with urlopen(base+'/api/briefing?task=priorities&region=DACH',timeout=3) as r: self.assertTrue(all(x['region']=='DACH' for x in json.load(r)['evidence']))
            with urlopen(base+'/api/snapshot',timeout=3) as r: self.assertEqual(len(json.load(r)['rows']),150)
            with urlopen(base,timeout=3) as r: self.assertIn(b'MarketTwin',r.read())
        finally: s.shutdown(); s.server_close(); t.join()

if __name__=='__main__': unittest.main()

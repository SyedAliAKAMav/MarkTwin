"""Bounded read-only commercial workflow. No arbitrary SQL or external AI service."""
from collections import defaultdict


def priorities(snapshot, region=None, product=None, limit=5):
    if not 1 <= limit <= 20: raise ValueError('limit must be 1–20')
    rows=[r for r in snapshot['rows'] if (region is None or r['region']==region) and (product is None or r['product']==product)]
    return sorted(rows,key=lambda r:(-r['uncovered_cents'],r['account_id'],r['product']))[:limit]


def territory_review(snapshot):
    groups=defaultdict(lambda:dict(revenue_cents=0,potential_cents=0,uncovered_cents=0,weighted_pipeline_cents=0))
    for row in snapshot['rows']:
        for key in groups[row['region']]: groups[row['region']][key]+=row[key]
    return sorted([dict(region=k,**v) for k,v in groups.items()],key=lambda r:-r['uncovered_cents'])


def briefing(snapshot, task='priorities', region=None, product=None):
    """Tool routing is deterministic; this is a workflow, not a trained or LLM agent."""
    if task=='quality': return dict(tool='source_quality',as_of=snapshot['as_of'],evidence=snapshot['audit'],rejected=snapshot['rejects'],action='Review rejected records with source-system owners before resolving them.')
    if task=='territories': return dict(tool='territory_review',as_of=snapshot['as_of'],evidence=territory_review(snapshot),action='Review the territories with the largest uncovered estimated potential; validate assumptions locally.')
    if task=='priorities': return dict(tool='rank_uncovered_potential',as_of=snapshot['as_of'],evidence=priorities(snapshot,region,product),action='Validate customer budgets and confirm whether existing opportunities cover the identified gap before contacting accounts.')
    raise ValueError('Unsupported task: priorities, territories or quality only')

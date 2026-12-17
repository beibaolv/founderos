"""Validate the manually curated product-watch input; no network or score inference."""
import json, math
from pathlib import Path
from datetime import date
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1]
def validate(data):
    assert data['schemaVersion']==1 and data['mode']=='manual-public-research'
    today=date.fromisoformat(data['reviewedAt']); seen=set()
    for p in data['products']:
        assert p['id'] not in seen; seen.add(p['id'])
        for u in (p['website'],p['productReference'],p['demand']['url'],p['counter']['url'],p['payment']['source']):
            assert urlsplit(u).scheme=='https' and urlsplit(u).hostname
        m=p['payment']; assert urlsplit(m['source']).hostname=='trustmrr.com'
        assert m['processor'] in ('Polar','RevenueCat','DodoPayment','Stripe')
        assert date.fromisoformat(m['asOf'])<=today
        assert m['status'] in ('expired','reported-connected')
        for k in ('lifetimeRevenueUSD','mrrUSD','activeSubscriptions','revenue30dUSD'):
            v=m[k]; assert v is None or (type(v) in (int,float) and math.isfinite(v) and v>=0)
        assert m['growthPct'] is None, 'no comparable dated 30-day windows in this round'
        assert p['verdict'] in ('RESEARCH','HOLD','WATCH_STALE')
        if m['status']=='expired':assert p['verdict']=='WATCH_STALE'
        assert p['next'] and p['decision'] and p['productReferenceType']
        if p.get('additionalCounter'):
            assert urlsplit(p['additionalCounter']['url']).scheme=='https' and urlsplit(p['additionalCounter']['url']).hostname
        assert p.get('launchDate') is None or date.fromisoformat(p['launchDate'])<=today
        assert p.get('retention') is None, 'retention requires a separately reviewed metric and period'
    return len(seen)
if __name__=='__main__':
    print('PASS: '+str(validate(json.loads((ROOT/'research/product-watch.json').read_text())))+' reviewed product records')

def build(history=(), root=ROOT):
    """Expose reviewed products and distinct evidence dates; a collector run is not a new payment observation."""
    data=json.loads((root/'research/product-watch.json').read_text())
    validate(data)
    # The immutable collector history retains complete prior public snapshots. Deduplicate
    # repeated references to the same date; conflicting revisions are never averaged.
    by_product={}
    for snapshot in [*(s.get('productWatch',{}) for s in history),data]:
        for p in snapshot.get('products',[]):
            m=p['payment']
            key=(m['source'],m['processor'],m['asOf'])
            by_product.setdefault(p['id'],set()).add(key)
    from product_evidence import build as evidence_map
    return {**data,'evidenceMap':evidence_map(data['products'],root),'distinctPaymentDates':{p['id']:sum(1 for source,processor,_ in by_product[p['id']] if (source,processor)==(p['payment']['source'],p['payment']['processor'])) for p in data['products']}}

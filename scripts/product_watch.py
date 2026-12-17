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
    return len(seen)
if __name__=='__main__':
    print('PASS: '+str(validate(json.loads((ROOT/'research/product-watch.json').read_text())))+' reviewed product records')

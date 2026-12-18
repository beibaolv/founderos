"""Deterministic, scoped eight-dimensional score. Never infer metrics from signals."""
import json
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from positive_evidence import require, number, exact_day, slug, url_identity, SOURCE_HOSTS, count
from discover import WEIGHTS

ROOT=Path(__file__).resolve().parents[1]
# ID, unit, method, minimum denominator, minimum inclusive days, scale
# All thresholds are initial review policy, not market calibration.
SPECS={
 '真实需求':('demand','percent recurring target buyers','longitudinal-distinct-target-buyers',30,90,100),
 '市场增长':('growth','percent 30-day paid buyer growth','same-bounded-market-settled-buyers',30,30,30),
 '付费意愿':('willingness','percent settled target buyer conversions','distinct-qualified-buyers-real-paid-pilot',30,30,20),
 '竞争空白':('gap','percent unmet best-incumbent tasks','matched-best-incumbent-end-to-end',30,1,100),
 'MVP可行性':('mvp','percent accepted MVP tasks','matched-mvp-end-to-end-including-review',30,1,100),
 '小团队适配度':('team','percent accepted planned milestones','at-most-three-fte-predeclared-milestones',10,30,100),
 '获客可行性':('acquisition','percent acquired settled target buyers','distinct-qualified-prospects-net-paid',100,30,10),
 '低运营成本':('cost','percent fully-loaded operating cost to revenue','actual-net-settled-revenue-fully-loaded-cost',100,30,100),
}
assert set(SPECS)==set(WEIGHTS)
def rounded(v):return v.quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
def clamp(v):return min(Decimal(100),max(Decimal(0),v))
def calculate(dim,d,start,end):
    key,unit,method,minimum,days,scale=SPECS[dim]
    extras={
      'demand':{'distinctOrganizations','weeklyRecurrence'},
      'growth':{'previousStart','previousEnd','sameMarketBoundary','distinctOrganizations','settledOnly'},
      'willingness':{'distinctOrganizations','settledOnly','allQualifiedIncluded'},
      'gap':{'bestAvailable','sameTasks','endToEnd','alternativesTested'},
      'mvp':{'sameTasks','endToEnd','includesHumanReview'},
      'team':{'fte','predeclaredScope','includesAllLabor'},
      'acquisition':{'distinctOrganizations','settledOnly','allQualifiedIncluded','includesAcquisitionCost'},
      'cost':{'currency','netSettledRevenue','fullyLoaded','includesHumanReview','sampleCount'},
    }[key]
    require(set(d)=={'numerator','denominator','independent','predefinedCriteria','method','protocolId','datasetId'}|extras,'incomplete score method')
    require(d['independent'] is True and d['predefinedCriteria'] is True and d['method']==method and slug(d['protocolId']) and slug(d['datasetId']),'unreviewed or mismatched score method')
    duration=(end-start).days+1
    require(duration>=days,'short measurement window')
    n,den=number(d['numerator']),number(d['denominator'])
    require(n>=0 and den>=minimum,'invalid numerator/denominator')
    if key!='cost':
        require(type(d['numerator']) is int and type(d['denominator']) is int,'counts must be integers')
        if key!='growth':require(n<=den,'numerator exceeds denominator')
    flags=extras-{'previousStart','previousEnd','alternativesTested','fte','currency','sampleCount'}
    require(all(d[k] is True for k in flags),'incomplete methodology')
    if key=='growth':
        ps,pe=exact_day(d['previousStart']),exact_day(d['previousEnd'])
        require(duration==30 and (pe-ps).days==29 and (start-pe).days==1,'growth requires adjacent exact 30-day windows')
        raw=(n/den-1)*100
    elif key=='cost':
        require(duration==30 and d['currency']=='USD' and count(d['sampleCount'],30),'operating cost requires actual 30-day USD aggregate')
        raw=n/den*100
    else:
        if key=='gap':count(d['alternativesTested'],3)
        if key=='team':require(0<number(d['fte'])<=3 and duration<=90,'not a bounded small-team test')
        raw=n/den*100
    score=100-raw if key=='cost' else raw*100/scale
    return rounded(raw),rounded(clamp(score)),unit

def evaluate(candidates,evidence,audits,as_of,root=ROOT,doc=None):
    if doc is None:
        path=root/'research/score-evidence.json'
        if not path.exists():return {}
        doc=json.loads(path.read_text())
    require(isinstance(doc,dict) and set(doc)=={'schemaVersion','records'} and doc['schemaVersion']==1 and isinstance(doc['records'],list),'invalid score registry')
    if not doc['records']:return {}
    today=exact_day(as_of); by_id={c['id']:c for c in candidates}; family={a['id']:a['family'] for a in audits}
    ids=set(); events=set(); refs_used=set(); urls_used=set(); result=defaultdict(lambda:defaultdict(list))
    for r in doc['records']:
        require(isinstance(r,dict) and set(r)=={'id','candidateId','dimension','scope','buyer','workflow','eventId','windowStart','windowEnd','reviewedAt','status','evidenceId','corroborationId','details'},'invalid score record')
        dim=r['dimension']; cid=r['candidateId']
        require(dim in SPECS and cid in by_id,'unknown score dimension/candidate')
        c=by_id[cid]
        require(r['scope']=='target-workflow' and r['buyer']==c['buyer'] and r['workflow']==c['wedge'],'not exact target score scope')
        require(slug(r['id']) and slug(r['eventId']) and r['id'] not in ids and r['eventId'] not in events,'duplicate score record/event')
        ids.add(r['id']);events.add(r['eventId'])
        start,end,review=[exact_day(r[k]) for k in ('windowStart','windowEnd','reviewedAt')]
        require(start<=end<=review<=today,'invalid score dates')
        require(r['status'] in ('verified','disputed'),'invalid measurement status')
        d=r['details']; require(isinstance(d,dict),'invalid measurement details')
        raw,score,unit=calculate(dim,d,start,end)
        key=SPECS[dim][0]; refs=(r['evidenceId'],r['corroborationId']); urls=[]; families=[]
        require(len(set(refs))==2 and all(i in c['ids'] and i in evidence and i not in refs_used for i in refs),'duplicate/unrelated score refs')
        for i,kind in zip(refs,('score-study-'+key,'score-verification-'+key)):
            e=evidence[i]; source=e['source']; u=url_identity(e['url'])
            require(e['kind']==kind and source in SOURCE_HOSTS and source in family and u[0] in SOURCE_HOSTS[source] and u not in urls_used,'not independent typed score source')
            require(e['period']==r['windowEnd'] and end<=exact_day(e['observed'])<=review,'score evidence date mismatch')
            require(number(e['value'])==raw and e['unit']==unit,'score evidence value/unit mismatch')
            urls.append(u);families.append(family[source])
        require(len(set(families))==2 and len({u[0] for u in urls})==2,'score requires distinct families and hosts')
        refs_used.update(refs);urls_used.update(urls)
        state='STALE' if (today-end).days>90 else 'DISPUTED' if r['status']=='disputed' else 'MEASURED'
        result[cid][dim].append(dict(id=r['id'],eventId=r['eventId'],windowStart=r['windowStart'],windowEnd=r['windowEnd'],reviewedAt=r['reviewedAt'],evidenceIds=list(refs),sourceFamilies=families,status=state,numerator=d['numerator'],denominator=d['denominator'],metric=float(raw),unit=unit,score=float(score) if state=='MEASURED' else None,method=d['method'],protocolId=d['protocolId'],datasetId=d['datasetId']))
    return dict(result)

def summarize(rows):
    """Never reweight missing dimensions. Fresh adverse scores are not ignored."""
    values={k:None for k in WEIGHTS}
    for dim,measurements in rows.items():
        fresh=[r for r in measurements if r['status']!='STALE']
        if not fresh or any(r['status']=='DISPUTED' for r in fresh):continue
        # Contradictory same-window readings cannot be cherry-picked.
        windows=defaultdict(set)
        for r in fresh:windows[(r['windowStart'],r['windowEnd'])].add(r['metric'])
        if any(len(v)>1 for v in windows.values()):continue
        values[dim]=min(r['score'] for r in fresh)
    total=None if any(v is None for v in values.values()) else float(rounded(sum(Decimal(str(values[k]))*w/100 for k,w in WEIGHTS.items())))
    return values,total

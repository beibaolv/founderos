"""Strict manual public evidence contract; no AI inference or automatic acceptance of claims."""
from datetime import date
from decimal import Decimal, InvalidOperation
from collections import defaultdict
from urllib.parse import urlsplit
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
MAX_AGE_DAYS=180
# Sources are not sufficient by themselves. Only manually reviewed original public
# primary documents + distinct independent corroboration can be classified as typed evidence.
# Vendor, revenue trackers, crowdfunding, listing/price/budget/analytics sources are never proof.
SOURCE_HOSTS={'github':{'github.com'},'hn':{'news.ycombinator.com'},'reddit':{'reddit.com'},'g2':{'g2.com'},'capterra':{'capterra.com'},'indiehackers':{'indiehackers.com'},'quora':{'quora.com'}}
ALLOWED=set(SOURCE_HOSTS)
KINDS={'payment':('buyer-payment-record','payment-verification'),
       'benchmark':('independent-benchmark','benchmark-verification'),
       'pain':('buyer-workflow-study','pain-study-verification'),
       'saturation':('target-market-census','census-verification'),
       'gap':('incumbent-task-study','gap-study-verification'),
       'platform':('platform-substitution-study','substitution-verification')}
BASIS={'payment':'buyer-published-settled-payment','benchmark':'independent-reproducible-benchmark',
       'pain':'independent-longitudinal-buyer-study','saturation':'independent-bounded-market-census',
       'gap':'independent-incumbent-task-test','platform':'independent-platform-task-test'}
REASONS={'pain':'至少90天、5家独立目标组织，至少60%持续每周受阻',
         'saturation':'有界市场普查：至少30个方案、30家买方，充分替代产品≤3且买方可用率≤20%',
         'gap':'至少3种直接替代、30个同口径任务，最佳现有方案至少50%未达标',
         'platform':'至少3种通用平台、30个同口径任务，至少80%全部未达标且存在结构性限制'}
def count(v,lo=0,hi=100000):
    require(type(v) is int and lo<=v<=hi,'invalid count/sample size')
    return v

def market_measure(typ,d,event):
    common={'protocolId','datasetId','sampleCount','affectedCount','independent','predefinedCriteria','windowStart','windowEnd'}
    extras={'pain':{'distinctOrganizations','weeklyRecurrence'},
            'saturation':{'alternativesAssessed','adequateAlternatives','discoveryChannels','boundedScope','includesFreeAndPaid','distinctOrganizations'},
            'gap':{'alternativesTested','bestAvailable','sameTasks','endToEnd','includesFreeOrManual'},
            'platform':{'platformsTested','currentVersions','sameTasks','endToEnd','structuralBarrier','includesNativeAndIntegrations'}}
    require(set(d)==common|extras[typ],'incomplete market measurement')
    require(slug(d['protocolId']) and slug(d['datasetId']),'invalid protocol/dataset')
    require(d['independent'] is True and d['predefinedCriteria'] is True,'not independent or predefined')
    start,end=exact_day(d['windowStart']),exact_day(d['windowEnd'])
    require(start<=end==event,'invalid measurement window')
    n=count(d['sampleCount'],5 if typ=='pain' else 30)
    affected=count(d['affectedCount'],0,n)
    rate=Decimal(affected)*100/n
    if typ=='pain':
        require(d['distinctOrganizations'] is True and d['weeklyRecurrence'] is True and (end-start).days>=90,'not longitudinal recurring buyer sample')
        qualified=rate>=60
        unit='percent target buyers recurrently affected'
    elif typ=='saturation':
        options=count(d['alternativesAssessed'],30)
        adequate=count(d['adequateAlternatives'],0,options)
        require(count(d['discoveryChannels'],3) and d['boundedScope'] is True and d['includesFreeAndPaid'] is True and d['distinctOrganizations'] is True,'incomplete bounded census')
        qualified=adequate<=3 and rate<=20
        unit='percent target buyers with adequate substitute'
    elif typ=='gap':
        require(count(d['alternativesTested'],3) and all(d[k] is True for k in ('bestAvailable','sameTasks','endToEnd','includesFreeOrManual')),'incomplete incumbent comparison')
        qualified=rate>=50
        unit='percent tasks unmet by best incumbent'
    else:
        require(count(d['platformsTested'],3) and all(d[k] is True for k in ('currentVersions','sameTasks','endToEnd','includesNativeAndIntegrations')),'incomplete platform comparison')
        require(type(d['structuralBarrier']) is bool,'structural barrier must be evaluated')
        qualified=rate>=80 and d['structuralBarrier']
        unit='percent tasks unmet by all tested platforms'
    return qualified,rate.quantize(Decimal('0.01')),unit,f'{affected}/{n} · {rate:.2f}% · {REASONS[typ]}'

def require(v,msg):
    if not v:raise ValueError('positive evidence: '+msg)

def number(v):
    require(type(v) in (int,float),'numeric metric required')
    try:d=Decimal(str(v))
    except InvalidOperation:raise ValueError('invalid metric')
    require(d.is_finite() and abs(d)<=Decimal('1000000000') and (d==0 or abs(d)>=Decimal('0.000001')),'finite bounded metric required')
    return d

def exact_day(v):
    require(isinstance(v,str),'ISO date required')
    d=date.fromisoformat(v)
    require(v==d.isoformat(),'ISO calendar date required')
    return d

def slug(v):
    import re
    return isinstance(v,str) and bool(re.fullmatch(r'[a-z0-9][a-z0-9-]{2,63}',v))

def url_identity(v):
    p=urlsplit(v)
    require(p.scheme=='https' and p.hostname and not p.username and not p.password,'unsafe provenance URL')
    return p.hostname.lower().removeprefix('www.'),p.path.rstrip('/')

def evaluate(candidates,evidence,audits,as_of,root=ROOT,doc=None):
    """Return reviewed signals, not a market-wide conclusion; empty file leaves old snapshots unchanged."""
    if doc is None:
        p=root/'research/positive-evidence.json'
        if not p.exists():return {}
        doc=json.loads(p.read_text())
    require(isinstance(doc,dict) and set(doc)=={'schemaVersion','records'} and doc['schemaVersion']==1 and isinstance(doc['records'],list),'invalid schema')
    if not doc['records']:return {}
    today=exact_day(as_of)
    by_id={c['id']:c for c in candidates}
    family={a['id']:a['family'] for a in audits}
    ids=set(); event_ids=set(); used_refs=set(); used_urls=set()
    result=defaultdict(list)
    for r in doc['records']:
        require(isinstance(r,dict),'record object required')
        base={'id','candidateId','type','scope','buyer','workflow','eventId','eventDate','reviewedAt','basis','evidenceId','corroborationId','details'}
        require(set(r)==base,'unknown/missing record fields')
        typ=r['type']; require(typ in KINDS,'unknown proof type')
        cid=r['candidateId']; require(cid in by_id,'unknown candidate')
        c=by_id[cid]
        require(r['scope']=='target-workflow' and r['buyer']==c['buyer'] and r['workflow']==c['wedge'],'not exact target ICP/workflow')
        require(slug(r['id']) and slug(r['eventId']) and r['id'] not in ids and r['eventId'] not in event_ids,'duplicate or invalid proof/event ID')
        ids.add(r['id']);event_ids.add(r['eventId'])
        event,review=exact_day(r['eventDate']),exact_day(r['reviewedAt'])
        require(event<=review<=today,'future or reversed dates')
        require(r['basis']==BASIS[typ],'unsupported basis')
        refs=(r['evidenceId'],r['corroborationId'])
        require(len(set(refs))==2 and all(i in c['ids'] and i in evidence and i not in used_refs for i in refs),'duplicate/unrelated/missing references')
        es=[evidence[i] for i in refs]
        sources=[]; urls=[]
        for e,k in zip(es,KINDS[typ]):
            require(e['kind']==k and e['source'] in ALLOWED and e['source'] in family,'not original typed non-vendor evidence')
            require(e['period']==r['eventDate'] and event<=exact_day(e['observed'])<=review,'event date or observation mismatch')
            u=url_identity(e['url']); require(u not in used_urls,'duplicate source URL')
            require(u[0] in SOURCE_HOSTS[e['source']], 'source host mismatch')
            urls.append(u); sources.append(family[e['source']])
        require(len(set(sources))==2 and len({u[0] for u in urls})==2,'corroboration must be distinct source family and host')
        used_refs.update(refs);used_urls.update(urls)
        d=r['details']; require(isinstance(d,dict),'details object required')
        if typ=='payment':
            require(set(d)=={'amount','currency','status','purpose'} and d['currency']=='USD' and d['purpose']=='target-software-or-paid-pilot','unsupported payment scope/metric')
            value=number(d['amount']);require(value>0,'nonpositive payment')
            require(d['status'] in ('settled','refunded','disputed'),'invalid payment status')
            require(all(number(e['value'])==value and e['unit']=='USD actual payment' for e in es),'payment evidence amount/unit mismatch')
            qualified=d['status']=='settled'
            label=f"{d['status']} · USD {d['amount']}"
        elif typ=='benchmark':
            require(set(d)=={'protocolId','datasetId','metric','baseline','ai','sampleCount','baselineQuality','aiQuality','endToEnd','sameTasks','sameWindows','baselineWindow','aiWindow','independent','includesHumanReview'},'incomplete comparison')
            require(slug(d['protocolId']) and slug(d['datasetId']) and d['metric']=='minutes-per-task','invalid protocol/metric')
            require(all(d[k] is True for k in ('endToEnd','sameTasks','sameWindows','independent','includesHumanReview')),'unmatched or incomplete experiment')
            windows=[]
            for k in ('baselineWindow','aiWindow'):
                w=d[k]
                require(isinstance(w,dict) and set(w)=={'start','end'},'invalid comparison window')
                start,end=exact_day(w['start']),exact_day(w['end'])
                require(start<=end<=event,'invalid comparison dates')
                windows.append((end-start).days)
            require(windows[0]==windows[1],'unequal comparison windows')
            require(type(d['sampleCount']) is int and d['sampleCount']>=30,'too few matched tasks (minimum 30)')
            baseline,ai,bq,aq=[number(d[k]) for k in ('baseline','ai','baselineQuality','aiQuality')]
            require(baseline>0 and ai>0 and 0<=bq<=100 and 0<=aq<=100,'invalid paired measurements')
            ratio=baseline/ai
            # Evidence states exact ratio, rounded only for display; evaluator compares unrounded measurements.
            require(all(number(e['value'])==ratio.quantize(Decimal('0.01')) and e['unit']=='x end-to-end speedup' for e in es),'comparison value/unit mismatch')
            qualified=ratio>=10 and aq>=bq and aq>=98
            label=f"{d['baseline']} → {d['ai']} min/task · {ratio:.2f}x · n={d['sampleCount']} · quality {bq}% → {aq}%"
        else:
            qualified,value,unit,label=market_measure(typ,d,event)
            require(all(number(e['value'])==value and e['unit']==unit for e in es),'market evidence value/unit mismatch')
        age=(today-event).days
        status='STALE' if age>(90 if typ=='platform' else MAX_AGE_DAYS) else 'QUALIFIED' if qualified else 'COUNTER'
        result[(cid,typ)].append(dict(id=r['id'],eventId=r['eventId'],eventDate=r['eventDate'],reviewedAt=r['reviewedAt'],evidenceIds=list(refs),sourceFamilies=sources,status=status,summary=label))
    return dict(result)

def decision(rows,typ,existing_counter=False):
    """Two independent buyer payments or one corroborated paired test; any fresh counter blocks."""
    eligible=[r for r in rows if r['status']=='QUALIFIED']
    if existing_counter or any(r['status']=='COUNTER' for r in rows):return False,'有未解决反证；不能通过'
    if typ=='payment':
        # Distinct event IDs are enforced globally; independent primary families are required.
        passed=len(eligible)>=2 and len({r['sourceFamilies'][0] for r in eligible})>=2
        return passed,'两条独立、已结算的目标实付记录' if passed else '需至少两条独立的已结算目标实付记录'
    passed=bool(eligible)
    if typ in REASONS:return passed,REASONS[typ] if passed else '缺少仍有效且符合口径的独立研究'
    return passed,'独立复核的同任务端到端 ≥10 倍、质量不降且 ≥98%' if passed else '缺少仍有效且符合口径的成对实验'

#!/usr/bin/env python3
"""Independent outcome and immutable release audit; read-only, no collectors or network except explicit --production."""
import argparse
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit
import json
from discover import WEIGHTS
from gate_review import GATES
from verify_release import ROOT, require, read_snapshot, verify_input, verify_processing, verify_deployment, git_hash

def unique(rows,key):
    m={r[key]:r for r in rows}
    require(len(m)==len(rows),'duplicate '+key)
    return m

def https(url):
    p=urlsplit(url)
    require(p.scheme=='https' and p.hostname and not p.username and not p.password,'invalid original source link')

def verify_protected(root=ROOT,manifest=None):
    m=manifest if manifest is not None else json.loads((root/'research/release-v3-protected.json').read_text())
    require(m['schemaVersion']==1 and bool(m['blobs']),'invalid protected manifest')
    for path,blob in m['blobs'].items():
        p=Path(path)
        require(not p.is_absolute() and '..' not in p.parts and (path.startswith(('assets/','app/','live/history/')) or path in ('legacy.html','live/v23-baseline.json','live/intelligence.json')),'unsafe protected path')
        require((root/p).is_file() and git_hash((root/p).read_bytes())==blob,'protected blob changed: '+path)
    return len(m['blobs'])

def verify_trends(data,history):
    """Independently require exact source/scope/unit/metric/entity date endpoints."""
    def key(o):return tuple(str(o[k]) for k in ('source','key','metric','unit','scope'))
    def identity(o):return '|'.join((*key(o),o['period']))
    def end(o):
        p=o['period'].split('/')
        if o['source']=='npm':
            if len(p)!=2 or (date.fromisoformat(p[1])-date.fromisoformat(p[0])).days!=6:return None
        elif len(p)!=1:return None
        return date.fromisoformat(p[-1])
    indexes={};current={}
    allowed={('github','stars','stars'),('appstore','rank','rank'),('npm','downloads','downloads')}
    for snap in [*history,data]:
        for o in snap['observations']:
            if (o['source'],o['metric'],o['unit']) not in allowed:continue
            ep=end(o)
            if ep is None:continue
            ix=(key(o),ep)
            if ix not in indexes or o['observedAt']>indexes[ix]['observedAt']:indexes[ix]=o
            if snap is data:current[identity(o)]=o
    rows=unique(data['intelligence']['githubTrends']+data['intelligence']['adoptionTrends'],'id')
    require(set(rows)==set(current),'trend coverage mismatch')
    known=Counter()
    for id,r in rows.items():
        o=current[id];ep=end(o)
        require(r['total']==o['value'] and r['period']==o['period'] and set(r['deltas'])=={'1','7','30','90'},'trend base mismatch')
        for n in (1,7,30,90):
            prev=indexes.get((key(o),ep-timedelta(days=n)))
            expected=None if prev is None or (o['source']=='npm' and n<7) else prev['value']-o['value'] if o['source']=='appstore' else o['value']-prev['value']
            require(r['deltas'][str(n)]==expected,'unmatched trend endpoint')
            if expected is not None:known[str(n)]+=1
    return {str(n):known[str(n)] for n in (1,7,30,90)}

def verify_outcome(data):
    """Independent checks against the published contract (not another invocation of its builders)."""
    i,d,h,w=(data[k] for k in ('intelligence','discovery','sourceHealth','productWatch'))
    require(i['asOf']==d['asOf']==h['asOf']==data['asOf'],'cross-section date mismatch')
    audits=unique(data['audits'],'source'); health=unique(h['rows'],'id'); coverage=unique(i['sourceCoverage'],'id')
    require(set(health)==set(coverage) and set(audits)<=set(health),'source coverage mismatch')
    require(h['counts']==dict(Counter(r['access'] for r in health.values())) and h['statusCounts']==dict(Counter(r['autoStatus'] for r in health.values())),'health counts mismatch')
    for id,r in health.items():
        a=audits.get(id)
        require(r['autoStatus']==(a['status'] if a else 'not-collected' if r['access']=='existing-adapter' else 'not-connected'),'source status mismatch')
        require(r['currentCount']==(a['count'] if a and a['status']=='ok' else None),'missing source represented as zero')
        if a:require(r['access']=='existing-adapter','unapproved auto adapter')
        if r['access']=='permission-required':require(not a,'permission-required source auto collected')
        https(r['url']);https(r['policyUrl'])
    c=unique(i['candidates'],'id'); e=unique(i['researchEvidence'],'id'); obs=unique(i['observations'],'id')
    require(i['counts']['registered']==len(health) and i['counts']['apiOk']==sum(a['status']=='ok' for a in audits.values()) and i['counts']['evidence']==len(e) and i['counts']['observation']==len(obs)==len(data['observations']),'outcome count mismatch')
    require(i['counts']['go']==sum(r['verdict']=='GO' for r in c.values()),'GO count mismatch')
    for r in e.values():
        https(r['url']);require(set(r['candidateIds'])<=set(c),'unknown candidate in evidence')
    for r in obs.values():
        https(r['url']);require(set(r['candidateIds'])<=set(c) and r['reason'],'unmapped observation not explained')
    for row in i['commercialEvidence']:
        require(row['evidenceId'] in e and row['url']==e[row['evidenceId']]['url'] and e[row['evidenceId']]['source']=='trustmrr' and row['scope']=='adjacent-product' and row['basis']=='platform-reported-payment-processor' and row['arrUSD'] is None,'unsupported commercial provenance')
    require(d['scoreWeights']==WEIGHTS,'score weight mismatch')
    passed=0;measured=0
    for id,r in c.items():
        refs=unique(r['evidence'],'id')
        require(set(refs)==set(r['ids']) and set(refs)<=set(e) and all(e[k]['url']==v['url'] for k,v in refs.items()),'candidate evidence identity mismatch')
        require(r['action'] and r['stop'] and set(r['liveContextIds'])<=set(obs),'missing actionable next/stop or context')
        rev=r['gateReview']; gates=unique(rev['gates'],'gate')
        require(set(gates)==set(GATES) and rev['required']==6 and rev['passed']==sum(g['result']=='PASS' for g in gates.values()),'hard gate count mismatch')
        for g in gates.values():
            require(g['test'] and g['stop'] and g['missing'] and g['result'] in ('UNKNOWN','PASS'),'gate lacks falsifiable research action')
            require(all(l['evidenceId'] in refs for l in g['links']),'untraceable gate link')
            if g['result']=='PASS':
                require(g.get('proofs') and all(set(p['evidenceIds'])<=set(refs) for p in g['proofs']),'untraceable gate proof')
                passed+=1
        dims=rev['scoreDimensions']
        require(rev['scoreWeights']==WEIGHTS and set(dims)==set(WEIGHTS),'candidate weights/dimensions mismatch')
        require(all(v is None or (type(v) in (int,float) and 0<=v<=100) for v in dims.values()),'invalid dimension score')
        measured+=sum(v is not None for v in dims.values())
        for key,v in dims.items():
            if v is not None:
                require(any(m['status']=='MEASURED' and m['score']==v and set(m['evidenceIds'])<=set(refs) for m in rev.get('scoreMeasurements',{}).get(key,[])),'untraceable measured dimension')
        total=rev['opportunityScore']
        require(total is None if any(v is None for v in dims.values()) else type(total) in (int,float) and abs(total-sum(dims[k]*WEIGHTS[k]/100 for k in dims))<=0.00500001,'total score inconsistent or unsupported')
        require(r['verdict']!='GO' or rev['passed']==6 and total is not None,'unsupported GO')
    sc=d['semanticReview']; domains=unique(d['domainCoverage'],'id'); routed=unique(sc['domains'],'id'); signals=unique(sc['rows'],'id')
    require(len(domains)==10 and set(domains)==set(routed),'ten-domain mismatch')
    counts=Counter()
    for s in signals.values():
        https(s['url']);tags=[t['domain'] for t in s['tags']]
        require(len(set(tags))==len(tags) and set(tags)<=set(domains),'invalid semantic domain')
        route='unclassified' if not tags else 'single' if len(tags)==1 else 'ambiguous'
        require(s['routing']==route,'semantic ambiguity suppressed');counts[route]+=1
    require(sc['counts']=={'total':len(signals),**{k:counts[k] for k in ('single','ambiguous','unclassified')}},'semantic count mismatch')
    for id,r in routed.items():
        matches=[s for s in signals.values() if id in [t['domain'] for t in s['tags']]]
        require(r['matched']==len(matches) and r['single']==sum(s['routing']=='single' for s in matches) and r['ambiguous']==sum(s['routing']=='ambiguous' for s in matches) and set(r['sourceFamilies'])=={s['sourceFamily'] for s in matches},'domain routing count mismatch')
    products=unique(w['products'],'id'); mappings=w['evidenceMap']['byProduct']; commercial=w['commercialHistory']['byProduct']
    require(set(products)==set(mappings)==set(commercial),'product research mismatch')
    known=0;comp_count=0
    for id,p in products.items():
        for url in (p['website'],p['productReference'],p['payment']['source'],p['demand']['url'],p['counter']['url']):https(url)
        require(p['next'] and p['decision'] and p['retention'] is None,'unsupported product retention/action')
        m=mappings[id]; rows=unique(m['rows'],'id')
        for r in rows.values():https(r['url']);require(r['productId']==id and r['limitation'],'unqualified product evidence')
        require({'supply','demand','counter','payment-platform'}<={r['role'] for r in rows.values()},'missing supply/demand/counter/payment context')
        require(m['targetPayment']=='UNKNOWN','target payment conflated with observed product')
        group=commercial[id]; dates=unique(group['observations'],'asOf')
        require(group['arrUSD'] is None and group['retention'] is None and group['distinctDates']==len(dates),'unsupported ARR/retention or date count')
        require({(r['metric'],r['days']) for r in group['comparisons']}=={(metric,days) for metric in ('mrrUSD','revenue30dUSD') for days in (7,30,90)} and len(group['comparisons'])==6,'commercial horizon mismatch')
        for r in group['comparisons']:
            comp_count+=1
            require((date.fromisoformat(r['currentDate'])-date.fromisoformat(r['previousDate'])).days==r['days'],'approximate commercial window')
            if r['growthPct'] is not None:
                known+=1;a,b=dates.get(r['previousDate']),dates.get(r['currentDate'])
                require(a and b and a['status']==b['status']=='reported-connected' and r['reason']=='comparable' and r['previousValue']==a[r['metric']] and r['currentValue']==b[r['metric']] and r['previousValue']>0,'unsupported commercial growth')
                require(abs(r['growthPct']-(r['currentValue']-r['previousValue'])/r['previousValue']*100)<=0.00500001,'commercial growth calculation mismatch')
                if r['metric']=='revenue30dUSD':
                    require(a['revenueWindow'] and b['revenueWindow'] and a['revenueWindow']['end']<b['revenueWindow']['start'],'overlapping commercial growth windows')
            elif r['reason'] not in ('zero-base','comparable'):
                require(r['delta'] is None,'unknown growth represented as delta')
    return {'sources':len(health),'adapterOk':i['counts']['apiOk'],'observations':len(obs),'evidence':len(e),'candidates':len(c),'go':i['counts']['go'],'gatePassed':passed,'gateTotal':len(c)*6,'measuredDimensions':measured,'dimensionTotal':len(c)*8,'domains':len(domains),'semanticRows':len(signals),'products':len(products),'commercialComparisonsKnown':known,'commercialComparisonsTotal':comp_count}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--snapshot-only',action='store_true',help='verify published snapshot even when newer research awaits collection')
    p.add_argument('--production',action='store_true')
    args=p.parse_args()
    require(not(args.snapshot_only and args.production),'production requires exact replay')
    data,history=read_snapshot(ROOT);verify_input(data)
    if not args.snapshot_only:verify_processing(data,history)
    result=verify_outcome(data);result['knownAdoptionEndpoints']=verify_trends(data,history);result['protectedBlobs']=verify_protected();result['immutableSnapshots']=len(history)+1;result['asOf']=data['asOf']
    if args.production:result['verifiedProductionPaths']=verify_deployment(ROOT)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    print('PASS: published decision contract + immutable manifest'+(' + exact replay' if not args.snapshot_only else '')+(' + production bytes' if args.production else ''))
if __name__=='__main__':
    try:main()
    except (ValueError,KeyError,TypeError,OSError) as exc:raise SystemExit('FAIL: '+str(exc)) from exc

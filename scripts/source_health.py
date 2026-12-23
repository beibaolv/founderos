"""Published snapshot source-health audit. No network calls or permission grants."""
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from source_registry import active_audits

ROOT=Path(__file__).resolve().parents[1]
# Existing bounded collector scope only. Not a general license for reuse.
SCOPES={
    'appstore':'US top-free chart top 20; daily ET rank',
    'github':'5 watched repository totals + up to 10 recent repositories; cumulative stars',
    'npm':'5 named packages; platform last-week downloads',
    'hn':'Top 10 + Ask 20 public story titles/score',
    'hnshow':'Up to 20 public Show HN story titles/score and publication date',
    'huggingface':'OCR model search top 10; reported downloads',
    'mcp':'Invoice search first page, up to 20 registry listings',
    'wordpress':'Invoice search first page, up to 15 rounded active-install counts',
    'stackexchange':'10 domain title queries; counts over 30 complete UTC days',
}
# Explicit blocks, no new terms accepted. Other registered sources are manual
# research only where previously sampled; automation remains unverified.
BLOCKED={
    'starterstory':('https://legal.hubspot.com/website-terms-of-use','Commercial use and redistribution not authorized. Link only; no automated or manual dataset ingestion.'),
    'reddit':('https://redditinc.com/policies/developer-terms','Commercial API/data use needs separate agreement; no automated ingestion.'),
    'producthunt':('https://www.producthunt.com/v2/docs','Default API use is noncommercial; seek permission for business use.'),
    'trustmrr':('https://trustmrr.com/terms','API-derived public display requires separate written permission; limited manual analytical references only.'),
    'trends':('https://developers.google.com/search/apis/trends','Alpha access requires approval; no programmatic access configured.'),
    'keywordplanner':(None,'Google Ads account and approved API access required.'),
    'amazonpoe':(None,'Seller account access required.'),
    'appfigures':(None,'Authorized plan/API access required.'),
    'similarweb':(None,'Authorized report/API access required.'),
    'acquire':(None,'Authorized transaction data needed; listings are not transactions.'),
}
MANUAL={'vendor','revenuecat','toolify','aicpb','indiehackers','googleplay','alternativeto','capterra','appsumo','kickstarter','indiegogo','tiktok','metaads','pinterest','etsy'}
RETENTION='Existing append-only public snapshot aggregates and bounded public title/link metadata; no user profiles or raw posts.'
MANUAL_RETENTION='Existing reviewed summaries and public links only; no automated raw dataset or identity collection.'
POLICY='Status reflects published snapshots, not every workflow attempt. Total-failure runs preserve latest; check Actions. Snapshot asOf is the batch time, not a per-request timestamp. Existing adapter scope is not blanket data authorization. Unknown or failed current counts are null; history is separate.'
ACTIONS='https://github.com/beibaolv/founderos/actions/workflows/founderos-collect.yml'

def timestamp(value):
    t=datetime.fromisoformat(value)
    if t.tzinfo is None: raise ValueError('timezone required')
    return t

def audits(snapshot, allowed):
    result={}
    counts=Counter(x['source'] for x in snapshot.get('observations',[]))
    for a in snapshot.get('audits',[]):
        src=a['source']; count=a['count']
        if src not in allowed or src in result or a['status'] not in ('ok','failed'):
            raise ValueError('unexpected/duplicate audit')
        if type(count) is not int or count<0 or count!=counts[src] or (a['status']=='ok' and count==0) or (a['status']=='failed' and count!=0):
            raise ValueError('audit count mismatch')
        result[src]=a
    if not set(counts)<=result.keys(): raise ValueError('observation without audit')
    return result

def build(data,history=(),root=ROOT):
    coverage=data['intelligence']['sourceCoverage']
    registered=json.loads((root/'research/round.json').read_text())['audits']
    registry={a['id']:a for a in active_audits(registered,data['asOf'])}
    registry.update({'stackexchange':{'family':'stackexchange'},'hnshow':{'family':'hn'}})
    ids={r['id'] for r in coverage}
    if len(ids)!=len(coverage) or ids!=registry.keys() or not (set(SCOPES)|set(BLOCKED)|MANUAL) <= ({a['id'] for a in registered}|{'stackexchange','hnshow'}):
        raise ValueError('source registry mismatch')
    current=audits(data,SCOPES)
    # Historical snapshot dates are unique, no future data or duplicate replay.
    end=timestamp(data['asOf']); snapshots={}
    for h in history:
        when=timestamp(h['asOf'])
        if when>=end: continue
        observed=audits(h,SCOPES)
        if when in snapshots and snapshots[when]!=observed:
            raise ValueError('conflicting snapshot audit')
        snapshots[when]=observed
    snapshots[end]=current
    rows=[]
    for r in coverage:
        src=r['id']; reg=registry[src]; auto=src in SCOPES
        a=current.get(src); status=a['status'] if a else 'not-collected' if auto else 'not-connected'
        past=[(t,aa[src]) for t,aa in sorted(snapshots.items()) if src in aa]
        successes=[(t,x) for t,x in past if x['status']=='ok']
        failures=[t for t,x in past if x['status']=='failed']
        last=successes[-1] if successes else None
        streak=0
        for _,x in reversed(past):
            if x['status']!='failed': break
            streak+=1
        if auto:
            access='existing-adapter'; link=a.get('docs') if a else r['url']
            scope=SCOPES[src]; note='Only the existing bounded documented endpoint; expansion or redistribution needs review.'
            if status=='failed':
                error=a.get('error') or ''
                remediation='Stop and review access; do not bypass authorization.' if error in ('HTTP 401','HTTP 403') else 'Respect rate limit and retry only within documented policy.' if error=='HTTP 429' else 'Inspect workflow error and adapter; preserve earlier snapshots.'
            elif status=='not-collected': remediation='Check collector configuration and Actions; no current observation.'
            else: remediation='Continue same-scope monitoring; no commercial inference.'
        else:
            access='permission-required' if src in BLOCKED else 'manual-only' if src in MANUAL else 'unverified'
            link,note=BLOCKED.get(src,(None,'Automation, commercial use and redistribution rights not verified; no automated collection.'))
            scope='Navigation link only; no data feed or copied records.' if src=='starterstory' else 'Limited reviewed public references; no configured metric feed.'
            remediation=reg.get('required',r['nextAction'])
        rows.append(dict(id=src,name=r['name'],family=reg['family'],access=access,accessNote=note,policyUrl=link or r['url'],url=r['url'],manualStatus=r['manualStatus'],manualObserved=reg.get('observed'),evidenceCount=r['evidenceCount'],autoStatus=status,currentCount=a['count'] if a and status=='ok' else None,lastAttemptAt=past[-1][0].isoformat() if past else None,lastSuccessfulAt=last[0].isoformat() if last else None,lastSuccessfulCount=last[1]['count'] if last else None,lastFailureAt=failures[-1].isoformat() if failures else None,consecutiveFailures=streak if past else None,metrics=sorted({x['metric']+' / '+x['unit'] for x in data['observations'] if x['source']==src}),scope=scope,retention=RETENTION if auto else 'Source URL and access decision only.' if src=='starterstory' else MANUAL_RETENTION,limitation=r['limitation'],remediation=remediation,error=a.get('error') if a else None))
    return dict(schemaVersion=1,asOf=data['asOf'],policyReviewed='2026-12-17',policy=POLICY,actionsUrl=ACTIONS,rows=rows,counts=dict(Counter(r['access'] for r in rows)),statusCounts=dict(Counter(r['autoStatus'] for r in rows)))

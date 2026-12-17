"""Explicit, manually reviewed supply–demand links, never fuzzy product identity or gate upgrades."""
import json
from pathlib import Path
from datetime import date
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1]
ROLES={'demand','payment-self-report','payment-platform','counter','supply'}
SCOPES={'adjacent-product','adjacent-workflow','direct-alternative','observed-product'}

def family(url):
    p=urlsplit(url)
    if p.scheme!='https' or not p.hostname or p.username or p.password or p.port not in (None,443):
        raise ValueError('invalid evidence URL')
    host=p.hostname.lower().removeprefix('www.')
    if host=='reddit.com' or host.endswith('.reddit.com'):return 'reddit'
    if host=='play.google.com':return 'google-play'
    if host=='apple.com' or host.endswith('.apple.com'):return 'apple'
    if host=='trustmrr.com':return 'trustmrr'
    return host

def build(products, root=ROOT):
    doc=json.loads((root/'research/product-evidence.json').read_text())
    if doc['schemaVersion']!=1:raise ValueError('invalid evidence schema')
    reviewed=date.fromisoformat(doc['reviewedAt'])
    ids={p['id']:p for p in products}; domains={d['id'] for d in json.loads((root/'research/domains.json').read_text())}
    rows=[]; seen=set(); keys=set()
    def add(r):
        fields={'id','productId','domain','subject','url','period','role','scope','summary','limitation'}
        if set(r)!=fields or any(not isinstance(r[k],str) or not r[k].strip() for k in fields):raise ValueError('invalid row shape')
        p=ids.get(r['productId'])
        if not p or r['domain']!=p['domain'] or r['domain'] not in domains:raise ValueError('unknown product/domain')
        if r['role'] not in ROLES or r['scope'] not in SCOPES:raise ValueError('invalid role/scope')
        if date.fromisoformat(r['period'].removeprefix('reviewed '))>reviewed:raise ValueError('future evidence')
        allowed={'demand':{'adjacent-workflow'},'payment-self-report':{'adjacent-product'},'payment-platform':{'observed-product'},'counter':{'direct-alternative'},'supply':{'observed-product'}}
        if r['scope'] not in allowed[r['role']]:raise ValueError('role cannot support this scope')
        # Never let a supplemental row masquerade as a processor observation.
        f=family(r['url']); key=(r['productId'],f,urlsplit(r['url']).path.rstrip('/'),r['period'],r['role'])
        if r['id'] in seen or key in keys:raise ValueError('duplicate evidence row')
        seen.add(r['id']);keys.add(key);rows.append({**r,'sourceFamily':f})
    for p in products:
        base={'productId':p['id'],'domain':p['domain'],'subject':p['name']}
        def row(suffix, role, scope, url, period, summary, limitation):
            add({**base,'id':p['id']+'-'+suffix,'role':role,'scope':scope,'url':url,'period':period,'summary':summary,'limitation':limitation})
        period='reviewed '+doc['reviewedAt']
        row('supply','supply','observed-product',p['productReference'],period,p['description'],p['productReferenceType']+'；厂商/平台介绍，非独立需求。')
        row('demand','demand','adjacent-workflow',p['demand']['url'],period,p['demand']['summary'],'有限手工公开需求线索；未独立验证目标客户付款。')
        m=p['payment'];row('payment','payment-platform','observed-product',m['source'],m['asOf'],'平台报告支付数据；金额和单位见上方原始记录。','过期；非当前收入。' if m['status']=='expired' else '非审计；不能推导目标买家付款或增长。')
        for k in ('counter','additionalCounter'):
            if p.get(k):row(k,'counter','direct-alternative',p[k]['url'],period,p[k]['summary'],'厂商功能自述，非独立实测。')
    for r in doc['rows']:
        if r.get('role') not in {'demand','payment-self-report','counter'}:raise ValueError('supplement must not assert product identity or financial metric')
        add(r)
    result={}
    for p in products:
        rs=[r for r in rows if r['productId']==p['id']]
        result[p['id']]={'rows':rs,'sourceFamilies':sorted({r['sourceFamily'] for r in rs}),
                         'demandFamilies':sorted({r['sourceFamily'] for r in rs if r['role']=='demand'}),
                         'targetPayment':'UNKNOWN','growth':'UNKNOWN','ongoingFrequency':'UNKNOWN',
                         'reviewState':p['verdict'],'next':p['next']}
    return {'reviewedAt':doc['reviewedAt'],'policy':'人工场景关联，非产品身份合并；相同来源族不重复计数，不推断独立人数；场景付款自述非已核验交易，六门槛不自动升级。','byProduct':result}

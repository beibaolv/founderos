"""Bounded lead generation, identity registry and ten-domain coverage. Evidence, not GO."""
import hashlib, json, re
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit
from semantic_review import build as semantic_review
ROOT=Path(__file__).resolve().parents[1]
WEIGHTS={'真实需求':20,'市场增长':15,'付费意愿':15,'竞争空白':15,'MVP可行性':10,'小团队适配度':10,'获客可行性':10,'低运营成本':5}
# Match explicit user-language intent, not generic technology names. No LLM inference.
PATTERNS=[('替代方案',r'\b(alternative|replacement|replace|switch from|better than)\b'),('重复操作',r'\b(manual|repetitive|tedious|automate|time-consuming)\b'),('求解决方案',r'\b(how (?:do|can|should)|what (?:tool|app|software)|recommend|looking for|anyone know)\b'),('成本压力',r'\b(expensive|pricing|afford|cost|paying|subscription)\b'),('困难/失败',r'\b(struggle|frustrat\w*|pain point|hard to|problem with|can.t find)\b')]
def leadid(source,key):return hashlib.sha256((source+'|'+str(key)).encode()).hexdigest()[:16]
def canonical_url(url):
    p=urlsplit(url)
    return (p.hostname or '').lower().removeprefix('www.')+p.path.rstrip('/')
def source_entities(data,history=()):
    # An identical canonical product URL is safe to compare; distinct surfaces remain separate, never fuzzy merged.
    rows={}; seen=set()
    for snap in [*history,data]:
        for o in snap.get('observations',[]):
            if o['source'] in ('hn','hnshow','stackexchange'):continue
            k=(o['source'],str(o['key']))
            unique=(*k,o['metric'],o['scope'],o['observedAt'])
            if unique in seen:continue
            seen.add(unique)
            x=rows.setdefault(k,{'id':leadid(*k),'source':k[0],'key':k[1],'title':o['title'],'url':o['url'],'firstSeen':o['observedAt'],'lastSeen':o['observedAt'],'observations':0,'periods':set()})
            x['firstSeen']=min(x['firstSeen'],o['observedAt']);x['lastSeen']=max(x['lastSeen'],o['observedAt'])
            x['observations']+=1;x['periods'].add(o['period'])
            if o['observedAt']==x['lastSeen']:x.update(title=o['title'],url=o['url'])
    out=[]
    for x in rows.values():
        x['periods']=len(x['periods'])
        x['canonicalUrl']=canonical_url(x['url'])
        out.append(x)
    groups=defaultdict(list)
    # MCP listing URLs refer to search results, not unique products, so exclude.
    for x in out:
        if x['source']!='mcp' and x['canonicalUrl']:groups[x['canonicalUrl']].append(x['id'])
    return {'entities':sorted(out,key=lambda x:(x['source'],x['key'])),'exactUrlGroups':[v for v in groups.values() if len(v)>1], 'identityPolicy':'Source+stable ID; cross-source exact URL only, distinct URLs unmerged. Registry includes repositories/packages/model listings, not all commercial products.'}
def build(data,history=(),root=ROOT):
    domains=json.loads((root/'research/domains.json').read_text())
    leads={}
    for snap in [*history,data]:
        for o in snap.get('observations',[]):
            if o['source']!='hn' or 'Ask HN' not in o['scope']:continue
            t=o['title']
            matches=[name for name,p in PATTERNS if re.search(p,t,re.I)]
            if not matches:continue
            lid=leadid('hn',o['key'])
            old=leads.get(lid)
            if old and old['lastSeen']>o['observedAt']:continue
            leads[lid]={'id':lid,'title':t,'source':'hn','url':o['url'],'firstSeen':old['firstSeen'] if old else o['observedAt'],'lastSeen':o['observedAt'],'signals':matches,'score':o['value'],'verdict':'RESEARCH','evidenceConfidence':'低：公开问题标题及社区分数，未阅读正文或验证用户身份','hypothesis':'可能存在独立工作流或替代方案需求；先读原讨论并区分提问、推荐和已有解决方案。','next':'找 3 个独立需求描述和 1 个现有付费替代方案；确认目标用户、频率、成本。','stop':'仅讨论新闻/观点、已有免费方案足够或没有重复需求则关闭。','opportunityScore':None,'scoreDimensions':{k:None for k in WEIGHTS}}
    launches={}
    current_keys={str(o['key']) for o in data['observations'] if o['source']=='hnshow'}
    for snap in sorted([*history,data],key=lambda x:x['asOf']):
        for o in snap.get('observations',[]):
            if o['source']!='hnshow':continue
            lid=leadid('hnshow',o['key']);old=launches.get(lid)
            if old and old['lastSeen']>o['observedAt']:continue
            launches[lid]={'id':lid,'title':o['title'],'source':'hnshow','url':o['url'],
                'firstSeen':old['firstSeen'] if old else o['observedAt'],'lastSeen':o['observedAt'],
                'publishedAt':o.get('publishedAt'),'inCurrentSample':str(o['key']) in current_keys,
                'signals':['产品发布'], 'score':o['value'],'verdict':'RESEARCH',
                'evidenceConfidence':'发布者自述和社区分数；不代表产品首发日期、用户规模、营收或真实痛点',
                'hypothesis':'观察新供给和可能的垂直市场；独立验证产品、团队、用户痛点及付费。',
                'next':'打开原帖与官网；查产品首次上线、价格/实际付款、独立用户需求及竞品；记录未知字段。',
                'stop':'仅教程、重复发布或没有明确产品/用户则停止跟踪。',
                'opportunityScore':None,'scoreDimensions':{k:None for k in WEIGHTS}}
    last={o['key']:o for o in data['observations'] if o['source']=='stackexchange'}
    coverage=[]
    for d in domains:
        o=last.get(d['id']);coverage.append({**d,'status':'sample' if o else 'not-sampled','count':o['value'] if o else None,'period':o['period'] if o else None,'url':o['url'] if o else None,'limitation':'单一社区、单一关键词、最近30日提问数；非痛点或全市场需求规模，不可跨社区排名。'})
    return {'schemaVersion':1,'asOf':data['asOf'],'semanticReview':semantic_review(data,history,root),'leads':sorted(leads.values(),key=lambda x:(x['lastSeen'],x['id']),reverse=True),'launches':sorted(launches.values(),key=lambda x:(x['inCurrentSample'],x['lastSeen'],x['score'],x['id']),reverse=True),'domainCoverage':coverage,'registry':source_entities(data,history),'scoreWeights':WEIGHTS,'scorePolicy':'缺证维度保持 null；覆盖不全不合成总分，门槛独立。'}

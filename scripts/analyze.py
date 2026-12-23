"""V2.2 evidence coverage and opportunity triage. No network, no inferred revenue."""
import json, re, math
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]
from gate_review import build as gate_review, GATES
from source_registry import active_audits
# Direct, reviewed links to existing research. Supply/adoption is context, never validation.
def related(o):
    s,t=o['source'],o['title'].lower()
    if s=='mcp':return ['construction','generic'], '发票生态供给检索；同一插件的国家版本不得推断独立竞品数'
    if s=='huggingface' or s=='github' and ('docling' in t or 'paddleocr' in t) or s=='npm' and 'pdf-parse' in t:return ['construction','generic','archive'],'文档技术/供给线索，未测试质量'
    if s=='github' and 'hyperframes' in t or s=='appstore' and 'capcut' in t:return ['video'],'视频编辑相邻供给/关注'
    if s=='github' and any(x in t for x in ('hermes-agent','/goose')) or s=='npm' and t=='playwright':return ['qa'],'Agent 或测试工具生态；非目标付费证明'
    if s=='wordpress':return ['construction','generic'],'发票插件搜索样本；安装量不是客户收入'
    return [],'尚未人工建立场景映射；保留到研究队列，不自动推断需求'
def observation_id(o):return '|'.join(str(o[k]) for k in ('source','key','metric','unit','scope','period'))
def series_key(o):return tuple(str(o[k]) for k in ('source','key','metric','unit','scope'))
def day(p):
    try:return date.fromisoformat(p)
    except (TypeError,ValueError):return None
def trends(data,history):
    by=defaultdict(dict)
    for snap in [*history,data]:
        for o in snap.get('observations',[]):
            if o.get('source')!='github' or o.get('metric')!='stars' or o.get('unit')!='stars' or not day(o.get('period')):continue
            k=series_key(o);p=o['period']; old=by[k].get(p)
            if old is None or o['observedAt']>old['observedAt']:by[k][p]=o
    result=[]
    for o in data['observations']:
        if o['source']!='github' or o['metric']!='stars':continue
        k=series_key(o);d=day(o['period']);dates=by[k]
        if not d:continue
        def val(n):
            r=dates.get((d-timedelta(days=n)).isoformat()); return None if r is None else r['value']
        ds={str(n):None if val(n) is None else o['value']-val(n) for n in (1,7,30,90)}
        accel=None if val(7) is None or val(14) is None else o['value']-2*val(7)+val(14)
        result.append(dict(id=observation_id(o),title=o['title'],url=o['url'],period=o['period'],total=o['value'],deltas=ds,acceleration7=accel,days=len(dates)))
    return result
def adoption_trends(data,history):
    # Never compare a different product, chart, unit or metric. Rolling weeks must not overlap.
    by=defaultdict(dict)
    def endpoint(o):
        if o['source']=='appstore' and o['metric']=='rank' and o['unit']=='rank': return day(o['period'])
        if o['source']=='npm' and o['metric']=='downloads' and o['unit']=='downloads':
            parts=o['period'].split('/')
            if len(parts)==2 and day(parts[0]) and day(parts[1]) and (day(parts[1])-day(parts[0])).days==6:return day(parts[1])
        return None
    for snap in [*history,data]:
        for o in snap.get('observations',[]):
            ep=endpoint(o)
            if ep is None:continue
            k=series_key(o);old=by[k].get(ep)
            if old is None or o['observedAt']>old['observedAt']:by[k][ep]=o
    rows=[]
    for o in data['observations']:
        ep=endpoint(o)
        if ep is None:continue
        dates=by[series_key(o)]
        ds={}
        for n in (1,7,30,90):
            prev=dates.get(ep-timedelta(days=n))
            ds[str(n)]=None if prev is None or (o['source']=='npm' and n<7) else (prev['value']-o['value'] if o['source']=='appstore' else o['value']-prev['value'])
        rows.append(dict(id=observation_id(o),source=o['source'],title=o['title'],url=o['url'],period=o['period'],total=o['value'],unit=o['unit'],deltas=ds,days=len(dates),interpretation='rank movement; positive=up' if o['source']=='appstore' else 'non-overlapping 7-day download windows'))
    return rows

# V2.4a: only manually reviewed, payment-platform-attributed adjacent products.
# A metric is not a payment by the candidate ICP. No derived ARR, profit or growth.
COMMERCIAL_FIELDS=('mrrUSD','arrUSD','lifetimeRevenueUSD','revenue30dUSD','activeSubscriptions','revenue30dGrowthPct')
COMMERCIAL_UNITS={'USD MRR':'mrrUSD','USD trailing 30d revenue':'revenue30dUSD','USD lifetime revenue':'lifetimeRevenueUSD'}
def commercial_context(evidence):
    rows=[]
    for e in evidence:
        if 'commercial' not in e:continue
        c=e['commercial']
        if (e['source']!='trustmrr' or e['kind']!='revenue'
            or urlsplit(e['url']).hostname!='trustmrr.com'
            or c.get('basis')!='platform-reported-payment-processor'
            or c.get('scope')!='adjacent-product'
            or c.get('processor') not in ('Stripe','Polar','RevenueCat','DodoPayment','LemonSqueezy')
            or not e.get('period') or not e.get('observed')
            or set(c)!=set(COMMERCIAL_FIELDS)|{'basis','scope','processor'}):
            raise ValueError('invalid commercial provenance: '+e['id'])
        for k in COMMERCIAL_FIELDS:
            v=c[k]
            if v is None:continue
            if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or (k!='revenue30dGrowthPct' and v<0):
                raise ValueError('invalid commercial metric: '+e['id'])
        if c['activeSubscriptions'] is not None and type(c['activeSubscriptions']) is not int:
            raise ValueError('subscription count must be an integer')
        if c['arrUSD'] is not None:
            raise ValueError('ARR not independently sourced in V2.4a')
        if c['revenue30dGrowthPct'] is not None and (c['revenue30dUSD'] is None or c['revenue30dGrowthPct'] < -100):
            raise ValueError('growth requires reported 30-day revenue and valid change')
        metric=COMMERCIAL_UNITS.get(e['unit'])
        if not metric or e['value'] is None or c[metric]!=e['value']:
            raise ValueError('commercial display unit/value mismatch: '+e['id'])
        rows.append(dict(evidenceId=e['id'],subject=e['subject'],period=e['period'],observed=e['observed'],url=e['url'],**c))
    return rows

def build(data,history=(),root=ROOT):
    round_=json.loads((root/'research/round.json').read_text()); candidates=json.loads((root/'research/candidates.json').read_text())
    ev={x['id']:x for x in round_['evidence']}
    assert len(ev)==len(round_['evidence'])
    round_['audits']=active_audits(round_['audits'],data['asOf'])
    commercial=commercial_context(ev.values())
    commercial_ids={x['evidenceId'] for x in commercial}
    audit={a['source']:a for a in data['audits']}; ids={x['id'] for x in candidates}
    assert len(ids)==len(candidates)
    for c in candidates:
        assert set(c['ids'])<=ev.keys() and set(c['support']+c['counter'])<=set(c['ids'])
    obs=[]; seen=set()
    for o in data['observations']:
        oid=observation_id(o)
        if oid in seen:raise ValueError('duplicate live observation')
        seen.add(oid); matches,why=related(o)
        assert set(matches)<=ids
        obs.append(dict(id=oid,source=o['source'],title=o['title'],metric=o['metric'],value=o['value'],unit=o['unit'],period=o['period'],scope=o['scope'],url=o['url'],candidateIds=matches,disposition='context' if matches else 'review',reason=why))
    gate_reviews=gate_review(candidates,ev,round_['audits'],root,as_of=data['asOf'][:10])
    assessed=[]
    for c in candidates:
        support=[ev[i] for i in c['support']]
        family=sorted({next(a['family'] for a in round_['audits'] if a['id']==e['source']) for e in support})
        gates=['有初步自述' if any(e['kind']=='pain' for e in support) else '缺直接痛点',
               '未验证目标付款（预算/相邻营收仅线索）','未知；需直接竞争与替代品比较',
               '假设；需实际工作流与差评验证','未实测','未知；需平台替代压力测试']
        if c['id']=='construction':gates[2]='竞争反证：GCPay / Siteline 已服务相邻流程，Buildertrend 已覆盖住宅建筑商账单/PO；细分饱和度未知';gates[3]='未知：Buildertrend 已覆盖账单到审批/支付和 QuickBooks 同步；目标缺口需对照测试'
        if c['id']=='generic':gates[2]='反证：成熟供给与低收入';gates[3]='反证：现有产品已覆盖部分工作流'
        assessed.append({**c,'verdict':'HOLD' if c['id']=='generic' else 'RESEARCH' if c['id'] in ('archive','cfo','homewarranty','familyinbox') else 'VALIDATE',
            'commercialContextIds':[i for i in c['ids'] if i in commercial_ids], 'gateReview':gate_reviews[c['id']], 'gates':dict(zip(GATES,gates)),'sourceFamilies':family,'evidence':[ev[i] for i in c['ids']],
            'liveContextIds':[x['id'] for x in obs if c['id'] in x['candidateIds']]})
    referenced={i for c in candidates for i in c['ids']}
    research=[dict(e,candidateIds=[c['id'] for c in candidates if e['id'] in c['ids']],disposition='reviewed' if e['id'] in referenced else 'market-context' if e['id']=='G6' else 'review',reason='总体流量降幅是规模不等于增长的反证，不能据此立项' if e['id']=='G6' else '已进入明确机会判断' if e['id'] in referenced else '需进一步分析') for e in ev.values()]
    source_rows=[]
    for a in round_['audits']:
        auto=audit.get(a['id']); count=sum(e['source']==a['id'] for e in ev.values())
        source_rows.append(dict(id=a['id'],name=a['name'],manualStatus=a['status'],evidenceCount=count,apiStatus=auto['status'] if auto else 'not-connected',liveCount=auto['count'] if auto and auto['status']=='ok' else None,limitation=a['limitation'],nextAction='核查失败；保留历史' if auto and auto['status']=='failed' else '继续同期追踪与质量审查' if auto else a['required'],url=a['url']))
    extra=audit.get('stackexchange')
    source_rows.append(dict(id='stackexchange',name='Stack Exchange (公开聚合)',manualStatus='new',evidenceCount=0,apiStatus=extra['status'] if extra else 'not-collected',liveCount=extra['count'] if extra and extra['status']=='ok' else None,limitation='限定社区关键词提问数，非市场需求规模或付费；不存储个人身份/正文',nextAction='验证真实场景和独立付费' if extra and extra['status']=='ok' else '核查失败；保留历史',url='https://api.stackexchange.com/docs/advanced-search'))
    show=audit.get('hnshow')
    source_rows.append(dict(id='hnshow',name='Show HN (与 Ask HN 同一 API 家族)',manualStatus='new',evidenceCount=0,apiStatus=show['status'] if show else 'not-collected',liveCount=show['count'] if show and show['status']=='ok' else None,limitation='最新最多20条产品发布自述；不是独立需求、首次上线或收入证明',nextAction='独立核查官网及付款、用户痛点' if show and show['status']=='ok' else '核查失败；保留历史',url='https://github.com/HackerNews/API'))
    return dict(schemaVersion=1,asOf=data['asOf'],researchAsOf=round_['asOf'],sourceCoverage=source_rows,observations=obs,researchEvidence=research,commercialEvidence=commercial,commercialPolicy='相邻产品平台报告；不视为目标客户付费。未知 ARR/增长为 null；不推算利润。',candidates=assessed,githubTrends=trends(data,history),adoptionTrends=adoption_trends(data,history),counts=dict(registered=len(source_rows),apiOk=sum(x['apiStatus']=='ok' for x in source_rows),evidence=len(research),evidenceDisposition=sum(x['disposition']!='review' for x in research),observation=len(obs),context=sum(x['disposition']=='context' for x in obs),review=sum(x['disposition']=='review' for x in obs),go=0))
if __name__=='__main__':
    import sys
    d=Path(sys.argv[1]); latest=json.loads(d.read_text()); history=[json.loads(p.read_text()) for p in sorted(d.parent.glob('history/*.json'))]
    print(json.dumps(build(latest,history),ensure_ascii=False,indent=2))


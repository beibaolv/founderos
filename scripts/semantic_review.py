"""Explainable scene routing over already-authorized titles and reviewed research.
No network, embeddings, product merge, payment inference, or opportunity scoring.
"""
import json,re
from pathlib import Path
from datetime import date
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1]
# Narrow phrases; generic 'AI', 'app', 'tracking', 'classes' are deliberately not domain indicators.
RULES={
 'work':r'\b(?:developer|software developer|programming|code review|debugging|github repo|docker desktop|post-training|data extraction|workplace|job interview|window switcher|automate windows|business invoice|agent threads)\b|开发者|编程|代码|小企业|承包商|工程款|重复录入|工作流|采购单|施工',
 'health':r'\b(?:fitness tracker|workout|exercise routine|sleep quality|blood pressure|healthcare|medical appointment|physical therapy|medication reminder)\b|健康管理|运动记录|睡眠质量|康复|就医|用药提醒',
 'wealth':r'\b(?:personal finance|budgeting|bank statement|invoice|bookkeeping|tax return|expense tracker|mortgage|retirement savings|cfo)\b|发票|账单|记账|财务|损益|应收|应付|银行付款|票据|预算',
 'family':r'\b(?:school notice|school schedule|parenting|childcare|family calendar|school pickup|after-school|child care|parent-teacher)\b|家长|育儿|家庭订阅|儿童|学校通知|课外活动|两所学校|学校活动',
 'learning':r'\b(?:classroom(?:s)?|math textbook(?:s)?|language learning|study plan|learning feedback|textbook(?:s)?|homework|teacher resource|getting dumber)\b|学习诊断|学习反馈|课堂|教材|作业|数学学习|教学工具',
 'home':r'\b(?:home inventory|home warranty|moving box(?:es)?|house repair|home maintenance|storage box(?:es)?|home renovation)\b|新房|保修|维修|验房|住宅|收纳|搬家|家庭库存|房屋',
 'shopping':r'\b(?:price comparison|shopping list|product comparison|return policy|refund request|order tracking|coupon finder|shopping assistant)\b|比价|退换货|售后|购物清单|商品比较|优惠券|退款',
 'self':r'\b(?:ai anxiety|time management|habit tracker|daily routine|procrastination|personal productivity|focus timer|burnout)\b|自我管理|时间管理|习惯追踪|拖延|专注计时|情绪|焦虑',
 'social':r'\b(?:friendship|social event|group chat|relationship advice|dating app|messaging|friend group|social coordination)\b|社交|人际关系|群聊|约会|朋友聚会|关系沟通',
 'fun':r'\b(?:podcast(?:s)?|streaming service|tv shows|movie(?:s)?|video games?|gaming|hobby|cooklang|favorite niche books|music playlist)\b|娱乐|游戏|电影|播客|兴趣活动|休闲'
}
def tag(text):
    return [{'domain':k,'phrases':sorted({m.group(0).lower() for m in re.finditer(pattern,text,re.I)})} for k,pattern in RULES.items() if re.search(pattern,text,re.I)]
def build(data,history=(),root=ROOT):
    domains=json.loads((root/'research/domains.json').read_text())
    if set(RULES)!={d['id'] for d in domains}:raise ValueError('domain rule coverage mismatch')
    rows={}
    def put(row, text, explicit=None):
        matches=tag(text) if explicit is None else [{'domain':explicit,'phrases':['人工审查场景映射']}]
        if row['id'] in rows:raise ValueError('duplicate review id')
        row['tags']=matches;row['routing']='unclassified' if not matches else 'ambiguous' if len(matches)>1 else 'single'
        rows[row['id']]=row
    def is_hn(o):return o['source']=='hnshow' or (o['source']=='hn' and 'Ask HN' in o['scope'])
    current={str(o['key']) for o in data['observations'] if is_hn(o)}
    items={}
    for snap in sorted([*history,data],key=lambda s:s['asOf']):
        for o in snap['observations']:
            if not is_hn(o):continue
            key=str(o['key']); prev=items.get(key)
            if prev is None or o['observedAt']>=prev['observedAt']:items[key]=o
    for key,o in sorted(items.items()):
        title=o['title']
        # Feed membership alone does not establish a person asking for a solution.
        role='supply-title' if title.lower().startswith('show hn:') else 'ask-title' if title.lower().startswith('ask hn:') else 'other-title'
        topic='classroom-noise' if role=='supply-title' and re.search(r'\bnoise meter for classrooms\b',title,re.I) else None
        put(dict(id='hn:'+key,title=title,url=o['url'],period=o['period'],sourceFamily='hackernews',role=role,current=key in current,topic=topic,summary='仅标题路由；不是独立需求、首次发布、收入或付费证据。'),title)
    r=json.loads((root/'research/round.json').read_text())
    family={x['id']:('hackernews' if x['family']=='hn' else x['family']) for x in r['audits']}
    for e in r['evidence']:
        put(dict(id='research:'+e['id'],title=e['subject'],url=e['url'],period=e['period'],sourceFamily=family[e['source']],role='reviewed-'+e['kind'],current=None,topic=None,summary=e['summary']),e['subject']+' '+e['summary'])
    manual=json.loads((root/'research/semantic-review.json').read_text())
    if manual['schemaVersion']!=1:raise ValueError('invalid semantic research schema')
    reviewed=date.fromisoformat(manual['reviewedAt'])
    for e in manual['rows']:
        p=urlsplit(e['url'])
        if e['domain'] not in RULES or e['role'] not in ('practice-context','counter') or e['topic'] not in manual['topicDecision'] or p.scheme!='https' or not p.hostname or date.fromisoformat(e['period'].removeprefix('reviewed '))>reviewed:
            raise ValueError('invalid manual semantic reference')
        put(dict(id='semantic:'+e['id'],title=e['title'],url=e['url'],period=e['period'],sourceFamily=e['sourceFamily'],role=e['role'],current=None,topic=e['topic'],summary=e['summary']),'',e['domain'])
    result=list(rows.values())
    coverage=[]
    for d in domains:
        only=[x for x in result if any(t['domain']==d['id'] for t in x['tags'])]
        coverage.append(dict(id=d['id'],name=d['name'],matched=len(only),single=sum(x['routing']=='single' for x in only),ambiguous=sum(x['routing']=='ambiguous' for x in only),
                             sourceFamilies=sorted({x['sourceFamily'] for x in only})))
    return dict(schemaVersion=1,policy='规则短语和人工链接，只用于场景复核；同一条多标签不重复当成独立证据。HN Ask/Show 属同一来源族；标题/竞争/评论/预算/营收角色不混合。零匹配不代表零市场，未知不评分。',
                domains=coverage,rows=result,topicDecisions=manual['topicDecision'],
                counts=dict(total=len(result),single=sum(x['routing']=='single' for x in result),ambiguous=sum(x['routing']=='ambiguous' for x in result),unclassified=sum(x['routing']=='unclassified' for x in result)))

"""Dated, bounded manual commercial citations. No API access or inferred ARR.
Growth compares exact source-date anchors; flow windows must be explicitly known,
equal-length and disjoint. Repeated collector snapshots do not add evidence.
"""
from datetime import date,timedelta
from decimal import Decimal
import math

METRICS=('lifetimeRevenueUSD','mrrUSD','activeSubscriptions','revenue30dUSD')
HORIZONS=(7,30,90)
MAX_AGE_DAYS=7

def day(s):
    d=date.fromisoformat(s)
    if d.isoformat()!=s:raise ValueError('expected ISO calendar date')
    return d

def record(m, cutoff):
    d=day(m['asOf'])
    if d>cutoff:raise ValueError('future payment observation')
    if m['status'] not in ('expired','reported-connected'):raise ValueError('invalid payment status')
    values={k:m[k] for k in METRICS}
    for k,v in values.items():
        if v is not None and (type(v) not in (int,float) or not math.isfinite(v) or v<0 or (k=='activeSubscriptions' and type(v) is not int)):
            raise ValueError('invalid payment metric')
    w=m.get('revenueWindow')
    if w is not None:
        if set(w)!= {'start','end','basis'} or w['basis']!='explicitly-reported' or values['revenue30dUSD'] is None:
            raise ValueError('invalid revenue window basis')
        a,b=day(w['start']),day(w['end'])
        if (b-a).days!=29 or b>d:raise ValueError('expected explicit 30 calendar day window')
    return dict(asOf=m['asOf'],source=m['source'],processor=m['processor'],status=m['status'],**values,revenueWindow=w)

def build(current,history,as_of):
    cutoff=day(as_of)
    rows={}
    for p in current['products']:
        m=p['payment']; key=(m['source'],m['processor'])
        # The canonical product ID and exact processor/source URL must match.
        observations={}
        for snap in [*(s.get('productWatch',{}) for s in history),current]:
            for q in snap.get('products',[]):
                payment=q['payment']
                if q['id']!=p['id'] or (payment['source'],payment['processor'])!=key:continue
                r=record(payment,cutoff)
                rs=observations.setdefault(r['asOf'],[])
                if r not in rs:rs.append(r)
        timeline=[]
        for d,rs in sorted(observations.items()):
            # Conflicting records never silently overwrite or average.
            if len(rs)>1:
                timeline.append(dict(asOf=d,source=key[0],processor=key[1],status='conflict',**dict.fromkeys(METRICS),revenueWindow=None))
            else:timeline.append(rs[0])
        by_date={r['asOf']:r for r in timeline}
        anchor=by_date[m['asOf']]
        def compare(metric,n):
            prior_date=(day(anchor['asOf'])-timedelta(days=n)).isoformat()
            prior=by_date.get(prior_date)
            out=dict(days=n,metric=metric,previousDate=prior_date,currentDate=anchor['asOf'],previousValue=None,currentValue=None,delta=None,growthPct=None,reason='missing-endpoint')
            if anchor['asOf']!=timeline[-1]['asOf']:
                out['reason']='stale-anchor'
            elif anchor['status']!='reported-connected' or (cutoff-day(anchor['asOf'])).days>MAX_AGE_DAYS:
                out['reason']='expired-conflict-or-stale'
            elif prior is None:pass
            elif prior['status']!='reported-connected':out['reason']='prior-expired-or-conflict'
            elif prior[metric] is None or anchor[metric] is None:out['reason']='missing-metric'
            elif metric=='revenue30dUSD':
                wa,wb=prior['revenueWindow'],anchor['revenueWindow']
                if not wa or not wb:out['reason']='unknown-window'
                elif day(wa['end'])>=day(wb['start']):out['reason']='overlapping-windows'
                elif (day(wb['end'])-day(wa['end'])).days!=n:out['reason']='window-anchor-mismatch'
                else:out['reason']='comparable'
            else:out['reason']='comparable'
            if out['reason']=='comparable':
                a,b=Decimal(str(prior[metric])),Decimal(str(anchor[metric]))
                out.update(previousValue=prior[metric],currentValue=anchor[metric],delta=float(b-a))
                if a==0:out['reason']='zero-base'
                else:out['growthPct']=round(float((b-a)/a*100),2)
            return out
        comparisons=[compare(metric,n) for metric in ('mrrUSD','revenue30dUSD') for n in HORIZONS]
        rows[p['id']]=dict(observations=timeline,comparisons=comparisons,distinctDates=len(timeline),conflictDates=[r['asOf'] for r in timeline if r['status']=='conflict'],arrUSD=None,retention=None)
    return dict(schemaVersion=1,asOf=as_of,policy='仅同一产品、来源及支付处理方的有限人工引用；以来源日历日期为准，非精确小时。7/30/90日 MRR 比较需精确日期；近30日收入另需明示且不重叠等长窗口。当前锚点过期、冲突、超过7日或数据缺失均未知；零基数百分比未知；不推算ARR、利润或留存。',byProduct=rows)

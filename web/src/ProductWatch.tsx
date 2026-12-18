import type {ProductWatch as Watch,ProductWatchItem} from './types';
import {fmt} from './data';
import {ProductEvidence} from './ProductEvidence';
import {CommercialHistory} from './CommercialHistory';
import {paymentReview} from './paymentReview';
const dollars=(v:number|null)=>v==null?'未知':'$'+fmt(v);
const verdict={RESEARCH:'继续研究',HOLD:'暂缓',WATCH_STALE:'过期观察'};
export function ProductWatch({watch,match,today=watch?.commercialHistory?.asOf??watch?.reviewedAt??''}:{watch?:Watch;match:(p:ProductWatchItem)=>boolean;today?:string}){
 const items=watch?.products.filter(p=>match(p)||!!watch.evidenceMap?.byProduct[p.id]&&match({...p,evidenceGroup:watch.evidenceMap.byProduct[p.id]} as ProductWatchItem))??[];
 return <section aria-label="新产品商业观察">
 <h2>新产品商业观察</h2>
 {!watch?<p className="empty">此历史或备用快照没有人工产品观察；不是零收入或零机会。</p>:<>
 <p className="muted">复核日期 {watch.reviewedAt} · {watch.policy} · 手工复核，不能作为增长排名。</p>
 {items.length===0?<div className="empty">无匹配产品</div>:<div className="productwatch-grid">{items.map(p=>{const history=watch.commercialHistory?.byProduct[p.id];const growth=history?.comparisons.find(c=>c.metric==='revenue30dUSD'&&c.days===30)?.growthPct;const review=paymentReview(p,history,today);const conflict=review.state==='conflict'||review.state==='unknown';const current=review.state==='reported';return <article className="productwatch evidence" key={p.id}>
 <div className="row"><h3>{p.name}</h3><span className={'badge '+(p.verdict==='RESEARCH'?'research':'hold')}>{verdict[p.verdict]}</span></div>
 <p>{p.description}</p><small>{p.audience} · 创立月份 {p.foundedMonth}（自述） · 团队 {fmt(p.teamSizeReported)} 人（自述）</small>
 <p>首次上线：{p.launchDate??'未知'} · 留存：未知</p>
 <div className="paymentbox">
 <div className="eyebrow">{review.state==='conflict'?'同日数据冲突 · 不可用':review.state==='unknown'?'日期未知或异常 · 不可用':review.state==='expired'?'历史过期 · 非当前收入':review.state==='stale'?'超过7日或锚点落后 · 非当前收入':'平台报告 · 非审计'} · {p.payment.processor} · 数据日期 {p.payment.asOf} · {review.age===null?'日期待核验':review.age+' 日前（UTC '+today+'）'}</div>
 {!current&&<p className="muted">以下为历史报告值，不代表当前商业表现。</p>}
 <div className="paymentgrid"><div><small>累计收入 USD</small><strong>{dollars(conflict?null:p.payment.lifetimeRevenueUSD)}</strong></div><div><small>MRR USD</small><strong>{dollars(conflict?null:p.payment.mrrUSD)}</strong></div><div><small>近30日收入 USD</small><strong>{dollars(conflict?null:p.payment.revenue30dUSD)}</strong></div><div><small>活跃订阅</small><strong>{fmt(conflict?null:p.payment.activeSubscriptions)}</strong></div></div>
 <p>可区分的历史支付观测：{fmt(watch.distinctPaymentDates[p.id])} · 近30日收入的30日可比增长：{!current||growth==null?'未知':fmt(growth)+'%'} · ARR / 利润：未知</p>
 {p.payment.dateNote&&<p>{p.payment.dateNote}</p>}
 <a href={p.payment.source} target="_blank" rel="noreferrer">平台原始收入证据 ↗</a></div>
 <details className="payment-review"><summary>下一次同口径 MRR 核验</summary>
 <p className="muted">以下仅为仍可尝试的精确来源日期，不是预测、收入或已安排的采集；超期或无有效 MRR 时先复核原始来源。历史日期不可补造，新增观测需实际来源支持。</p>
 <ul>{review.targets.map(t=><li key={t.days}>{t.days} 日：{t.on?t.on+'（基准 '+t.from+'）':'先取得可用的同源 MRR 日期'}</li>)}</ul>
 <p>近30日收入还需明示不重叠窗口；留存、利润及 ARR 不推算。</p></details>
 {history&&<CommercialHistory group={history} policy={watch.commercialHistory!.policy}/>}
 <p>标价：{p.pricing}</p>
 <p><a href={p.productReference} target="_blank" rel="noreferrer">产品参考 ↗</a> · {p.productReferenceType}</p>
 <p><a href={p.website} target="_blank" rel="noreferrer">产品网址 ↗</a></p>
 <p><a href={p.demand.url} target="_blank" rel="noreferrer">独立需求线索 ↗</a> · {p.demand.summary}</p>
 <p><a href={p.counter.url} target="_blank" rel="noreferrer">直接竞品反证 ↗</a> · {p.counter.summary}</p>
 {p.additionalCounter&&<p><a href={p.additionalCounter.url} target="_blank" rel="noreferrer">补充直接竞品反证 ↗</a> · {p.additionalCounter.summary}</p>}
 <ProductEvidence group={watch.evidenceMap?.byProduct[p.id]}/>
 <div className="wedge"><b>研判：</b>{p.decision}<p><b>下一步：</b>{p.next}</p></div>
 </article>})}</div>}</>}
 </section>
}

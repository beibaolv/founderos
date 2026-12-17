import type {CommercialHistoryGroup} from './types';
import {fmt} from './data';
const usd=(v:number|null)=>v==null?'未知':'$'+fmt(v);
const reason:Record<string,string>={'missing-endpoint':'缺精确日期观测','expired-conflict-or-stale':'过期、冲突或超过7日','stale-anchor':'当前锚点落后','prior-expired-or-conflict':'历史观测过期或冲突','missing-metric':'缺同口径指标','unknown-window':'窗口未明示','overlapping-windows':'收入窗口重叠','window-anchor-mismatch':'窗口与日期间隔不同','zero-base':'零基数不可算百分比','comparable':'同口径可比'};
export function CommercialHistory({group,policy}:{group:CommercialHistoryGroup;policy:string}){
 return <details className="commercial-history"><summary>日期与增长核验 · {group.distinctDates} 个来源日期</summary>
 <p className="muted">{policy}</p>
 <div className="tablewrap"><table><thead><tr><th>来源日期</th><th>状态</th><th>累计收入 USD</th><th>MRR USD</th><th>近30日收入 USD</th><th>活跃订阅</th></tr></thead><tbody>{group.observations.map(o=><tr key={o.asOf}><td><a href={o.source} target="_blank" rel="noreferrer">{o.asOf} ↗</a><br/><small>{o.processor}</small></td><td>{o.status==='conflict'?'同日冲突':o.status==='expired'?'过期':'平台报告'}</td><td>{usd(o.lifetimeRevenueUSD)}</td><td>{usd(o.mrrUSD)}</td><td>{usd(o.revenue30dUSD)}<br/><small>{o.revenueWindow?o.revenueWindow.start+' / '+o.revenueWindow.end:'窗口未知'}</small></td><td>{fmt(o.activeSubscriptions)}</td></tr>)}</tbody></table></div>
 <div className="tablewrap"><table><thead><tr><th>指标 / 期间</th><th>需比较来源日期</th><th>变化</th><th>增长率</th><th>判定</th></tr></thead><tbody>{group.comparisons.map(c=><tr key={c.metric+':'+c.days}><td>{c.metric==='mrrUSD'?'MRR':'近30日收入'} · {c.days}日</td><td>{c.previousDate} → {c.currentDate}</td><td>{usd(c.delta)}</td><td>{c.growthPct==null?'未知':fmt(c.growthPct)+'%'}</td><td>{reason[c.reason]??'未知'}</td></tr>)}</tbody></table></div></details>
}

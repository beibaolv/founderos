import type {ProductEvidenceGroup,ProductEvidenceMap,ProductWatchItem} from './types';
const roles={'demand':'用户需求自述','payment-self-report':'相邻产品付款自述','payment-platform':'产品平台支付报告','counter':'竞争反证','supply':'产品供给自述'};
const scopes:Record<string,string>={'adjacent-product':'相邻产品','adjacent-workflow':'相邻工作流','direct-alternative':'直接替代','observed-product':'本产品'};
export function ProductEvidence({group}:{group?:ProductEvidenceGroup}){
 if(!group)return <p className="muted">历史快照尚无证据映射。</p>;
 return <details className="evidence-map"><summary>供需证据链 · {group.rows.length} 条 · {group.sourceFamilies.length} 个来源族</summary>
 <p className="muted">需求来源族：{group.demandFamilies.join(' / ')||'未知'}。不同来源族不等于独立人数；同一平台不重复计数。</p>
 <p>目标客户实付：未知 · 长期频率：未知 · 可比增长：未知</p>
 {group.rows.map(r=><div key={r.id} className="mapping-row"><small>{roles[r.role]} · {scopes[r.scope]??r.scope} · {r.sourceFamily} · {r.period}</small><p><a href={r.url} target="_blank" rel="noreferrer">{r.subject} ↗</a> · {r.summary}</p><small>{r.limitation}</small></div>)}
 </details>
}
export function DemandProductLinks({map,products,match,openWinners}:{map?:ProductEvidenceMap;products:ProductWatchItem[];match:(thing:unknown)=>boolean;openWinners:()=>void}){
 if(!map)return null;
 const items=products.filter(p=>match({product:p,group:map.byProduct[p.id]}));
 return <section aria-label="跨来源场景映射"><h2>供需证据映射</h2><p className="muted">{map.policy}</p>
 {items.map(p=>{const g=map.byProduct[p.id];return g&&<article className="evidence" key={p.id}><h3>{p.name} · {p.domain}</h3><p>{g.demandFamilies.length} 个需求来源族 · {g.rows.filter(r=>r.role==='counter').length} 条竞品反证 · 目标客户实付未知</p><ProductEvidence group={g}/></article>})}
 <button className="button secondary" onClick={openWinners}>查看产品收入与研判 →</button></section>
}

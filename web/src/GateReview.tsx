import type {Candidate} from './types';
const stateLabel={PARTIAL:'初步支持',COUNTER:'存在反证',MIXED:'支持与反证并存',UNKNOWN:'缺直接证据'};
const roleLabel={support:'支持线索',counter:'反证线索',context:'背景/间接线索'};
const scopeLabel={'target-workflow':'目标场景相关','adjacent-workflow':'相邻场景','market':'市场背景','alternative':'现有替代'};
export function GateReview({candidate}:{candidate:Candidate}){
 const review=candidate.gateReview;
 if(!review)return <><p className="muted">历史快照未包含逐门槛证据核验；不代表通过。</p>{Object.entries(candidate.gates).map(([k,v])=><div className="gate" key={k}><b>{k}</b><span>{v}</span></div>)}</>;
 return <section aria-label="逐门槛证据矩阵" className="gate-review"><p className="muted">人工复核 {review.reviewedAt} · 已验证通过 {review.passed}/{review.required} · {review.policy}</p>
 {review.gates.map(g=><details className="gate-detail" key={g.gate}>
 <summary><b>{g.gate}</b><span>{stateLabel[g.state]} · {g.result}</span></summary>
 <p><b>缺失条件：</b>{g.missing}</p>
 {g.links.length===0?<p className="muted">没有已关联的直接证据</p>:<ul>{g.links.map(l=>{const e=candidate.evidence.find(x=>x.id===l.evidenceId);return <li key={l.evidenceId}><small>{roleLabel[l.role]} · {scopeLabel[l.scope]} · {l.sourceFamily} · {e?.period??'日期未知'}</small>{e?<><a href={e.url} target="_blank" rel="noreferrer">{e.id} · {e.subject} ↗</a><p>{e.summary}</p></>:<p>缺失证据引用 {l.evidenceId}</p>}</li>})}</ul>}
 <p><b>验证动作：</b>{g.test}</p><p><b>停止条件：</b>{g.stop}</p>
 </details>)}
 <details className="gate-detail"><summary><b>八维评分（独立于硬门槛）</b><span>{review.opportunityScore??'UNKNOWN'}</span></summary><p>{review.scoreReason}</p><div className="weights">{Object.entries(review.scoreWeights).map(([k,v])=><div key={k}>{k} · 权重 {v}%<b>{review.scoreDimensions[k]??'UNKNOWN'}</b></div>)}</div></details>
 </section>
}

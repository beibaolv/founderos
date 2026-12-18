import type {Candidate} from './types';
const stateLabel={PARTIAL:'初步支持',COUNTER:'存在反证',MIXED:'支持与反证并存',UNKNOWN:'缺直接证据',VERIFIED:'类型化证据已核验'};
const roleLabel={support:'支持线索',counter:'反证线索',context:'背景/间接线索'};
const scopeLabel={'target-workflow':'目标场景相关','adjacent-workflow':'相邻场景','market':'市场背景','alternative':'现有替代'};
const marketRequirements:Record<string,string>={
 '长期痛点':'至少90天、5家独立目标组织，其中至少60%持续每周受阻；需独立复核。',
 '低饱和度':'有界市场普查至少30个方案、30家目标买方；充分替代产品≤3、买方可用率≤20%。',
 '现有方案不足':'至少3种直接替代、30个匹配任务；最佳现有方案至少50%未达预设标准。',
 '低平台替代风险':'至少3种当前通用平台、30个匹配任务；至少80%全部未达预设标准且有结构性限制；90天内。'
};
const scoreRequirements:Record<string,string>={
 '真实需求':'≥30家目标组织、90天持续周度痛点占比',
 '市场增长':'同一有界市场相邻两个30天实付买方数，基期≥30家',
 '付费意愿':'≥30家合格目标买方实际结算转化率',
 '竞争空白':'最佳现有方案未达标任务占比，≥30个匹配任务',
 'MVP可行性':'≥30个匹配端到端任务验收通过率（含人审）',
 '小团队适配度':'≤3 FTE、30–90天、≥10个预定里程碑验收率',
 '获客可行性':'≥100家合格潜客实际净付费转化率（含获客成本核查）',
 '低运营成本':'30天全成本/实际净结算收入（≥30样本，USD）'
};
export function GateReview({candidate}:{candidate:Candidate}){
 const review=candidate.gateReview;
 if(!review)return <><p className="muted">历史快照未包含逐门槛证据核验；不代表通过。</p>{Object.entries(candidate.gates).map(([k,v])=><div className="gate" key={k}><b>{k}</b><span>{v}</span></div>)}</>;
 return <section aria-label="逐门槛证据矩阵" className="gate-review"><p className="muted">人工复核 {review.reviewedAt} · 已验证通过 {review.passed}/{review.required} · {review.policy}</p>
 {review.gates.map(g=><details className="gate-detail" key={g.gate}>
 <summary><b>{g.gate}</b><span>{stateLabel[g.state]} · {g.result}</span></summary>
 <p><b>{g.result==='PASS'?'原始验证要求：':'缺失条件：'}</b>{g.missing}</p>
 {!g.proofs&&g.gate==='付费证明'&&<p className="muted">核验要求：至少两条独立、已结算的目标客户软件付款/付费试点，原始公开凭证与独立佐证；180 天内。预算、标价、相邻 MRR 不算。</p>}
 {!g.proofs&&g.gate==='AI 数量级改善'&&<p className="muted">核验要求：独立可复核的同任务、同口径等长窗口对照，至少 30 个任务，计算完整流程（含人审）；速度 ≥10 倍且准确率不降、≥98%。厂商案例只作线索。</p>}
 {!g.proofs&&marketRequirements[g.gate]&&<p className="muted">核验要求：{marketRequirements[g.gate]}</p>}
 {g.proofs&&<div className="wedge"><b>独立公开证据核验：{g.proofReason}</b>{g.proofs.map(p=><div key={p.id}><p>{p.status} · {p.eventDate} · {p.summary}</p><small>复核 {p.reviewedAt} · {p.sourceFamilies.join(' / ')}</small><ul>{p.evidenceIds.map(id=>{const e=candidate.evidence.find(e=>e.id===id);return <li key={id}>{e?<a href={e.url} target="_blank" rel="noreferrer">{id} · {e.subject} ↗</a>:id}</li>})}</ul></div>)}</div>}
 {g.links.length===0?<p className="muted">没有已关联的直接证据</p>:<ul>{g.links.map(l=>{const e=candidate.evidence.find(x=>x.id===l.evidenceId);return <li key={l.evidenceId}><small>{roleLabel[l.role]} · {scopeLabel[l.scope]} · {l.sourceFamily} · {e?.period??'日期未知'}</small>{e?<><a href={e.url} target="_blank" rel="noreferrer">{e.id} · {e.subject} ↗</a><p>{e.summary}</p></>:<p>缺失证据引用 {l.evidenceId}</p>}</li>})}</ul>}
 <p><b>验证动作：</b>{g.test}</p><p><b>停止条件：</b>{g.stop}</p>
 </details>)}
 <details className="gate-detail"><summary><b>八维评分（独立于硬门槛）</b><span>{review.opportunityScore??'UNKNOWN'}</span></summary><p>{review.scoreReason}</p><p className="muted">已测量 {Object.values(review.scoreDimensions).filter(v=>v!==null).length}/8；不是门槛通过数或立项建议。</p><div className="weights">{Object.entries(review.scoreWeights).map(([k,v])=><div key={k}>{k} · 权重 {v}%<b>{review.scoreDimensions[k]??'UNKNOWN'}</b><small>{scoreRequirements[k]}</small></div>)}</div>{Object.entries(review.scoreMeasurements??{}).map(([dimension,measurements])=><div className="wedge" key={dimension}><b>{dimension} · 独立测量</b>{measurements.map(m=><div key={m.id}><p>{m.status} · {m.windowStart} 至 {m.windowEnd} · {m.numerator}/{m.denominator} · {m.metric} {m.unit} · 分数 {m.score??'UNKNOWN'}</p><small>{m.method} · {m.protocolId} / {m.datasetId} · {m.sourceFamilies.join(' / ')} · 复核 {m.reviewedAt}</small><ul>{m.evidenceIds.map(id=>{const e=candidate.evidence.find(e=>e.id===id);return <li key={id}>{e?<a href={e.url} target="_blank" rel="noreferrer">{id} · {e.subject} ↗</a>:id}</li>})}</ul></div>)}</div>)}</details>
 </section>
}

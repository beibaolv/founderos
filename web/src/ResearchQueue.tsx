import {useState} from 'react';
import type {Candidate} from './types';
import {buildQueue,filterQueue,STAGES,type Focus,type QueueScope,type Stage} from './researchQueue';
type Props={candidates:Candidate[];saved:string[];status:Record<string,string>;focus:Focus;asOf:string;match:(c:Candidate)=>boolean;onStage:(id:string,stage:Stage)=>void;onFocus:(id:string,gate:string)=>void;onWatch:(id:string)=>void;onOpen:(c:Candidate)=>void};
export function ResearchQueue({candidates,saved,status,focus,asOf,match,onStage,onFocus,onWatch,onOpen}:Props){
 const [scope,setScope]=useState<QueueScope>('active');
 const [watchedOnly,setWatchedOnly]=useState(false);
 const rows=buildQueue(candidates,saved,status,focus,new Date().toISOString().slice(0,10),asOf);
 const visible=filterQueue(rows,scope,watchedOnly,match);
 return <section className="research-queue" aria-label="个性化研究任务队列">
  <h2>下一步研究任务</h2>
  <p className="muted">关注优先、个人阶段、原研究顺序；暂缓或否决不进入活动队列。任务不是创业评分，手动阶段不会改变公开门槛或 GO。</p>
  <div className="toolbar queue-toolbar"><label>队列 <select aria-label="研究队列范围" value={scope} onChange={e=>setScope(e.target.value as QueueScope)}><option value="active">待推进 · {rows.filter(r=>r.active).length}</option><option value="inactive">暂停 / HOLD / 否决 · {rows.filter(r=>!r.active).length}</option><option value="all">全部 · {rows.length}</option></select></label><label><input type="checkbox" checked={watchedOnly} onChange={e=>setWatchedOnly(e.target.checked)}/> 仅关注方向</label></div>
  {visible.length===0?<p className="empty">当前筛选没有研究任务；可查看其他阶段或调整关注筛选。</p>:<div className="queue-grid">{visible.map(r=>{
   const c=r.candidate,g=r.gate;
   return <article className="queue-card" key={c.id} data-candidate={c.id}>
    <div className="row"><span className={'badge '+c.verdict.toLowerCase()}>{c.verdict}</span><button className="star" aria-label={r.watched?'队列取消关注':'队列加入关注'} onClick={()=>onWatch(c.id)}>{r.watched?'★':'☆'}</button></div>
    <h3>{c.title}</h3><small>{r.watched?'已关注 · ':''}{r.inactiveReason??r.reason}</small>
    <label>个人阶段 <select aria-label={c.title+' 研究阶段'} value={r.stage} onChange={e=>onStage(c.id,e.target.value as Stage)}>{STAGES.map(s=><option key={s}>{s}</option>)}</select></label>
    {c.gateReview&&r.active&&<label>当前验证门槛 <select aria-label={c.title+' 验证门槛'} value={r.focusValid?focus[c.id]:''} onChange={e=>onFocus(c.id,e.target.value)}><option value="">自动建议{g?' · '+g.gate:''}</option>{c.gateReview.gates.filter(x=>x.result==='UNKNOWN').map(x=><option key={x.gate} value={x.gate}>{x.gate}</option>)}</select></label>}
    <div className="queue-action"><b>{r.active?(g?.gate??'待补证')+' · UNKNOWN':r.inactiveReason}</b>
      {r.active&&g&&<p>{g.missing}</p>}
      <p><b>下一步：</b>{r.action}</p><p><b>停止条件：</b>{r.stop}</p>
      {r.active&&g&&<details><summary>任务关联证据 · {g.links.length} 条引用</summary><ul>{g.links.map(l=>{const e=c.evidence.find(x=>x.id===l.evidenceId);return <li key={l.evidenceId}>{e?<a href={e.url} target="_blank" rel="noreferrer">{e.id} · {e.subject} ↗</a>:<span>引用缺失 · {l.evidenceId}</span>} <small>· {l.role==='counter'?'反证':l.role==='support'?'初步支持':'间接背景'} · {l.sourceFamily}</small></li>})}</ul></details>}
    </div>
    <small className="muted">人工复核：{c.gateReview?.reviewedAt??'未知'} · 快照：{asOf.slice(0,10)}{r.refreshNeeded?' · 需重新核查日期/时效':''}</small>
    <button className="linkbtn" onClick={()=>onOpen(c)}>查看机会与完整门槛 →</button>
   </article>;
  })}</div>}
  <p className="muted">阶段、关注和验证门槛只保存于本浏览器；不上传。复核超过30日或采集快照超过2日仅提示检查时效，不判定证据失效。</p>
 </section>
}

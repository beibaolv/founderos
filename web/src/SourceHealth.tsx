import React,{useState} from 'react';
import type {SourceHealth as Health} from './types';
const accessLabels:Record<string,string>={'existing-adapter':'现有有限采集','permission-required':'需额外授权','manual-only':'仅有限人工研究','unverified':'自动权限未核实'};
const statusLabels:Record<string,string>={ok:'成功',failed:'失败','not-collected':'未采样','not-connected':'未接通'};
const ts=(v:string|null)=>v?v.replace('T',' ').slice(0,19)+' UTC':'未知';
const val=(v:number|null)=>v===null?'未知':v;
export function SourceHealth({health,match}:{health?:Health;match:(v:unknown)=>boolean}){
 const [access,setAccess]=useState('all'),[status,setStatus]=useState('all');
 if(!health)return <section aria-label="数据源健康矩阵"><p className="empty">此历史快照没有源健康矩阵；失败或未采集不代表零需求。</p></section>;
 const rows=health.rows.filter(r=>(access==='all'||r.access===access)&&(status==='all'||r.autoStatus===status)&&match(r));
 return <section aria-label="数据源健康矩阵">
  <h2>权限与采集健康矩阵 · {health.rows.length} 来源</h2>
  <p className="muted">截至 {ts(health.asOf)}（已发布批次，非实时）。全源失败不会刷新快照；检查 <a href={health.actionsUrl} target="_blank" rel="noreferrer">采集 Actions ↗</a>。失败或未采样计数为未知，与历史成功分开。现有有限采集不代表通用数据许可。</p>
  <div className="auditgrid">{Object.entries(accessLabels).map(([k,v])=><article className="domain" key={k}><small>{v}</small><strong>{health.counts[k]??0}</strong></article>)}</div>
  <div className="filters"><label>访问权限 <select aria-label="源访问权限" value={access} onChange={e=>setAccess(e.target.value)}><option value="all">全部</option>{Object.entries(accessLabels).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label> <label>采集状态 <select aria-label="源采集状态" value={status} onChange={e=>setStatus(e.target.value)}><option value="all">全部</option>{Object.entries(statusLabels).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label></div>
  <p className="muted">显示 {rows.length}/{health.rows.length}；人工状态与 API 健康独立。来源家族相同不作独立交叉验证。</p>
  <div className="tablewrap"><table><thead><tr><th>来源 / 家族</th><th>权限 / 人工</th><th>本轮 API / 样本</th><th>最近成功 / 失败（发布批次）</th><th>范围、保留及恢复</th></tr></thead><tbody>{rows.map(r=><tr className="source-health-row" key={r.id}><td><a href={r.url} target="_blank" rel="noreferrer">{r.name}</a><br/><small>{r.family}</small></td><td>{accessLabels[r.access]}<br/><small>人工：{r.manualStatus} · {r.manualObserved??'日期未知'} · 证据 {r.evidenceCount}</small><br/><a href={r.policyUrl} target="_blank" rel="noreferrer">来源规则/文档 ↗</a></td><td>{statusLabels[r.autoStatus]} · {val(r.currentCount)}<br/><small>最近尝试 {ts(r.lastAttemptAt)}</small>{r.error&&<p>{r.error}</p>}</td><td><small>成功 {ts(r.lastSuccessfulAt)}<br/>历史样本 {val(r.lastSuccessfulCount)}<br/>失败 {ts(r.lastFailureAt)}<br/>连续失败批次 {val(r.consecutiveFailures)}</small></td><td><details><summary>范围与恢复</summary><p>{r.scope}</p><p>当前指标：{r.metrics.join('；')||'未知'}</p><p>{r.accessNote}</p><p>{r.retention}</p><p>{r.limitation}</p><p>{r.remediation}</p></details></td></tr>)}</tbody></table></div>
  {!rows.length&&<p className="empty">无符合筛选的来源</p>}
 </section>
}

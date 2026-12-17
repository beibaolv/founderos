import React,{useState} from 'react';
import type {SemanticReview as Review} from './types';
const roles:Record<string,string>={'ask-title':'Ask HN · 问题标题','supply-title':'Show HN · 供给标题','other-title':'社区其他标题','practice-context':'教育实践背景','counter':'直接竞争反证','reviewed-pain':'人工需求自述','reviewed-review':'人工评论','reviewed-counter':'人工反证','reviewed-budget':'发布预算','reviewed-revenue':'平台报告收入','reviewed-growth':'增长指标','reviewed-adoption':'采用指标','reviewed-price':'标价','reviewed-supplier':'厂商自述','reviewed-tech':'技术供给'};
export function SemanticReview({review,match}:{review?:Review;match:(o:unknown)=>boolean}){
 const [domain,setDomain]=useState('all'),[routing,setRouting]=useState('all'),[role,setRole]=useState('all');
 if(!review)return <section aria-label="场景复核队列"><h2>场景复核队列</h2><p className="muted">历史快照没有场景路由结果，未知不是零需求。</p></section>;
 const names=Object.fromEntries(review.domains.map(d=>[d.id,d.name]));
 const rows=review.rows.filter(r=>match(r)&&(domain==='all'||r.tags.some(t=>t.domain===domain))&&(routing==='all'||r.routing===routing)&&(role==='all'||r.role===role));
 const roleKeys=[...new Set(review.rows.map(r=>r.role))].sort();
 return <section className="semantic-review" aria-label="场景复核队列">
 <h2>场景复核队列 · 十个领域</h2>
 <p className="muted">{review.policy}</p>
 <div className="domainGrid semantic-domains">{review.domains.map(d=><button className={'domain '+(domain===d.id?'selected-domain':'')} key={d.id} onClick={()=>setDomain(domain===d.id?'all':d.id)} aria-pressed={domain===d.id}><h3>{d.name}</h3><strong>{d.matched}</strong><small>{d.matched?d.ambiguous+' 条跨领域 · '+d.sourceFamilies.length+' 来源族':'本批未匹配；市场需求未知'}</small></button>)}</div>
 <div className="row semantic-filters"><label>领域 <select aria-label="场景领域" value={domain} onChange={e=>setDomain(e.target.value)}><option value="all">全部领域</option>{review.domains.map(d=><option value={d.id} key={d.id}>{d.name}</option>)}</select></label>
 <label>路由 <select aria-label="场景路由" value={routing} onChange={e=>setRouting(e.target.value)}><option value="all">全部</option><option value="single">单领域</option><option value="ambiguous">跨领域待复核</option><option value="unclassified">未分类</option></select></label>
 <label>证据角色 <select aria-label="场景证据角色" value={role} onChange={e=>setRole(e.target.value)}><option value="all">全部角色</option>{roleKeys.map(k=><option key={k} value={k}>{roles[k]??k}</option>)}</select></label></div>
 <p><b>{rows.length} 条待复核</b> · 全部 {review.counts.total} 条，其中跨领域 {review.counts.ambiguous}、未分类 {review.counts.unclassified}。不自动去重成同一产品或机会。</p>
 {Object.entries(review.topicDecisions).filter(([k])=>rows.some(r=>r.topic===k)).map(([k,t])=><article className="evidence semantic-topic" key={k}><h3>{t.label} · {t.decision}</h3><p>{t.reason}</p><p>{t.next}</p></article>)}
 {rows.length===0?<p className="empty">当前筛选无匹配；不代表市场无需求。</p>:<div className="rows semantic-rows">{rows.map(r=><article className="evidence semantic-row" key={r.id}><div className="eyebrow">{roles[r.role]??r.role} · {r.sourceFamily} · {r.period} · {r.current===true?'本轮样本':r.current===false?'历史样本':'人工审查'}</div><a href={r.url} target="_blank" rel="noreferrer">{r.title} ↗</a><p>{r.summary}</p><small>{r.routing==='ambiguous'?'跨领域待复核 · ':r.routing==='unclassified'?'未分类 · ':''}{r.tags.length?r.tags.map(t=>names[t.domain]+'：'+t.phrases.join('、')).join(' / '):'没有明确场景短语'}</small></article>)}</div>}
 </section>
}

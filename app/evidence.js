/* FounderOS V2.2: display only validated evidence, not an autonomous investment verdict. */
(()=> {
 const $=id=>document.getElementById(id), h=s=>String(s??'未知').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 let current=null;
 const link=(url,label='来源')=>/^https:\/\//.test(url||'')?'<a href="'+h(url)+'" target="_blank" rel="noopener">'+h(label)+' ↗</a>':'';
 function validate(d){
  if(!d||d.schemaVersion!==1||!Array.isArray(d.sourceCoverage)||d.sourceCoverage.length!==46||new Set(d.sourceCoverage.map(x=>x.id)).size!==46||!Array.isArray(d.candidates)||!Array.isArray(d.observations)||!Array.isArray(d.researchEvidence)||!Array.isArray(d.githubTrends))throw Error('分析结构不符');
  const obs=new Set(d.observations.map(x=>x.id)), ids=new Set(d.candidates.map(x=>x.id)), ev=new Set(d.researchEvidence.map(x=>x.id));
  if(obs.size!==d.observations.length||ev.size!==d.researchEvidence.length||d.observations.some(x=>!Array.isArray(x.candidateIds)||x.candidateIds.some(i=>!ids.has(i))||!/^https:\/\//.test(x.url))||d.candidates.some(x=>!['VALIDATE','RESEARCH','HOLD'].includes(x.verdict)||x.ids.some(i=>!ev.has(i))||x.liveContextIds.some(i=>!obs.has(i))))throw Error('证据引用不完整');
  if(d.counts.observation!==obs.size||d.counts.evidence!==ev.size||d.counts.review+d.counts.context!==obs.size||d.counts.go!==0)throw Error('覆盖计数不符');
  return d;
 }
 function render(){
  if(!current)return;const d=current,q=$('f22query').value.toLowerCase().trim(),mode=$('f22mode').value;
  const match=x=>!q||JSON.stringify(x).toLowerCase().includes(q);
  $('f22stats').innerHTML=[['API 成功',d.counts.apiOk+'/46'],['人工证据已归类',d.counts.evidenceDisposition+'/'+d.counts.evidence],['自动观测',d.counts.observation],['待人工研判',d.counts.review],['已达 GO',d.counts.go]].map(([k,v])=>'<div><strong>'+h(v)+'</strong><small>'+h(k)+'</small></div>').join('');
  $('f22status').textContent='分析快照 '+d.asOf+' · 人工证据 '+d.researchAsOf+'；自动归类仅为上下文，不是付费验证。';
  $('f22cards').innerHTML=d.candidates.filter(x=>match(x)&&(!mode||x.verdict===mode)).map(c=>'<article class="v2opp"><div class="v2fhead"><span class="v2tag '+(c.verdict==='HOLD'?'v2red':'v2amber')+'">'+h(c.verdict)+'</span><small>'+h(c.sourceFamilies.length)+' 个支持来源家族 · '+h(c.liveContextIds.length)+' 个自动上下文</small></div><h3>'+h(c.title)+'</h3><p><b>目标客户：</b>'+h(c.buyer)+'</p><p><b>痛点：</b>'+h(c.pain)+'</p><p><b>最小切入点：</b>'+h(c.wedge)+'</p><div class="v2analysis"><b>判断：</b>'+h(c.assessment)+'</div><p><b>第一步：</b>'+h(c.action)+'</p><p><b>停止条件：</b>'+h(c.stop)+'</p><details><summary>六项门槛 · 明确缺证</summary>'+Object.entries(c.gates).map(([k,v])=>'<p><b>'+h(k)+'：</b>'+h(v)+'</p>').join('')+'</details><details><summary>人工支持、反证和自动上下文</summary>'+c.evidence.map(e=>'<p><b>'+h(e.id)+' · '+h(c.counter.includes(e.id)?'反证/风险':c.support.includes(e.id)?'支持线索':'背景')+' · '+h(e.subject)+'</b> '+h(e.summary)+' '+link(e.url)+'</p>').join('')+d.observations.filter(o=>c.liveContextIds.includes(o.id)).map(o=>'<p>'+h(o.title)+' · '+h(o.value)+' '+h(o.unit)+' · '+h(o.reason)+' '+link(o.url)+'</p>').join('')+'</details><button class="action" data-f22-brain="'+h(c.id)+'">复制 Brainstorm Prompt</button></article>').join('')||'<p>无符合条件的机会。</p>';
  $('f22queue').innerHTML=d.observations.filter(match).map(o=>'<tr><td>'+h(o.title)+'<small> · '+h(o.source)+'</small></td><td>'+h(o.value)+' '+h(o.unit)+' · '+h(o.period)+'</td><td>'+h(o.disposition==='context'?'已关联上下文':'待人工研判')+'</td><td>'+h(o.reason)+' '+link(o.url)+'</td></tr>').join('');
  $('f22sources').innerHTML=d.sourceCoverage.filter(match).map(s=>'<tr><td>'+h(s.name)+'</td><td>'+h(s.manualStatus)+' · '+h(s.evidenceCount)+' 条</td><td>'+h(s.apiStatus)+' · '+h(s.liveCount)+' 条</td><td>'+h(s.nextAction)+' · '+h(s.limitation)+' '+link(s.url)+'</td></tr>').join('');
  $('f22trends').innerHTML=d.githubTrends.filter(match).map(t=>'<tr><td>'+h(t.title)+' '+link(t.url)+'</td><td>'+h(t.total)+'</td>'+['1','7','30','90'].map(k=>'<td>'+h(t.deltas[k])+'</td>').join('')+'<td>'+h(t.acceleration7)+'</td><td>'+h(t.days)+'</td></tr>').join('');
  $('f22research').innerHTML=d.researchEvidence.filter(match).map(e=>'<tr><td>'+h(e.id)+' · '+h(e.subject)+'</td><td>'+h(e.summary)+'</td><td>'+h(e.disposition)+' · '+h(e.candidateIds.join(', ')||e.reason)+'</td><td>'+link(e.url)+'</td></tr>').join('');
  document.querySelectorAll('[data-f22-brain]').forEach(b=>b.onclick=async()=>{const c=d.candidates.find(x=>x.id===b.dataset.f22Brain);const p='你是 FounderOS 的产品挑战者，先读取 grill-me.md（若未提供请提示），每次只问一个关键问题。验证六项门槛，区分事实与假设，目标是 48 小时/7 天的 MVP 实验。\n'+JSON.stringify({candidate:c,context:d.observations.filter(o=>c.liveContextIds.includes(o.id))},null,2);try{await navigator.clipboard.writeText(p);b.textContent='已复制'}catch(e){const t=document.createElement('textarea');t.value=p;b.after(t);t.select();b.textContent='请手动复制'}})
 }
 window.fos22Apply=d=>{try{validate(d);if(current&&Date.parse(current.asOf)>Date.parse(d.asOf))return;current=d;render()}catch(e){$('f22status').textContent='分析验证失败：'+e.message}};
 document.addEventListener('DOMContentLoaded',()=>{ $('f22query').addEventListener('input',render);$('f22mode').addEventListener('change',render);fetch('live/intelligence.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error('HTTP '+r.status);return r.json()}).then(window.fos22Apply).catch(e=>{if(!current)$('f22status').textContent='初始分析未加载：'+e.message})});
})();

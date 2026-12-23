import {createServer} from 'vite';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
const server=await createServer({server:{middlewareMode:true},appType:'custom'});
try {
 const {ProductWatch}=await server.ssrLoadModule('/src/ProductWatch.tsx');
 const watch=JSON.parse(execFileSync('python',['-c','import sys,json;sys.path.insert(0,"../scripts");from product_watch import build;print(json.dumps(build(),ensure_ascii=False))'],{encoding:'utf8'}));
 const render=(watch,match)=>renderToStaticMarkup(React.createElement(ProductWatch,{watch,match}));
 const output=render(watch,()=>true);
 for(const value of ['Little Space','Stowria','Snappd','历史过期 · 非当前收入','30日可比增长：未知','https://getremio.com/','累计收入 USD','首次上线：未知','供需证据链','相邻产品付款自述','目标客户实付：未知','Itemtopia','日期与增长核验','缺精确日期观测','Stow: Home Inventory'])assert.ok(output.includes(value),value);
 assert.equal((output.match(/class="productwatch evidence"/g)||[]).length,3);
 const {paymentReview}=await server.ssrLoadModule('/src/paymentReview.ts');
 const stow=watch.products.find(p=>p.id==='stowria');
 const actual=JSON.parse(await (await import('node:fs/promises')).readFile('../live/latest.json','utf8')).productWatch;
 const hist=actual.commercialHistory.byProduct.stowria;
 const first=paymentReview(stow,hist,'2026-12-18');
 assert.equal(first.state,'reported');assert.equal(first.age,1);
 assert.deepEqual(first.targets.map(t=>t.on),['2026-12-22','2027-01-14','2027-03-15']);
 assert.equal(paymentReview(stow,hist,'2026-12-24').state,'reported');
 assert.equal(paymentReview(stow,hist,'2026-12-25').state,'stale');
 assert.equal(paymentReview(stow,hist,'2026-12-25').targets[0].on,null);
 assert.equal(paymentReview(stow,hist,'2026-12-16').state,'unknown');
 assert.equal(paymentReview(stow,{...hist,conflictDates:['2026-12-17']},'2026-12-18').state,'conflict');
 assert.equal(paymentReview(stow,undefined,'2026-12-18').targets[0].on,null);
 const staleMarkup=renderToStaticMarkup(React.createElement(ProductWatch,{watch:actual,match:p=>p.name==='Stowria',today:'2026-12-25'}));
 assert.ok(staleMarkup.includes('非当前收入')&&staleMarkup.includes('历史报告值')&&staleMarkup.includes('先取得可用的同源 MRR 日期'));
 const currentMarkup=renderToStaticMarkup(React.createElement(ProductWatch,{watch:actual,match:p=>p.name==='Stowria',today:'2026-12-18'}));
 assert.ok(currentMarkup.includes('2026-12-22')&&currentMarkup.includes('下一次同口径 MRR 核验'));
 console.log('PASS: UTC freshness boundary, exact future MRR anchors, missed date, conflict and legacy');
 const filtered=render(watch,p=>p.name==='Stowria');assert.ok(filtered.includes('Stowria')&&!filtered.includes('Snappd'));
 assert.ok(render(undefined,()=>true).includes('此历史或备用快照没有人工产品观察'));
 assert.ok(filtered.includes('10 条')&&filtered.includes('6 个来源族'));
 // Actual reviewed data, not synthetic opportunity scores.
 const q=await server.ssrLoadModule('/src/researchQueue.ts');
 const {ResearchQueue}=await server.ssrLoadModule('/src/ResearchQueue.tsx');
 const data=JSON.parse(execFileSync('python',['-c','import sys,json;sys.path.insert(0,"../scripts");from analyze import build;print(json.dumps(build(json.load(open("../live/latest.json"))),ensure_ascii=False))'],{encoding:'utf8'}));
 const cs=data.candidates, today='2026-12-17', asOf='2026-12-17T20:52:00Z';
 const before=JSON.stringify(cs);
 assert.deepEqual(q.readWatch(['archive','archive',false,'__proto__','old-lead']),['archive','old-lead']);
 assert.deepEqual(q.readStages({archive:'研究中',fake:'invalid'}),{archive:'研究中'});
 assert.deepEqual(q.readStages([]),{});
 assert.deepEqual(q.readFocus({archive:'付费证明',bad:2}),{archive:'付费证明'});
 assert.equal(q.ageDays('2026-02-30',today),null);
 assert.equal(q.ageDays('2026-12-18',today),null);
 const rows=q.buildQueue(cs,['archive'],{construction:'验证中'},{archive:'付费证明'},today,asOf);
 assert.equal(rows[0].candidate.id,'archive');
 assert.equal(rows[0].gate.gate,'付费证明');
 assert.equal(rows[0].focusValid,true);
 const generic=rows.find(r=>r.candidate.id==='generic');
 assert.equal(generic.active,false);
 assert.equal(generic.inactiveReason,'公开研究判断为 HOLD');
 assert.equal(q.filterQueue(rows,'active',false,()=>true).length,7);
 assert.equal(q.filterQueue(rows,'active',true,()=>true).length,1);
 const paused=q.buildQueue(cs,['archive'],{archive:'已暂停',generic:'验证中'},{archive:'付费证明'},today,asOf);
 assert.equal(paused.find(r=>r.candidate.id==='archive').active,false);
 assert.equal(paused.find(r=>r.candidate.id==='generic').active,false);
 assert.equal(q.filterQueue(paused,'inactive',true,()=>true).length,1);
 const resumed=q.buildQueue(cs,['archive'],{archive:'验证中'},{archive:'无效门槛'},today,asOf);
 assert.equal(resumed[0].gate.gate,'现有方案不足');
 assert.equal(resumed[0].focusValid,false);
 assert.equal(resumed[0].refreshNeeded,false);
 assert.equal(q.buildQueue(cs,[],{}, {},'2027-01-18',asOf).every(r=>r.refreshNeeded),true);
 const legacy=q.buildQueue([{...cs[0],gateReview:undefined}],[],{}, {},today,asOf)[0];
 assert.equal(legacy.gate,undefined);assert.equal(legacy.refreshNeeded,true);assert.ok(legacy.action.includes('历史快照'));
 assert.equal(JSON.stringify(cs),before,'local lifecycle must not mutate market evidence');
 const queueOutput=renderToStaticMarkup(React.createElement(ResearchQueue,{candidates:cs,saved:['archive'],status:{},focus:{archive:'付费证明'},asOf,match:()=>true,onStage:()=>{},onFocus:()=>{},onWatch:()=>{},onOpen:()=>{}}));
 assert.ok(queueOutput.includes('下一步研究任务')&&queueOutput.includes('停止条件')&&queueOutput.includes('只保存于本浏览器')&&queueOutput.includes('UNKNOWN'));
 console.log('PASS: research queue sorting, focus, HOLD/pause, stale and legacy, local lifecycle separation');
 console.log('PASS: React SSR cards, unknown/stale, independent competitor, filter and fallback');
}finally{await server.close();}
const guardServer=await createServer({server:{middlewareMode:true},appType:'custom'});
try {
 const fs=await import('node:fs/promises');
 const latest=JSON.parse(await fs.readFile('../live/latest.json','utf8'));
 const baseline=JSON.parse(await fs.readFile('../live/v23-baseline.json','utf8'));
 const {validSnapshot}=await guardServer.ssrLoadModule('/src/snapshotGuard.ts');
 const {loadSnapshot}=await guardServer.ssrLoadModule('/src/data.ts');
 assert.ok(validSnapshot(latest),'actual latest must be accepted');
 assert.ok(validSnapshot(baseline),'actual legacy fallback must be accepted');
 const badChanges=[
  d=>delete d.audits,d=>delete d.intelligence.githubTrends,d=>delete d.discovery.registry,
  d=>d.intelligence.candidates[0].gateReview={gates:[]},
  d=>d.sourceHealth={rows:null},d=>d.productWatch={products:[]},
  d=>d.discovery.semanticReview={rows:null},d=>d.intelligence.candidates[0].evidence[0].url='javascript:alert(1)',
  d=>d.asOf='invalid',d=>d.discovery.leads=[null]
 ];
 for(const mutate of badChanges){const d=structuredClone(latest);mutate(d);assert.equal(validSnapshot(d),false);}
 // The backend fixture remains in test code; no synthetic proof in live data.
 const fixture=JSON.parse(execFileSync('python',['-c','import sys,json;sys.path.insert(0,"../scripts");from test_positive_evidence import fixture,DAY;from gate_review import build;c,e,a,g,d=fixture();print(json.dumps({"review":build(c,e,a,doc=g,as_of=DAY,proof_doc=d)["example"],"evidence":list(e.values())},ensure_ascii=False))'],{encoding:'utf8'}));
 const typed=structuredClone(latest);const c=typed.intelligence.candidates[0];c.gateReview=fixture.review;c.evidence.push(...fixture.evidence);
 assert.equal(c.gateReview.passed,2);assert.ok(validSnapshot(typed));
 const {GateReview}=await guardServer.ssrLoadModule('/src/GateReview.tsx');
 const html=renderToStaticMarkup(React.createElement(GateReview,{candidate:c}));
 for(const token of ['已验证通过 2/6','类型化证据已核验','USD 100','10.00x','https://github.com/fixture-1-0','UNKNOWN'])assert.ok(html.includes(token),token);
 const wrong=structuredClone(typed);const pay=wrong.intelligence.candidates[0].gateReview.gates.find(g=>g.gate==='付费证明');pay.proofs.pop();assert.equal(validSnapshot(wrong),false);
 const duplicate=structuredClone(typed);const dp=duplicate.intelligence.candidates[0].gateReview.gates.find(g=>g.gate==='付费证明');dp.proofs.push(dp.proofs[0]);assert.equal(validSnapshot(duplicate),false);
 const missing=structuredClone(typed);missing.intelligence.candidates[0].evidence=missing.intelligence.candidates[0].evidence.filter(e=>e.id!=='fixture-1-0');assert.equal(validSnapshot(missing),false);
 const q=await guardServer.ssrLoadModule('/src/researchQueue.ts');const row=q.buildQueue([c],[],{}, {[c.id]:'付费证明'},'2026-12-17',typed.asOf)[0];assert.equal(row.focusValid,false);assert.notEqual(row.gate.gate,'付费证明');
 console.log('PASS: typed payment and benchmark rendered with provenance; reject insufficient/missing proof; passed gate excluded from focus');
 const market=JSON.parse(execFileSync('python',['-c','import sys,json;sys.path.insert(0,"../scripts");from test_positive_evidence import market_fixture,DAY;from gate_review import build;c,e,a,g,d=market_fixture();print(json.dumps({"review":build(c,e,a,doc=g,as_of=DAY,proof_doc=d)["example"],"evidence":list(e.values())},ensure_ascii=False))'],{encoding:'utf8'}));
 const marketSnapshot=structuredClone(latest);const mc=marketSnapshot.intelligence.candidates[0];mc.gateReview=market.review;mc.evidence.push(...market.evidence);
 assert.equal(mc.gateReview.passed,6);assert.ok(validSnapshot(marketSnapshot));
 const mh=renderToStaticMarkup(React.createElement(GateReview,{candidate:mc}));
 for(const token of ['已验证通过 6/6','https://github.com/fixture-pain-0','https://github.com/fixture-saturation-0','https://github.com/fixture-gap-0','https://github.com/fixture-platform-0'])assert.ok(mh.includes(token),token);
 const wrongKind=structuredClone(marketSnapshot);wrongKind.intelligence.candidates[0].evidence.find(e=>e.id==='fixture-gap-0').kind='budget';assert.equal(validSnapshot(wrongKind),false);
 console.log('PASS: all six independently typed gates, original references and wrong-kind rejection');
 const scored=JSON.parse(execFileSync('python',['-c','import sys,json;sys.path.insert(0,"../scripts");from test_opportunity_score import score_fixture,DAY;from gate_review import build;c,e,a,g,p,s=score_fixture();print(json.dumps({"review":build(c,e,a,doc=g,as_of=DAY,proof_doc=p,score_doc=s)["example"],"evidence":list(e.values())},ensure_ascii=False))'],{encoding:'utf8'}));
 const scoreSnapshot=structuredClone(latest);const sc=scoreSnapshot.intelligence.candidates[0];sc.gateReview=scored.review;sc.evidence.push(...scored.evidence);
 assert.equal(sc.gateReview.opportunityScore,60);assert.ok(validSnapshot(scoreSnapshot));
 const sh=renderToStaticMarkup(React.createElement(GateReview,{candidate:sc}));
 for(const token of ['已测量 8/8','24/30','https://github.com/score-demand-0','33.33'])assert.ok(sh.includes(token),token);
 for(const mutate of [d=>d.opportunityScore=100,d=>d.scoreDimensions['市场增长']=99,d=>d.scoreWeights['市场增长']=99,d=>d.scoreMeasurements['真实需求'][0].evidenceIds=['missing','fake'],d=>d.scoreMeasurements['真实需求'][0].status='STALE']){const broken=structuredClone(scoreSnapshot);mutate(broken.intelligence.candidates[0].gateReview);assert.equal(validSnapshot(broken),false);}
 console.log('PASS: eight measured dimensions, unaltered weights, original links and malformed score rejection');
 const realFetch=globalThis.fetch;
 try{
  let called=[];
  globalThis.fetch=async path=>{called.push(path);return {ok:true,json:async()=>path.startsWith('https')?{asOf:latest.asOf}:baseline}};
  assert.equal((await loadSnapshot()).origin,'站点快照');assert.equal(called.length,2);
  called=[];globalThis.fetch=async path=>{called.push(path);if(called.length<3)throw Error('offline');return {ok:true,json:async()=>baseline}};
  assert.equal((await loadSnapshot()).origin,'发布基线（非新采集）');assert.equal(called.length,3);
  globalThis.fetch=async path=>({ok:true,json:async()=>path.startsWith('https')?baseline:latest});
  assert.equal((await loadSnapshot()).origin,'站点快照');
  assert.equal((await loadSnapshot()).data.asOf,latest.asOf);
  globalThis.fetch=async path=>({ok:true,json:async()=>path.startsWith('https')?latest:baseline});
  assert.equal((await loadSnapshot()).origin,'GitHub 最新快照');
  globalThis.fetch=async()=>{throw Error('offline')};await assert.rejects(loadSnapshot);
 }finally{globalThis.fetch=realFetch}
 console.log('PASS: actual latest + legacy validation, 10 malformed/unsafe snapshots, valid fallback, offline fallback, total failure');
}finally{await guardServer.close()}

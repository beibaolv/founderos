import type {Snapshot} from './types';
type Row=Record<string,unknown>;
const record=(x:unknown):x is Row=>x!==null&&typeof x==='object'&&!Array.isArray(x);
const str=(x:unknown):x is string=>typeof x==='string';
const num=(x:unknown)=>typeof x==='number'&&Number.isFinite(x);
const arr=(x:unknown,p:(v:unknown)=>boolean):boolean=>Array.isArray(x)&&x.every(p);
const texts=(x:unknown)=>arr(x,str);
const fields=(x:unknown,ks:string[])=>record(x)&&ks.every(k=>str(x[k]));
const rows=(x:unknown,ks:string[])=>arr(x,v=>fields(v,ks));
const https=(x:unknown)=>{try{return str(x)&&new URL(x).protocol==='https:'}catch{return false}};
const date=(x:unknown)=>str(x)&&Number.isFinite(Date.parse(x));
const optional=(x:unknown,p:(v:unknown)=>boolean)=>x===undefined||p(x);
const metricMap=(v:unknown)=>record(v)&&Object.values(v).every(x=>x===null||num(x));
const evidence=(v:unknown)=>record(v)&&fields(v,['id','source','kind','subject','summary','period'])&&https(v.url)&&(v.value===null||num(v.value));
const proof=(v:unknown)=>record(v)&&fields(v,['id','eventId','summary','status'])&&date(v.eventDate)&&date(v.reviewedAt)&&Array.isArray(v.evidenceIds)&&v.evidenceIds.length===2&&texts(v.evidenceIds)&&new Set(v.evidenceIds).size===2&&Array.isArray(v.sourceFamilies)&&v.sourceFamilies.length===2&&texts(v.sourceFamilies)&&new Set(v.sourceFamilies).size===2&&['QUALIFIED','STALE','COUNTER'].includes(v.status as string);
const proofKinds:Record<string,string[]>={'长期痛点':['buyer-workflow-study','pain-study-verification'],'付费证明':['buyer-payment-record','payment-verification'],'低饱和度':['target-market-census','census-verification'],'现有方案不足':['incumbent-task-study','gap-study-verification'],'AI 数量级改善':['independent-benchmark','benchmark-verification'],'低平台替代风险':['platform-substitution-study','substitution-verification']};
const gate=(g:unknown)=>record(g)&&fields(g,['gate','state','result','missing','test','stop'])&&rows(g.links,['evidenceId','role','scope','sourceFamily'])&&['PARTIAL','COUNTER','MIXED','UNKNOWN','VERIFIED'].includes(g.state as string)&&['UNKNOWN','PASS'].includes(g.result as string)&&optional(g.proofs,p=>arr(p,proof))&&optional(g.proofReason,str)&&(g.result==='PASS'?(g.state==='VERIFIED'&&Object.prototype.hasOwnProperty.call(proofKinds,g.gate as string)&&Array.isArray(g.proofs)&&str(g.proofReason)&&!g.proofs.some(p=>p.status==='COUNTER')&&Array.isArray(g.links)&&!g.links.some(l=>l.role==='counter')&&(g.gate==='付费证明'?new Set(g.proofs.filter(p=>p.status==='QUALIFIED').map(p=>p.sourceFamilies[0])).size>=2:g.proofs.some(p=>p.status==='QUALIFIED'))):g.state!=='VERIFIED');
const uniqueProofs=(gates:Row[])=>{
 const proofs=gates.flatMap(g=>Array.isArray(g.proofs)?g.proofs:[]);
 const refs=proofs.flatMap(p=>p.evidenceIds);
 return new Set(refs).size===refs.length&&new Set(proofs.map(p=>p.id)).size===proofs.length&&new Set(proofs.map(p=>p.eventId)).size===proofs.length;
};
const scoreSpec:Record<string,[number,string,string,number]>={'真实需求':[20,'demand','percent recurring target buyers',100],'市场增长':[15,'growth','percent 30-day paid buyer growth',30],'付费意愿':[15,'willingness','percent settled target buyer conversions',20],'竞争空白':[15,'gap','percent unmet best-incumbent tasks',100],'MVP可行性':[10,'mvp','percent accepted MVP tasks',100],'小团队适配度':[10,'team','percent accepted planned milestones',100],'获客可行性':[10,'acquisition','percent acquired settled target buyers',10],'低运营成本':[5,'cost','percent fully-loaded operating cost to revenue',100]};
const within=(x:unknown,y:number)=>num(x)&&Math.abs((x as number)-y)<0.011;
function scoreValid(v:Row,ev:unknown,asOf:unknown):boolean{
 if(!record(v.scoreWeights)||!record(v.scoreDimensions)||!Array.isArray(ev)||!str(asOf)||!str(v.scoreReason))return false;
 const keys=Object.keys(scoreSpec);const weights=v.scoreWeights,dims=v.scoreDimensions;
 if(Object.keys(weights).length!==8||Object.keys(dims).length!==8||!keys.every(k=>weights[k]===scoreSpec[k][0]&&Object.prototype.hasOwnProperty.call(dims,k)))return false;
 const rows=v.scoreMeasurements??{};if(!record(rows)||Object.keys(rows).some(k=>!keys.includes(k)))return false;
 const ids=new Set(),events=new Set(),refs=new Set();
 for(const k of keys){
  const rr=rows[k]??[];if(!Array.isArray(rr))return false;
  const [,code,unit,scale]=scoreSpec[k];const values:number[]=[];let conflict=false;const windows=new Map<string,number>();
  for(const m of rr){
   if(!record(m)||!fields(m,['id','eventId','status','method','protocolId','datasetId'])||!date(m.windowStart)||!date(m.windowEnd)||!date(m.reviewedAt)||!str(m.windowStart)||!str(m.windowEnd)||!str(m.reviewedAt)||m.windowStart>m.windowEnd||m.windowEnd>m.reviewedAt||m.reviewedAt>asOf.slice(0,10)||!num(m.numerator)||!num(m.denominator)||!num(m.metric)||(m.numerator as number)<0||(m.denominator as number)<=0||m.unit!==unit||!['MEASURED','DISPUTED','STALE'].includes(m.status as string)||!Array.isArray(m.evidenceIds)||m.evidenceIds.length!==2||!texts(m.evidenceIds)||!Array.isArray(m.sourceFamilies)||m.sourceFamilies.length!==2||!texts(m.sourceFamilies)||new Set(m.sourceFamilies).size!==2||ids.has(m.id)||events.has(m.eventId))return false;
   ids.add(m.id);events.add(m.eventId);
   for(let i=0;i<2;i++){const id=m.evidenceIds[i];if(refs.has(id)||!ev.some(e=>e.id===id&&e.kind===(i?'score-verification-':'score-study-')+code&&e.value===m.metric&&e.unit===unit&&e.period===m.windowEnd))return false;refs.add(id);}
   const raw=((m.numerator as number)/(m.denominator as number)-(code==='growth'?1:0))*100;
   const score=Math.max(0,Math.min(100,code==='cost'?100-raw:raw*100/scale));
   const age=(Date.parse(asOf.slice(0,10))-Date.parse(m.windowEnd))/86400000;
   if(!within(m.metric,raw)||(age>90)!==(m.status==='STALE'))return false;
   if(m.status==='MEASURED'){if(!within(m.score,score)||!num(m.score)||(m.score as number)<0||(m.score as number)>100)return false;values.push(m.score as number);}
   else if(m.score!==null)return false;
   if(m.status!=='STALE'){if(m.status==='DISPUTED')conflict=true;const w=m.windowStart+'|'+m.windowEnd;if(windows.has(w)&&windows.get(w)!==m.metric)conflict=true;windows.set(w,m.metric as number);}
  }
  const expected=conflict||!values.length?null:Math.min(...values);if(dims[k]!==expected)return false;
 }
 const complete=keys.every(k=>num(dims[k]));
 return complete?num(v.opportunityScore)&&(v.opportunityScore as number)>=0&&(v.opportunityScore as number)<=100&&Math.abs((v.opportunityScore as number)-Math.round((keys.reduce((sum,k)=>sum+(dims[k] as number)*scoreSpec[k][0]/100,0)+1e-10)*100)/100)<1e-8:v.opportunityScore===null;
}
const gateReview=(v:unknown,ev:unknown,asOf:unknown)=>record(v)&&scoreValid(v,ev,asOf)&&date(v.reviewedAt)&&num(v.passed)&&v.required===6&&metricMap(v.scoreWeights)&&metricMap(v.scoreDimensions)&&Array.isArray(v.gates)&&v.gates.length===6&&new Set(v.gates.map(g=>g?.gate)).size===6&&v.gates.every(g=>gate(g)&&Object.prototype.hasOwnProperty.call(proofKinds,g.gate))&&uniqueProofs(v.gates)&&v.passed===v.gates.filter(g=>g.result==='PASS').length&&Array.isArray(ev)&&v.gates.every(g=>!g.proofs||g.proofs.every((p:Row)=>Array.isArray(p.evidenceIds)&&p.evidenceIds.every((id,i)=>ev.some(e=>e.id===id&&e.kind===proofKinds[g.gate][i]))));
const candidate=(v:unknown,asOf:unknown)=>record(v)&&fields(v,['id','title','buyer','pain','wedge','assessment','action','stop','verdict'])&&['VALIDATE','RESEARCH','HOLD'].includes(v.verdict as string)&&num(v.priority)&&record(v.gates)&&arr(v.evidence,evidence)&&texts(v.support)&&texts(v.counter)&&texts(v.sourceFamilies)&&texts(v.liveContextIds)&&optional(v.gateReview,g=>gateReview(g,v.evidence,asOf));
const lead=(v:unknown)=>record(v)&&fields(v,['id','title','source','firstSeen','lastSeen','evidenceConfidence','hypothesis','next','stop','verdict'])&&https(v.url)&&texts(v.signals)&&num(v.score);
const trend=(v:unknown)=>record(v)&&fields(v,['id','title','period'])&&https(v.url)&&num(v.total)&&metricMap(v.deltas);
const ref=(v:unknown)=>record(v)&&https(v.url)&&str(v.summary);
const watch=(v:unknown)=>record(v)&&date(v.reviewedAt)&&record(v.distinctPaymentDates)&&arr(v.products,p=>record(p)&&fields(p,['id','name','description','audience','decision','next'])&&https(p.website)&&https(p.productReference)&&ref(p.demand)&&ref(p.counter)&&optional(p.additionalCounter,ref)&&record(p.payment)&&https(p.payment.source)&&date(p.payment.asOf))&&optional(v.evidenceMap,m=>record(m)&&record(m.byProduct)&&Object.values(m.byProduct).every(g=>record(g)&&texts(g.sourceFamilies)&&texts(g.demandFamilies)&&rows(g.rows,['id','subject','summary','period','sourceFamily','role','scope','limitation'])))&&optional(v.commercialHistory,h=>record(h)&&record(h.byProduct)&&Object.values(h.byProduct).every(g=>record(g)&&texts(g.conflictDates)&&rows(g.comparisons,['metric','previousDate','currentDate','reason'])&&rows(g.observations,['asOf','processor','status','source'])));
const semantic=(v:unknown)=>record(v)&&record(v.counts)&&record(v.topicDecisions)&&arr(v.domains,d=>record(d)&&fields(d,['id','name'])&&texts(d.sourceFamilies))&&arr(v.rows,r=>record(r)&&fields(r,['id','title','role','period','sourceFamily','summary','routing'])&&https(r.url)&&arr(r.tags,t=>record(t)&&str(t.domain)&&texts(t.phrases)));
const health=(v:unknown)=>record(v)&&date(v.asOf)&&record(v.counts)&&https(v.actionsUrl)&&arr(v.rows,r=>record(r)&&fields(r,['id','name','family','access','autoStatus'])&&https(r.url)&&https(r.policyUrl)&&texts(r.metrics)&&['lastAttemptAt','lastSuccessfulAt','lastFailureAt'].every(k=>r[k]===null||str(r[k])));
// Every external anchor must be HTTPS. A damaged newest response is rejected, not rendered.
function linksSafe(v:unknown):boolean{
 if(Array.isArray(v))return v.every(linksSafe);
 if(!record(v))return true;
 return Object.entries(v).every(([k,x])=>((/^(url|website|productReference|policyUrl|actionsUrl)$/i.test(k)&&x!==null)?https(x):true)&&linksSafe(x));
}
export function validSnapshot(x:unknown):x is Snapshot{
 if(!record(x)||x.schemaVersion!==1||!date(x.asOf)||!record(x.intelligence)||!record(x.discovery))return false;
 const i=x.intelligence,d=x.discovery;
 return arr(x.audits,a=>record(a)&&fields(a,['source','name','status'])&&num(a.count))&&arr(x.observations,o=>record(o)&&fields(o,['source','key','title','metric','unit','period','scope'])&&num(o.value)&&https(o.url))&&date(i.researchAsOf)&&arr(i.candidates,c=>candidate(c,x.asOf))&&arr(i.researchEvidence,evidence)&&arr(i.githubTrends,trend)&&optional(i.adoptionTrends,t=>arr(t,trend))&&rows(i.sourceCoverage,['id','name','manualStatus','apiStatus','limitation','nextAction'])&&rows(i.observations,['id','source','title','period','reason','disposition'])&&record(i.counts)&&num(i.counts.go)&&arr(d.leads,lead)&&optional(d.launches,l=>arr(l,lead))&&rows(d.domainCoverage,['id','name','site','query','manual'])&&record(d.registry)&&rows(d.registry.entities,['id','source','title','lastSeen'])&&metricMap(d.scoreWeights)&&str(d.scorePolicy)&&optional(d.semanticReview,semantic)&&optional(x.sourceHealth,health)&&optional(x.productWatch,watch)&&linksSafe(x);
}

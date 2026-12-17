import type {Candidate,GateAssessment} from './types';

export const STAGES=['未开始','研究中','验证中','已暂停','已否决'] as const;
export type Stage=typeof STAGES[number];
export type QueueScope='active'|'inactive'|'all';
export type Focus=Record<string,string>;
export const WATCH_KEY='founderos-v23-watch';
export const STAGE_KEY='founderos-v23-status';
export const FOCUS_KEY='founderos-v29b-focus';
const isRecord=(v:unknown):v is Record<string,unknown>=>!!v&&typeof v==='object'&&!Array.isArray(v);
const validKey=(v:string)=>v!== '__proto__'&&v!=='constructor'&&v!=='prototype'&&v.length>0;
export function stageOf(v:unknown):Stage{return STAGES.includes(v as Stage)?v as Stage:'未开始'}
export function readWatch(raw:unknown):string[]{return Array.isArray(raw)?[...new Set(raw.filter((x):x is string=>typeof x==='string'&&validKey(x)))]:[]}
export function readStages(raw:unknown):Record<string,Stage>{
 return Object.fromEntries(isRecord(raw)?Object.entries(raw).filter(([k,v])=>validKey(k)&&STAGES.includes(v as Stage)):[]) as Record<string,Stage>;
}
export function readFocus(raw:unknown):Focus{
 return Object.fromEntries(isRecord(raw)?Object.entries(raw).filter(([k,v])=>validKey(k)&&typeof v==='string'&&v.length>0):[]) as Focus;
}
export function readLocal<T>(key:string,parse:(v:unknown)=>T):T{
 try{return parse(JSON.parse(localStorage.getItem(key)??'null'))}catch{return parse(null)}
}
export function writeLocal(key:string,value:unknown){try{localStorage.setItem(key,JSON.stringify(value))}catch{/* restricted storage; keep this session */}}
const utcDay=(v:string):number|null=>{
 const d=v.slice(0,10);
 if(!/^\d{4}-\d{2}-\d{2}$/.test(d))return null;
 const n=Date.parse(d+'T00:00:00Z');
 return Number.isFinite(n)&&new Date(n).toISOString().slice(0,10)===d?n/86400000:null;
};
export function ageDays(value:string|undefined,today:string):number|null{
 if(!value)return null;
 const a=utcDay(value),b=utcDay(today);
 return a===null||b===null||b<a?null:b-a;
}
export function suggestGate(gates:GateAssessment[],stage:Stage):GateAssessment|undefined{
 const gap=(name:string)=>gates.find(g=>g.gate===name&&g.result==='UNKNOWN');
 const pain=gap('长期痛点'),existing=gap('现有方案不足'),pay=gap('付费证明');
 // Research ordering is an action heuristic, not a score. Establish recurring
 // demand first when support is absent; falsify direct competition before paid trials.
 if(pain&&pain.state==='UNKNOWN')return pain;
 if(existing&&(existing.state==='COUNTER'||existing.state==='MIXED'))return existing;
 if(stage==='验证中'&&pay)return pay;
 return pain??pay??gates.find(g=>g.result==='UNKNOWN');
}
export interface QueueItem {
 candidate:Candidate;stage:Stage;watched:boolean;active:boolean;inactiveReason:string|null;
 gate?:GateAssessment;focusValid:boolean;reviewAge:number|null;snapshotAge:number|null;
 refreshNeeded:boolean;reason:string;action:string;stop:string;
}
export function buildQueue(candidates:Candidate[],saved:string[],status:Record<string,string>,focus:Focus,today:string,asOf:string):QueueItem[]{
 const watched=new Set(saved);
 const stageOrder:Record<Stage,number>={'验证中':0,'研究中':1,'未开始':2,'已暂停':3,'已否决':4};
 return candidates.map(candidate=>{
  const stage=stageOf(status[candidate.id]),isWatched=watched.has(candidate.id);
  const inactiveReason=stage==='已否决'?'个人已否决':stage==='已暂停'?'个人已暂停':candidate.verdict==='HOLD'?'公开研究判断为 HOLD':null;
  const gates=candidate.gateReview?.gates??[];
  const selected=gates.find(g=>g.gate===focus[candidate.id]&&g.result==='UNKNOWN');
  const gate=selected??suggestGate(gates,stage);
  const reviewAge=ageDays(candidate.gateReview?.reviewedAt,today),snapshotAge=ageDays(asOf,today);
  const refreshNeeded=reviewAge===null||reviewAge>30||snapshotAge===null||snapshotAge>2;
  const reason=selected?'个人选定门槛':gate?.gate==='现有方案不足'?'先排除已有方案能解决的反证':gate?.gate==='长期痛点'?'先核验重复真实痛点':gate?.gate==='付费证明'?'验证真实目标付款，不采用预算或标价':'待明确门槛';
  const action=inactiveReason?'暂不推进；仅在新证据或手动恢复后重新评估，不自动改变公开判断。':!gate?'历史快照无逐项核验，先复核原始证据。'+candidate.action:refreshNeeded?'先检查最新快照与原始引用的日期、范围；确认仍有效后再执行：'+gate.test:gate.test;
  return {candidate,stage,watched:isWatched,active:inactiveReason===null,inactiveReason,gate,focusValid:!!selected,reviewAge,snapshotAge,refreshNeeded,reason,action,stop:inactiveReason?candidate.stop:gate?.stop??candidate.stop};
 }).sort((a,b)=>Number(b.active)-Number(a.active)||Number(b.watched)-Number(a.watched)||stageOrder[a.stage]-stageOrder[b.stage]||a.candidate.priority-b.candidate.priority||a.candidate.id.localeCompare(b.candidate.id));
}
export function filterQueue(rows:QueueItem[],scope:QueueScope,watchedOnly:boolean,match:(c:Candidate)=>boolean):QueueItem[]{
 return rows.filter(r=>(scope==='all'||r.active===(scope==='active'))&&(!watchedOnly||r.watched)&&match(r.candidate));
}

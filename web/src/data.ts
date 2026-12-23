import type {Snapshot,Candidate,Lead} from './types';
import {validSnapshot} from './snapshotGuard';
export async function loadSnapshot():Promise<{data:Snapshot;origin:string}> {
 const read=async (path:string,origin:string)=>{
  try{const r=await fetch(path,{cache:'no-store',signal:AbortSignal.timeout(10000)});if(!r.ok)return null;const data:unknown=await r.json();return validSnapshot(data)?{data,origin}:null;}catch{return null;}
 };
 // A valid but stale cache must not shadow a newer deployed scientific snapshot.
 const [raw,site]=await Promise.all([
  read('https://raw.githubusercontent.com/beibaolv/founderos/refs/heads/main/live/latest.json','GitHub 最新快照'),
  read('./live/latest.json','站点快照')
 ]);
 if(raw&&site)return Date.parse(site.data.asOf)>Date.parse(raw.data.asOf)?site:raw;
 if(raw||site)return (raw??site)!;
 const baseline=await read('./live/v23-baseline.json','发布基线（非新采集）');
 if(baseline)return baseline;
 throw new Error('暂时无法读取有效情报快照');
}
export const fmt=(n:number|null|undefined)=>n==null?'未知':n.toLocaleString('en-US');
export const date=(d:string)=>new Date(d).toLocaleString('zh-CN',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'});
export function prompt(c:Candidate|Lead):string {
 const detail='buyer' in c? `目标用户：${c.buyer}\n痛点：${c.pain}\n切入：${c.wedge}\n判断：${c.assessment}\n研究证据：${c.evidence.map(e=>e.summary+' '+e.url).join('\n')}\n逐门槛核验：${c.gateReview?c.gateReview.gates.map(g=>g.gate+' '+g.result+'；'+(g.proofReason??'缺证：'+g.missing)+'；验证：'+g.test+'；停止：'+g.stop).join('\n'):'历史快照未含逐门槛核验'}\n第一步：${c.action}\n停止条件：${c.stop}`: `发现的用户语言：${c.title}\n来源：${c.url}\n仅为未经验证的线索：${c.evidenceConfidence}\n下一步：${c.next}\n停止：${c.stop}`;
 return `# FounderOS · Action-first Opportunity Grill\n你是我的创业联合创始人和 CPO/GTM/CTO 挑战者。我将上传 grill-me.md；先阅读，未收到时说明。中文交流。一次仅问一个关键问题，给推荐答案、理由及选项，优先查证事实。\n机会：${c.title}\n${detail}\n目标不是把商业计划写完，而是判断 GO / VALIDATE / PIVOT / NO-GO。六门槛：长期真实痛点、已有付费、低饱和度、现有方案不足、AI 数量级改善、低通用平台替代风险。不要用高分掩盖缺证。核验 ICP、痛点频率及代价、竞争/反证、MVP、GTM、前10位付费用户、定价/单位经济、爆发机制、三大风险。不把预算、流量和 stars 当收入。最多8–12问，足够即停止。最终输出48小时/7天/30天行动表及停止条件。先给初步判断，只问一个最影响Go/No-Go的问题。行动，行动，行动。\n`;
}

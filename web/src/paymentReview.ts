import type {CommercialHistoryGroup,ProductWatchItem} from './types';
import {ageDays} from './researchQueue';

const DAY=86400000;
function plusDays(day:string,n:number){
 return new Date(Date.parse(day+'T00:00:00Z')+n*DAY).toISOString().slice(0,10);
}
// Calendar dates, not collector run dates. No prediction or inferred revenue.
export function paymentReview(p:ProductWatchItem,history:CommercialHistoryGroup|undefined,today:string){
 const age=ageDays(p.payment.asOf,today);
 const conflict=history?.conflictDates.includes(p.payment.asOf)??false;
 const outdated=!!history?.observations.some(o=>o.asOf>p.payment.asOf);
 const state=conflict?'conflict':p.payment.status==='expired'?'expired':age===null?'unknown':outdated||age>7?'stale':'reported';
 const anchors=(history?.observations??[]).filter(o=>o.status==='reported-connected'&&o.mrrUSD!==null&&o.source===p.payment.source&&o.processor===p.payment.processor&&ageDays(o.asOf,today)!==null);
 const targets=[7,30,90].map(days=>{
  const eligible=anchors.map(o=>({from:o.asOf,on:plusDays(o.asOf,days)})).filter(o=>o.on>=today).sort((a,b)=>a.on.localeCompare(b.on));
  return {days,...(eligible[0]??{from:null,on:null})};
 });
 return {age,state,targets};
}

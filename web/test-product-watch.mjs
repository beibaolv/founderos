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
 const filtered=render(watch,p=>p.name==='Stowria');assert.ok(filtered.includes('Stowria')&&!filtered.includes('Snappd'));
 assert.ok(render(undefined,()=>true).includes('此历史或备用快照没有人工产品观察'));
 assert.ok(filtered.includes('10 条')&&filtered.includes('6 个来源族'));
 console.log('PASS: React SSR cards, unknown/stale, independent competitor, filter and fallback');
}finally{await server.close();}

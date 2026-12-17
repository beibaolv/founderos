import {createServer} from 'vite';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const server=await createServer({server:{middlewareMode:true},appType:'custom'});
try {
 const {ProductWatch}=await server.ssrLoadModule('/src/ProductWatch.tsx');
 const data=JSON.parse(fs.readFileSync('../research/product-watch.json','utf8'));
 const watch={...data,distinctPaymentDates:Object.fromEntries(data.products.map(p=>[p.id,1]))};
 const render=(watch,match)=>renderToStaticMarkup(React.createElement(ProductWatch,{watch,match}));
 const output=render(watch,()=>true);
 for(const value of ['Little Space','Stowria','Snappd','历史过期 · 非当前收入','30日可比增长：未知','https://getremio.com/','累计收入 USD','首次上线：未知'])assert.ok(output.includes(value),value);
 assert.equal((output.match(/class="productwatch evidence"/g)||[]).length,3);
 const filtered=render(watch,p=>p.name==='Stowria');assert.ok(filtered.includes('Stowria')&&!filtered.includes('Snappd'));
 assert.ok(render(undefined,()=>true).includes('此历史或备用快照没有人工产品观察'));
 console.log('PASS: React SSR cards, unknown/stale, independent competitor, filter and fallback');
}finally{await server.close();}

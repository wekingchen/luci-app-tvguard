'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
const file='htdocs/luci-static/resources/view/tvguard/backup.js';
let scope, calls=[], confirmed=false;
const E=(tag,a,c)=>({tag,a,c,value:a.value||'',files:[],checked:false,addEventListener(){}});
const view={extend:x=>x},ui={},L={resource:x=>x};
const arr=Array.from({length:25000},(_,i)=>i%255), sha='a'.repeat(64), id='1'.repeat(32);
let uploaded=[],downloaded;
const window={confirm:()=>confirmed},document={body:{appendChild(){}},createElement:()=>({click(){},remove(){}})};
const URL={createObjectURL:b=>{downloaded=b;return 'blob:test';},revokeObjectURL(){}};
const rpc={exec:async(tool,args)=>{
 assert.equal(tool,'/usr/libexec/tvguard-portable');calls.push(args);
 const reply=(stdout)=>({code:0,stdout});
 switch(args[0]){
 case 'status':return reply('n1 · 持久存储就绪');
 case 'export':return reply(id+' '+arr.length);
 case 'part':return reply(Buffer.from(arr.slice(+args[2],+args[2]+12288)).toString('base64'));
 case 'begin':uploaded=[];return reply(id);
 case 'append':assert.equal(+args[2],uploaded.length);uploaded.push(...Buffer.from(args[3],'base64'));return reply('');
 case 'inspect':return reply(sha+' 来源：n1；学习文件：3');
 case 'apply':assert.deepEqual(args,['apply',id,sha,'learning','plain']);return reply('ok');
 case 'clear':case 'undo':return reply('');
 default:throw Error(args);
 }}};
const page=new Function('view','fs','ui','E','L','window','document','URL',fs.readFileSync(file,'utf8'))(view,rpc,ui,E,L,window,document,URL);
function all(x){return !x||typeof x!=='object'?[]:[x,...(Array.isArray(x.c)?x.c.flatMap(all):[])];}
(async()=>{
 const nodes=all(page.render(await page.load()));nodes.find(n=>n.tag==='select').value='learning';
 const btn=t=>nodes.find(x=>x.tag==='button'&&x.c===t);
 const click=t=>btn(t).a.click();
 await click('下载备份');assert.deepEqual([...new Uint8Array(await downloaded.arrayBuffer())],arr);
 nodes.find(n=>n.tag==='input'&&n.a.type==='file').files=[{size:arr.length,arrayBuffer:async()=>Uint8Array.from(arr).buffer}];
 await click('确认恢复');assert(!calls.some(c=>c[0]==='apply'));
 await click('检查备份');assert.deepEqual(uploaded,arr);
 await click('确认恢复');assert(!calls.some(c=>c[0]==='apply'));
 confirmed=true;await click('确认恢复');assert.equal(calls.filter(c=>c[0]==='apply').length,1);
 console.log('PASS production LuCI entry: chunk export/download + upload + preview + explicit restore');
})().catch(e=>{console.error(e);process.exitCode=1;});

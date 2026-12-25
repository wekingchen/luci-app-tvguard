'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
const file='htdocs/luci-static/resources/view/tvguard/backup.js';
let calls=[], confirmed=false, confirmations=[], failInspect=false, legacyInspect=false, learningFile=false, onInspect, onConfirm, uploaded=[], downloaded;
const E=(tag,a={},c=[])=>{
 const events={};
 return {tag,a,c,files:[],checked:false,disabled:false,
   value:tag==='select'?c[0].value:(a.value||''),
   addEventListener(k,fn){events[k]=fn;},change(){events.change();}};
};
const view={extend:x=>x},ui={},L={resource:x=>x};
const arr=Array.from({length:25000},(_,i)=>i%255), sha='a'.repeat(64), id='1'.repeat(32);
const window={confirm:(msg)=>{confirmations.push(msg);if(onConfirm)onConfirm();return confirmed;}},document={body:{appendChild(){}},createElement:()=>({click(){},remove(){}})};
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
 case 'inspect':{
   if(onInspect)onInspect();
   if(failInspect)return {code:1,stderr:'错误'};
   if(legacyInspect)return reply(sha+' 来源：n1；学习文件：3');
   assert.equal(args.length,4);
   const mode=args[2], keys=args[3];
   if(learningFile && mode!=='learning')return {code:1,stderr:'此备份只含学习记录'};
   const warning=learningFile?'none':mode==='learning'?'learning':keys==='plain'?'keys':'none';
   return reply(sha+' '+warning+' 来源：n1；文件包含：学习文件 3；本次恢复：'+mode+'/'+keys);
 }
 case 'apply':return reply('ok');
 case 'clear':case 'undo':return reply('');
 default:throw Error(args);
 }}};
const page=new Function('view','fs','ui','E','L','window','document','URL',fs.readFileSync(file,'utf8'))(view,rpc,ui,E,L,window,document,URL);
function all(x){return !x||typeof x!=='object'?[]:[x,...(Array.isArray(x.c)?x.c.flatMap(all):[])];}
(async()=>{
 const nodes=all(page.render(await page.load()));
 for(const p of ['n1','x86','future-device']){
  const badge=all(page.render(p+' · 持久存储就绪')).find(n=>n.a.class?.includes('tvg-pill'));
  assert.equal(badge.c,'持久存储已就绪');
 }
 assert(!all(page.render('持久存储未就绪')).some(n=>n.c==='持久存储已就绪'));
 const byId=id=>nodes.find(x=>x.a.id===id),btn=t=>nodes.find(x=>x.tag==='button'&&x.c===t);
 const exp=btn('下载备份'),check=btn('检查备份'),apply=btn('确认恢复'),undo=btn('恢复导入前快照');
 const warn=nodes.find(n=>n.a.class==='tvg-backup-warning');
 const input=byId('tvg-backup-file'),m=byId('tvg-backup-import-mode'),k=byId('tvg-backup-import-keys');
 const om=byId('tvg-backup-export-mode'),ok=byId('tvg-backup-export-keys');
 assert(check.disabled && apply.disabled && k.disabled && ok.disabled && !k.checked && !ok.checked);
 await apply.a.click(); await check.a.click(); assert(!calls.some(c=>c[0]==='apply'||c[0]==='begin'));
 await exp.a.click();assert.deepEqual([...new Uint8Array(await downloaded.arrayBuffer())],arr);
 assert(calls.some(c=>c.join('/')==='export/learning/plain')); assert(apply.disabled);
 const f={size:arr.length,arrayBuffer:async()=>Uint8Array.from(arr).buffer};input.files=[f];input.change();
 assert(!check.disabled && apply.disabled);await check.a.click();assert.deepEqual(uploaded,arr);assert(!apply.disabled);assert(warn.textContent.includes('本次仅恢复学习记录'));
 await apply.a.click();assert(!calls.some(c=>c[0]==='apply'));assert(!apply.disabled);assert(confirmations.at(-1).includes('仍然继续'));
 m.value='portable';m.change();assert(!k.disabled && !k.checked && apply.disabled);
 await check.a.click();assert(warn.textContent.includes('本次不导入'));await apply.a.click();assert(confirmations.at(-1).includes('配对与通知'));assert(!calls.some(c=>c[0]==='apply'));k.checked=true;k.change();assert(apply.disabled && !warn.textContent);
 await check.a.click();input.files=[{...f}];input.change();assert(apply.disabled);
 await check.a.click();om.value='portable';om.change();ok.checked=true;ok.change();
 await exp.a.click();assert(calls.some(c=>c.join('/')==='export/portable/keys'));assert(apply.disabled);
 failInspect=true;await check.a.click();assert(apply.disabled);failInspect=false;
 legacyInspect=true;await check.a.click();assert(apply.disabled);legacyInspect=false;
 // Scope/file changes during async preview or confirmation must not apply.
 onInspect=()=>{k.checked=false;k.change();};await check.a.click();assert(apply.disabled);onInspect=null;k.checked=true;k.change();
 await check.a.click();confirmed=true;onConfirm=()=>{m.value='learning';m.change();};await apply.a.click();assert(!calls.some(c=>c[0]==='apply'));onConfirm=null;
 m.value='portable';m.change();k.checked=true;k.change();await check.a.click();assert(!warn.textContent);await apply.a.click();
 assert.deepEqual(calls.filter(c=>c[0]==='apply'),[['apply',id,sha,'portable','keys','normal']]);assert(apply.disabled);
 m.value='learning';m.change();assert(k.disabled && !k.checked);
 await check.a.click();await apply.a.click();assert.deepEqual(calls.filter(c=>c[0]==='apply').at(-1),['apply',id,sha,'learning','plain','narrow']);assert(confirmations.at(-1).includes('仍然继续'));
 learningFile=true;await check.a.click();assert(!warn.textContent);await apply.a.click();
 assert.deepEqual(calls.filter(c=>c[0]==='apply').at(-1),['apply',id,sha,'learning','plain','normal']);
 assert(!confirmations.at(-1).includes('仍然继续'));
 confirmed=false;await undo.a.click();assert(!calls.some(c=>c[0]==='undo'));confirmed=true;await undo.a.click();assert(calls.some(c=>c[0]==='undo'));
 console.log('PASS production LuCI view: generic status, default opt-out, chunk round trip, preview invalidation, explicit apply/undo.');
})().catch(e=>{console.error(e);process.exitCode=1;});

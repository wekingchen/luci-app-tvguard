'use strict';
'require view';
'require fs';
'require ui';

var TOOL = '/usr/libexec/tvguard-portable', CHUNK = 12288, MAX = 4194304;
function call(args) {
    return fs.exec(TOOL,args).then(function(r){
        if (r.code !== 0) throw new Error((r.stderr || '操作失败').trim());
        return (r.stdout || '').trim();
    });
}
function b64(bytes) { return btoa(String.fromCharCode.apply(null,bytes)); }
function bytes(s) { return Uint8Array.from(atob(s),function(c){return c.charCodeAt(0);}); }
function download(blob) {
    var u=URL.createObjectURL(blob), a=document.createElement('a');
    a.href=u; a.download='TVGuard-'+new Date().toISOString().slice(0,10)+'.tvgb';
    document.body.appendChild(a);a.click();a.remove();setTimeout(function(){URL.revokeObjectURL(u);},1000);
}
return view.extend({
    load:function(){return call(['status']);},
    render:function(status){
        var busy=false, preview=null, msg=E('p',{'role':'status','aria-live':'polite'},'');
        var mode=E('select',{},[
            E('option',{value:'learning'},'仅学习记录（推荐）'),
            E('option',{value:'portable'},'跨设备迁移：学习、观看历史及时间设置'),
            E('option',{value:'local'},'本机恢复：仅限同一安装标识')
        ]);
        var keys=E('input',{type:'checkbox'}), file=E('input',{type:'file',accept:'.tvgb'});
        var buttons=[];
        function button(label,fn,danger) {
            var b=E('button',{type:'button','class':'btn tvg-btn cbi-button-'+(danger?'negative':'positive'),click:async function(){
                if(busy)return;busy=true;buttons.forEach(function(x){x.disabled=true;});
                try {await fn();} catch(e){msg.textContent=e.message || String(e);}
                finally {busy=false;buttons.forEach(function(x){x.disabled=false;});}
            }},label);buttons.push(b);return b;
        }
        function secret(){return mode.value!=='learning' && keys.checked?'keys':'plain';}
        function clearPreview(){preview=null;msg.textContent='';}
        file.addEventListener('change',clearPreview);
        mode.addEventListener('change',function(){keys.disabled=mode.value==='learning';keys.checked=false;clearPreview();});
        keys.disabled=true;keys.addEventListener('change',clearPreview);
        function note(s){return E('p',{'class':'description'},s);}
        return E('div',{'class':'tvg-root'},[
           E('link',{rel:'stylesheet',href:L.resource('view/tvguard/panel.css')+'?v=0.1.18-r1'}),
           E('h2',{'class':'tvg-page-title'},'TV Guard · 备份与恢复'),
           E('section',{'class':'tvg-panel'},[E('h3',{},'备份范围'),note(status),mode,
             E('label',{},[keys,' 包含电视配对、有效家长授权和 Bark 凭据']),
             note('默认不含凭据。含凭据的备份未加密，仅在可信设备本地保管，不要发给他人。隧道令牌和浏览器 Cookie 不会被复制。')]),
           E('section',{'class':'tvg-panel'},[E('h3',{},'导出备份'),button('下载备份',async function(){
             var reply=(await call(['export',mode.value,secret()])).split(' '),id=reply[0],size=Number(reply[1]);
             if(!/^[a-f0-9]{32}$/.test(id)||!(size>0 && size<=MAX))throw new Error('备份响应无效');
             var parts=[];
             try {for(var off=0;off<size;off+=CHUNK){msg.textContent='正在下载：'+Math.floor(100*off/size)+'%';
               var part=bytes(await call(['part',id,String(off)]));if(part.length!==Math.min(CHUNK,size-off))throw new Error('传输不完整');parts.push(part);}
               download(new Blob(parts,{type:'application/octet-stream'}));msg.textContent='已生成备份，请保管下载文件。';
             }finally{await call(['clear',id]).catch(function(){});}
           })]),
           E('section',{'class':'tvg-panel'},[E('h3',{},'导入恢复'),note('先检查文件，确认摘要后才会写入。保留目标 IP、接口与绑定；不会开启正式控制。不同网段请重新核对电视 MAC。'),file,
             button('检查备份',async function(){
               preview=null;var f=file.files[0];if(!f||!f.size||f.size>MAX)throw new Error('请选择不超过 4 MiB 的 .tvgb 文件');
               var data=new Uint8Array(await f.arrayBuffer()),id=await call(['begin']);
               try{for(var off=0;off<data.length;off+=CHUNK){msg.textContent='正在检查：'+Math.floor(off*100/data.length)+'%';await call(['append',id,String(off),b64(data.subarray(off,off+CHUNK))]);}
                 var result=await call(['inspect',id]),p=result.indexOf(' '),hash=result.slice(0,p);
                 if(!/^[a-f0-9]{64}$/.test(hash))throw new Error('校验失败');
                 preview={id:id,hash:hash,mode:mode.value,keys:secret()};msg.textContent=result.slice(p+1);
               }catch(e){await call(['clear',id]).catch(function(){});throw e;}
             }),button('确认恢复',async function(){
               if(!preview||preview.mode!==mode.value||preview.keys!==secret())throw new Error('请先检查备份');
               if(!window.confirm('覆盖所选记录，关闭正式控制和授权，并保存本机回滚快照？'))return;
               msg.textContent=await call(['apply',preview.id,preview.hash,mode.value,secret()]);preview=null;
             },true)]),
           E('section',{'class':'tvg-panel'},[E('h3',{},'本机回滚'),note('仅在需要撤销最近一次导入时使用。之后新增的记录不保留，正式控制仍保持关闭。'),
             button('恢复导入前快照',async function(){if(window.confirm('确定撤销最近一次导入？之后新增的记录将被替换。'))msg.textContent=await call(['undo']);},true)]),msg
        ]);
    },
    handleSaveApply:null,handleSave:null,handleReset:null
});

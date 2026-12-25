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
    load: function() { return call(['status']); },
    render: function(status) {
        var busy = false, preview = null, gates = [];
        function el(tag, cl, children) { return E(tag, { 'class': cl }, children); }
        function live() { return E('p', { 'class':'tvg-message', role:'status', 'aria-live':'polite' }, ''); }
        function caption(text) { return el('p', 'tvg-card-desc', text); }
        function heading(cl,level,text) { return E('div', { 'class':cl, role:'heading', 'aria-level':level }, text); }
        function header(title,desc) { return el('div', 'tvg-card-header', [heading('tvg-card-title','2',title),caption(desc)]); }
        function sync() { gates.forEach(function(g) { g.node.disabled = busy || !!(g.block && g.block()); }); }
        function gate(node, block) { gates.push({ node:node, block:block }); return node; }
        function action(label, fn, msg, block, danger) {
            var b = E('button', { type:'button', 'class':'btn tvg-btn cbi-button-' + (danger ? 'negative' : 'positive'), click:async function() {
                if (busy || b.disabled || (block && block())) return;
                busy = true; sync();
                try { await fn(); } catch (e) { msg.textContent = e.message || String(e); }
                finally { busy = false; sync(); }
            } }, label);
            return gate(b, block);
        }
        // The backend uses one transfer ticket. Starting another transfer invalidates the old preview.
        var exportMsg = live(), importMsg = live(), undoMsg = live();
        function clearPreview() { preview = null; importMsg.textContent = ''; sync(); }
        function settings(prefix, verb) {
            var id = 'tvg-backup-' + prefix;
            var mode = gate(E('select', { id:id+'-mode', 'class':'tvg-field', 'aria-describedby':id+'-mode-help' }, [
                E('option', { value:'learning' }, '仅学习记录（推荐）'),
                E('option', { value:'portable' }, '跨设备迁移'),
                E('option', { value:'local' }, '本机恢复')
            ]));
            var keys = gate(E('input', { type:'checkbox', id:id+'-keys', 'aria-describedby':id+'-hint' }), function() { return mode.value === 'learning'; });
            var hint = E('p', { id:id+'-hint', 'class':'tvg-caption' }, '');
            var modeHelp = E('p', { id:id+'-mode-help', 'class':'tvg-caption' }, '');
            function describe() {
                modeHelp.textContent = { learning:'仅转移学习记录，不包含设置或凭据。', portable:'转移学习记录、观看历史和时间设置；保留本机网络绑定。', local:'仅限同一安装标识，不能用于跨设备迁移。' }[mode.value];
                hint.textContent = keys.checked ? '备份未加密，只在可信设备间传输，不要分享。' :
                    (mode.value === 'learning' ? '切换到跨设备迁移或本机恢复后可选。' : '默认不包含凭据；隧道令牌和浏览器 Cookie 不会被复制。');
            }
            function changed() { describe(); if (prefix === 'import') clearPreview(); else { exportMsg.textContent = ''; sync(); } }
            mode.addEventListener('change', function() { keys.checked = false; changed(); });
            keys.addEventListener('change', changed);
            describe();
            return { mode:mode, secret:function() { return mode.value !== 'learning' && keys.checked ? 'keys' : 'plain'; }, node:el('div','tvg-backup-options',[
                el('div','tvg-backup-scope',[E('label', { 'for':id+'-mode', 'class':'tvg-backup-label' }, verb+'范围'), mode, modeHelp]),
                el('div','tvg-backup-secrets',[el('span','tvg-backup-label','配对与通知'),
                    E('label', { 'for':id+'-keys', 'class':'tvg-backup-check' }, [keys, el('span','tvg-check-text','包含电视配对、有效家长授权和 Bark 凭据')]), hint])
            ]) };
        }
        var out = settings('export','导出'), into = settings('import','恢复');
        var file = gate(E('input', { type:'file', accept:'.tvgb', id:'tvg-backup-file', 'aria-describedby':'tvg-file-hint' }));
        file.addEventListener('change', clearPreview);
        var exportBtn = action('下载备份', async function() {
            clearPreview();
            var reply = (await call(['export',out.mode.value,out.secret()])).split(' '), id = reply[0], size = Number(reply[1]);
            if (!/^[a-f0-9]{32}$/.test(id) || !(size > 0 && size <= MAX)) throw new Error('备份响应无效');
            var parts = [];
            try {
                for (var off=0; off<size; off+=CHUNK) {
                    exportMsg.textContent='正在下载：'+Math.floor(100*off/size)+'%';
                    var part=bytes(await call(['part',id,String(off)]));
                    if (part.length!==Math.min(CHUNK,size-off)) throw new Error('传输不完整');
                    parts.push(part);
                }
                download(new Blob(parts,{type:'application/octet-stream'})); exportMsg.textContent='已生成备份，请保管下载文件。';
            } finally { await call(['clear',id]).catch(function(){}); }
        },exportMsg);
        var inspectBtn = action('检查备份',async function() {
            clearPreview();
            var f=file.files[0];
            if (!f || !f.size || f.size>MAX) throw new Error('请选择不超过 4 MiB 的 .tvgb 文件');
            var data=new Uint8Array(await f.arrayBuffer()), id=await call(['begin']);
            try {
                for (var off=0; off<data.length; off+=CHUNK) {
                    importMsg.textContent='正在检查：'+Math.floor(off*100/data.length)+'%';
                    await call(['append',id,String(off),b64(data.subarray(off,off+CHUNK))]);
                }
                var result=await call(['inspect',id]), p=result.indexOf(' '), hash=result.slice(0,p);
                if (p<0 || !/^[a-f0-9]{64}$/.test(hash)) throw new Error('校验失败');
                preview={id:id,hash:hash,file:f,mode:into.mode.value,keys:into.secret()};
                importMsg.textContent='检查通过，请核对备份摘要：\n'+result.slice(p+1).split('；').join('\n');
            } catch(e) { await call(['clear',id]).catch(function(){}); throw e; }
        },importMsg,function() { return !file.files || !file.files[0]; });
        var applyBtn = action('确认恢复',async function() {
            if (!window.confirm('覆盖所选记录，关闭正式控制和授权，并保存本机回滚快照？')) return;
            var checked=preview; preview=null;
            importMsg.textContent=await call(['apply',checked.id,checked.hash,into.mode.value,into.secret()]);
        },importMsg,function() { return !preview || preview.file!==file.files[0] || preview.mode!==into.mode.value || preview.keys!==into.secret(); },true);
        var undoBtn = action('恢复导入前快照',async function() {
            if (!window.confirm('确定撤销最近一次导入？之后新增的记录将被替换。')) return;
            clearPreview(); undoMsg.textContent=await call(['undo']);
        },undoMsg,null,true);
        sync();
        var ready = /^(?:[^·\n]+\s*·\s*)?持久存储就绪$/.test(status);
        return el('div','tvg-console tvg-backup',[
            E('link',{rel:'stylesheet',href:L.resource('view/tvguard/panel.css')+'?v=backup-layout-3'}),
            el('div','tvg-header',[
                E('div',{},[heading('tvg-page-heading','1','TV Guard · 备份与恢复'),el('p','tvg-intro','换设备时，旧机导出，新机检查后恢复。')]),
                el('span','tvg-pill '+(ready?'is-good':'is-warn'),ready?'持久存储已就绪':'存储状态待确认')
            ]),
            el('div','tvg-layout',[
                el('section','tvg-card',[header('导出备份','在旧设备选择要保留的内容。'),out.node,
                    el('div','tvg-controls',[exportBtn]),exportMsg]),
                el('section','tvg-card',[header('导入恢复','在新设备检查文件，核对摘要后再确认写入。'),
                    el('div','tvg-backup-file-row',[E('label',{ 'for':'tvg-backup-file','class':'tvg-backup-label' },'备份文件'),file,
                    E('p',{ id:'tvg-file-hint','class':'tvg-caption' },'.tvgb 格式，最大 4 MiB。')]),into.node,
                    el('div','tvg-controls',[inspectBtn]),importMsg,
                    el('div','tvg-backup-apply',[caption('保留本机 IP、接口和绑定。恢复后正式控制关闭；迁移的 Bark 通知需手动启用。'),applyBtn])])
            ]),
            el('details','tvg-details tvg-backup-undo',[E('summary',{},'撤销最近一次导入'),caption('用本机快照回到导入前。此后新增的记录不会保留，正式控制仍保持关闭。'),
                undoBtn,undoMsg])
        ]);
    },
    handleSaveApply:null,handleSave:null,handleReset:null
});

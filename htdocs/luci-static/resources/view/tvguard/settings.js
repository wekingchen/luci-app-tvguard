'use strict';
'require view';
'require form';
'require uci';
'require fs';
'require rpc';
'require ui';

// 与概览、家长遥控、远程访问共用透明卡片和紧凑排版。
var STYLE = (typeof L !== 'undefined' && L.resource)
    ? L.resource('view/tvguard/panel.css') : '/luci-static/resources/view/tvguard/panel.css';

function validateServer(section_id, value) {
    var url = String(value || '').trim();
    return /^https?:\/\/[^\s\/?#@]+\/?$/.test(url) ? true :
        '请输入 Bark 服务器根地址，例如 https://api.day.app（不含推送 ID、路径或参数）';
}

function validateKey(section_id, value) {
    var key = String(value || '');
    return !key || /^[A-Za-z0-9_-]{6,128}$/.test(key) ? true :
        'Bark 推送 ID 只能包含字母、数字、下划线或连字符（6–128 位）';
}

function validateChildName(section_id, value) {
    return String(value || '').trim().length > 0 &&
        String(value).length <= 32 && !/[\r\n]/.test(value) ? true :
        '孩子称呼不能为空，最多 32 个字符，不允许换行';
}

function validateTime(section_id, value) {
    var m = String(value || '').match(/^([01]\d|2[0-3]):([0-5]\d)$/);
    return m ? true : '请输入 24 小时制时间，例如 08:00 或 21:30';
}

// Pairing is an explicit, one-use authorization for the saved TV. Reading
// status never opens/resumes it (in particular, not after backup restore).
function renderAgentPairing() {
    var read = '/usr/libexec/tvguard-agent-pair-status';
    var write = '/usr/libexec/tvguard-agent-pair-manage';
    var line = E('strong', { 'data-tvg-pair-state':'', role:'status' }, '正在检查配对状态…');
    var detail = E('p', { 'class':'tvg-binding-note' });
    var open = E('button', { type:'button', 'class':'btn cbi-button cbi-button-apply', disabled:true }, '开启 120 秒配对窗口');
    var close = E('button', { type:'button', 'class':'btn cbi-button', disabled:true }, '关闭窗口');
    var refresh = E('button', { type:'button', 'class':'btn cbi-button' }, '刷新状态');
    var box = E('div', { 'class':'tvg-binding', 'data-tvg-agent-pair':'' }, [
        line, detail, E('div', { 'class':'tvg-binding-actions' }, [open, close, refresh]),
        E('p', { 'class':'tvg-binding-note' }, '先在上方保存电视绑定，再开启窗口。在电视助手按「自动配对」即可，成功或超时后窗口关闭。这里不是家长手机配对。')
    ]);
    var hints = {
        binding:'请唤醒电视，确认上方已保存正确的网络接口和电视地址，再刷新状态。',
        storage:'持久存储或配对目录尚未就绪。请先检查 TVGuard 数据存储。',
        key:'电视助手配对凭据未就绪。请检查 TVGuard 安装。',
        service:'配对接口或 Web 服务未就绪。请检查 TVGuard 安装和路由器 Web 服务。'
    };
    var mayManage = false;
    var access = rpc.declare({ object:'session', method:'access', params:['scope','object','function'], expect:{access:false} });
    var busy = false, left = 0, until = 0, state = 'service', ip = '', timer = null, ticks = 0;
    function buttons() {
        open.disabled = busy || !mayManage || state !== 'ready' || left > 0;
        close.disabled = busy || !mayManage || left <= 0;
        refresh.disabled = busy;
    }
    function display() {
        left = Math.max(0, Math.ceil((until - Date.now()) / 1000));
        line.textContent = left > 0 ? '配对窗口已开启 · 剩余 ' + left + ' 秒' :
            (state === 'ready' ? '配对窗口已关闭' : '配对暂不可用');
        detail.textContent = state === 'ready' ? '已绑定电视：' + ip : hints[state];
        if (!mayManage) detail.textContent += ' · 当前账号无配对管理权限';
        buttons();
    }
    function stopTimer() { if (timer !== null) { clearTimeout(timer); timer = null; } }
    function tick() {
        if (!box.isConnected) return;
        display();
        if (left <= 0 || ++ticks >= 3) { request(); return; }
        timer = setTimeout(tick, 1000);
    }
    function request(action) {
        if (busy) return;
        stopTimer(); busy = true; buttons();
        return Promise.resolve().then(function() {
            return fs.exec(action ? write : read, action ? [action] : []);
        }).then(function(r) {
            var m = /^(\d{1,3}) (ready|binding|storage|key|service) (-|[0-9.]+)$/.exec(String(r.stdout || '').trim());
            if (r.code || !m || Number(m[1]) > 120) throw new Error('invalid');
            state = m[2]; ip = m[3]; until = Date.now() + Number(m[1]) * 1000; ticks = 0;
            display();
            if (left > 0) timer = setTimeout(tick, 1000);
        }).catch(function() {
            state = 'service'; left = 0; until = 0;
            line.textContent = '未能确认配对窗口状态';
            detail.textContent = '请刷新状态，确认设备在线且当前 LuCI 账号有相应管理权限。';
        }).then(function() { busy = false; buttons(); });
    }
    open.onclick = function() {
        if (open.disabled || !window.confirm('允许已绑定的电视 ' + ip + ' 在接下来 120 秒内向本机配对？只开放一次。')) return;
        return request('open');
    };
    close.onclick = function() { if (!close.disabled) return request('close'); };
    refresh.onclick = function() { return request(); };
    Promise.resolve().then(function() { return access('file', write, 'exec'); }).then(function(allowed) {
        mayManage = allowed === true;
    }).catch(function() { mayManage = false; }).then(function(){ return request(); });
    return box;
}

return view.extend({
    load: function() {
        return uci.load('tvguard').then(function(){return fs.exec('/usr/libexec/tvguard-status',['list']);});
    },

    render: function(info) {
        var m = new form.Map(
            'tvguard',
            'TV Guard · 设置',
            '这里配置日常时间规则与通知。正式网络控制和实验回程观测属于高风险功能，不在普通设置页提供开关。'
        );

        var quota = m.section(form.NamedSection, 'main', 'tvguard', '每日额度');
        quota.addremove = false;
        quota.anonymous = true;
        quota.description = '分别设置工作日和周末的儿童基础额度；家长临时奖励会在当天额度上追加。';

        var o = quota.option(form.Value, 'weekday_minutes', '工作日基础额度');
        o.datatype = 'range(0,600)';
        o.rmempty = false;
        o.description = '周一至周五每天可用的基础分钟数。设为 0 表示当天没有基础额度。';
        o.placeholder = '60';
        o.suffix = ' 分钟';

        o = quota.option(form.Value, 'weekend_minutes', '周末基础额度');
        o.datatype = 'range(0,600)';
        o.rmempty = false;
        o.description = '周六、周日每天可用的基础分钟数。';
        o.placeholder = '120';
        o.suffix = ' 分钟';

        o = quota.option(form.Value, 'max_bonus_minutes', '每天最大奖励');
        o.datatype = 'range(0,600)';
        o.rmempty = false;
        o.description = '限制当天通过“+15 / +30 / +60 分钟”累计追加的总量，防止误操作无限增加。';
        o.placeholder = '120';
        o.suffix = ' 分钟';

        var schedule = m.section(form.NamedSection, 'main', 'tvguard', '可使用时段');
        schedule.addremove = false;
        schedule.anonymous = true;
        schedule.description = '儿童模式下，只有处于允许时段并且额度未用完时才满足“可用”条件。观察模式只记录判断结果，不会断网。';

        o = schedule.option(form.Value, 'allow_start', '开始时间');
        o.rmempty = false;
        o.placeholder = '08:00';
        o.description = '24 小时制，例如 08:00。';
        o.validate = validateTime;

        o = schedule.option(form.Value, 'allow_end', '结束时间');
        o.rmempty = false;
        o.placeholder = '21:00';
        o.description = '24 小时制，例如 21:00。开始和结束相同表示不限制时间段。支持跨午夜，例如 20:00 → 07:00。';
        o.validate = validateTime;

        var detection = m.section(form.NamedSection, 'main', 'tvguard', '计时判断');
        detection.addremove = false;
        detection.anonymous = true;
        detection.description = '这里只调整“多久没有看到电视网络包后，才认为当前会话静默”。它不是屏幕状态识别。';

        o = detection.option(form.Value, 'silence_seconds', '网络静默确认时间');
        o.datatype = 'range(10,600)';
        o.rmempty = false;
        o.placeholder = '60';
        o.suffix = ' 秒';
        o.description = '默认 60 秒。数值越小，停止计时更快，但网络短暂停顿更容易被误判为静默；建议没有明确证据时保持默认。';

        var report = m.section(form.NamedSection, 'main', 'tvguard', '每日观看日报 · Bark');
        report.addremove = false;
        report.anonymous = true;
        report.description = '默认不发通知。启用并填写推送 ID 后，每天在设定时间仅发送前一天儿童模式下的累计观看估算；超额也会完整统计，不改变断网设置。';

        o = report.option(form.Value, 'child_name', '孩子称呼');
        o.rmempty = false;
        o.placeholder = '孩子';
        o.default = '孩子';
        o.validate = validateChildName;
        o.description = '仅用于推送标题，例如“小明的电视观看日报”。';

        o = report.option(form.Flag, 'bark_enabled', '启用 Bark 每日推送');
        o.default = '0';
        o.rmempty = false;
        o.description = '关闭时只在本地记录，绝不发送网络推送。';

        o = report.option(form.Value, 'bark_server', 'Bark 服务器地址');
        o.rmempty = false;
        o.placeholder = 'https://api.day.app';
        o.default = 'https://api.day.app';
        o.validate = validateServer;
        o.description = '官方服务器或自建 Bark 服务根地址。公网推荐 HTTPS；HTTP 会明文传输推送 ID。';

        o = report.option(form.Value, 'bark_key', 'Bark 推送 ID 1');
        o.password = true;
        o.rmempty = true;
        o.validate = validateKey;
        o.description = '第一台接收设备的 Bark Key。最多支持两台设备；至少填写一个推送 ID。不会通过状态接口或操作记录输出。';

        o = report.option(form.Value, 'bark_key2', 'Bark 推送 ID 2（可选）');
        o.password = true;
        o.rmempty = true;
        o.validate = validateKey;
        o.description = '第二台接收设备的 Bark Key，例如爸爸和妈妈各一台。留空时只推送给 ID 1；与 ID 1 相同时自动只发送一次。';

        o = report.option(form.Value, 'bark_daily_time', '每日推送时间');
        o.rmempty = false;
        o.placeholder = '00:05';
        o.default = '00:05';
        o.validate = validateTime;
        o.description = '路由器本地时间，默认次日 00:05 发送昨天的完整观看估算。当天儿童模式没有观看记录则不推送。';

        o = report.option(form.Button, '_bark_test', '发送测试推送');
        o.inputstyle = 'apply';
        o.description = '请先保存并应用 Bark 服务器和至少一个推送 ID。点击后立即采样，把截至此刻的儿童模式累计观看时长同时推送给已填写的设备；零记录不发送。不会占用或取消每天的正式日报。';
        o.onclick = function() {
            return fs.exec('/usr/libexec/tvguardctl', ['bark-test']).then(function(r) {
                if (r.code)
                    throw new Error(String(r.stderr || r.stdout || 'Bark 测试推送失败').trim());
                ui.addNotification(null,
                    E('p', {}, String(r.stdout || 'Bark 测试推送已发送').trim()), 'info');
            }).catch(function(err) {
                ui.addNotification(null, E('p', {}, String(err.message || err)), 'error');
            });
        };

        var device = m.section(form.NamedSection, 'main', 'tvguard', '电视设备绑定');
        device.addremove = false;
        device.anonymous = true;
        var savedMac = uci.get('tvguard','main','mac') || '';
        var savedIP = uci.get('tvguard','main','ip') || '';
        var savedDev = uci.get('tvguard','main','interface') || '';
        function parseRows(data){return String(data.stdout || '').trim().split('\n').map(function(line){return line.split(' ');});}
        var rows = parseRows(info);
        var lan = (rows.find(function(r){return r[0]==='lan';}) || [])[1];
        var last = rows.find(function(r){return r[0]==='last';});
        var devices = rows.filter(function(r){return r[0]==='dev';}).map(function(r){return r[1];});
        var hosts = rows.filter(function(r){return r[0]==='host';});
        var field = device.option(form.DummyValue, '_binding', '当前绑定');
        field.cfgvalue = function(){return (savedMac || savedIP || '未绑定') + ' · ' + savedDev;};
        field.renderWidget = function() {
            function opt(v,t){return E('option',{value:v},t);}
            function row(t,el){return E('label',{'class':'tvg-binding-row'},[
                E('span',{},t),el]);}
            var dev = E('select',{'class':'cbi-input-select'});
            function interfaces(selected){
                var extra = [], primary = [];
                devices.forEach(function(d){
                    (d===lan || d===savedDev || !/^(docker|br-[0-9a-f]{12}$|zt|veth|virbr|tun|wg)/.test(d) ? primary : extra)
                        .push(opt(d,d===lan ? d+'（系统 LAN）' : d));
                });
                dev.replaceChildren.apply(dev, primary.concat(extra.length ? [E('optgroup',{label:'其他 / 虚拟接口'},extra)] : []));
                dev.value = devices.indexOf(selected)>=0 ? selected : (lan || '');
            }
            interfaces(savedDev);
            dev.value = devices.indexOf(savedDev)>=0 ? savedDev : (lan || '');
            var mode = E('select',{'class':'cbi-input-select'},[opt('mac','MAC 地址 · 跟随 IP 变化'),opt('ip','固定 IPv4')]);
            mode.value = savedMac ? 'mac':'ip';
            var picker = E('select',{'class':'cbi-input-select'});
            var value = E('input',{type:'text','class':'cbi-input-text',autocomplete:'off'});
            var warning = E('p',{'class':'cbi-value-description'});
            var result = E('p',{'role':'status'});
            var addressLabel = E('span',{});
            var seen = E('p',{'class':'tvg-binding-note'});
            function refresh(preserve){
                var entered = value.value;
                last = rows.find(function(r){return r[0]==='last';});
                seen.textContent=last ? '最近确认的地址：'+last[1]+'（地址变化记录：'+new Date(Number(last[2])*1000).toLocaleString()+'）' : '暂无已确认的设备地址';
                picker.replaceChildren(opt('','手动填写或选择设备'));
                hosts.forEach(function(r,i){
                    if(r[1]===dev.value) picker.appendChild(opt(String(i),r[2]+' · '+r[3]+(r[4]==='STALE'?'（缓存）':'')));
                });
                rows.forEach(function(r){
                    if(r[0] !== 'lease' || dev.value !== lan || hosts.some(function(h){return h[1]===lan && (h[2]===r[1] || h[3]===r[2]);})) return;
                    hosts.push(['host',lan,r[1],r[2],'STALE']);
                    picker.appendChild(opt(String(hosts.length-1),r[1]+' · '+r[2]+'（DHCP 租约）'));
                });
                addressLabel.textContent=mode.value==='mac'?'电视 MAC 地址':'电视 IPv4 地址';
                value.placeholder = mode.value==='mac'?'AA:BB:CC:DD:EE:FF':'电视 IPv4';
                value.value = preserve===true ? entered : dev.value===savedDev ? (mode.value==='mac'?savedMac:savedIP) : '';
                warning.textContent = rows.some(function(r){return r[0]==='ipv6' && r[1]===dev.value;}) ?
                    '此接口具有 IPv6 地址；当前仅控制 IPv4，不能确认电视是否使用 IPv6。':'当前仅管理 IPv4。';
                result.textContent='';
            }
            dev.onchange=mode.onchange=function(){refresh(false);};
            picker.onchange=function(){if(picker.value!=='') value.value=hosts[Number(picker.value)][mode.value==='mac'?3:2];};
            refresh(false);
            function refreshList(){
                return fs.exec('/usr/libexec/tvguard-status',['list']).then(function(r){
                    if(r.code) throw new Error(r.stderr || '设备发现失败');
                    rows=parseRows(r);
                    lan=(rows.find(function(row){return row[0]==='lan';}) || [])[1];
                    devices=rows.filter(function(row){return row[0]==='dev';}).map(function(row){return row[1];});
                    hosts=rows.filter(function(row){return row[0]==='host';});
                    interfaces(dev.value);
                    refresh(true);
                }).catch(function(err){result.textContent=String(err.message||err);});
            }
            function action(apply){
                var args=[dev.value,mode.value,value.value.trim().toLowerCase().replace(/-/g,':')];
                if(apply && !window.confirm('立即切换受管设备？请确认地址属于电视，并先保存其他设置。'))return;
                result.textContent=apply?'正在保存绑定…':'正在检测设备…';
                return fs.exec(apply ? '/usr/libexec/tvguardctl' : '/usr/libexec/tvguard-status',[apply?'bind':'check'].concat(args)).then(function(r){
                    if(r.code)throw new Error(r.stderr || '校验失败，请检查地址和接口');
                    result.textContent=(apply?'绑定成功 · ':'地址校验通过 · ')+r.stdout.trim();
                    if(apply)window.location.reload();
                }).catch(function(err){result.textContent=String(err.message||err);});
            }
            return E('div',{'class':'tvg-binding'},[
                E('strong',{},field.cfgvalue()),seen,
                row('网络接口',dev),row('绑定方式',mode),row('从局域网选择设备',picker),
                E('button',{type:'button','class':'btn cbi-button',click:refreshList},'刷新设备列表'),
                E('label',{'class':'tvg-binding-row'},[addressLabel,value]),
                warning,E('p',{'class':'tvg-binding-note'},'请唤醒电视。更换绑定前需关闭正式控制及授权。绑定单独生效。'),
                E('div',{'class':'tvg-binding-actions'},[
                    E('button',{type:'button','class':'btn cbi-button',click:function(){return action(false);}},'检测设备'),
                    E('button',{type:'button','class':'btn cbi-button cbi-button-apply',click:function(){return action(true);}},'保存绑定')
                ]),result
            ]);
        };
        var agentPair = device.option(form.DummyValue, '_agent_pair', '电视助手配对');
        agentPair.renderWidget = renderAgentPairing;
        // Only wrap the rendered LuCI form. Map, UCI validators, save/apply and
        // the Bark test callbacks remain owned by the stock form implementation.
        return Promise.resolve(m.render()).then(function(mapNode) {
            return E('div', { 'class': 'tvg-settings-root' }, [
                E('link', { 'rel': 'stylesheet', 'href': STYLE + '?v=0.1.18-r1' }),
                E('div', { 'class': 'tvg-settings-header' }, [
                    E('div', { 'class': 'tvg-settings-heading', 'role': 'heading', 'aria-level': '1' },
                        'TV Guard · 设置'),
                    E('p', { 'class': 'tvg-settings-intro' },
                        '这里配置日常时间规则与通知。正式网络控制和实验回程观测属于高风险功能，不在普通设置页提供开关。')
                ]),
                mapNode
            ]);
        });
    }
});

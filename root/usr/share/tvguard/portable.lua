-- Portable backup schema v1. No generic archive extraction, UCI import, or shell state restore.
local MAX, ITEM, CHUNK = 4194304, 1048576, 12288
local run, ctlLock = "/var/run/tvguard-portable", "/var/run/tvguard.lock"
local data, fw, audit = "/usr/libexec/tvguard-data", "/usr/libexec/tvguard-fw", "/usr/libexec/tvguard-isolation-audit"
local cfg, ram = "/etc/config/tvguard", "/var/run/tvguard.state"
local D, profile, remote, tmp, locked, transaction
local function need(v,m) if not v then error(m or "操作未完成",0) end return v end
local function q(s) return "'" .. s:gsub("'","'\\''") .. "'" end
local function ok(cmd) local a=os.execute(cmd); return a==0 or a==true end
local function cmd(s) need(ok(s),"系统检查或文件操作失败") end
local function capture(s)
  local p=assert(io.popen("("..s..") && printf '\\nTVG_OK'"))
  local v=p:read("*a"); p:close()
  need(v:sub(-7)=="\nTVG_OK","外部检查失败")
  return (v:sub(1,-8):gsub("\n$",""))
end
local function islink(p) return ok("test -L "..q(p)) end
local function present(p) return ok("test -e "..q(p)) end
local function regular(p)
  need(not islink(p),"拒绝符号链接")
  if not present(p) then return false end
  need(ok("test -f "..q(p)) and capture("ls -ldn "..q(p)):match("^%S+%s+(%d+)%s")=="1","拒绝特殊文件或硬链接")
  return true
end
local function directory(p,create)
  need(not islink(p),"目录不能是符号链接")
  if not present(p) and create then cmd("mkdir -m 700 "..q(p)) end
  need(ok("test -d "..q(p)),"目录不可用")
end
local function read(p,limit)
  if not regular(p) then return nil end
  local f=assert(io.open(p,"rb")); local s=f:read((limit or ITEM)+1) or "";f:close()
  need(#s<=(limit or ITEM),"数据超过大小限制");return s
end
local function write(p,s)
  regular(p)
  local f=assert(io.open(p,"wb"));assert(f:write(s));assert(f:close())
end
local function atomic(p,s)
  regular(p)
  if s==nil then if present(p) then assert(os.remove(p)) end;return end
  local t=capture("mktemp "..q(p..".XXXXXX"));write(t,s)
  local a,b=os.rename(t,p); if not a then os.remove(t);error(b) end
end
local function hex(s,n) return type(s)=="string" and #s==n and s:match("^[0-9a-f]+$") end
local function lines(s,fn) if #s>0 then need(s:sub(-1)=="\n","记录不完整") end; for l in s:gmatch("([^\n]*)\n") do fn(l) end end
local function root()
  D=capture(data.." persistent-root")
  if D=="/etc/tvguard" then profile="x86";remote=D.."/remote"
  elseif D=="/mnt/mmcblk2p4/tvguard" then profile="n1";remote="/mnt/mmcblk2p4/tvguard-remote"
  else error("未知存储布局",0) end
  need(capture(data.." status")=="persistent|"..D.."|mounted","持久存储未就绪")
  directory(D,false)
  if profile=="n1" then need(capture("readlink -f /etc/tvguard")==D,"N1 数据链接异常") end
end
local function lock()
  for i=1,6 do
    if ok("mkdir "..q(ctlLock).." 2>/dev/null") then locked=true
      -- Use the actual Lua PID; the standard controller clears dead PID owners.
      write(ctlLock.."/pid", assert(io.open("/proc/self/stat")):read("*l"):match("^(%d+)").."\n");return
    end
    if i<6 then cmd("sleep 1") end
  end
  error("TVGuard 忙，请稍后重试",0)
end
local function unlock() if locked then os.remove(ctlLock.."/pid");cmd("rmdir "..q(ctlLock));locked=false end end
local learn={"calibration-v3.csv","calibration-v4.csv","calibration-v5.csv","learning-sessions.csv","learning-last.txt"}
local prefs={"weekday_minutes","weekend_minutes","max_bonus_minutes","allow_start","allow_end","silence_seconds","child_name","bark_daily_time"}
local sensitive={"agent-bridge.key","bark_key","bark_key2","bark_server","generation","sessions","device-names"}
local hist={"events.log","counters","binding"}
local function set(t) local s={};for _,k in ipairs(t) do s[k]=true end;return s end
local L,P,S,H=set(learn),set(prefs),set(sensitive),set(hist)
local function get(k) return capture("uci -q get "..q("tvguard.main."..k).." || :") end
local function clock(v) local h,m=v:match("^(%d%d):(%d%d)$");return h and tonumber(h)<24 and tonumber(m)<60 end
local function number(v,n) return #v<=9 and v:match("^%d+$") and tonumber(v)<=n end
local function date(v) return v:match("^%d%d%d%d%-%d%d%-%d%d$") end
local function fields(s,sep) local t={};for x in (s..sep):gmatch("(.-)"..sep) do t[#t+1]=x end;return t end
-- Store names by the full authorization hash, never the short UI ID.
local function alias_valid(s)
  return #s>0 and #s<=96 and not s:find('[%c|"\\]')
end
local function name_records(v)
  local names={}
  lines(v,function(l)
    local id,label=l:match("^([0-9a-f]+)|(.+)$")
    need(hex(id,64) and alias_valid(label) and not names[id],"家长设备名称无效或重复")
    names[id]=label.."\n"
  end)
  return names
end
local function session_ids(v,gen)
  local ids={}
  lines(v,function(l)
    local a=fields(l,"|")
    need(hex(a[1],64) and a[3]==gen and not ids[a[1]],"家长授权记录重复或不匹配")
    ids[a[1]]=true
  end)
  return ids
end
local function validate(k,v)
  need(#v<=ITEM and not v:find("%z") and not v:find("[\001-\008\011-\031\127]"),"文件含不兼容内容")
  if k=="origin" then return hex(v,32) end
  if k=="platform" then return v=="n1" or v=="x86" end
  if k=="binding" then return v=="" or (#v==17 and v:match("^%x%x:%x%x:%x%x:%x%x:%x%x:%x%x$")) end
  if k=="agent-bridge.key" then local s=v:gsub("\n$","");return hex(s,32) end
  if k=="generation" then return hex(v:gsub("\n$",""),64) end
  if k=="device-names" then name_records(v);return true end
  if k=="sessions" then
    lines(v,function(l) local a=fields(l,"|");need(#a==5 and hex(a[1],64) and #a[2]<=12 and a[2]:match("^%d+$") and hex(a[3],64) and #a[4]<=12 and a[4]:match("^%d+$") and #a[5]<=48 and a[5]:match("^[%w ]+$"),"家长授权格式无效") end);return true
  end
  if P[k] or k:match("^bark_") then
    if v:find("[\r\n\t]") or #v>256 then return false end
    if k=="child_name" then return #v<=96 end
    if k=="bark_key" or k=="bark_key2" then return v=="" or (#v>=6 and #v<=128 and v:match("^[%w_%-]+$")) end
    if k=="bark_server" then return v:match("^https?://[%w%.:%[%]%-]+/?$") end
    if k=="allow_start" or k=="allow_end" or k=="bark_daily_time" then return clock(v) end
    return number(v,k=="silence_seconds" and 86400 or 1440)
  end
  if k=="counters" then
    local a=fields(v,"|");return #a==4 and date(a[1]) and number(a[2],86400) and (a[3]=="none" or date(a[3])) and number(a[4],86400)
  end
  if L[k] or k=="events.log" then
    if k:match("%.csv$") then
      lines(v,function(l)
        local a=fields(l,",")
        need(#l<=8192 and a[1] and a[1]:match("^%d+$") and not l:find("[^%w_.,%+%-%~/:%$]"),"学习样本包含未识别字段")
        if k=="calibration-v3.csv" then need(#a==8)
        elseif k=="calibration-v4.csv" then need(#a==12)
        elseif k=="calibration-v5.csv" then need(#a>=14 and #a<=26)
        else need(#a>=18 and #a<=43) end
      end)
    end
    return true
  end
  return false
end
local function counters()
  local v=read(ram) or read(D.."/state");if not v then return nil end
  local a={};for k,x in v:gmatch("([A-Z_]+)=([^\n]*)") do a[k]=x end
  if not a.TODAY or not a.USED_S then return nil end
  return table.concat({a.TODAY,a.USED_S,a.PREV_DATE or "none",a.PREV_WATCH_S or "0"},"|")
end
local function identity(create)
  local p=D.."/.portable-id";local s=read(p)
  if not s and create then s=capture("/usr/libexec/tvguard-random-hex 16");need(hex(s,32));atomic(p,s) end
  if s then need(hex(s,32),"本机标识异常") end;return s
end
local function collect(mode,secret)
  local t={origin=identity(true),platform=profile}
  for _,k in ipairs(learn) do t[k]=read(D.."/"..k) end
  if mode~="learning" then
    t["events.log"]=read(D.."/events.log");t.counters=counters();t.binding=get("mac"):lower()
    for _,k in ipairs(prefs) do local s=get(k);if s~="" then t[k]=s end end
    if secret then
      t["agent-bridge.key"]=read(D.."/agent-bridge.key")
      for _,k in ipairs({"bark_key","bark_key2","bark_server"}) do local s=get(k);if s~="" then t[k]=s end end
      if present(remote) then
        directory(remote,false);t.generation=read(remote.."/generation")
        if t.generation then
          local g=t.generation:gsub("\n$","");need(hex(g,64))
          local selected={}
          need(not islink(remote.."/revoked"))
          lines(read(remote.."/sessions") or "",function(l) local a=fields(l,"|");if hex(a[1],64) and a[3]==g and tonumber(a[2]) and (tonumber(a[2])==0 or tonumber(a[2])>os.time()) and not present(remote.."/revoked/"..a[1]) then selected[#selected+1]=l.."\n" end end)
          t.sessions=table.concat(selected)
          local dir=remote.."/device-names"
          need(not islink(dir),"拒绝设备名称目录符号链接")
          local entries={}
          if present(dir) then
            directory(dir,false)
            for id in pairs(session_ids(t.sessions,g)) do
              local label=read(dir.."/"..id,97)
              if label then
                label=label:gsub("\n$","")
                need(alias_valid(label),"家长设备名称无效")
                entries[#entries+1]=id.."|"..label.."\n"
              end
            end
          end
          table.sort(entries);t["device-names"]=table.concat(entries)
        end
      end
    end
  end
  return t
end
local function digest(p) local s=capture("sha256sum "..q(p)):match("^(%x+)");need(hex(s,64));return s end
local function pack(t)
  local names={};for k in pairs(t) do names[#names+1]=k end;table.sort(names)
  local b={"TVGUARD-MIGRATION 1\n"}
  for _,k in ipairs(names) do need(validate(k,t[k]),"不支持的数据字段："..k);b[#b+1]=k.." "..#t[k].."\n"..t[k].."\n" end
  b=table.concat(b);need(#b+72<=MAX,"备份超过 4 MiB");write(tmp.."/body",b)
  return b.."SHA256 "..digest(tmp.."/body").."\n"
end
local function unpackblob(blob)
  need(blob and #blob<=MAX,"备份为空或过大")
  local body,hash=blob:match("^(.*)SHA256 ([0-9a-f]+)\n$")
  need(body and hex(hash,64),"缺少完整性校验");write(tmp.."/body",body)
  need(digest(tmp.."/body")==hash,"SHA256 不匹配")
  local hdr="TVGUARD-MIGRATION 1\n";need(body:sub(1,#hdr)==hdr,"不支持的备份版本")
  local t,i,count={},#hdr+1,0
  while i<=#body do
    local j=body:find("\n",i,true);need(j and j-i<=96)
    local k,n=body:sub(i,j-1):match("^([%w.%-_]+) (%d+)$");need(k and #n<=7)
    need(k=="origin" or k=="platform" or L[k] or P[k] or S[k] or H[k],"备份有未知项目")
    n=tonumber(n);need(n<=ITEM and t[k]==nil and body:sub(j+n+1,j+n+1)=="\n","重复或截断的字段")
    local v=body:sub(j+1,j+n);need(validate(k,v),"内容校验未通过："..k);t[k]=v;i=j+n+2;count=count+1
  end
  need(t.origin and t.platform and count>2,"没有可恢复的记录")
  need((t.sessions~=nil)==(t.generation~=nil),"家长授权记录不完整")
  if t["device-names"]~=nil then
    need(t.sessions and t.generation,"设备名称缺少对应家长授权")
    local ids=session_ids(t.sessions,t.generation:gsub("\n$",""))
    for id in pairs(name_records(t["device-names"])) do need(ids[id],"设备名称不对应备份内家长授权") end
  end
  return t,hash
end
local function paths()
  local m={config=cfg,config_mirror=D.."/config/tvguard",state=D.."/state",runtime=ram,["agent-bridge.key"]=D.."/agent-bridge.key",generation=remote.."/generation",sessions=remote.."/sessions"}
  for _,k in ipairs(learn) do m[k]=D.."/"..k end;m["events.log"]=D.."/events.log";return m
end
-- Only exact full hashes can become dynamic snapshot paths. Older snapshots
-- have no such entries and remain readable.
local function name_path(k,create)
  local id=k:match("^name%-([0-9a-f]+)$")
  if not hex(id,64) then return nil end
  local dir=remote.."/device-names"
  directory(remote,create);directory(dir,create)
  return dir.."/"..id
end
local function disarm()
  cmd("uci set tvguard.main.enforce=0 && uci set tvguard.main.allow_enforcement=0 && uci commit tvguard")
  cmd(fw.." sync");need(capture(fw.." inspect")=="allowed","防火墙未确认放行");cmd(audit.." >/dev/null")
end
local function snapshot(m)
  local s=capture("mktemp -d "..q(D.."/.portable-snap.XXXXXX"))
  local entries={}
  need(regular(cfg),"没有可快照的本机配置")
  for k,p in pairs(m) do
    local v=read(p);if v then write(s.."/"..k,v) end
    entries[#entries+1]=k.." "..(v and digest(s.."/"..k) or "absent")
  end
  table.sort(entries);write(s.."/manifest",table.concat(entries,"\n").."\n")
  cmd("sync");return s
end
local function valid_snapshot(s,m)
  directory(s,false)
  local seen={};lines(need(read(s.."/manifest",ITEM),"缺少本机快照清单"),function(l)
    local k,h=l:match("^([%w.%-_]+) (%S+)$");need(k and not seen[k],"本机快照清单错误")
    if not m[k] then m[k]=name_path(k,true) end
    need(m[k],"本机快照清单错误")
    seen[k]=true
    if h=="absent" then need(k~="config" and not regular(s.."/"..k))
    else need(hex(h,64) and regular(s.."/"..k) and digest(s.."/"..k)==h,"本机快照校验失败") end
  end)
  for k in pairs(m) do need(seen[k],"本机快照不完整") end
end
local function recover(s,m,reboot)
  valid_snapshot(s,m)
  for k,p in pairs(m) do
    if k=="runtime" and reboot then atomic(p,nil) else atomic(p,read(s.."/"..k)) end
  end
  disarm();cmd(data.." backup-config");cmd("sync");os.remove(D.."/.portable-pending");cmd("sync")
end
local function safe_snapshot(s)
  return s and s:sub(1,#D+1)==D.."/" and s:sub(#D+2):match("^%.portable%-snap%.%w%w%w%w%w%w$") and not islink(s)
end
local function check_mode(t,mode)
  need(mode=="learning" or t.binding~=nil,"此备份只含学习记录，请选择对应模式")
  if mode=="local" then need(t.origin==identity(false) and t.platform==profile,"不是本机备份，请选跨设备迁移") end
  if mode=="learning" then
    local n=0;for k in pairs(t) do if L[k] then n=n+1 end end
    need(n>0,"没有可恢复的学习数据")
  end
end
local function restore(t,mode,secret)
  check_mode(t,mode)
  local m=paths();local staged={}
  need(capture("uci changes tvguard")=="","请先保存或撤销未提交的 TVGuard 配置")
  directory(D.."/config",true);directory(remote,true)
  need(not read(D.."/.portable-pending"),"上次恢复未收尾，请先执行恢复检查")
  for _,k in ipairs(learn) do staged[k]=t[k] end
  if mode~="learning" then
    staged["events.log"]=t["events.log"]
    if t.counters then
      local a=fields(t.counters,"|")
      local s=string.format("DATA_ROOT_MODE=persistent\nWATCH_SCOPE=child\nTODAY=%s\nUSED_S=%s\nWATCH_S=%s\nPREV_DATE=%s\nPREV_WATCH_S=%s\n",a[1],a[2],a[2],a[3],a[4])
      staged.state=s;staged.runtime=s
    end
    if secret then
      for _,k in ipairs({"agent-bridge.key","generation","sessions"}) do staged[k]=t[k] end
      -- Omitted in legacy backups: preserve any existing local remarks.
      -- An explicit empty map means no custom names for the imported IDs.
      if t["device-names"]~=nil then
        local names=name_records(t["device-names"])
        need(not islink(remote.."/revoked"),"拒绝撤销目录符号链接")
        for id in pairs(session_ids(t.sessions,t.generation:gsub("\n$",""))) do
          if not present(remote.."/revoked/"..id) then
            local key="name-"..id
            m[key]=name_path(key,true)
            staged[key]=names[id] or false
          end
        end
      end
    end
  end
  local old=read(D.."/.portable-last");if old then need(safe_snapshot(old),"旧快照标识异常") end
  local needbytes=65536
  for _,p in pairs(m) do local v=read(p);if v then needbytes=needbytes+#v+4096 end end
  for _,v in pairs(staged) do if v then needbytes=needbytes+#v+4096 end end
  local free=tonumber(capture("df -Pk "..q(D).." | awk 'END {print $4}'"))
  need(free and free*1024>=needbytes,"目标存储空间不足，无法安全创建快照")
  local s=snapshot(m);atomic(D.."/.portable-pending",s);cmd("sync");transaction={s,m}
  disarm()
  for k,v in pairs(staged) do if k~="generation" then atomic(m[k],v or nil) end end
  if staged.generation then atomic(m.generation,staged.generation) end
  if mode~="learning" then
    for k,v in pairs(t) do if P[k] or (secret and (k=="bark_server" or k=="bark_key" or k=="bark_key2")) then cmd("uci set "..q("tvguard.main."..k.."="..v)) end end
    if secret and (t.bark_key or t.bark_key2 or t.bark_server) then
      for _,k in ipairs({"bark_key","bark_key2","bark_server"}) do
        if not t[k] then cmd("uci set "..q("tvguard.main."..k.."=")) end
      end
    end
    -- Do not send notifications to an imported endpoint without a fresh owner opt-in.
    cmd("uci set tvguard.main.bark_enabled=0 && uci commit tvguard")
  end
  cmd(data.." backup-config");need(capture(fw.." inspect")=="allowed");cmd(audit.." >/dev/null");cmd("sync")
  atomic(D.."/.portable-last",s);assert(os.remove(D.."/.portable-pending"));cmd("sync");transaction=nil
  if old and old~=s then ok("rm -rf "..q(old)) end
end
-- Standard OpenWrt BusyBox does not enable the base64 applet. Keep chunks
-- bounded and use Lua 5.1 arithmetic; never pass user bytes through a shell.
local alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
local index={};for i=1,64 do index[alphabet:byte(i)]=i-1 end
local floor=math.floor
local function enc64(s)
  local out={}
  local function c(n) return alphabet:sub(n+1,n+1) end
  for i=1,#s,3 do local a,b,d=s:byte(i,i+2)
    out[#out+1]=c(floor(a/4))..c((a%4)*16+floor((b or 0)/16))..(b and c((b%16)*4+floor((d or 0)/64)) or "=")..(d and c(d%64) or "=")
  end
  return table.concat(out)
end
local function dec64(s)
  need(type(s)=="string" and #s>0 and #s<=CHUNK*4/3 and #s%4==0,"分块长度无效")
  local out={}
  for i=1,#s,4 do local x,y,z,w=s:byte(i,i+3);local a,b,c,d=index[x],index[y],index[z],index[w]
    need(a and b and (c or z==61) and (d or w==61),"分块含未知字符")
    if z==61 then need(w==61 and i+3==#s and b%16==0,"填充无效")
    elseif w==61 then need(i+3==#s and c%4==0,"填充无效") end
    out[#out+1]=string.char(a*4+floor(b/16))..(c and string.char((b%16)*16+floor(c/4)) or "")..(d and string.char((c%4)*64+d) or "")
  end
  return table.concat(out)
end
local function transfer()
  directory(run,true);cmd("chmod 700 "..q(run));tmp=capture("mktemp -d "..q(run.."/job.XXXXXX"))
end
local function ticket()
  local id=capture("/usr/libexec/tvguard-random-hex 16");need(hex(id,32));atomic(run.."/ticket",id);os.remove(run.."/review");return id
end
local function verifyid(id) need(hex(id,32) and read(run.."/ticket")==id,"文件已过期或已被另一操作替换") end
local function choose(mode,s)
  need(mode=="learning" or mode=="portable" or mode=="local","未知恢复模式");need(s=="plain" or s=="keys")
  return s=="keys" and mode~="learning"
end
local function summary(t)
  local n,l,keys=0,0,false
  for k,v in pairs(t) do if L[k] then n=n+1;if k=="learning-sessions.csv" then local discard;discard,l=v:gsub("\n","") end end;if S[k] then keys=true end end
  return string.format("来源：%s；学习文件：%d；历史学习会话：%d；含凭据：%s；原绑定 MAC：%s",t.platform,n,l,keys and "是" or "否",t.binding or "无")
end
-- The original inspect/apply CLI stays compatible. A scoped inspect additionally
-- binds the preview to the upload ticket, digest and exact selected scope.
local function review_scope(t,mode,secret)
  local n,l,p,b,a=0,0,0,0,0
  for k,v in pairs(t) do
    if L[k] then n=n+1;if k=="learning-sessions.csv" then local discard;discard,l=v:gsub("\n","") end end
    if P[k] then p=p+1 end
  end
  if t.bark_key and t.bark_key~="" then b=b+1 end
  if t.bark_key2 and t.bark_key2~="" then b=b+1 end
  if t.sessions then local discard;discard,a=t.sessions:gsub("\n","") end
  local names=0; if t["device-names"] then for _ in pairs(name_records(t["device-names"])) do names=names+1 end end
  local agent=t["agent-bridge.key"]~=nil
  local server=t.bark_server~=nil
  local full=t.binding~=nil
  local function yes(v) return v and "有" or "无" end
  local function counts(prefs,hist,events,bark,serverSet,paired,aliases,bridge)
    return string.format("时间与常规设置：%d 项，观看时长：%s，历史事件：%s，Bark 推送 ID：%d 个，Bark 服务器设置：%s，家长授权记录：%d 条，家长设备自定义名称：%d 个，电视配对密钥：%s",prefs,yes(hist),yes(events),bark,yes(serverSet),paired,aliases,yes(bridge))
  end
  local all=counts(p,t.counters~=nil,t["events.log"]~=nil,b,server,a,names,agent)
  local apply=counts(mode~="learning" and p or 0,mode~="learning" and t.counters~=nil,mode~="learning" and t["events.log"]~=nil,secret and b or 0,secret and server,secret and a or 0,secret and names or 0,secret and agent)
  local warning="none";local note=""
  if full and mode=="learning" then
    warning="learning";note="；注意：这是跨设备/本机完整范围备份，但你选择了仅学习记录。设置、观看历史、配对与通知均不导入。若要迁移它们，请切换恢复范围并重新检查。"
  elseif mode~="learning" and not secret and (b>0 or a>0 or agent or server) then
    warning="keys";note="；注意：本次不会导入备份中的配对及通知内容（包括 Bark 服务器设置）。如需恢复这些内容，请勾选配对与通知并重新检查。"
  end
  if t.sessions and t["device-names"]==nil then note=note.."；旧版备份未包含家长设备自定义名称，目标已有名称保持不变。" end
  return warning,string.format("来源：%s；文件中的学习记录：%d 个文件 / %d 条历史学习会话；文件中有完整迁移范围：%s；文件包含：%s；本次恢复（%s）：%d 个学习文件，%s；原绑定 MAC：%s%s",t.platform,n,l,yes(full),all,({learning="仅学习记录",portable="跨设备迁移",["local"]="本机恢复"})[mode],n,apply,t.binding or "无",note)
end
local function reviewed(id,hash,mode,keys)
  return table.concat({id,hash,mode,keys}," ")
end
local function main()
  local op=arg[1];need(op and #arg<=(op=="apply" and 6 or 5));root();transfer();lock()
  local payload=run.."/file"
  if op=="status" then print(profile.." · 持久存储就绪");return end
  if op=="recover" then local s=read(D.."/.portable-pending");if s then need(safe_snapshot(s));recover(s,paths(),true) end;return end
  if op=="undo" then local s=read(D.."/.portable-last");need(safe_snapshot(s),"无可用快照");valid_snapshot(s,paths());os.remove(run.."/review");atomic(D.."/.portable-pending",s);cmd("sync");recover(s,paths(),false);print("已恢复导入前快照，正式控制保持关闭");return end
  if op=="export" then
    local secret=choose(arg[2],arg[3]);local a=pack(collect(arg[2],secret));unpackblob(a)
    atomic(payload,a);print(ticket().." "..#a);return
  end
  if op=="begin" then atomic(payload,"");print(ticket());return end
  verifyid(arg[2])
  if op=="clear" then os.remove(payload);os.remove(run.."/ticket");os.remove(run.."/review");return end
  if op=="append" then
    local v=dec64(arg[4]);local n=tonumber(arg[3])
    need(regular(payload) and n and n>=0 and n+#v<=MAX,"文件过大或无效")
    local f=assert(io.open(payload,"r+b"));local size=assert(f:seek("end"))
    if n~=size then f:close();error("队列已改变",0) end
    os.remove(run.."/review");assert(f:write(v));assert(f:close());return
  end
  if op=="part" then
    local n=tonumber(arg[3]);need(n and n>=0 and n<=MAX and n%CHUNK==0)
    need(regular(payload));local f=assert(io.open(payload,"rb"));assert(f:seek("set",n))
    local v=f:read(CHUNK) or "";f:close();print(enc64(v));return
  end
  local t,hash=unpackblob(read(payload,MAX))
  if op=="inspect" then
    local target="；目标绑定："..get("mac").." / "..capture("/usr/libexec/tvguard-device current 2>/dev/null || :")
    os.remove(run.."/review")
    if #arg==2 then print(hash.." "..summary(t)..target);return end
    need(#arg==4,"检查范围无效")
    local secret=choose(arg[3],arg[4]);check_mode(t,arg[3])
    local warning,info=review_scope(t,arg[3],secret)
    atomic(run.."/review",reviewed(arg[2],hash,arg[3],arg[4]))
    print(hash.." "..warning.." "..info..target);return
  end
  need(op=="apply" and hex(arg[3],64) and arg[3]==hash,"预览已失效")
  local secret=choose(arg[4],arg[5])
  local review=read(run.."/review")
  if #arg==6 or review then
    need(review==reviewed(arg[2],hash,arg[4],arg[5]),"所选恢复范围已改变，请重新检查备份")
    local warning=review_scope(t,arg[4],secret)
    need(arg[6]==(warning=="none" and "normal" or "narrow"),"请确认本次恢复范围")
  end
  restore(t,arg[4],secret);os.remove(payload);os.remove(run.."/ticket");os.remove(run.."/review")
  print("已导入所选内容。正式控制及其启用许可已关闭；请核对目标电视绑定与播放计时。"..(arg[4]~="learning" and " Bark 日报保持关闭，核对后可手动开启。" or ""))
end
local success,err=pcall(main)
if not success and transaction then
  local b=pcall(recover,transaction[1],transaction[2],false)
  if b then ok("rm -rf "..q(transaction[1])) end
  err=b and "导入未完成，已回滚；正式控制保持关闭" or "回滚未完成，请保留数据快照并执行恢复检查"
end
if tmp then ok("rm -rf "..q(tmp)) end
if locked then pcall(unlock) end
if not success then io.stderr:write(tostring(err),"\n");os.exit(1) end

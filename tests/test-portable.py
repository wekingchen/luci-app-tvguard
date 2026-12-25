"""Fixture tests use two distinct, temporary roots. Never invoke a host router service."""
import base64, hashlib, json, os, pathlib, re, subprocess, tempfile
P=pathlib.Path
SRC=P("root/usr/share/tvguard/portable.lua").read_text()
LUA=os.environ.get("LUA","lua5.1")
class Fixture:
 def __init__(self,root,profile):
    self.r=root
    self.data=root/("etc/tvguard" if profile=="x86" else "mnt/mmcblk2p4/tvguard")
    self.data.mkdir(parents=True)
    for p in ("usr/libexec","var/run","etc/config","bin"): (root/p).mkdir(parents=True,exist_ok=True)
    if profile=="n1": (root/"etc/tvguard").symlink_to(self.data)
    def exe(name,body):
        p=root/name;p.write_text("#!/bin/sh\nset -eu\n"+body+"\n");p.chmod(0o755)
    exe("usr/libexec/tvguard-data",f"""case "$1" in persistent-root) echo '{self.data}';; status) echo 'persistent|{self.data}|mounted';; backup-config) if [ -e '{root}/fail-once' ]; then rm '{root}/fail-once';exit 1;fi; cp '{root}/etc/config/tvguard' '{self.data}/config/tvguard';; esac""")
    exe("usr/libexec/tvguard-fw",'[ "$1" != inspect ] || echo allowed')
    exe("usr/libexec/tvguard-isolation-audit","echo ok")
    exe("usr/libexec/tvguard-random-hex",'head -c 24 /dev/urandom | sha256sum | cut -c1-32')
    exe("bin/sync",":")
    self.config=root/"etc/config/tvguard"
    self.config.write_text("enforce=1\nallow_enforcement=1\nweekday_minutes=75\nmac=02:01:02:03:04:05\nbark_server=https://api.day.app\nbark_key=secret123456\n")
    exe("bin/uci",f'''f='{self.config}'
[ "$1" != "-q" ] || shift
case "$1" in
 changes|commit) :;;
 get) k="${{2#tvguard.main.}}"; sed -n "s/^$k=//p" "$f";;
 set) kv="${{2#tvguard.main.}}"; k="${{kv%%=*}}"; grep -v "^$k=" "$f" > "$f.tmp" || :; printf '%s\\n' "$kv" >> "$f.tmp"; mv "$f.tmp" "$f";;
 *) exit 2;;esac'''.replace('\\$','$'))
    t=SRC
    for pre in ("/usr/libexec/","/var/run/","/etc/tvguard","/mnt/mmcblk2p4/","/etc/config/"):
        t=t.replace(pre,str(root)+pre)
    self.script=root/"transfer.lua";self.script.write_text(t)
 def go(self,*args,good=True):
    p=subprocess.run([LUA,str(self.script),*map(str,args)],env=dict(os.environ,PATH=str(self.r/"bin")+":"+os.environ["PATH"]),text=True,capture_output=True,umask=0o077)
    assert (p.returncode==0)==good,(args,p.stdout,p.stderr);return p.stdout.strip()
 def admin(self,*args):
    remote=self.data/"remote" if self.data==self.r/"etc/tvguard" else self.data.parent/"tvguard-remote"
    profile="x86" if self.data==self.r/"etc/tvguard" else "n1"
    p=P("root/usr/libexec/tvguard-remote-admin") if profile=="x86" else P("profiles/n1/root/usr/libexec/tvguard-remote-admin")
    source=p.read_text()
    # CI copies the N1 shell script over root before these fixtures: choose
    # the actual root prefix by contents, not the staged layout.
    source=re.sub(r"^ROOT=.*$",f"ROOT='{remote}'",source,flags=re.M)
    source=re.sub(r"^require_storage\(\) \{.*?^\}",'require_storage() { mkdir -p "$ROOT"; }',source,flags=re.M|re.S)
    source=source.replace("ENABLED=/etc/tvguard/remote-enabled",f"ENABLED='{self.data}/remote-enabled'").replace("LAN_ENABLED=/etc/tvguard/remote-lan-enabled",f"LAN_ENABLED='{self.data}/remote-lan-enabled'")
    # Do not probe a host listener in an isolated fixture.
    source=source.replace("if command -v curl >/dev/null 2>&1; then","if false; then")
    p=self.r/"admin.sh";p.write_text(source)
    out=subprocess.run(["sh",str(p),*args],text=True,capture_output=True)
    assert out.returncode==0,(args,out.stdout,out.stderr)
    return out.stdout
 def upload(self,b):
    t=self.go("begin")
    for i in range(0,len(b),12288): self.go("append",t,i,base64.b64encode(b[i:i+12288]).decode())
    return t
 def download(self,mode,secret="plain"):
    t,n=self.go("export",mode,secret).split()
    return b''.join(base64.b64decode(self.go("part",t,i)) for i in range(0,int(n),12288))
def names_test():
 with tempfile.TemporaryDirectory() as s:
    n,x=Fixture(P(s)/"N","n1"),Fixture(P(s)/"X","x86")
    ids=[c*64 for c in "123456"]
    gen="c"*64
    labels=["爸爸的 iPhone 17","妈妈的手机 O'Neil"]
    def remote(f): return f.data/"remote" if f is x else f.data.parent/"tvguard-remote"
    def apply(f,blob,mode="portable",keys="keys",good=True):
        t=f.upload(blob)
        if not good: f.go("inspect",t,mode,keys,good=False);return
        preview=f.go("inspect",t,mode,keys)
        h,w,_=preview.split(" ",2)
        f.go("apply",t,h,mode,keys,"normal" if w=="none" else "narrow")
        return preview
    def edit(blob,field,value):
        body=blob[:-72]
        pattern=rb"(?m)^"+field+rb" (\d+)\n"
        m=re.search(pattern,body)
        assert m
        end=m.end()+int(m.group(1))+1
        replacement=b"" if value is None else field+b" "+str(len(value)).encode()+b"\n"+value+b"\n"
        body=body[:m.start()]+replacement+body[end:]
        return body+b"SHA256 "+hashlib.sha256(body).hexdigest().encode()+b"\n"
    for src,dst in [(n,x),(x,n)]:
        sr,dr=remote(src),remote(dst)
        for r in (sr,dr):
            (r/"device-names").mkdir(parents=True,exist_ok=True)
            (r/"revoked").mkdir(exist_ok=True)
            (r/"generation").write_text(gen+"\n")
            (r/"sessions").write_text("".join(f"{id}|{1 if i==3 else 0}|{gen}|42|Browser\n" for i,id in enumerate(ids[:5])))
            (r/"revoked"/ids[2]).write_text("revoked\n")
        (sr/"device-names"/ids[2]).write_text("revoked label\n")
        (sr/"device-names"/ids[3]).write_text("expired label\n")
        (sr/"device-names"/ids[5]).write_text("orphan label\n")
        for i,label in enumerate(labels):
            src.admin("rename-device",ids[i][:16],label)
        (sr/"device-names"/ids[4]).unlink(missing_ok=True)
        (src.data/"learning-last.txt").write_text("test\n")
        (dr/"device-names"/ids[0]).write_text("target-0\n")
        (dr/"device-names"/ids[1]).unlink(missing_ok=True)
        (dr/"device-names"/ids[4]).write_text("target unnamed\n")
        before={p.name:p.read_bytes() for p in (dr/"device-names").iterdir()}
        b=src.download("portable","keys")
        assert all(v.encode() in b for v in labels)
        assert all(v not in b for v in (b"revoked label",b"expired label",b"orphan label"))
        for mode in ("portable","learning"):
            assert b"device-names" not in src.download(mode,"plain")
        for mode in ("learning","portable"):
            preview=apply(dst,b,mode,"plain")
            assert "家长设备自定义名称：0 个" in preview and "家长设备自定义名称：2 个" in preview
            assert {p.name:p.read_bytes() for p in (dr/"device-names").iterdir()}==before
        # Intact old-format backup remains accepted and never clears names.
        legacy=edit(b,b"device-names",None)
        assert "旧版备份未包含家长设备自定义名称" in apply(dst,legacy)
        assert {p.name:p.read_bytes() for p in (dr/"device-names").iterdir()}==before
        # Invalid names, duplicate IDs, unknown IDs, path injection, and
        # incorrect generation cannot be made trusted merely by rehashing.
        for payload in [("f"*64+"|unknown\n"),(ids[0]+"|bad|split\n"),(ids[0]+'|bad"json\n'),(ids[0]+"|bad\\slash\n"),(ids[0]+"|bad\ttab\n"),(ids[0]+"|"+"a"*97+"\n"),(ids[0]+"|a\n"+ids[0]+"|b\n"),("../secret|bad\n")]:
            apply(dst,edit(b,b"device-names",payload.encode()),good=False)
        assert {p.name:p.read_bytes() for p in (dr/"device-names").iterdir()}==before
        # Symlink/hardlink destination must fail closed; no external overwrite.
        outside=dst.r/"outside";outside.write_text("untouched")
        target=dr/"device-names"/ids[0];target.unlink();target.symlink_to(outside)
        t=dst.upload(b);h=dst.go("inspect",t,"portable","keys").split()[0]
        dst.go("apply",t,h,"portable","keys","normal",good=False)
        assert outside.read_text()=="untouched"
        target.unlink();os.link(outside,target)
        t=dst.upload(b);h=dst.go("inspect",t,"portable","keys").split()[0]
        dst.go("apply",t,h,"portable","keys","normal",good=False)
        assert outside.read_text()=="untouched"
        target.unlink();target.write_bytes(before[ids[0]])
        # Inject failure AFTER writes; both new and overwritten alias files
        # and a cleared target alias are restored atomically.
        (dst.r/"fail-once").touch()
        t=dst.upload(b);h=dst.go("inspect",t,"portable","keys").split()[0]
        dst.go("apply",t,h,"portable","keys","normal",good=False)
        assert {p.name:p.read_bytes() for p in (dr/"device-names").iterdir()}==before
        preview=apply(dst,b)
        assert preview.count("家长设备自定义名称：2 个")==2
        assert all(label not in preview for label in labels)
        actual=json.loads(dst.admin("status"))["devices"]
        assert {d["id"]:d["label"] for d in actual}=={ids[0][:16]:labels[0],ids[1][:16]:labels[1],ids[4][:16]:""}
        assert not (dr/"device-names"/ids[4]).exists()
        assert all((dr/"device-names"/id).stat().st_mode & 0o077==0 for id in ids[:2])
        dst.go("undo")
        assert {p.name:p.read_bytes() for p in (dr/"device-names").iterdir()}==before
        # Power-loss journal replay restores names as well as sessions.
        apply(dst,b)
        (dst.data/".portable-pending").write_text((dst.data/".portable-last").read_text())
        dst.go("recover")
        assert {p.name:p.read_bytes() for p in (dr/"device-names").iterdir()}==before
        # Same-device restore must also use the same name mapping.
        local=src.download("local","keys")
        src.admin("rename-device",ids[0][:16],"renamed after backup")
        apply(src,local,"local")
        assert json.loads(src.admin("status"))["devices"][0]["label"]==labels[0]
    print("PASS device names: actual rename/status, N1 ↔ x86, local, opt-in, old files, rejected tampering, rollback and recovery")
def main():
 with tempfile.TemporaryDirectory() as s:
    n,x=Fixture(P(s)/"N","n1"),Fixture(P(s)/"X","x86")
    # The codec must work without a base64 binary on stock OpenWrt.
    assert "base64 -d " not in SRC and 'capture("base64 ' not in SRC
    import random
    rng=random.Random(17)
    for length in (1,2,3,127,12287,12288,12289,24579):
        raw=bytes(rng.randrange(256) for _ in range(length));token=n.upload(raw)
        result=b"".join(base64.b64decode(n.go("part",token,i),validate=True) for i in range(0,length,12288))
        assert result==raw
    token=n.go("begin")
    for invalid in ("=AAA","YW=J","aa==","aa=a","AAAA====","A","AAA!"):
        n.go("append",token,0,invalid,good=False)
    assert n.go("part",token,0)==""
    csv=b"1720000000,1720000000-1,playing,com.test.app,176,13,163,4096\n"
    for src,dst in [(n,x),(x,n)]:
        (src.data/"calibration-v3.csv").write_bytes(csv)
        (src.data/"learning-last.txt").write_text("中文，正常播放\n")
        (src.data/"state").write_text("TODAY=2026-12-23\nUSED_S=290\nWATCH_SCOPE=child\nPREV_DATE=none\nPREV_WATCH_S=0\nEXTRA=not-portable\n")
        (src.data/"agent-bridge.key").write_text("a"*32+"\n")
        b=src.download("portable")
        assert b"secret123456" not in b and b"agent-bridge.key" not in b and b"EXTRA=" not in b
        t=dst.upload(b); summary=dst.go("inspect",t); h=summary.split()[0]
        old=dst.data/"learning-last.txt";old.write_text("before\n")
        dst.go("apply",t,h,"local","plain",good=False)
        assert old.read_text()=="before\n"
        dst.go("apply",t,h,"portable","plain")
        assert old.read_text()=="中文，正常播放\n" and (dst.data/"calibration-v3.csv").read_bytes()==csv
        assert "USED_S=290\n" in (dst.data/"state").read_text() and "EXTRA" not in (dst.data/"state").read_text()
        for key in ("enforce","allow_enforcement"): assert key+"=0\n" in dst.config.read_text()
        dst.go("undo");assert old.read_text()=="before\n"
        # Damaged trailer, stale preview, safe parsing failures do not touch live data.
        t=dst.upload(b[:-20]);dst.go("inspect",t,good=False);assert old.read_text()=="before\n"
        t=dst.upload(b);dst.go("apply",t,"0"*64,"portable","keys",good=False)
        # A target write failure after changing files must restore the previous bytes.
        (dst.r/"fail-once").touch()
        dst.go("apply",t,hashlib.sha256(b[:-72]).hexdigest(),"portable","plain",good=False)
        assert not (dst.r/"fail-once").exists() and old.read_text()=="before\n"
        assert not (dst.data/".portable-pending").exists()
        # Simulated reboot after a durable journal was written: restore before startup.
        last=(dst.data/".portable-last").read_text()
        (dst.data/".portable-pending").write_text(last)
        old.write_text("incomplete\n")
        dst.go("recover")
        assert old.read_text()=="before\n" and not (dst.data/".portable-pending").exists()
        # Explicit authorization on both sides; a plain import preserves the target's key.
        rr=(src.data/"remote") if src is x else (src.data.parent/"tvguard-remote")
        rr.mkdir(exist_ok=True); (rr/"revoked").mkdir(exist_ok=True)
        gen="c"*64
        (rr/"generation").write_text(gen+"\n")
        (rr/"revoked"/("2"*64)).write_text("revoked\n")
        (rr/"sessions").write_text("1"*64+"|0|"+gen+"|42|Browser\n"+"2"*64+"|0|"+gen+"|42|Browser\n"+"3"*64+"|1|"+gen+"|42|Browser\n")
        b=src.download("portable","keys")
        assert b"secret123456" in b and b"1"*64 in b and b"2"*64 not in b and b"3"*64 not in b
        (dst.data/"agent-bridge.key").write_text("b"*32+"\n")
        # Agent protocol uses exactly 32 lowercase hex digits. An old exporter
        # could accept a 64-digit key; an intact legacy file with that field
        # must not overwrite a working target. Parent generations remain 64.
        key=src.data/"agent-bridge.key"
        key.write_text("a"*64+"\n")
        src.go("export","portable","keys",good=False)
        key.write_text("a"*32+"\n")
        body=b[:-72]
        field=b"agent-bridge.key 33\n"+b"a"*32+b"\n\n"
        assert body.count(field)==1
        body=body.replace(field,b"agent-bridge.key 65\n"+b"a"*64+b"\n\n")
        legacy_hash=hashlib.sha256(body).hexdigest()
        legacy=dst.upload(body+b"SHA256 "+legacy_hash.encode()+b"\n")
        dst.go("inspect",legacy,"portable","keys",good=False)
        dst.go("apply",legacy,legacy_hash,"portable","keys","normal",good=False)
        assert (dst.data/"agent-bridge.key").read_text()=="b"*32+"\n"
        t=dst.upload(b);h=dst.go("inspect",t).split()[0];dst.go("apply",t,h,"learning","plain")
        assert (dst.data/"agent-bridge.key").read_text().strip()=="b"*32
        t=dst.upload(b);h=dst.go("inspect",t).split()[0];dst.go("apply",t,h,"portable","keys")
        assert (dst.data/"agent-bridge.key").read_text().strip()=="a"*32

    # Real scope regression: distinct source and target settings and valid,
    # revoked and expired authorization records, both migration directions.
    for src,dst in [(n,x),(x,n)]:
        src.config.write_text("enforce=1\nallow_enforcement=1\nweekday_minutes=91\nmac=02:01:02:03:04:05\nbark_enabled=1\nbark_server=https://api.day.app\nbark_key=sourceKey123\nbark_key2=sourceOther456\n")
        dst.config.write_text("enforce=1\nallow_enforcement=1\nweekday_minutes=45\nmac=02:11:12:13:14:15\nbark_enabled=1\nbark_key=targetKey123\n")
        rr=(src.data/"remote") if src is x else (src.data.parent/"tvguard-remote")
        rr.mkdir(exist_ok=True);(rr/"revoked").mkdir(exist_ok=True)
        gen="c"*64
        (rr/"generation").write_text(gen+"\n")
        (rr/"revoked"/("2"*64)).write_text("revoked\n")
        (rr/"sessions").write_text("1"*64+"|0|"+gen+"|42|Browser\n"+"2"*64+"|0|"+gen+"|42|Browser\n"+"3"*64+"|1|"+gen+"|42|Browser\n")
        # A genuine learning pack needs no narrowing confirmation.
        learning=src.download("learning")
        t=dst.upload(learning);summary=dst.go("inspect",t,"learning","plain");h=summary.split()[0]
        assert summary.split()[1]=="none"
        dst.go("inspect",t,"portable","keys",good=False)
        before=dst.config.read_bytes()
        dst.go("apply",t,h,"learning","plain","normal",good=False);assert dst.config.read_bytes()==before
        t=dst.upload(learning);h=dst.go("inspect",t,"learning","plain").split()[0]
        dst.go("apply",t,h,"learning","plain","normal")
        assert "weekday_minutes=45\n" in dst.config.read_text()
        b=src.download("portable","keys")
        t=dst.upload(b);before=dst.config.read_bytes()
        preview=dst.go("inspect",t,"learning","plain");h,warning,_=preview.split(" ",2)
        assert warning=="learning" and "文件包含：时间与常规设置：1 项" in preview
        assert "Bark 推送 ID：2 个" in preview and "家长授权记录：1 条" in preview
        assert "本次恢复（仅学习记录）：" in preview
        assert "Bark 推送 ID：0 个" in preview and "家长授权记录：0 条" in preview
        for private in ("sourceKey123","sourceOther456","targetKey123","1"*64,gen):
            assert private not in preview
        assert dst.config.read_bytes()==before
        # A different mode/credential selection, missing confirmation, or
        # wrong confirmation cannot write data, even with the correct digest.
        for mode,keys,flag in [("learning","plain","normal"),("portable","plain","narrow"),("portable","keys","normal"),("learning","keys","narrow")]:
            dst.go("apply",t,h,mode,keys,flag,good=False)
            assert dst.config.read_bytes()==before
        dst.go("apply",t,h,"learning","plain",good=False)
        dst.go("apply",t,h,"learning","plain","narrow")
        assert "weekday_minutes=45\n" in dst.config.read_text() and "bark_key=targetKey123\n" in dst.config.read_text()
        # Reject stale tickets even when the re-upload has the same digest.
        t=dst.upload(b);h=dst.go("inspect",t,"portable","keys").split()[0]
        other=dst.upload(b)
        dst.go("apply",t,h,"portable","keys","normal",good=False)
        dst.go("apply",other,h,"portable","keys","normal",good=False)
        summary=dst.go("inspect",other,"portable","plain")
        assert summary.split()[1]=="keys" and "Bark 推送 ID：0 个" in summary
        dst.go("apply",other,h,"portable","plain","normal",good=False)
        dst.go("apply",other,h,"portable","plain","narrow")
        assert "weekday_minutes=91\n" in dst.config.read_text() and "bark_key=targetKey123\n" in dst.config.read_text()
        other=dst.upload(b);h=dst.go("inspect",other,"portable","plain").split()[0]
        # Reinspect exact same upload with expanded authorization, invalidating
        # the earlier preview receipt.
        summary=dst.go("inspect",other,"portable","keys")
        assert summary.split()[1]=="none"
        assert summary.count("Bark 推送 ID：2 个")==2
        assert summary.count("家长授权记录：1 条")==2
        dst.go("apply",other,h,"portable","plain","narrow",good=False)
        dst.go("apply",other,h,"portable","keys","normal")
        config=dst.config.read_text()
        assert all(key in config for key in ("weekday_minutes=91\n","bark_key=sourceKey123\n","bark_key2=sourceOther456\n","bark_enabled=0\n","mac=02:11:12:13:14:15\n"))
        target=(dst.data/"remote") if dst is x else (dst.data.parent/"tvguard-remote")
        assert (target/"sessions").read_text()=="1"*64+"|0|"+gen+"|42|Browser\n"
        # Deliberately importing settings without credentials preserves the
        # target key; a plain file has nothing extra to omit.
        b=src.download("portable")
        t=dst.upload(b);summary=dst.go("inspect",t,"portable","plain")
        assert summary.split()[1]=="none"
        dst.go("apply",t,summary.split()[0],"portable","plain","normal")
        assert "bark_key=sourceKey123\n" in dst.config.read_text()
    print("PASS scoped preview: learning and complete backups, counts, explicit skip, stale/switch rejection, settings and credentials across both profiles")
    print("PASS N1 → x86 → N1 through export, chunked transfer, preview, restore, disarm, rollback, keys opt-in")
if __name__=="__main__":
    main()
    names_test()

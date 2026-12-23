"""Fixture tests use two distinct, temporary roots. Never invoke a host router service."""
import base64, hashlib, os, pathlib, subprocess, tempfile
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
    p=subprocess.run([LUA,str(self.script),*map(str,args)],env=dict(os.environ,PATH=str(self.r/"bin")+":"+os.environ["PATH"]),text=True,capture_output=True)
    assert (p.returncode==0)==good,(args,p.stdout,p.stderr);return p.stdout.strip()
 def upload(self,b):
    t=self.go("begin")
    for i in range(0,len(b),12288): self.go("append",t,i,base64.b64encode(b[i:i+12288]).decode())
    return t
 def download(self,mode,secret="plain"):
    t,n=self.go("export",mode,secret).split()
    return b''.join(base64.b64decode(self.go("part",t,i)) for i in range(0,int(n),12288))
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
        t=dst.upload(b);h=dst.go("inspect",t).split()[0];dst.go("apply",t,h,"learning","plain")
        assert (dst.data/"agent-bridge.key").read_text().strip()=="b"*32
        t=dst.upload(b);h=dst.go("inspect",t).split()[0];dst.go("apply",t,h,"portable","keys")
        assert (dst.data/"agent-bridge.key").read_text().strip()=="a"*32
    print("PASS N1 → x86 → N1 through export, chunked transfer, preview, restore, disarm, rollback, keys opt-in")
if __name__=="__main__":main()

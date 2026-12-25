#!/usr/bin/env python3
"""Offline fixtures: UI gates, both storage layouts, no secret in RPC output."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
READ="tvguard-agent-pair-status"; WRITE="tvguard-agent-pair-manage"
all_acl=json.loads((ROOT/"root/usr/share/rpcd/acl.d/luci-app-tvguard.json").read_text())
acl=all_acl["luci-app-tvguard"]
assert acl["read"]["file"].get("/usr/libexec/"+READ)==["exec"]
assert "/usr/libexec/"+WRITE not in acl["read"]["file"]
assert "/usr/libexec/"+WRITE not in acl["write"]["file"]
assert all_acl["luci-app-tvguard-agent-pairing"]["write"]=={"file":{"/usr/libexec/"+WRITE:["exec"]}}
assert all("/agent-bridge.key" not in path and not path.endswith("bridge-pair") and not path.endswith("bridge-report") for scope in ("read","write") for path in acl[scope]["file"])
for profile in ("n1","x86"):
    with tempfile.TemporaryDirectory() as tmp:
        t=Path(tmp); env={**os.environ,"PERSIST":"","CURRENT":"10.0.0.76","HEALTH":"1","STORAGE":"1","AUTH":"1","NEIGH":"1"}
        (t/"tmp").mkdir(); (t/"lock").mkdir()
        def put(p, s):
            p=t/p; p.write_text(s); p.chmod(0o755); return p
        etc=t/"data"; target=t/"xfs" if profile=="n1" else etc
        target.mkdir(); env["PERSIST"]=str(target)
        if profile=="n1": etc.symlink_to(target,target_is_directory=True)
        key=etc/"agent-bridge.key"; key.write_text("7"*32+"\n")
        def mapped(s):
            for a,b in (("PATH=/usr/sbin:/usr/bin:/sbin:/bin","PATH="+str(t)+":/usr/bin:/bin"),
                        ("/usr/libexec/",str(t)+"/"),("/etc/init.d/uhttpd",str(t/"web")),
                        ("/www/cgi-bin/tvguard-agent",str(t/"cgi")),("/var/run/tvguard-agent-bridge",str(t/"tmp")),
                        ("/var/lock/",str(t/"lock")+"/"),("/etc/tvguard",str(etc))):
                s=s.replace(a,b)
            return s
        for n in (READ,WRITE):
            put(n,mapped((ROOT/"root/usr/libexec"/n).read_text()))
        pair="tvguard-agent-bridge-pair"
        put(pair,mapped((ROOT/"bridge/root/usr/libexec"/pair).read_text()))
        put("web",'#!/bin/sh\n[ "$1" = running ] && [ "$HEALTH" = 1 ]\n')
        put("cgi",'#!/bin/sh\nexit 0\n')
        put("uci",'#!/bin/sh\ncase "$3" in tvguard.main.interface) echo br-lan;; *) exit 1;; esac\n')
        put("tvguard-data",'#!/bin/sh\nif [ "$STORAGE" = 1 ]; then echo "persistent|$PERSIST|mounted"; else echo "volatile|/tmp|unavailable"; fi\n')
        put("tvguard-device",'#!/bin/sh\ncase "$1" in current) [ -n "$CURRENT" ] && echo "$CURRENT";; check) [ "$2:$3:$4" = "br-lan:ip:10.0.0.76" ];; authorize) [ "$AUTH" = 1 ] && [ "$2" = 10.0.0.76 ];; *) exit 2;; esac\n')
        put("ip",'#!/bin/sh\n[ "$NEIGH" != 1 ] || echo "10.0.0.76 lladdr 06:11:22:33:44:55 REACHABLE"\n')
        def run(n,*args,ok=True):
            a=subprocess.run([str(t/n),*args],capture_output=True,text=True,env=env)
            assert (a.returncode==0)==ok,(n,args,a.returncode,a.stdout,a.stderr)
            assert "7"*32 not in a.stdout+a.stderr
            return a.stdout.strip()
        assert run(READ)=="0 ready 10.0.0.76"
        for k,v,reason in (("HEALTH","0","service"),("STORAGE","0","storage"),("CURRENT","","binding"),("AUTH","0","binding"),("NEIGH","0","binding")):
            old=env[k];env[k]=v
            assert run(READ)=="0 "+reason+" -"
            run(WRITE,"open",ok=False);assert not (t/"tmp/pair-window").exists();env[k]=old
        key.write_text("bad\n");assert run(READ)=="0 key -";run(WRITE,"open",ok=False);key.write_text("7"*32+"\n")
        run(READ,"open",ok=False);run(WRITE,"open","extra",ok=False);run(WRITE,"status",ok=False)
        assert re.fullmatch(r'1(?:19|20) ready 10[.]0[.]0[.]76',run(WRITE,"open"))
        window=t/"tmp/pair-window"; expiry=int(window.read_text());window.write_text(str(expiry-45)+"\n")
        run(WRITE,"open");assert int(window.read_text())==expiry-45
        env["NEIGH"]="0";run(WRITE,"close");assert not window.exists();env["NEIGH"]="1"
        window.write_text("1\n");assert run(READ)=="0 ready 10.0.0.76"
        run(WRITE,"open");assert int(window.read_text())>1
        run(WRITE,"close");assert key.read_text()=="7"*32+"\n"
        print("PASS: "+profile+" LAN binding / storage / key / service / one-use window controls & scoped ACL")

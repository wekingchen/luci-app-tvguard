#!/usr/bin/env python3
"""Exercise the real x86 nft adapter's initial-create race without host nft/UCI."""
import os
import subprocess
import tempfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "root/usr/libexec/tvguard-fw-nft"
SCHEMA = """table ip tvguard_x86 {
chain tvg_gate {
return
}
chain tvg_count {
counter comment "TVG_COUNT"
ip protocol tcp counter comment "TVG_TCP"
ip protocol udp counter comment "TVG_UDP"
jump tvg_gate
}
chain tvg_pre {
type filter hook prerouting priority -301; policy accept;
iifname "br-lan" ip saddr 192.168.101.76 jump tvg_count
}
chain tvg_rx_lan {
type filter hook prerouting priority -301; policy accept;
}
chain tvg_rx_local {
type filter hook output priority -301; policy accept;
}
}
"""
NFT = r'''#!/usr/bin/env python3
import os, sys
from pathlib import Path
root=Path(os.environ["NFT_TEST_ROOT"])
args=sys.argv[1:]
table=root/"table"
case=os.environ["NFT_SCENARIO"]
schema=(root/"schema").read_text()
if args==["list","ruleset"]:
    pass
elif args==["list","tables"]:
    if table.exists(): print("table ip tvguard_x86")
elif args==["-s","-y","list","table","ip","tvguard_x86"]:
    if not table.exists(): sys.exit(1)
    sys.stdout.write(table.read_text())
elif args==["-f","-"]:
    batch=sys.stdin.read()
    with (root/"writes").open("a") as log: log.write("BEGIN\n"+batch)
    # This is the moment another sync atomically commits its table between
    # our read_owned() and the losing create. The mock never touches real nft.
    if case=="normal":
        table.write_text(schema)
    else:
        contender={
            "equivalent":schema, "drop-equivalent":schema.replace("return\n","drop\n",1),
            "wrong-gate":schema.replace("return\n","drop\n",1),
            "wrong-scope":schema.replace("192.168.101.76","192.168.101.77"),
            "wrong-reply":schema.replace('chain tvg_rx_lan {\ntype filter hook prerouting priority -301; policy accept;','chain tvg_rx_lan {\ntype filter hook prerouting priority -301; policy accept;\niifname "br-lan" ip daddr 192.168.101.76 counter comment "TVG_RX_LAN"').replace('chain tvg_rx_local {\ntype filter hook output priority -301; policy accept;','chain tvg_rx_local {\ntype filter hook output priority -301; policy accept;\noifname "br-lan" ip daddr 192.168.101.76 counter comment "TVG_RX_LOCAL"'),
            "foreign":"table ip tvguard_x86 {\nchain unrelated { drop }\n}\n",
            "non-exist-error":schema,
            "existing-rebuild":schema,
        }.get(case)
        if contender is not None: table.write_text(contender)
        sys.stderr.write("create table ip tvguard_x86: " + ("Permission denied" if case=="non-exist-error" else "File exists") + "\n")
        sys.exit(1)
else:
    raise AssertionError(args)
'''
UCI = r'''#!/bin/sh
case "$*" in
    '-q get tvguard.main.ip') echo 192.168.101.76 ;;
    '-q get tvguard.main.interface') echo br-lan ;;
    '-q get tvguard.main.mac') exit 1 ;;
    '-q get tvguard.main.enforce'|'-q get tvguard.main.allow_enforcement') echo "${NFT_TEST_ARMED:-0}" ;;
    *) echo 0 ;;
esac
'''
def test(case, expected, armed=False, initial="", want_gate=None):
    with tempfile.TemporaryDirectory(prefix="tvg-nft-race-") as tmp:
        root=Path(tmp)
        bin=root/"bin";bin.mkdir()
        for name,contents in [("nft",NFT),("uci",UCI)]:
            command=bin/name;command.write_text(contents);command.chmod(0o755)
        (root/"schema").write_text(SCHEMA)
        if initial: (root/"table").write_text(initial)
        code=SOURCE.read_text().replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin",f"PATH={bin}:/usr/bin:/bin")
        script=root/"adapter";script.write_text(code)
        cmd=["gate",str(want_gate)] if want_gate is not None else ["sync"]
        env=dict(os.environ,NFT_TEST_ROOT=tmp,NFT_SCENARIO=case,NFT_TEST_ARMED=str(int(armed)))
        result=subprocess.run(["/bin/sh",str(script),*cmd],env=env,text=True,capture_output=True,timeout=8)
        assert (result.returncode==0)==expected,(case,result)
        writes=(root/"writes").read_text() if (root/"writes").exists() else ""
        return result,writes
for case,gate,armed in [("normal",None,False),("equivalent",None,False),("drop-equivalent",1,True)]:
    r,w=test(case,True,armed=armed,want_gate=gate)
    assert "File exists" not in r.stderr and w.count("BEGIN")==1 and "delete table" not in w,case
for case in ("foreign","wrong-gate","wrong-scope","wrong-reply","non-exist-error","absent"):
    r,w=test(case,False)
    assert "nft isolated table initialization failed" in r.stderr and w.count("BEGIN")==1 and "delete table" not in w,case
r,w=test("foreign",False,initial="table ip tvguard_x86 {\nchain unrelated { drop }\n}\n")
assert "foreign/incomplete" in r.stderr and not w
r,w=test("equivalent",False,want_gate=1)
assert "enforcement not armed" in r.stderr and not w
r,w=test("existing-rebuild",False,initial=SCHEMA.replace("192.168.101.76","192.168.101.77"))
assert "nft isolated table initialization failed" in r.stderr and w.count("BEGIN")==1
print("PASS x86 nft initial-create race: equivalent owner only, wrong scope/gate/reply, foreign, absent, permission error, unarmed and existing rebuild rejected")

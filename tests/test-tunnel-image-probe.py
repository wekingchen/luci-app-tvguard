#!/usr/bin/env python3
"""Run both production tunnel start paths with a fake Docker CLI, no real token."""
import os
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FAKE = r'''#!/usr/bin/env python3
import os,sys
from pathlib import Path
args=sys.argv[1:]
scenario=os.environ["TVG_CASE"]
with Path(os.environ["TVG_CALLS"]).open("a") as f: f.write(" ".join(args)+"\n")
if args==["info"]:
    pass
elif args[:2]==["container","inspect"]:
    sys.exit(1)
elif args[:2]==["image","inspect"]:
    sys.exit(1 if scenario=="missing" else 0)
elif args==["run","--rm","--network","none","cloudflare/cloudflared:latest","--version"]:
    if scenario=="overlay":
        print('docker: failed to mount /tmp/containerd-mount: fstype: overlay, private_marker_SECRET_123',file=sys.stderr)
        sys.exit(125)
    if scenario=="upperdir":
        print('overlay: filesystem not supported as upperdir private_marker_SECRET_123',file=sys.stderr)
        sys.exit(125)
    if scenario=="generic":
        print("docker: permission denied private_marker_SECRET_123",file=sys.stderr)
        # A version-looking line must never override Docker's failure.
        print("cloudflared version 2026.10.1")
        sys.exit(125)
    if scenario=="malformed":
        print("private_marker_SECRET_123 docker version 2026.1.2")
    elif scenario=="too-old":
        print("cloudflared version 2025.3.9")
    elif scenario=="stderr-version":
        print("cloudflared version 2025.4.0 (built 2025-04-01)",file=sys.stderr)
    else:
        print("cloudflared version 2026.10.7 (built 2026-10-30)")
elif args[:2]==["run","-d"]:
    assert "--token-file" in args and "--protocol" in args and "http2" in args
else:
    raise AssertionError(args)
'''
def run(source, scenario, succeeds, message):
    with tempfile.TemporaryDirectory(prefix="tvg-tunnel-probe-") as tmp:
        d=Path(tmp);bin=d/"bin";bin.mkdir()
        fake=bin/"docker";fake.write_text(FAKE);fake.chmod(0o755)
        data=d/"data";data.mkdir();token=data/"token";token.write_text("a"*128)
        text=source.read_text().replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin",f"PATH={bin}:/usr/bin:/bin")
        text,n=re.subn(r"^DATA=.*$",f"DATA={data}",text,flags=re.M);assert n==1
        text,n=re.subn(r"storage_ready\(\) \{\n.*?\n\}","storage_ready() { return 0; }",text,count=1,flags=re.S);assert n==1
        script=d/"controller";script.write_text(text)
        calls=d/"calls"
        result=subprocess.run(["/bin/sh",str(script),"start"],text=True,capture_output=True,
            env=dict(os.environ,TVG_CASE=scenario,TVG_CALLS=str(calls)),timeout=10)
        assert (result.returncode==0)==succeeds,(source,scenario,result)
        assert message in result.stdout+result.stderr,(source,scenario,result)
        assert "private_marker_SECRET_123" not in result.stdout+result.stderr
        assert "a"*128 not in result.stdout+result.stderr
        assert token.read_text()=="a"*128
        commands=calls.read_text().splitlines()
        assert any(x.startswith("run -d ") for x in commands)==succeeds
        for x in commands:
            assert not x.startswith(("stop ","rm ","rename ","pull "))
            assert "a"*128 not in x
        if scenario=="missing": assert not any(x.startswith("run ") for x in commands)
        else: assert "run --rm --network none cloudflare/cloudflared:latest --version" in commands

for p in ("root/usr/libexec/tvguard-tunnel","profiles/n1/root/usr/libexec/tvguard-tunnel"):
    for scenario,success,expected in (
        ("overlay",False,"Docker 无法挂载镜像文件系统（OverlayFS）"),
        ("upperdir",False,"Docker 无法挂载镜像文件系统（OverlayFS）"),
        ("generic",False,"Docker 无法启动 cloudflared 版本探测容器"),
        ("malformed",False,"输出格式无法识别"),
        ("too-old",False,"cloudflared 低于 2025.4.0"),
        ("missing",False,"本机没有 cloudflare/cloudflared:latest"),
        ("stderr-version",True,"已创建并启动"),
        ("normal",True,"已创建并启动"),
    ):
        run(ROOT/p,scenario,success,expected)
    print("PASS",p,": overlay/generic failed start, malformed/old/missing image, supported stderr/stdout, no raw or token leakage")

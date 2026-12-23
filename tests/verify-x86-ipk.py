#!/usr/bin/env python3
"""Check the real x86 candidate IPK, not just its source tree."""
from pathlib import Path
import io
import sys
import tarfile
import subprocess
import tempfile

pkg = Path(sys.argv[1])
assert pkg.name == "luci-app-tvguard_0.1.18-1_x86_64.ipk"
with tarfile.open(pkg, "r:gz") as outer:
    ctrl = tarfile.open(fileobj=io.BytesIO(outer.extractfile("./control.tar.gz").read()), mode="r:gz")
    data = tarfile.open(fileobj=io.BytesIO(outer.extractfile("./data.tar.gz").read()), mode="r:gz")
    metadata = ctrl.extractfile("./control").read().decode()
    assert "Package: luci-app-tvguard\n" in metadata
    assert "Version: 0.1.18-1\n" in metadata
    assert "Architecture: x86_64\n" in metadata
    assert "Conflicts: tvguard-agent-bridge\n" in metadata
    for name in ("preinst", "postinst", "prerm"):
        assert ctrl.getmember("./" + name).mode & 0o111
        subprocess.run(["dash", "-n"], input=ctrl.extractfile("./" + name).read(), check=True)
    for name in ("tvguard-x86-storage", "tvguard-x86-backend", "tvguard-x86-bind",
                 "tvguard-device", "tvguard-fw", "tvguard-fw-nft", "tvguard-fw-legacy",
                 "tvguard-isolation-audit", "tvguard-compat-check", "tvguard-data"):
        m = data.getmember("./usr/libexec/" + name)
        assert m.mode & 0o111, name
        subprocess.run(["dash", "-n"], input=data.extractfile(m).read(), check=True)
    assert data.extractfile("./usr/share/tvguard/build-id").read().strip() == b"v0.1.18-r1-x86-64-candidate"
    assert b"/etc/tvguard/" in data.extractfile("./lib/upgrade/keep.d/tvguard").read()
    for path in ("./usr/libexec/tvguard-data", "./usr/libexec/tvguard-remote-admin",
                 "./usr/libexec/tvguard-remote-watchdog", "./usr/libexec/tvguard-tunnel",
                 "./usr/share/tvguard-remote/www/cgi-bin/tvg"):
        assert b"/mnt/mmcblk2p4" not in data.extractfile(path).read(), path
    assert not any(m.name.endswith("agent-bridge.key") for m in data.getmembers())
    assert b"option enforce '0'" in data.extractfile("./etc/config/tvguard").read()
    assert b"option allow_enforcement '0'" in data.extractfile("./etc/config/tvguard").read()
    assert data.getmember("./www/cgi-bin/tvguard-agent").mode & 0o111
    for m in data.getmembers():
        assert not m.name.startswith("/") and ".." not in Path(m.name).parts
        assert m.uid == 0 and m.gid == 0
print(f"PASS: x86_64 v0.1.18-r1 package architecture, executables, persistent keep rules, Agent and default observer mode ({pkg.stat().st_size} bytes)")

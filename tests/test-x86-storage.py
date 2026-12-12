#!/usr/bin/env python3
"""Exercise the x86 durable-storage guard and core storage in a temp tree."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

def check(test, message):
    if not test:
        raise AssertionError(message)

with tempfile.TemporaryDirectory(prefix="tvguard-x86-storage-") as t:
    root = Path(t)
    etc = root / "etc"
    etc.mkdir()
    mounts = root / "mounts"
    helper = root / "storage"
    content = (ROOT / "root/usr/libexec/tvguard-x86-storage").read_text()
    content = content.replace("/proc/mounts", str(mounts))
    # Replace absolute etc paths together, without touching real /etc.
    content = content.replace("/etc/tvguard", str(etc / "tvguard"))
    content = content.replace("[ -d /etc ]", f'[ -d "{etc}" ]')
    content = content.replace("[ -w /etc ]", f'[ -w "{etc}" ]')
    helper.write_text(content)
    helper.chmod(0o755)
    def run():
        return subprocess.run(["dash", str(helper)], capture_output=True).returncode

    mounts.write_text("/dev/sda2 / ext4 rw,relatime 0 0\n")
    check(run() == 0, "direct ext4 root rejected")
    mounts.write_text("/dev/sda2 /overlay ext4 rw,relatime 0 0\n"
                      "overlayfs:/overlay / overlay rw,relatime 0 0\n")
    check(run() == 0, "persistent ext4 overlay rejected")
    mounts.write_text("tmpfs /overlay tmpfs rw 0 0\n"
                      "overlayfs:/overlay / overlay rw 0 0\n")
    check(run() != 0, "RAM-only overlay accepted")
    mounts.write_text("/dev/sda2 / ext4 ro,relatime 0 0\n")
    check(run() != 0, "read-only root accepted")
    mounts.write_text("/dev/sda2 / ext4 rw 0 0\n")
    persistent = etc / "tvguard"
    persistent.symlink_to(root / "foreign")
    check(run() != 0, "unexpected symlink accepted")
    persistent.unlink()
    persistent.mkdir()
    key = persistent / "agent-bridge.key"
    key.write_text("a" * 32 + "\n")
    data = root / "data"
    content = (ROOT / "root/usr/libexec/tvguard-data").read_text()
    replacements = [
        ("/usr/libexec/tvguard-x86-storage", str(helper)),
        ("/etc/config/tvguard", str(etc / "config/tvguard")),
        ("/etc/.tvguard-config-v1", str(etc / ".tvguard-config-v1")),
        ("/etc/tvguard", str(persistent)),
        ("/var/run/tvguard-data", str(root / "volatile")),
        ("/usr/share/tvguard/default-config", str(root / "default-config")),
        ("/proc/mounts", str(mounts)),
    ]
    for old, new in replacements:
        content = content.replace(old, new)
    data.write_text(content)
    def call(action):
        return subprocess.run(["dash", str(data), action], capture_output=True, text=True, check=True).stdout.strip()
    call("prepare")
    call("prepare")
    check(call("root") == str(persistent), "wrong durable data path")
    check(call("status").startswith("persistent|"), "persistent storage not reported")
    check(key.read_text() == "a" * 32 + "\n", "original credential changed")
    check(not persistent.is_symlink(), "x86 directory replaced by link")
    mounts.write_text("tmpfs / tmpfs rw 0 0\n")
    call("prepare")
    check(call("status").startswith("volatile|"), "volatile fallback not reported")
    check(key.read_text() == "a" * 32 + "\n", "fallback changed durable key")
print("PASS: direct root, persistent overlay, volatile/readonly refusal, symlink refusal and idempotent storage")

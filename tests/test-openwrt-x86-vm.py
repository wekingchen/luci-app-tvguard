#!/usr/bin/env python3
"""Real OpenWrt guest; run ONLY on a disposable CI VM as root.

Two virtual NICs: isolated LAN (tap/bridge/netns) and QEMU user-mode WAN.
The serial console remains available even while the simulated TV is blocked.
No host default route or firewall changes.
"""
import functools
import hashlib
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import os
import pathlib
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from urllib.request import urlopen
import pexpect

BR, TAP, NS, PEER, CLIENT = "tvgvmbr", "tvgvmtap", "tvgvmns", "tvgvmpeer", "tv0"
LAN, HOST, OLD, NEW = "192.168.77.1", "192.168.77.254", "192.168.77.76", "192.168.77.78"
MAC = "02:12:34:56:78:90"
PORT = 18880
PAIRING_TEST_PASSWORD = uuid.uuid4().hex

def run(*args, check=True, timeout=20):
    return subprocess.run(args, check=check, timeout=timeout, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

def ip(*args):
    return run("ip", *args)

def client(*args, check=True, timeout=20):
    return run("ip", "netns", "exec", NS, *args, check=check, timeout=timeout)

def require(condition, detail):
    if not condition:
        raise AssertionError(detail)

def ping(dst, expected=True):
    r = client("ping", "-c", "2", "-W", "2", dst, check=False)
    require((r.returncode == 0) == expected, r.stdout)

def probe_http(expected=True, *, execute=client, url=None):
    # QEMU slirp's host alias reaches the CI HTTP server via guest WAN.
    # Silence progress output, retain error messages and require exact body.
    r = execute("curl", "--silent", "--show-error", "--noproxy", "*",
                "--fail", "--max-time", "5",
                url or f"http://10.0.2.2:{PORT}/probe.txt", check=False)
    if expected:
        require(r.returncode == 0 and r.stdout.strip() == "tvguard-vm-probe", r.stdout)
    else:
        # A real DROP must time out; HTTP/application errors are not proof of blocking.
        require(r.returncode == 28, f"expected dropped probe timeout, got {r.returncode}: {r.stdout}")
    print(f"PASS: HTTP probe {'allowed' if expected else 'blocked'}", flush=True)

def configure_network():
    ip("link", "add", BR, "type", "bridge")
    ip("addr", "add", HOST + "/24", "dev", BR)
    ip("link", "set", BR, "up")
    ip("tuntap", "add", "dev", TAP, "mode", "tap")
    ip("link", "set", TAP, "master", BR)
    ip("link", "set", TAP, "up")
    ip("netns", "add", NS)
    ip("link", "add", PEER, "type", "veth", "peer", "name", CLIENT)
    ip("link", "set", PEER, "master", BR)
    ip("link", "set", PEER, "up")
    ip("link", "set", CLIENT, "netns", NS)
    client("ip", "link", "set", "lo", "up")
    client("ip", "link", "set", CLIENT, "address", MAC)
    client("ip", "addr", "add", OLD + "/24", "dev", CLIENT)
    client("ip", "link", "set", CLIENT, "up")
    client("ip", "route", "add", "default", "via", LAN)

def serial_receipt(vm, *, reset_input=False, timeout=8):
    # At boot the login prompt can appear before the serial line discipline
    # reliably accepts a full command. A short, fresh, unquoted echo is harmless;
    # the complete output line (not the command's echoed input) must round-trip.
    if reset_input:
        vm.sendcontrol("c")
        vm.sendline("")
    token = "TVG_SYNC_" + uuid.uuid4().hex[:12]
    vm.sendline("echo " + token)
    vm.expect(r"\r*\n" + token + r"\r*\n", timeout=timeout)

def prompt(vm, timeout=180):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        vm.sendline("")
        try:
            vm.expect([r"root@[^\r\n]+:[^\r\n]*#\s*", r"Please press Enter to activate this console"], timeout=8)
            if vm.match.group(0).startswith("root@"):
                serial_receipt(vm, reset_input=True)
                return
        except pexpect.TIMEOUT:
            pass
    raise RuntimeError("OpenWrt serial shell unavailable")

def guest(vm, cmd, timeout=90):
    token = "TVG_" + uuid.uuid4().hex
    print("guest:", cmd, flush=True)
    vm.sendline("sh -c " + shlex.quote("set -e; " + cmd)
                + "; printf '\\n" + token + ":%s\\n' $?")
    vm.expect(r"\r*\n" + token + r":([0-9]+)\r*\n", timeout=timeout)
    output = vm.before
    code = vm.match.group(1)
    require(code == "0", f"guest exit {code}: {output}")
    print("guest command completed", flush=True)
    return output

def wait_guest_ready(vm, timeout=180):
    # The serial shell can appear before first-boot UCI defaults are generated.
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            guest(vm, 'uci -q get network.lan >/dev/null; '
                      'uci -q get network.wan >/dev/null; '
                      'ubus call network.interface.lan status >/dev/null; '
                      'ubus call network.interface.wan status >/dev/null', timeout=20)
            print("PASS: OpenWrt network configuration ready", flush=True)
            return
        except pexpect.TIMEOUT:
            # The boot console may consume the very first line while netifd
            # and the login shell come up. Retry ONLY this read-only probe,
            # with a fresh unique completion marker and the existing deadline.
            print("Serial readiness receipt missing; resetting input before read-only retry", flush=True)
            # A dropped quote can leave ash in its secondary prompt. Appending
            # more commands only extends that partial line. Interrupt this
            # read-only boot probe, never a mutating or installation command.
            try:
                serial_receipt(vm, reset_input=True)
            except pexpect.TIMEOUT:
                pass
        except AssertionError:
            time.sleep(3)
    raise RuntimeError("OpenWrt first-boot network defaults not ready")

def wait_lan(timeout=60):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            ping(LAN)
            return
        except AssertionError:
            time.sleep(2)
    raise RuntimeError("guest LAN not reachable")

def wait_current(vm, address, timeout=90):
    # Reachable neighbor entries may legitimately overlap after renumbering.
    # Do not flush them or weaken the device resolver to manufacture a pass.
    end = time.monotonic() + timeout
    diagnostic = ""
    while time.monotonic() < end:
        try:
            output = guest(vm, f'ping -c 2 -W 2 {address}; '
                               'ip -4 neigh show dev br-lan; '
                               f'ip -4 route get {address}; '
                               'current="$(/usr/libexec/tvguard-device current || :)"; '
                               'echo "resolved=$current"; '
                               f'[ "$current" = {address} ]')
            print(output, flush=True)
            print(f"PASS: current MAC address resolved to {address}", flush=True)
            return
        except AssertionError as error:
            diagnostic = str(error)
            print(diagnostic, flush=True)
            time.sleep(5)
    raise AssertionError(f"MAC resolution did not converge: {diagnostic}")

def check_gate(vm, state):
    guest(vm, f'[ "$(/usr/libexec/tvguard-fw inspect)" = {state} ]; '
              '[ "$(/usr/libexec/tvguard-isolation-audit)" = ok ]')

def boot(log):
    args = ["-machine", "pc", "-accel", "tcg", "-m", "512", "-smp", "2",
            "-drive", f"file={image},format=raw,if=ide",
            "-netdev", f"tap,id=lan,ifname={TAP},script=no,downscript=no",
            "-device", "e1000,netdev=lan,mac=02:11:22:33:44:01",
            "-netdev", "user,id=wan", "-device", "e1000,netdev=wan,mac=02:11:22:33:44:02",
            "-display", "none", "-chardev", "stdio,id=tvgserial,signal=off",
            "-serial", "chardev:tvgserial", "-monitor", "none"]
    vm = pexpect.spawn("qemu-system-x86_64", args, encoding="utf-8", codec_errors="replace", timeout=90)
    vm.logfile_read = log
    return vm

# Serve longer checks with the same isolated fixture as the package. The boot
# console's line editor can truncate a pasted long command before its closing quote.
MIGRATION_FIXTURE = r"""#!/bin/sh
set -e
umask 077
# Exercise rpcd's real file.exec route, the transport behind LuCI fs.exec().
# JSON-encode arguments with OpenWrt's own library, never via shell evaluation.
. /usr/share/libubox/jshn.sh
transfer() {
    json_init
    json_add_string command /usr/libexec/tvguard-portable
    json_add_array params
    for arg in "$@"; do json_add_string "" "$arg"; done
    json_close_array
    result=$(ubus -t 60 call file exec "$(json_dump)") || return 1
    rc=$(jsonfilter -s "$result" -e '@.code')
    if [ "$rc" != 0 ]; then jsonfilter -s "$result" -e '@.stderr' >&2; return 1; fi
    jsonfilter -s "$result" -e '@.stdout' || :
}
printf 'sample result\n' > /etc/tvguard/learning-last.txt
receipt=$(transfer export learning plain)
id=${receipt%% *}
test -n "$id"
# Exercise the same methods as the LuCI download and upload buttons, not just
# restoring the cached export. This small fixture is exactly one chunk.
test "${receipt#* }" -le 12288
chunk=$(transfer part "$id" 0)
test -n "$chunk"
transfer clear "$id"
id=$(transfer begin)
transfer append "$id" 0 "$chunk"
summary=$(transfer inspect "$id" learning plain)
h=${summary%% *}
case "$summary" in "$h none "*) ;; *) exit 1;; esac
printf 'changed\n' > /etc/tvguard/learning-last.txt
transfer apply "$id" "$h" learning plain normal
grep -qx 'sample result' /etc/tvguard/learning-last.txt
test "$(uci get tvguard.main.allow_enforcement)" = 0
test "$(/usr/libexec/tvguard-fw inspect)" = allowed
transfer undo
grep -qx changed /etc/tvguard/learning-last.txt
echo "PASS: OpenWrt migration, disarm and undo"
# Reproduce the N1-to-x86 UI mistake via the real rpcd endpoint: a full
# backup inspected as learning-only must identify omissions and refuse an
# unconfirmed narrowing, then restore settings when the scope is corrected.
uci set tvguard.main.weekday_minutes=91
uci set tvguard.main.bark_enabled=0
uci set tvguard.main.bark_key=fixtureSource123
uci commit tvguard
receipt=$(transfer export portable keys)
id=${receipt%% *}
test "${receipt#* }" -le 12288
chunk=$(transfer part "$id" 0)
transfer clear "$id"
id=$(transfer begin)
transfer append "$id" 0 "$chunk"
uci set tvguard.main.weekday_minutes=45
uci set tvguard.main.bark_key=fixtureTarget456
uci commit tvguard
summary=$(transfer inspect "$id" learning plain)
h=${summary%% *}
case "$summary" in "$h learning "*) ;; *) exit 1;; esac
if transfer apply "$id" "$h" learning plain normal; then exit 1; fi
if transfer apply "$id" "$h" portable keys normal; then exit 1; fi
test "$(uci get tvguard.main.weekday_minutes)" = 45
test "$(uci get tvguard.main.bark_key)" = fixtureTarget456
summary=$(transfer inspect "$id" portable keys)
case "$summary" in "$h none "*) ;; *) exit 1;; esac
case "$summary" in *fixtureSource123*|*fixtureTarget456*) exit 1;; esac
transfer apply "$id" "$h" portable keys normal
test "$(uci get tvguard.main.weekday_minutes)" = 91
test "$(uci get tvguard.main.bark_key)" = fixtureSource123
test "$(uci get tvguard.main.bark_enabled)" = 0
test "$(uci get tvguard.main.allow_enforcement)" = 0
test "$(/usr/libexec/tvguard-fw inspect)" = allowed
transfer undo
test "$(uci get tvguard.main.weekday_minutes)" = 45
test "$(uci get tvguard.main.bark_key)" = fixtureTarget456
echo "PASS: OpenWrt scoped preview and full settings recovery through ubus file.exec"
b=/tmp/tvg-sysupgrade-backup.tar.gz
trap 'rm -f "$b" /tmp/tvg-sysupgrade.list' EXIT
sysupgrade -b "$b"
tar -tzf "$b" > /tmp/tvg-sysupgrade.list
entry=$(grep -Ex '(\./)?etc/tvguard/learning-last[.]txt' /tmp/tvg-sysupgrade.list)
tar -xzOf "$b" "$entry" | grep -qx changed
cfg=$(grep -Ex '(\./)?etc/config/tvguard' /tmp/tvg-sysupgrade.list)
actual=$(tar -xzOf "$b" "$cfg" | sha256sum | cut -d' ' -f1)
expected=$(sha256sum /etc/config/tvguard | cut -d' ' -f1)
test "$actual" = "$expected"
echo "PASS: OpenWrt sysupgrade -b preserves learning file and config bytes (no flash)"
"""

def test(vm):
    prompt(vm)
    wait_guest_ready(vm)
    guest(vm, 'test "$(uname -m)" = x86_64; test -x /sbin/fw4; '
              'cat /etc/openwrt_release; '
              f'uci set network.lan.ipaddr={LAN}; uci commit network; /etc/init.d/network restart')
    wait_lan()
    for i in range(12):
        try:
            guest(vm, 'ubus call network.interface.wan status | jsonfilter -e "@.up" | grep -qx true')
            break
        except AssertionError:
            if i == 11:
                raise
            time.sleep(5)
    guest(vm, 'opkg update', timeout=240)
    guest(vm, f'wget -O /tmp/tvguard.ipk http://{HOST}:{PORT}/{package.name}; '
              'opkg install /tmp/tvguard.ipk luci-theme-bootstrap uhttpd-mod-ubus', timeout=240)
    # Capture actual guest nft version and table before strict ownership check.
    # Do not repair/delete rules in the test: failures must remain visible.
    print(guest(vm, 'nft --version; nft -s -y list table ip tvguard_x86 || :; '
                    'nft -j -s list table ip tvguard_x86 || :; '
                    'sh -x /usr/libexec/tvguard-fw-nft preflight 2>&1 || :'), flush=True)
    guest(vm, 'cat /usr/share/tvguard/build-id; /usr/libexec/tvguard-compat-check; '
              '[ "$(/usr/libexec/tvguard-data status)" = "persistent|/etc/tvguard|mounted" ]; '
              'test -s /etc/tvguard/agent-bridge.key; /etc/init.d/tvguard running')
    ping(LAN)
    guest(vm, f'/usr/libexec/tvguardctl bind br-lan ip {OLD}')
    check_gate(vm, "allowed")
    probe_http()
    ping(LAN)
    guest(vm, f"ping -c 2 -W 2 {OLD}; ip -4 neigh show dev br-lan")
    guest(vm, f'/usr/libexec/tvguardctl bind br-lan mac {MAC}; '
              f'[ "$(/usr/libexec/tvguard-device current)" = {OLD} ]')
    probe_http()
    # Keep the disposable VM's test password out of the serial transcript.
    env = dict(os.environ, TVG_TEST_VM_PASSWORD=PAIRING_TEST_PASSWORD)
    log = vm.logfile_read
    vm.logfile_read = None
    try:
        vm.sendline("passwd root")
        vm.expect(r"(?i)new password:", timeout=10)
        vm.sendline(PAIRING_TEST_PASSWORD)
        vm.expect(r"(?i)(retype|repeat) password:", timeout=10)
        vm.sendline(PAIRING_TEST_PASSWORD)
        vm.expect(r"password for root changed by root", timeout=15)
    finally:
        vm.logfile_read = log
    # A live TV must be a reachable bound LAN neighbor before opening the UI.
    # Exercise genuine guest checks; do not seed a neighbor, open a window or
    # change authorization to make this pass. Status contains no token/key.
    ping(LAN)
    proof = guest(vm, f'ping -c 1 -W 2 {OLD} >/dev/null; '
                      's=$(/usr/libexec/tvguard-agent-pair-status); '
                      'echo "pair readiness: $s"; '
                      f'[ "$s" = "0 ready {OLD}" ]')
    print("PASS: closed pairing window, real bound neighbor and healthy receiver", flush=True)
    subprocess.run([sys.executable, str(pathlib.Path(__file__).with_name("test-agent-pair-browser.py")), LAN, OLD],
                   env=env, check=True, timeout=220)
    # Expired RAM marker from the old command line cannot authorize a claim.
    guest(vm, 'printf "1\\n" > /var/run/tvguard-agent-bridge/pair-window')
    expired=client("curl","--noproxy","*","-sS","-o","/dev/null","-w","%{http_code}",
                   "--max-time","5","--data-binary","PAIR1\n",f"http://{LAN}/cgi-bin/tvguard-agent")
    require(expired.stdout=="403", "expired pairing window did not reject TV")
    client("ip", "addr", "flush", "dev", CLIENT, "scope", "global")
    client("ip", "addr", "add", NEW + "/24", "dev", CLIENT)
    client("ip", "route", "replace", "default", "via", LAN)
    ping(LAN)
    # Prove real traffic works before waiting for the old neighbor to age.
    probe_http()
    wait_current(vm, NEW)
    probe_http()
    guest(vm, 'uci set tvguard.main.allow_enforcement=1; uci commit tvguard; '
              '/usr/libexec/tvguardctl mode locked; /usr/libexec/tvguardctl enforce on')
    # Span more than a complete 10-second daemon tick interval. A single
    # instantaneous gate read is insufficient to prove enforcement persists.
    for _ in range(3):
        check_gate(vm, "blocked")
        probe_http(False)
    check_gate(vm, "blocked")
    # Management traffic from a distinct source MAC continues to work.
    require(run("ping", "-I", BR, "-c", "2", "-W", "2", LAN).returncode == 0, "management isolated")
    guest(vm, '/etc/init.d/firewall reload')
    check_gate(vm, "blocked")
    probe_http(False)
    guest(vm, '/usr/libexec/tvguardctl mode parent')
    check_gate(vm, "allowed")
    probe_http()
    guest(vm, 'sha256sum /etc/tvguard/agent-bridge.key > /etc/tvg-vm-key.sha; '
              'cat /proc/sys/kernel/random/boot_id > /etc/tvg-vm-boot-id; sync')
    vm.sendline("reboot")
    # The old shell prompt may remain buffered after the command marker.
    # Wait for the new kernel and its new serial login before sending commands.
    vm.expect(r"Linux version [0-9]", timeout=180)
    vm.expect(r"Please press Enter to activate this console", timeout=180)
    prompt(vm)
    wait_guest_ready(vm)
    guest(vm, '[ "$(cat /proc/sys/kernel/random/boot_id)" != "$(cat /etc/tvg-vm-boot-id)" ]')
    wait_lan()
    wait_current(vm, NEW)
    guest(vm, f'[ "$(uci get tvguard.main.mac)" = {MAC} ]; '
              f'[ "$(/usr/libexec/tvguard-device current)" = {NEW} ]; '
              'sha256sum -c /etc/tvg-vm-key.sha; /etc/init.d/tvguard running; '
              '[ "$(/usr/libexec/tvguard-data status)" = "persistent|/etc/tvguard|mounted" ]; '
              '[ "$(/usr/libexec/tvguard-status status | jsonfilter -e "@.mode")" = parent ]; '
              '[ "$(uci get tvguard.main.enforce)" = 1 ]')
    check_gate(vm, "allowed")
    probe_http()
    guest(vm, f"wget -q -O /tmp/tvg-migration.sh http://{HOST}:{PORT}/migration.sh")
    digest = hashlib.sha256(MIGRATION_FIXTURE.encode()).hexdigest()
    guest(vm, f'echo "{digest}  /tmp/tvg-migration.sh" | sha256sum -c -')
    print(guest(vm, "sh /tmp/tvg-migration.sh", timeout=200), flush=True)
    print("PASS: actual OpenWrt x86 install, IP/MAC binding, address migration, IPv4 WAN isolation, fw4 reload, reboot persistence", flush=True)

def create_server(directory, address):
    return ThreadingHTTPServer(address,
        functools.partial(SimpleHTTPRequestHandler, directory=directory))

def self_test():
    # Exercise the real host HTTP fixture without QEMU or root networking.
    # This also catches accidental module/function shadowing and bind failures.
    with tempfile.TemporaryDirectory() as directory:
        pathlib.Path(directory, "probe.txt").write_text("tvguard-vm-probe")
        server = create_server(directory, ("127.0.0.1", 0))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urlopen(f"http://127.0.0.1:{server.server_port}/probe.txt", timeout=5) as response:
                require(response.read() == b"tvguard-vm-probe", "HTTP fixture integrity")
            probe_http(execute=run, url=f"http://127.0.0.1:{server.server_port}/probe.txt")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
    print("PASS: host HTTP fixture self-test", flush=True)
    # Real local PTY transport and the exact CR CR LF format seen in QEMU.
    local = pexpect.spawn("/bin/sh", ["-i"], encoding="utf-8", timeout=5)
    try:
        local.sendline("printf \'unfinished")
        serial_receipt(local, reset_input=True, timeout=5)
        guest(local, "true", timeout=5)
        try:
            guest(local, "false", timeout=5)
        except AssertionError as err:
            require("guest exit 1" in str(err), str(err))
        else:
            raise AssertionError("guest transport missed nonzero exit")
        local.sendline("printf '\\r\\r\\nTVG_TEST:1\\r\\n'")
        local.expect(r"\r*\nTVG_TEST:1\r*\n", timeout=5)
    finally:
        local.close(force=True)
    print("PASS: serial command transport and nonzero exit self-test", flush=True)

def main():
    global image, package
    self_test()
    if sys.argv[1:] == ["--self-test"]:
        return
    image, package = map(lambda v: pathlib.Path(v).resolve(), sys.argv[1:])
    require(os.geteuid() == 0, "disposable CI root required")
    # Refuse pre-existing names so cleanup can't touch unrelated interfaces.
    for dev in (BR, TAP, PEER):
        require(run("ip", "link", "show", dev, check=False).returncode != 0, f"{dev} already exists")
    require(NS not in run("ip", "netns", "list").stdout.split(), f"{NS} already exists")
    vm = server = None
    try:
        configure_network()
        with tempfile.TemporaryDirectory() as directory, open("openwrt-vm-console.log", "w") as log:
            shutil.copy(package, directory)
            pathlib.Path(directory, "migration.sh").write_bytes(MIGRATION_FIXTURE.encode())
            pathlib.Path(directory, "probe.txt").write_text("tvguard-vm-probe")
            server = create_server(directory, ("0.0.0.0", PORT))
            threading.Thread(target=server.serve_forever, daemon=True).start()
            vm = boot(log)
            test(vm)
    finally:
        if vm is not None:
            vm.close(force=True)
        if server is not None:
            server.shutdown()
            server.server_close()
        for args in (("netns", "del", NS), ("link", "del", PEER), ("link", "del", TAP), ("link", "del", BR)):
            run("ip", *args, check=False)

if __name__ == "__main__":
    main()


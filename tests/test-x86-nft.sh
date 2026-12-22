#!/bin/sh
# MUST be run inside an isolated network namespace with CAP_NET_ADMIN.
set -eu
[ "$(readlink /proc/self/ns/net)" != "$(readlink /proc/1/ns/net)" ] || {
    echo "Refusing to run firewall test in host namespace" >&2; exit 1;
}
ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT HUP INT TERM
mkdir -p "$T/bin"
export TVG_TEST_DIR="$T"
printf '%s\n' 127.0.0.2 > "$T/ip"
printf '%s\n' lo > "$T/iface"
printf '0\n' > "$T/enforce"
printf '0\n' > "$T/armed"
printf '0\n' > "$T/reply"
printf '0\n' > "$T/offload"
cat > "$T/bin/uci" <<'SH'
#!/bin/sh
[ "$1" = -q ] && [ "$2" = get ] || exit 1
case "$3" in
  tvguard.main.mac) [ -f "$TVG_TEST_DIR/mac" ] || exit 1; f=mac;;
  tvguard.main.ip) f=ip;;
  tvguard.main.interface) f=iface;;
  tvguard.main.enforce) f=enforce;;
  tvguard.main.allow_enforcement) f=armed;;
  tvguard.main.observe_reply) f=reply;;
  'firewall.@defaults[0].flow_offloading') f=offload;;
  'firewall.@defaults[0].flow_offloading_hw') echo 0; exit 0;;
  *) exit 1;;
esac
cat "$TVG_TEST_DIR/$f"
SH
chmod 755 "$T/bin/uci"
sed "s|^PATH=/usr/sbin:/usr/bin:/sbin:/bin$|PATH=$T/bin:/usr/sbin:/usr/bin:/sbin:/bin|;s|FILE=/etc/tvguard/state|FILE=$T/state|" \
    "$ROOT/root/usr/libexec/tvguard-fw-nft" > "$T/fw"
chmod 755 "$T/fw"
FW="$T/fw"
ip link set lo up
ip addr add 127.0.0.2/32 dev lo
ip addr add 127.0.0.3/32 dev lo
nft add table inet fw4
nft 'add chain inet fw4 input { type filter hook input priority 0; policy accept; }'
nft 'add rule inet fw4 input counter'
nft -s -y list table inet fw4 > "$T/before"
"$FW" preflight
[ "$("$FW" inspect)" = absent ]
"$FW" sync
[ "$("$FW" audit)" = ok ]
[ "$("$FW" inspect)" = allowed ]
ping -c 2 -W 1 -I 127.0.0.2 127.0.0.1 >/dev/null
set -- $("$FW" sample)
[ "$#" -eq 6 ] && [ "$1" -ge 2 ] && [ "$2" -gt 0 ]
[ "$("$FW" count)" -ge 2 ]
# Enable reply observation, while preserving existing primary counters.
before="$("$FW" count)"
printf '1\n' > "$T/reply"
"$FW" sync-reply
[ "$("$FW" inspect-reply)" = ready ]
[ "$("$FW" count)" -ge "$before" ]
ping -c 1 -W 1 -I 127.0.0.2 127.0.0.1 >/dev/null
set -- $("$FW" sample-reply)
[ "$#" -eq 4 ] && [ "$1" -ge 1 ] && [ "$3" -ge 1 ]
# Direct gate calls must respect the two-key interlock.
if "$FW" gate 1; then echo "unarmed drop accepted" >&2; exit 1; fi
printf '1\n' > "$T/enforce"
printf '1\n' > "$T/armed"
before="$("$FW" count)"
"$FW" gate 1
[ "$("$FW" inspect)" = blocked ]
[ "$("$FW" count)" -ge "$before" ]
if ping -c 1 -W 1 -I 127.0.0.2 127.0.0.1 >/dev/null; then
    echo "TV source bypassed blocked gate" >&2; exit 1
fi
# A non-TV source is never affected.
ping -c 1 -W 1 -I 127.0.0.3 127.0.0.1 >/dev/null
"$FW" gate 0
ping -c 1 -W 1 -I 127.0.0.2 127.0.0.1 >/dev/null
# Rebinding while armed is rejected.
printf '%s\n' 127.0.0.3 > "$T/ip"
if "$FW" gate 1; then echo "armed rebind accepted" >&2; exit 1; fi
printf '0\n' > "$T/enforce"
printf '0\n' > "$T/armed"
"$FW" sync
[ "$("$FW" inspect)" = allowed ]
# Flow offload must not be silently disabled or bypassed.
printf '1\n' > "$T/offload"
if "$FW" preflight; then echo "offload accepted" >&2; exit 1; fi
[ "$("$FW" inspect)" = unknown ]
printf '0\n' > "$T/offload"
# Same hardware, new address; old address on another client.
ip link add lan0 type veth peer name tv0
ip addr add 10.80.0.1/24 dev lan0
ip link set lan0 up
ip link set tv0 address 02:00:00:00:00:01
ip link set tv0 up
echo lan0 > "$T/iface"
echo 02:00:00:00:00:01 > "$T/mac"
"$FW" sync
"$FW" audit
send_frame() {
    python3 - "$1" "$2" <<'PYTHON'
import socket,sys
dst=bytes.fromhex(open('/sys/class/net/lan0/address').read().strip().replace(':',''))
src=bytes.fromhex(sys.argv[1])
s=socket.socket(socket.AF_PACKET,socket.SOCK_RAW)
s.bind(('tv0',0))
h=bytearray.fromhex('4500001c00000000401100000a5000020a500001')
h[15]=int(sys.argv[2])
v=sum(int.from_bytes(h[i:i+2],'big') for i in range(0,20,2))
while v>65535:v=(v&65535)+(v>>16)
h[10:12]=(65535-v).to_bytes(2,'big')
s.send(dst+src+b'\x08\x00'+h+bytes.fromhex('1234567800080000'))
PYTHON
}
send_frame 020000000001 2
send_frame 020000000001 3
send_frame 020000000002 2
[ "$("$FW" count)" = 2 ]
echo 1 > "$T/armed"
echo 1 > "$T/enforce"
"$FW" gate 1
[ "$("$FW" inspect)" = blocked ]
"$FW" gate 0
echo 0 > "$T/armed"
echo 0 > "$T/enforce"
# Reject tampered private table and refuse to delete unknown rules.
nft add rule ip tvguard_x86 tvg_count accept
if "$FW" audit; then echo "tampered table audited clean" >&2; exit 1; fi
if "$FW" remove; then echo "tampered table removed" >&2; exit 1; fi
nft delete table ip tvguard_x86
"$FW" sync
"$FW" remove
[ "$("$FW" inspect)" = absent ]
nft -s -y list table inet fw4 > "$T/after"
cmp "$T/before" "$T/after"
echo "PASS: real nftables kernel rules, scoped counters, two-key gate, reply counters, rebind, offload refusal and unrelated firewall unchanged"

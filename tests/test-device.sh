#!/bin/sh
set -eu
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
export T
mkdir -p "$T/lan0"
sed "s|^PATH=.*|PATH=$T:/usr/bin:/bin|;s|/sys/class/net|$T|g;s|/usr/libexec/tvguard-x86-backend|$T/backend|g;s|/var/run/tvguard.binding|$T/history|g" root/usr/libexec/tvguard-device > "$T/device"
cat > "$T/uci" <<'SH'
#!/bin/sh
case "$3" in
*.interface) echo lan0;;
*.mac) cat "$T/mac";;
*.ip) echo 192.168.101.76;;
esac
SH
cat > "$T/ip" <<'SH'
#!/bin/sh
case "$2 $3" in
'route get') case "$4" in
10.0.0.1) echo "local $4 dev lo";;
10.0.0.*) echo "$4 dev lan0 src 10.0.0.1";;
*) echo "$4 via 10.0.0.254 dev lan0";;
esac;;
'route show') echo "default via 10.0.0.254 dev lan0";;
'neigh show') cat "$T/neigh";;
esac
SH
printf '#!/bin/sh\necho nft\n' > "$T/backend"
chmod +x "$T/"*
mac=02:00:01:02:03:04
echo "$mac" > "$T/mac"
expect_fail() { if "$T/device" "$@"; then echo "unexpected success $*"; exit 1; fi; }
echo "10.0.0.2 lladdr $mac REACHABLE" > "$T/neigh"
[ "$("$T/device" check lan0 mac "$mac")" = 10.0.0.2 ]
"$T/device" refresh
"$T/device" authorize 10.0.0.2
echo "10.0.0.2 lladdr 02:00:00:00:00:09 REACHABLE" > "$T/neigh"
echo "10.0.0.4 lladdr $mac REACHABLE" >> "$T/neigh"
"$T/device" refresh
grep '^last 10.0.0.4 .* 10.0.0.2$' "$T/history"
expect_fail authorize 10.0.0.2
"$T/device" authorize 10.0.0.4
echo "10.0.0.3 lladdr $mac REACHABLE" >> "$T/neigh"
expect_fail check lan0 mac "$mac"
expect_fail check lan0 mac ff:ff:ff:ff:ff:ff
for v in 10.0.0.254 10.0.0.1 10.0.0.257 10.0.0.00 8.8.8.8; do expect_fail check lan0 ip "$v"; done
: > "$T/mac"
"$T/device" authorize 192.168.101.76
expect_fail authorize 10.0.0.4
# Fixed IP mode must not fabricate a confirmation for an absent or stale device.
rm -f "$T/history"
expect_fail refresh
[ ! -e "$T/history" ]
echo "192.168.101.76 lladdr $mac STALE" > "$T/neigh"
expect_fail refresh
[ ! -e "$T/history" ]
echo "192.168.101.76 lladdr $mac REACHABLE" > "$T/neigh"
"$T/device" refresh
grep '^last 192.168.101.76 ' "$T/history"
echo "PASS: MAC discovery, address reuse, migration, invalid targets and IP fallback"

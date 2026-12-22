#!/bin/sh
set -eu
[ "$(readlink /proc/self/ns/net)" != "$(readlink /proc/1/ns/net)" ] || exit 1
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
export T
cat > "$T/uci" <<'SH'
#!/bin/sh
case "$3" in
*.interface) echo lan0;;
*.mac) cat "$T/mac";;
*.ip) echo 10.80.0.2;;
*) echo 0;;
esac
SH
for name in fw-legacy isolation-audit-legacy; do
    sed "s|^PATH=.*|PATH=$T:/usr/sbin:/usr/bin:/sbin:/bin|;s|^IPT=.*|IPT=/usr/sbin/iptables-legacy|;s|^AUDIT=.*|AUDIT=$T/isolation-audit-legacy|" "root/usr/libexec/tvguard-$name" > "$T/$name"
done
chmod +x "$T/"*
export PATH="$T:$PATH"
FW="$T/fw-legacy"
: > "$T/mac"
"$FW" sync
"$FW" remove
echo 02:00:00:00:00:01 > "$T/mac"
"$FW" sync
"$T/isolation-audit-legacy"
[ "$("$FW" inspect)" = allowed ]
"$FW" gate 1
[ "$("$FW" inspect)" = blocked ]
"$FW" gate 0
"$FW" remove
[ "$("$FW" inspect)" = absent ]
echo "PASS: iptables-legacy IP and MAC hooks, audit, gate and cleanup"

#!/bin/sh
# Test the production canonicalizer on nft-like formatting without root.
set -eu
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT HUP INT TERM
sed -n '/^normalize() {$/,/^}$/p' root/usr/libexec/tvguard-fw-nft > "$T/functions"
. "$T/functions"
cat > "$T/expected" <<'RULES'
table ip tvguard_x86 {
chain tvg_gate {
return
}
chain tvg_pre {
type filter hook prerouting priority -301; policy accept;
iifname "br-lan" ip saddr 192.168.101.76 jump tvg_count
counter comment "TVG_COUNT"
}
}
RULES
awk '{print "    " $0; if ($0 ~ /chain/) print ""}' "$T/expected" |
    sed 's/counter comment/counter packets 12 bytes 345 comment/' > "$T/actual"
normalize < "$T/expected" > "$T/canon"
normalize < "$T/actual" > "$T/got"
cmp "$T/canon" "$T/got"
grep -Fxq 'iifname "br-lan" ip saddr 192.168.101.76 jump tvg_count' "$T/got"
for replacement in 's/return/drop/' 's/-301/-300/' 's/192.168.101.76/192.168.101.77/' 's/br-lan/brlan/' 's/TVG_COUNT/TVG_ COUNT/' 's/jump tvg_count/accept/'; do
    sed "$replacement" "$T/actual" | normalize > "$T/foreign"
    if cmp -s "$T/canon" "$T/foreign"; then echo "unsafe equivalence: $replacement" >&2; exit 1; fi
done
echo 'PASS: nft formatting normalization preserves actual rule content and rejects scope/verdict mutations'

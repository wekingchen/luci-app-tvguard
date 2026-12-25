#!/bin/sh
# Run from the extracted, offline N1 bundle. This file must survive opkg.
set -eu
umask 077
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH
cd "$(dirname "$0")"
M=/mnt/mmcblk2p4
D=$M/tvguard
B=$M/tvguard-n1-snapshots
C=/etc/config/tvguard
R=/var/run/tvguard.state
L=/usr/libexec
A=luci-app-tvguard_0.1.16-27_all.ipk
N=luci-app-tvguard_0.1.18-3_all.ipk
old=v0.1.16-r27-ota-etc-link-recovery
new=v0.1.18-r3-n1-candidate
previous=v0.1.17-r2-n1-candidate
previous3=v0.1.17-r3-n1-candidate
die() { echo "TVGuard: $*" >&2; exit 1; }
build() { cat /usr/share/tvguard/build-id; }
get() { uci -q get "tvguard.main.$1"; }
field() { awk -F= -v k="$2" '$1==k {v=$2;n++}END{if(n!=1)exit 1;print v}' "$1"; }
floor_ok() {
    awk -F= 'NR==FNR {a[$1]=$2;next} {b[$1]=$2}
    END {
        if(a["TODAY"]!~/^[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]$/ || a["USED_S"]!~/^[0-9]+$/)exit 1
        if(a["TODAY"]==b["TODAY"]) {
            if(a["BONUS_S"]!=b["BONUS_S"] || a["MODE"]!=b["MODE"])exit 1
            v=b["USED_S"]
        } else if(a["TODAY"]==b["PREV_DATE"])v=b["PREV_WATCH_S"]
        else exit 1
        exit !(v~/^[0-9]+$/ && v+0>=a["USED_S"]+0)
    }' "$1" "$2"
}
storage() {
    [ "$(id -u)" = 0 ] && [ "$(uname -m)" = aarch64 ] || die '仅支持 N1 root'
    [ "$(readlink /etc/tvguard)" = "$D" ] && [ ! -L "$D" ] &&
    [ "$("$L/tvguard-data" status)" = "persistent|$D|mounted" ] || die 'XFS 或数据链接异常'
    [ -f "$C" ] && [ -s "$D/agent-bridge.key" ] && [ -s "$D/state" ] || die '缺少配置、配对密钥或持久状态'
    changes="$(uci changes tvguard)" || die "UCI 不可用"
    [ -z "$changes" ] || die '请先处理未提交的 UCI 修改'
    for d in "$B" "$M/tvguard-remote" "$M/tvguard-cloudflared"; do
        [ ! -L "$d" ] || die "异常链接 $d"
    done
}
health() {
    storage
    "$L/tvguard-isolation-audit" | grep -qx ok || return 1
    for name in tvguard tvguard-agent-bridge tvguard-remote-watchdog; do
        /etc/init.d/"$name" running || return 1
    done
    "$L/tvguard-status" status | jsonfilter -e '@.used_seconds' | grep -Eq '^[0-9]+$' || return 1
    gate=allowed
    if [ "$(get enforce)" = 1 ] && [ "$(get allow_enforcement)" = 1 ] && [ "$(field "$R" BLOCKED)" = 1 ]; then gate=blocked; fi
    [ "$("$L/tvguard-fw" inspect)" = "$gate" ] || return 1
    "$L/tvguard-fw" sample >/dev/null || return 1
    if [ "$(cat "$D/remote-enabled" 2>/dev/null || :)" = 1 ]; then
        [ "$(curl --noproxy '*' -s --max-time 3 -o /dev/null -w '%{http_code}' 'http://127.0.0.1:18765/cgi-bin/tvg?action=status')" = 401 ] || return 1
    fi
}
snapshot() {
    mkdir -p "$B"
    chmod 700 "$B"
    S="$(mktemp -d "$B/$1-XXXXXX")"
    echo "快照 $S"
    cp "$C" "$S/config"
    cp "$D/agent-bridge.key" "$S/key"
    cp "$R" "$S/state"
    [ "$(field "$S/state" DATA_ROOT_MODE)" = persistent ] || die '当前数据并非持久模式'
    day="$(field "$D/state" TODAY)"
    if [ "$day" = "$(field "$S/state" TODAY)" ]; then
        [ "$(field "$S/state" USED_S)" -ge "$(field "$D/state" USED_S)" ] || die '内存观看时长低于磁盘记录'
    else
        floor_ok "$D/state" "$S/state" || die '日期衔接异常'
    fi
    set -- tvguard
    for d in tvguard-remote tvguard-cloudflared; do
        if [ -d "$M/$d" ]; then set -- "$@" "$d"; fi
    done
    (cd "$M"; tar -czf "$S/data.tar.gz" "$@")
    tar -tzf "$S/data.tar.gz" >/dev/null
    (cd "$S"; sha256sum config key state data.tar.gz > SHA256SUMS; sha256sum -c SHA256SUMS)
    sync
}
check_after() {
    [ "$(build)" = "$1" ] || die '版本不符'
    cmp -s "$S/key" "$D/agent-bridge.key" || die 'Agent 密钥发生变化'
    cmp -s "$S/expected" "$C" || die '配置发生意外变化'
    i=0
    until health; do
        i=$((i+1)); [ "$i" -lt 8 ] || die '服务、遥控或防火墙自检未通过'
        sleep 2
    done
    floor_ok "$S/state" "$R" && floor_ok "$S/state" "$D/state" || die '观看时长、模式或奖励核对失败'
    for rel in tvguard-cloudflared/token tvguard-remote/generation tvguard/remote-enabled tvguard/remote-lan-enabled; do
        if tar -tzf "$S/data.tar.gz" | grep -Fxq "$rel"; then
            tar -xOzf "$S/data.tar.gz" "$rel" | cmp -s - "$M/$rel" || die "配置不一致 $rel"
        fi
    done
    echo "PASS $(build) gate=$gate used=$(field "$R" USED_S)"
}
recover() {
    rc=$?
    trap - EXIT
    if [ "$rc" != 0 ] && [ "$paused" = 1 ]; then
        echo '操作未完成，保留快照。尝试恢复已安装服务，请检查版本及控制状态。' >&2
        for svc in tvguard tvguard-agent-bridge tvguard-remote tvguard-remote-watchdog; do
            /etc/init.d/"$svc" start 2>/dev/null || :
        done
    fi
    rmdir /var/run/tvguard-trial.lock || :
    exit "$rc"
}
action="$1"
storage
case "$action" in
    check) health || die '自检失败'; echo "PASS $(build) gate=$gate"; exit 0;;
    upgrade) source="$(build)"; case "$source" in "$old"|"$previous"|"$previous3"|v0.1.17-r4-n1-candidate|v0.1.18-r1-n1-candidate|v0.1.18-r2-n1-candidate) :;; *) die '仅支持从稳定 r27、0.1.17-r2/r3/r4 或 0.1.18-r1/r2 升级';; esac; target="$new";;
    rollback) [ "$(build)" = "$new" ] || die '仅支持从 v0.1.18-r3 回退'; target="$old";;
    *) die '使用 check / upgrade / rollback';;
esac
mkdir /var/run/tvguard-trial.lock || die '已有维护任务'
paused=0
trap recover EXIT
trap 'exit 1' HUP INT TERM
echo "77642bd8b1dccd4a6b0339cde583389a2f47fa754334ca5753a8bd24dcbc672a  $A" | sha256sum -c -
if [ "$action" = upgrade ]; then
    grep -Eq "^[0-9a-f]{64}  luci-app-tvguard_0[.]1[.]18-3_all[.]ipk$" candidate.sha256 || die "校验文件缺失"
    sha256sum -c candidate.sha256
    health || die '原服务异常，未升级'
    [ "$source" != "$old" ] || [ -z "$(get mac || :)" ] || die '原配置存在未知 MAC 项'
fi
"$L/tvguard-isolation-audit" | grep -qx ok || die '规则隔离检查未通过'
paused=1
for svc in tvguard-remote-watchdog tvguard-remote tvguard-agent-bridge tvguard; do
    if /etc/init.d/"$svc" running; then
        /etc/init.d/"$svc" stop
    fi
done
[ ! -d /var/run/tvguard.lock ] || die '计时器忙'
[ -s "$R" ] || cp "$D/state" "$R"
snapshot "$action"
"$L/tvguardctl" sync
floor_ok "$S/state" "$D/state" || die '持久化核对失败，未操作软件包' 
if [ "$action" = rollback ] && [ -n "$(get mac || :)" ]; then
    ip="$("$L/tvguard-device" check "$(get interface)" mac "$(get mac)")" || die '请唤醒电视，确认当前 IP 后再回退'
    [ "$(get enforce)" = 0 ] && [ "$(get allow_enforcement)" = 0 ] || die 'MAC 回退前请关闭控制和授权，避免误封'
    "$L/tvguard-fw" remove
    uci set "tvguard.main.ip=$ip"
    uci delete tvguard.main.mac
    uci commit tvguard
    "$L/tvguardctl" sync
fi
cp "$C" "$S/expected"
if [ "$action" = upgrade ]; then
    opkg install "./$N"
else
    opkg --force-downgrade install "./$A"
fi
[ "$(build)" = "$target" ] || die 'opkg 未切换到目标版本'
if ! cmp -s "$S/expected" "$C"; then
    cp "$S/expected" "$C.trial"
    mv "$C.trial" "$C"
    /etc/init.d/tvguard reload
fi
check_after "$target"
paused=0

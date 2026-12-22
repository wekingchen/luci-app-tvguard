#!/bin/sh
set -eu
t="$(mktemp -d)"
trap 'rm -rf "$t"' EXIT
cp -R root bridge ipkg htdocs tests "$t/"
cp -R profiles/n1/. "$t/"
cd "$t"
# Emulate the N1 preinst platform only in the disposable test tree.
mkdir "$t/mmc"
sed -i "s|/mnt/mmcblk2p4|$t/mmc|g;s|\\\$(uname -m)|x86_64|g" ipkg/preinst
if sh ipkg/preinst; then echo "accepted wrong architecture"; exit 1; fi
sed -i 's/= aarch64/= x86_64/' ipkg/preinst
for f in adaptive config-persistence controller daemon daily-report data-root enforcement init-service learning policy retention shadow soak; do
    sh "tests/test-$f.sh"
done
for f in admin-e2e cgi-e2e coldboot lifecycle watchdog; do
    python3 "tests/test-remote-$f.py"
done

#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
t="$(mktemp -d)"
trap 'rm -rf "$t"' EXIT
cp -R root htdocs scripts ipkg bridge "$t/"
cp -R profiles/n1/. "$t/"
rm -f "$t/root/lib/upgrade/keep.d/tvguard"
sed -i 's/ARCH="x86_64"/ARCH="all"/;s/x86_64 compatibility/N1 XFS/' "$t/scripts/build-ipk.sh"
printf '%s\n' usr/libexec/tvguard-fw-r27 usr/libexec/tvguard-isolation-audit-r27 >> "$t/scripts/package-executables.txt"
echo v0.1.17-r4-n1-candidate > "$t/root/usr/share/tvguard/build-id"
sh "$t/scripts/build-ipk.sh" 0.1.17 4
mkdir -p dist/n1
cp "$t"/dist/*.ipk dist/n1/

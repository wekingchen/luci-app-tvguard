#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
t="$(mktemp -d)"
trap 'rm -rf "$t"' EXIT
cp -R root htdocs scripts ipkg bridge "$t/"
cp -R profiles/n1/. "$t/"
rm -f "$t/root/lib/upgrade/keep.d/tvguard"
sed -i 's/ARCH="x86_64"/ARCH="all"/;s/x86_64 compatibility/N1 XFS/' "$t/scripts/build-ipk.sh"
echo v0.1.17-r1-n1-candidate > "$t/root/usr/share/tvguard/build-id"
sh "$t/scripts/build-ipk.sh"
mkdir -p dist/n1
cp "$t"/dist/*.ipk dist/n1/

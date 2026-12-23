#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
old=luci-app-tvguard_0.1.16-27_all.ipk
new=luci-app-tvguard_0.1.18-1_all.ipk
t="$(mktemp -d)"
trap 'rm -rf "$t"' EXIT
k="$t/tvguard-n1-v018-r1"
mkdir "$k"
cp "$1/$old" "$k/"
cp "dist/n1/$new" tools/n1-trial.sh "$k/"
(
    cd "$k"
    echo "77642bd8b1dccd4a6b0339cde583389a2f47fa754334ca5753a8bd24dcbc672a  $old" | sha256sum -c -
    sha256sum "$new" > candidate.sha256
)
tar -czf dist/TVGuard-N1-v018-r1.tar.gz -C "$t" tvguard-n1-v018-r1

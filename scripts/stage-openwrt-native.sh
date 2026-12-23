#!/bin/sh
# Stage a native OpenWrt image without silently overwriting core/Bridge files.
set -eu

src=$1
dst=$2
profile=$3
case "$profile" in x86|n1) ;; *) echo 'TVGuard: unsupported native build profile' >&2; exit 1;; esac
ipkg_dir="$src/ipkg"
test -d "$src/root" && test -d "$src/bridge/root" && test -d "$src/native/root"
test -d "$dst/root" || { echo 'TVGuard: missing staging root' >&2; exit 1; }

# Overlay only the explicit N1 variant, before adding collision-checked files.
if [ "$profile" = n1 ]; then
    cp -pR "$src/profiles/n1/root/." "$dst/root/"
    rm -f "$dst/root/lib/upgrade/keep.d/tvguard"
    sed 's/-x86-64-/-n1-/' "$src/root/usr/share/tvguard/build-id" > "$dst/root/usr/share/tvguard/build-id"
    ipkg_dir="$src/profiles/n1/ipkg"
fi
for subtree in bridge/root native/root; do
    find "$src/$subtree" -type f | while IFS= read -r file; do
        rel=$(printf '%s\n' "$file" | sed "s#^$src/$subtree/##")
        if [ -e "$dst/root/$rel" ] || [ -L "$dst/root/$rel" ]; then
            echo "TVGuard native package path collision: $rel" >&2
            exit 1
        fi
    done
    cp -pR "$src/$subtree/." "$dst/root/"
done

# Never embed generated credentials. Reuse tested runtime setup scripts.
install -d "$dst/root/usr/libexec"
install -m 0755 "$src/bridge/ipkg/postinst" \
    "$dst/root/usr/libexec/tvguard-agent-bridge-setup"
install -m 0755 "$ipkg_dir/postinst" \
    "$dst/root/usr/libexec/tvguard-package-postinst"

# Both packaging paths must ship exactly the same executable entrypoints.
while IFS= read -r file; do
    [ -n "$file" ] || continue
    if [ ! -f "$dst/root/$file" ]; then
        echo "TVGuard native package missing executable: $file" >&2
        exit 1
    fi
    chmod 755 "$dst/root/$file"
done < "$src/scripts/package-executables.txt"
if [ "$profile" = n1 ]; then
    chmod 755 "$dst/root/usr/libexec/tvguard-fw-r27" "$dst/root/usr/libexec/tvguard-isolation-audit-r27"
fi

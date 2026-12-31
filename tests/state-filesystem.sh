#!/bin/sh
set -eu
. "$1"
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
mkdir "$root/adb"
parent="$root/adb"
state="$parent/tailscale"
reject() {
    if prepare_state "$parent"; then
        echo "unsafe state accepted" >&2
        exit 1
    fi
}
prepare_state "$parent"
prepare_state "$parent"
for dir in "$state" "$state/home" "$state/tmp"; do
    test "$(stat -c %a "$dir")" = 700
done
touch "$state/tailscaled.state"
chmod 644 "$state/tailscaled.state"
prepare_state "$parent"
test "$(stat -c %a "$state/tailscaled.state")" = 600
ln "$state/tailscaled.state" "$state/alias"
reject
rm "$state/alias" "$state/tailscaled.state"
ln -s "$root/target" "$state/tailscaled.state"
reject
rm "$state/tailscaled.state"
mkfifo "$state/tailscaled.state"
reject
rm "$state/tailscaled.state"
touch "$state/tailscaled.sock"
reject
rm "$state/tailscaled.sock"
ln -s "$root/target" "$state/tailscaled.sock"
reject
rm "$state/tailscaled.sock"
chmod 777 "$state/home"
reject
chmod 700 "$state/home"
rmdir "$state/tmp"
ln -s "$root" "$state/tmp"
reject
rm "$state/tmp"
prepare_state "$parent"
chmod 777 "$parent"
reject
chmod 755 "$parent"
prepare_state "$parent"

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
for mode in 0660 0602 0666; do
    chmod "$mode" "$state/tailscaled.state"
    reject
    # A rejected state file must not be silently normalized.
    test "$(stat -c %a "$state/tailscaled.state")" = "${mode#0}"
done
chmod 600 "$state/tailscaled.state"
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

# Inherited set-ID bits on private root-owned directories must be cleared.
chmod 02700 "$state/home"
test "$(stat -c %a "$state/home")" = 2700
prepare_state "$parent"
test "$(stat -c %a "$state/home")" = 700

# Root-owned ancestor must still be protected.
chmod 777 "$root"
reject
chmod 700 "$root"
prepare_state "$parent"
echo "root filesystem fixtures passed"

# Android init's actual /data ownership and mode, not a mocked stat result.
# The runner must be privileged to create files owned by UID/GID 1000.
chown 1000:1000 "$root"
chmod 771 "$root"
prepare_state "$parent"
prepare_state "$parent"
test "$(stat -c %u:%g:%a "$root")" = 1000:1000:771
test "$(stat -c %u:%g:%a "$parent")" = 0:0:755
for dir in "$state" "$state/home" "$state/tmp"; do
    test "$(stat -c %u:%g:%a "$dir")" = 0:0:700
done
chmod 770 "$root"
prepare_state "$parent"
test "$(stat -c %u:%g:%a "$root")" = 1000:1000:770
echo "Android 0771 and 0770 ancestor fixtures passed"

# Reject unsafe Android parent modes and unrelated ownership/group.
for mode in 777 775 1771 2771 4771; do
    # GNU chmod otherwise preserves directory set-ID bits, which would
    # contaminate the next fixture even though the requested mode differs.
    chmod 00771 "$root"
    chmod "$mode" "$root"
    test "$(stat -c %a "$root")" = "$mode"
    reject
done
chmod 00771 "$root"
test "$(stat -c %a "$root")" = 771
echo "Android unsafe ancestor mode rejection fixtures passed"
chown 1000:1001 "$root"
reject
chown 1001:1000 "$root"
reject
chown 1000:1000 "$root"
prepare_state "$parent"

# The Android exception applies ONLY to the data ancestor.
chown 1000:1000 "$parent"
reject
chown 0:0 "$parent"
chmod 775 "$parent"
reject
chmod 755 "$parent"
chown 1000:1000 "$state"
reject
chown 0:0 "$state"
chown 1000:1000 "$state/home"
reject
chown 0:0 "$state/home"
chown 1000:1000 "$state/tmp"
reject
chown 0:0 "$state/tmp"
touch "$state/tailscaled.state"
chmod 600 "$state/tailscaled.state"
chown 1000:1000 "$state/tailscaled.state"
reject
chown 0:0 "$state/tailscaled.state"
prepare_state "$parent"

# Reject a symlink at either trusted ancestor, even to a valid directory.
# Use a separate fixture for the link so the trap never follows it.
ln -s "$parent" "$root/adb-link"
if prepare_state "$root/adb-link"; then
    echo "symlink adb parent accepted" >&2
    exit 1
fi
ln -s "$root" "$root/data-link"
if prepare_state "$root/data-link/adb"; then
    echo "symlink data ancestor accepted" >&2
    exit 1
fi
echo "Android system-owned filesystem fixtures passed"

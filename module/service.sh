#!/system/bin/sh
MODDIR=${0%/*}

# Record the actual Magisk service context before touching network state.
. "$MODDIR/selinux-report.sh" || exit 1
selinux_report >&2 || echo "tailscaled: SELinux diagnostics unavailable" >&2

. "$MODDIR/prepare-state.sh" || exit 1
prepare_state || { echo "tailscaled: unsafe state filesystem" >&2; exit 1; }
export TMPDIR=/data/adb/tailscale/tmp
umask 077

. "$MODDIR/prepare-ca.sh" || exit 1
prepare_ca_store || { echo "tailscaled: Android system CA store unavailable" >&2; exit 1; }

# Use the same lock inode as Android netd; never create a private fallback.
[ -f /system/etc/xtables.lock ] || exit 1
export XTABLES_LOCKFILE=/system/etc/xtables.lock
export PATH="$MODDIR/system/product/bin:/system/bin:/system/xbin"
sh "$MODDIR/magicdns.sh" attach || exit 1
export TS_DEBUG_FIREWALL_MODE=iptables
umask 077
exec "$MODDIR/system/product/bin/tailscaled" --statedir=/data/adb/tailscale --socket=/data/adb/tailscale/tailscaled.sock

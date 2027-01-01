#!/system/bin/sh
MODDIR=${0%/*}
export PATH="$MODDIR/system/product/bin:/system/bin:/system/xbin"
export XTABLES_LOCKFILE=/system/etc/xtables.lock
export TS_DEBUG_FIREWALL_MODE=iptables
umask 077
# Never delete the node identity, state directory or persistent lock inode.
# The daemon authenticates the private stop request, completes shutdown, and
# acquires the same lock for best-effort stale kernel-state cleanup.
if [ ! -f "$XTABLES_LOCKFILE" ] ||
   ! "$MODDIR/system/product/bin/tailscaled" --magisk-stop --statedir=/data/adb/tailscale --socket=/data/adb/tailscale/tailscaled.sock; then
    echo "tailscaled: uninstall cleanup failed; state preserved; reboot with old service disabled" >&2
    exit 1
fi

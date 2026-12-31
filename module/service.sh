#!/system/bin/sh
MODDIR=${0%/*}

. "$MODDIR/prepare-state.sh" || exit 1
prepare_state || exit 1

sh "$MODDIR/magicdns.sh" attach
export TS_DEBUG_FIREWALL_MODE=iptables
umask 077
exec "$MODDIR/system/product/bin/tailscaled" --statedir=/data/adb/tailscale --socket=/data/adb/tailscale/tailscaled.sock

#!/system/bin/sh
MODDIR=${0%/*}

. "$MODDIR/prepare-state.sh" || exit 1
prepare_state || exit 1

sh "$MODDIR/magicdns.sh" attach
exec "$MODDIR/system/product/bin/tailscaled"

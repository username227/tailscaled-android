#!/system/bin/sh
# Read-only diagnostics. Never modify SELinux policy or enforcement.
selinux_report() {
    printf 'SELinux enforcement: '
    /system/bin/getenforce || return 1
    printf 'Service execution context: '
    /system/bin/id -Z || return 1
    for path in /dev/net/tun /dev/socket/dnsproxyd /system/etc/xtables.lock \
        /data/adb/tailscale /data/adb/tailscale/home /data/adb/tailscale/tmp \
        /data/adb/tailscale/tailscaled.state /data/adb/tailscale/tailscaled.sock \
        /apex/com.android.conscrypt/cacerts /system/etc/security/cacerts; do
        if [ -e "$path" ] || [ -L "$path" ]; then
            /system/bin/ls -Zd "$path" || printf 'Cannot inspect label: %s\n' "$path"
        else
            printf 'Absent or inaccessible: %s\n' "$path"
        fi
    done
}

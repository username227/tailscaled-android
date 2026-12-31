#!/system/bin/sh
# Called by installation and boot; never follow a symlink at either path.
prepare_state() {
    [ "$(id -u)" = 0 ] || return 1
    for dir in /data/adb/tailscale /data/adb/tailscale/home; do
        [ ! -L "$dir" ] || return 1
        if [ ! -e "$dir" ]; then
            (umask 077; mkdir "$dir") || return 1
        fi
        [ -d "$dir" ] && [ ! -L "$dir" ] || return 1
        chown 0:0 "$dir" && chmod 0700 "$dir" || return 1
    done
}

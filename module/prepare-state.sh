#!/system/bin/sh
# Require trusted ancestors before touching persistent state.
prepare_state() {
    [ "$(id -u)" = 0 ] || return 1
    state_parent=${1:-/data/adb}
    state_dir="$state_parent/tailscale"
    for ancestor in "$(dirname "$state_parent")" "$state_parent"; do
        [ -d "$ancestor" ] && [ ! -L "$ancestor" ] || return 1
        [ "$(stat -c %u "$ancestor")" = 0 ] || return 1
        mode=$(stat -c %a "$ancestor") || return 1
        [ "$((0$mode & 022))" = 0 ] || return 1
    done
    for dir in "$state_dir" "$state_dir/home" "$state_dir/tmp"; do
        [ ! -L "$dir" ] || return 1
        if [ ! -e "$dir" ]; then
            (umask 077; mkdir "$dir") || return 1
        fi
        [ -d "$dir" ] && [ ! -L "$dir" ] || return 1
        [ "$(stat -c %u "$dir")" = 0 ] || return 1
        mode=$(stat -c %a "$dir") || return 1
        [ "$((0$mode & 022))" = 0 ] || return 1
        chown 0:0 "$dir" && chmod 0700 "$dir" || return 1
    done
    state_file="$state_dir/tailscaled.state"
    [ ! -L "$state_file" ] || return 1
    if [ -e "$state_file" ]; then
        [ -f "$state_file" ] || return 1
        [ "$(stat -c %u "$state_file")" = 0 ] || return 1
        [ "$(stat -c %h "$state_file")" = 1 ] || return 1
        chmod 0600 "$state_file" || return 1
    fi
    state_socket="$state_dir/tailscaled.sock"
    [ ! -L "$state_socket" ] || return 1
    if [ -e "$state_socket" ]; then
        [ -S "$state_socket" ] || return 1
        [ "$(stat -c %u "$state_socket")" = 0 ] || return 1
    fi
}

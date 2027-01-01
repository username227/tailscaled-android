#!/system/bin/sh
# Android init owns /data as system:system (1000:1000), normally mode 0771.
# Trust this specific Android ancestor, not arbitrary non-root directories.
# /data/adb and all Tailscale-owned directories retain the stricter root policy.
# stat emits octal digits; mksh does not interpret a leading zero in
# arithmetic as octal in its default mode. Convert explicitly with printf
# (supported by both Android mksh and Magisk BusyBox ash).
state_mode_decimal() (
    mode=$(stat -c %a "$1") || return 1
    case "$mode" in
        [0-7]|[0-7][0-7]|[0-7][0-7][0-7]|[0-7][0-7][0-7][0-7]) ;;
        *) return 1 ;;
    esac
    printf '%d\n' "0$mode"
)

prepare_state() (
    [ "$(id -u)" = 0 ] || return 1
    state_parent=${1:-/data/adb}
    state_dir="$state_parent/tailscale"
    data_parent=$(dirname "$state_parent") || return 1

    [ -d "$data_parent" ] && [ ! -L "$data_parent" ] || return 1
    owner=$(stat -c %u:%g "$data_parent") || return 1
    mode=$(state_mode_decimal "$data_parent") || return 1
    # Decimal masks: 18 = 0022, 505 = 0771, 448 = 0700.
    case "$owner" in
        0:*)
            [ "$((mode & 18))" = 0 ] || return 1
            ;;
        1000:1000)
            # Allow Android's 0771 or a more restrictive mode with owner
            # rwx. In particular, no world write, world read or special bits.
            [ "$((mode & ~505))" = 0 ] || return 1
            [ "$((mode & 448))" = "448" ] || return 1
            ;;
        *)
            return 1
            ;;
    esac

    [ -d "$state_parent" ] && [ ! -L "$state_parent" ] || return 1
    [ "$(stat -c %u "$state_parent")" = 0 ] || return 1
    mode=$(state_mode_decimal "$state_parent") || return 1
    [ "$((mode & 18))" = 0 ] || return 1

    for dir in "$state_dir" "$state_dir/home" "$state_dir/tmp"; do
        [ ! -L "$dir" ] || return 1
        if [ ! -e "$dir" ]; then
            (umask 077; mkdir "$dir") || return 1
        fi
        [ -d "$dir" ] && [ ! -L "$dir" ] || return 1
        [ "$(stat -c %u "$dir")" = 0 ] || return 1
        mode=$(state_mode_decimal "$dir") || return 1
        [ "$((mode & 18))" = 0 ] || return 1
        # An explicit leading zero clears inherited set-ID directory bits
        # with GNU chmod as well as Android's chmod. Verify the result.
        chown 0:0 "$dir" && chmod 00700 "$dir" || return 1
        [ "$(stat -c %u:%g:%a "$dir")" = 0:0:700 ] || return 1
    done
    state_file="$state_dir/tailscaled.state"
    [ ! -L "$state_file" ] || return 1
    if [ -e "$state_file" ]; then
        [ -f "$state_file" ] || return 1
        [ "$(stat -c %u "$state_file")" = 0 ] || return 1
        [ "$(stat -c %h "$state_file")" = 1 ] || return 1
        mode=$(state_mode_decimal "$state_file") || return 1
        # Do not trust contents that a non-root account could have modified.
        [ "$((mode & 18))" = 0 ] || return 1
        chmod 0600 "$state_file" || return 1
    fi
    state_socket="$state_dir/tailscaled.sock"
    [ ! -L "$state_socket" ] || return 1
    if [ -e "$state_socket" ]; then
        [ -S "$state_socket" ] || return 1
        [ "$(stat -c %u "$state_socket")" = 0 ] || return 1
    fi
)

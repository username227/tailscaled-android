SKIPUNZIP=0

bin_dir="$MODPATH/system/product/bin"
# A failed permission operation or missing binary must abort installation,
# not leave a partial module that is reported as installed.
for binary in tailscaled xtables-legacy-multi rsync; do
    [ -f "$bin_dir/$binary" ] && [ ! -L "$bin_dir/$binary" ] ||
        abort "Missing or invalid packaged binary: $binary"
done
for binary in tailscaled xtables-legacy-multi rsync; do
    set_perm "$bin_dir/$binary" 0 0 0755 ||
        abort "Cannot set executable permissions: $binary"
done

install_alias() {
    alias_path="$bin_dir/$2"
    # Never follow a pre-existing directory while creating an alias.
    [ ! -d "$alias_path" ] || [ -L "$alias_path" ] || return 1
    ln -sfn "$1" "$alias_path" && [ -L "$alias_path" ] &&
        [ "$(readlink "$alias_path")" = "$1" ]
}
install_alias tailscaled tailscale || abort "Cannot install tailscale alias"
install_alias xtables-legacy-multi iptables || abort "Cannot install iptables alias"
install_alias xtables-legacy-multi ip6tables || abort "Cannot install ip6tables alias"

. "$MODPATH/prepare-state.sh" || abort "Cannot load state preparation"
prepare_state || abort "Cannot secure Tailscale state and SSH home"

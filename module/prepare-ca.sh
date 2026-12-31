#!/system/bin/sh
# Select only the Android system trust store. Optional prefix is for tests.
prepare_ca_store() {
    ca_root=${1:-}
    ca_apex="$ca_root/apex/com.android.conscrypt/cacerts"
    ca_legacy="$ca_root/system/etc/security/cacerts"
    if [ -d "$ca_apex" ]; then
        ca_dir=$ca_apex
    else
        ca_dir=$ca_legacy
    fi
    # Do not silently fall back from an existing but unusable APEX store.
    [ -d "$ca_dir" ] && [ -r "$ca_dir" ] && [ -x "$ca_dir" ] || return 1
    ca_found=
    for ca_file in "$ca_dir"/*; do
        if [ -f "$ca_file" ] && [ -r "$ca_file" ] && [ -s "$ca_file" ]; then
            ca_found=1
            break
        fi
    done
    [ "$ca_found" = 1 ] || return 1
    # Go's Linux crypto/x509 honors these overrides. Disable bundle discovery.
    SSL_CERT_FILE=/dev/null
    SSL_CERT_DIR=$ca_dir
    export SSL_CERT_FILE SSL_CERT_DIR
}

#!/bin/sh
set -eu
. "$1"
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
legacy="$root/system/etc/security/cacerts"
apex="$root/apex/com.android.conscrypt/cacerts"
if prepare_ca_store "$root"; then exit 1; fi
mkdir -p "$legacy"
printf fixture > "$legacy/12345678.0"
SSL_CERT_FILE=/untrusted
SSL_CERT_DIR=/untrusted
prepare_ca_store "$root"
test "$SSL_CERT_DIR" = "$legacy"
test "$SSL_CERT_FILE" = /dev/null
mkdir -p "$apex"
if prepare_ca_store "$root"; then exit 1; fi
printf fixture > "$apex/abcdef12.0"
prepare_ca_store "$root"
test "$SSL_CERT_DIR" = "$apex"
rm "$apex/abcdef12.0"
touch "$apex/empty.0"
if prepare_ca_store "$root"; then exit 1; fi
rm -rf "$apex"
prepare_ca_store "$root"
test "$SSL_CERT_DIR" = "$legacy"

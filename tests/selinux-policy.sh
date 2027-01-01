#!/bin/sh
set -eu
module=$1
for script in "$module"/*.sh; do
    sh -n "$script"
done
# No policy overrides or permissive-mode commands in shipped scripts.
test ! -e "$module/sepolicy.rule"
if grep -En '(^|[[:space:]/;])(setenforce|magiskpolicy|supolicy|chcon|restorecon)([[:space:];]|$)' "$module"/*.sh; then
    echo "Unexpected SELinux policy or label mutation" >&2
    exit 1
fi

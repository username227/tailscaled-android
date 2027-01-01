#!/bin/sh
set -eu
module=$1
# The service must not install DNS hooks; uninstallation must use the
# scoped protected daemon command and keep identity and the lock inode.
if grep -Eq 'magicdns\.sh|iptables[[:space:]].*-(A|I|N|F)' "$module/service.sh"; then
    echo "service modifies the firewall before daemon ownership" >&2
    exit 1
fi
if grep -Eq '(^|[[:space:]/;])(killall|pkill|rm)([[:space:];]|$)' "$module/uninstall.sh"; then
    echo "uninstall uses an unscoped kill or removes state" >&2
    exit 1
fi
grep -F -- '--magisk-stop' "$module/uninstall.sh" >/dev/null
if sh "$module/magicdns.sh" attach; then
    echo "unsafe legacy DNS attach accepted" >&2
    exit 1
fi
if sh "$module/magicdns.sh" detach; then
    echo "unverified legacy DNS detach accepted" >&2
    exit 1
fi

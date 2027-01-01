# Exclusive daemon lifecycle — checkpoint 1.20

The Linux-built module requires root and uses one fixed persistent flock inode,
`/data/adb/tailscale/.magisk.lock`, independent of state, socket and tun flags.
The daemon itself takes the lock before any networking cleanup, including
a manual launch and `--cleanup`. A busy lock fails without changing global
networking state. The private directory and the root/system Android ancestors
are checked, and symlinked, non-regular, multi-link or inadequately protected
lock files are refused. The inode is never unlinked by installation or
uninstallation. SIGKILL/crash releases the kernel lock; it does not itself
clean kernel network state. Only cooperating builds share the lock.

A normal owner listens on a separate private Unix stop socket, mode 0600,
and checks kernel peer UID zero. `tailscaled --magisk-stop` is the explicit
module stop operation: request cancellation, wait up to 45 seconds for the
lock, then take exclusive ownership and perform cleanup. It never sends a
signal by process name or guesses a PID. The socket and lock are reserved
paths, and the daemon refuses state/socket overrides aliasing them.
The startup goroutine is joined and a late backend shut down before the
lock is released. Failed backend construction closes any completed engine;
normal shutdown follows upstream LocalBackend shutdown. The service does
not install DNS NAT rules before it starts.

Router Up rolls back owned policy rules on failed initialization, including
partial dual-stack rules. Failure during initial firewall activation aborts
before new routes/addresses are applied and attempts removal of the partial
hooks/chains. Shutdown attempts link, policy, firewall and throw-route
cleanup independently and reports joined errors. Event callbacks are stopped
without holding the router mutex, avoiding a possible deadlock. Startup and
exit also attempt the existing best-effort cleanup; that upstream cleanup
logs errors rather than guaranteeing atomic removal. Active-mode transition
recovery, full route-table ownership, IPv6 capability probing, verification
of all firewall cleanup results and conntrack state remain checkpoint 1.22
and device qualification. SIGKILL leaves kernel state until subsequent
exclusive cleanup or reboot. No new DNS interception is installed at all
through checkpoint 1.21; see [Android DNS](android-dns.md).

## Migration and uninstallation

Do not run this alongside the original rooted Tailscale module or another
uncooperative Linux Tailscale daemon. Disable the old service/module, save
the node state by a trusted root-only backup, and reboot before first
installation. Ensure an independent local recovery path, not SSH over
the tunnel being replaced. The known older LocalAPI socket under `run/`
differs from the current socket path; do not adopt an unknown listener.
Read-only preflight refuses a live known/requested socket, a foreign
policy rule at the reserved priority or referencing table 52, or an
old `magicdns` NAT chain. It does not infer ownership from a similar
name or mark, and never deletes the unidentified legacy rules.
Preflight is not a proof that every possible older implementation has
stopped; do not try to bypass it. Legacy rules that persist across reboot
need separate ownership verification before migration.

Uninstall uses the module's own binary and its scoped stop operation,
never `killall`. It intentionally **preserves** persistent node state,
SSH home, lock inode and credentials for reinstallation; deletion requires
a separately deliberate action after shutdown. If ownership, stop or read-only preflight fails, it reports failure, keeps state, and requests a reboot with
the old service disabled. A Magisk removal hook cannot guarantee that
Magisk itself aborts removal on script failure. No force-kill fallback. As noted above the inherited global kernel cleanup is best effort and its actual results still require validation.

CI exercises a real competing process and lock release on process death,
peer-authenticated stop and waiting for the lock, unsafe/symlinked/hardlinked
paths, live/stale sockets, legacy rule detection, simulated partial
firewall activation and dual-stack Up rollback, and cleanup despite
injected failures. The tests do not touch host iptables. Android SELinux,
actual flock support on the device's filesystem, service removal behavior,
actual kernel cleanup and migration remain unqualified on physical hardware.

## Checkpoint 1.24 — packaged hook regression fixtures

The installer refuses missing/symlinked binaries and aborts when setting
permissions or creating aliases fails. The package-level chroot fixtures
run the shipped scripts with a fake daemon, checking startup failure/retry,
missing shared lock rejection, failed/successful scoped stop and
preservation of the persistent state and lock inode. See
[package validation](package-validation.md) for the scope; this does not
replace Magisk or Android kernel qualification.

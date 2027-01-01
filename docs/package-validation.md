# Checkpoint 1.24 — package and regression validation

The development-branch validation workflow now requires all of the following
before publishing an **experimental CI artifact**, not a release:

- Build the locked static ARM64 daemon with forward-only, zero-fuzz patch
  application (including the vendor netlink patches). Exact-context offsets
  are permitted; reversed, skipped and fuzzy patches are not.
- Run every `TestMagisk*` regression in the touched Go packages, with verbose
  output and bounded timeouts. Retain the selected upstream Linux regressions
  and the real privileged LocalAPI Unix peer credential check from 1.23.
- Build the complete Magisk ZIP through the same default flake package as the
  normal module builder. All module builds (including outside this workflow)
  validate the actual archive with its version, exact file list, original
  script bytes, CRCs, Unix modes, equality with the explicit upstream pin,
  and three static little-endian AArch64 ELF
  executables. Absolute/traversal paths, duplicate or unexpected entries,
  symlinks, shared-library dependencies and missing binaries are refused.
  The validator itself has positive and negative metadata fixtures.
- On the native ARM64 CI runner, run only the packaged daemon, CLI, iptables,
  ip6tables and rsync version queries, plus the checkpoint 2.5
  [utility capability and local rsync transfer checks](networking-utilities.md).
  The daemon and CLI must report the exact pinned version on their first
  output line (not a substring match). No real daemon or firewall changes
  on the runner; transfer fixtures are
  temporary local files, with no SSH or remote peers.
- Run the packaged shell hooks in a disposable privileged chroot with a
  pinned static BusyBox and a realistic root/system-owned Android directory
  layout. The fixture supplies Magisk's `set_perm` and `abort` functions and
  uses a daemon test double, never the real daemon or firewall programs as
  root. It exercises missing binaries, permission and alias errors, install,
  reinstall, unsafe state rejection, missing shared xtables lock, daemon
  startup failure and retry, uninstall failure and successful scoped stop.
  It checks the exact daemon arguments, private TMPDIR, PATH, backend,
  umask, inode preservation, and node identity and SSH home preservation.

The ZIP keeps exactly the three needed binaries; aliases are created by
the installer, which now aborts on binary, permission or alias failure.
The archive marks the installer and service/uninstall entry points
executable. The test BusyBox and privileged test executables are not
part of the module.

A green CI run is a **host/package qualification**, not proof of Android
compatibility. The chroot does not invoke Magisk's actual manager/recovery
installer or mount overlays, exercise Android SELinux labels, run real
Android TUN/netlink/iptables operations, or establish migration safety on a
device. The Go suites use controlled fault injection for kernel startup
rollback and lifecycle recovery, not a physical kernel. No claim of a
release-ready build is made. Those remain the first real-device
qualification checkpoint (1.25).

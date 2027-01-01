# Magisk filesystem layout

The Linux-built Magisk binaries always default to /data/adb/tailscale/tailscaled.state and /data/adb/tailscale/tailscaled.sock, independent of directory existence, distro detection, HOME or TMPDIR. The service explicitly supplies the state directory and socket, and sets umask 077. Upstream explicit CLI overrides remain available. Existing state and socket paths are retained to avoid migration and client incompatibility. The state directory also contains the SSH home and upstream VarRoot data. Runtime socket remains in the protected state directory for compatibility; moving it to a separate run directory is deferred until module migration is designed. Installation and service still require prepare-state.sh. This does not establish SELinux compatibility or validate arbitrary pre-existing files; those are later filesystem/security checkpoints. The targeted Go test verifies absolute defaults and environment independence; device validation and explicit override integration tests remain outstanding.

## Checkpoint 1.15 (historical; corrected by 1.19 below)

Installation and service preparation now require root-owned, non-group/world-writable ancestors and state directories. Existing unsafe directory ownership or write permissions are rejected instead of repaired. State files must be regular, root-owned, single-link files and are restricted to 0600. Existing socket paths must be root-owned Unix sockets, not symlinks or regular files. The service uses a private 0700 TMPDIR and sets umask before firewall setup. CI runs root-owned filesystem fixtures using sudo. Existing paths are unchanged. The optional parent argument is a test seam; production callers supply none.

This is startup validation, not a race-proof filesystem sandbox. It assumes trusted root and protected /data/adb ancestry; arbitrary nested VarRoot files, live socket ownership and replacement, direct manual daemon launches, uninstall lifecycle and SELinux remain separate review/qualification items. No existing state is deleted or migrated.

## Checkpoint 1.19 — Android ancestor compatibility

Checkpoint 1.15 incorrectly applied Linux root ownership and group-write restrictions to the Android data partition. AOSP init creates /data as system:system (UID/GID 1000:1000), mode 0771. The immediate ancestor of /data/adb now accepts that exact owner/group and mode (or a more restrictive subset with owner rwx); root-owned non-group/world-writable ancestors also remain supported. Special bits and world-read/write permissions are not allowed for the system-owned exception. The exception never applies to /data/adb or any Tailscale-owned directory. Neither Android ancestor is modified. Private directory normalization explicitly clears inherited set-ID bits and verifies the resulting root:root 0700 metadata.

Existing root-owned state files must also be non-group/world-writable before permissions are normalized to 0600. Unsafe files are refused, not silently trusted or deleted. This is not proof of historical confidentiality or integrity of migrated state. Existing shell-home contents, direct manual launches and comprehensive migration/lifecycle protection remain separate review items.

The mandatory root CI test uses genuine 1000:1000 ownership and 0771 permissions on a temporary Android-layout ancestor, checks idempotence and unchanged ancestor metadata, and rejects unsafe modes, incorrect owners/groups, symlinks and application of the exception to the adb/state/home directories. Root-owned fixtures continue to exercise the existing protections and reject writable state files without silently changing them.

## Checkpoint 1.23 — validate direct daemon launches

Before startup, the daemon itself validates the protected root, private SSH
home and temporary directory, state file, requested socket parents, and
the existing managed certificate/Taildrop directories. State must be a
root-owned regular single-link file with mode 0600 if present. Existing
managed directories and files must be root-owned, not group/world-writable,
and not symlinks, special files or hard-linked regular files. User-managed
SSH home and temporary contents are not recursively inspected. The daemon
does not repair unsafe metadata or follow links; module preparation still
normalizes the default state layout.

Explicit state, statedir and socket flags still parse normally, but actual
Magisk startup restricts filesystem overrides to canonical absolute paths
inside the pre-existing protected tree. This deliberately disallows blanket
upstream external-path and remote-provider overrides; `--state=mem:` remains
available with a private socket. Existing normal/legacy state paths remain
unchanged. State and socket paths cannot coincide. Private storage validation
does not establish historical integrity or confidentiality of old contents,
nor does it defend against another trusted root process modifying the tree.

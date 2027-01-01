# Android SSH environment

Checkpoint 1.7 uses only exact allowlisted Android system PATH entries from init, with a deterministic fallback and duplicate removal. The protected root home selects this policy before the upstream PATH override. The standard system directories are always included, including /product/bin for Magisk executables. Android shell sessions skip Linux login/su and use the existing direct incubator path. Existing upstream environment forwarding restrictions remain in force. Tests cover malformed PATH, read failure, duplicates, root environment and login selection. Mount trust, SELinux, actual interactive/noninteractive/SFTP behavior and full forwarded-environment review remain for device qualification and phase-one review.

## Checkpoint 1.23 — SSH identity and session hardening

Platform detection no longer depends on the state directory. The static
Linux process detects Android through platform markers; the decision is
cached for that process. Both the SSH parent and the incubator enforce the
canonical root account, UID/GID 0, supplementary groups exactly [0],
protected home and /system/bin/sh. The direct-exec fallback is disabled on
Android; the incubator skips Linux PAM/login/su and logind integration,
checks home ownership and mode, confirms credentials and supplementary
groups, and refuses a missing or unusable home instead of falling back to /.
The initial environment includes fixed Android runtime paths (APEX paths
only when present) and private TMPDIR. Explicit policy-forwarded application
variables remain available, but cannot replace these runtime/identity paths,
SSH metadata or loader/shell control variables; locale and TERM are subject
to normal safety validation. SFTP continues to use the embedded server.

Root SSH/SFTP is intentionally full device access, not a home-directory
sandbox; authorization still uses the tailnet SSH policy. No SELinux
permissive fallback is introduced. CI runs identity/env regression tests and
the existing upstream Linux SSH session tests. Android qualification still
requires real root/non-root policy attempts, commands, interactive PTY,
SFTP transfers, rsync in both directions, home/environment/group checks,
agent forwarding if used, LocalAPI access, and inspection of SELinux denials
on an enforcing device. CI does not substitute for these device tests.

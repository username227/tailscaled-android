# Checkpoint 1.25 — Android host metadata

The first physical startup on the Moto g84 succeeded with SELinux enforcing,
a root daemon, a private state directory and 0600 state/LocalAPI/stop
socket/lock metadata. The LocalAPI responded. However, the existing
Android node's migrated state could not reconnect: coordination reported
that the OS had changed since the last connection. The Linux-targeted
daemon's upstream hostinfo constructor uses the build target via
`version.OS()`, reporting Linux on this Android device.

Patch 0018 uses the existing runtime Android detector and the upstream
Hostinfo constructor hook to report Android only on an Android host.
It obtains Android release and model from the absolute system getprop
binary when available, removes inappropriate Linux distro/desktop fields,
and leaves missing values unset. Other Linux builds keep their original
metadata. The process still runs as GOOS=linux for networking, SSH, and
other Linux implementation paths; no global GOOS override is used.
The real Hostinfo constructor and positive/negative platform cases are
covered by mandatory CI tests.

This is an accurate platform metadata correction, not a new authentication
mechanism. No coordination authorization, ACL, or Tailnet Lock/signature
checks are weakened. The original state, module and network-lock directories
remain protected in the rollback backup. Preserve the existing node identity
and re-test with the corrected build before considering forced login or
state removal. If a new identity is required, it must be authorized by the
tailnet administrator and, when Tailnet Lock is enabled, signed by a trusted
signing node. The device reconnect and signature status are still unverified.

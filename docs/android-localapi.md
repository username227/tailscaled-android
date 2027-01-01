# LocalAPI security — checkpoint 1.17

The Magisk Linux build requires an authenticated Unix socket actor with a
kernel-derived UID of zero before any ipnserver HTTP endpoint is served,
including server-status and CONNECT. Missing credentials, non-Unix
connections, non-root UIDs and synthetic actors are rejected. Existing
upstream authorization remains in place for accepted root peers. Operator
settings and certificate UID overrides cannot grant non-root access through
this gate. The protected 0700 state directory remains the filesystem boundary.

This deliberately chooses root-only access for the initial CLI. The future
GUI must use a separately reviewed privileged broker or explicit root
execution, not a world-accessible LocalAPI socket. This does not secure
optional debug listeners or unrelated HTTP servers; service does not enable
a debug listener. Actual socket mode, peer credentials, SELinux and root CLI
operation require device tests. CI tests the UID decision and rejection
before backend initialization; it does not simulate a successful real root
connection or all API operations.

## Checkpoint 1.23 — real peer credentials and private listener

The Magisk daemon now binds its own Unix socket within the protected storage
tree and explicitly sets mode 0600; generic Linux safesocket behavior would
otherwise widen permissions to 0666. A lifecycle-locked listener refuses
non-socket paths, symlinks, unsafe ancestors and live existing sockets.
The normal and legacy socket locations remain supported when their parent
directories are already safe. Root-only peer credential authorization is
still required, even if socket permissions are accidentally relaxed.

CI exercises the actual HTTP handler and ConnContext over a Unix socket.
The Nix sandbox test verifies rejection of its non-root UID; a separate test
binary (not in the shipped module) runs on the CI host under sudo and checks
both UID 0 and an actual child process running as UID/GID 65534. The test
deliberately opens fixture permissions to exercise the peer gate rather than
merely the filesystem gate. Authenticated CONNECT receives Linux's normal
405 response; unauthenticated requests receive 401. This verifies the gate,
not all LocalAPI functionality or Android SELinux permissions.

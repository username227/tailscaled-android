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

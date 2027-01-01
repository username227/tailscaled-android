# Android routing netlink compatibility — checkpoint 1.13

The pinned Tailscale netlink implementation is patched after Nix copies the
fixed-output Go vendor tree, preserving the upstream vendor hash. The patch
applies with zero fuzz against github.com/tailscale/netlink (4d49adab4de7).
It covers the routing backend used for Magisk policy rules, interface
addresses, links and routes.

- Routing snapshots (RTM_GETRULE, RTM_GETADDR, RTM_GETLINK and RTM_GETROUTE
  with NLM_F_DUMP) are only successful after NLMSG_DONE. An ACK alone,
  a receive error, an overrun or an unexpected message cannot certify
  a partial snapshot. Older kernels may return an empty DONE payload.
- NLM_F_DUMP_INTR invalidates the entire snapshot. Interrupted dumps
  are drained through the terminal message before the result is discarded.
  Standalone read-only routing dumps may retry at most twice, each on a
  fresh socket and sequence number. Mutation requests and shared sockets
  are not automatically retried. Timeout and permission failures propagate.
- Recvmsg detects truncated datagrams; malformed error/status payloads and
  route attributes return errors rather than panicking or returning partial
  data. An unpadded final attribute is accepted; incomplete padding is not.
  Unterminated string attributes no longer cause a slice panic. Socket
  initialization errors close the newly created socket.
- The policy reconciliation and address cleanup paths already propagate
  discovery errors instead of mutating state based on an incomplete list.
  This patch does not change rule selectors, routing tables, firewall marks,
  Android interface ownership, or the separate mdlayher netlink monitor.

The mandatory Nix check phase runs the vendored TestMagiskNetlink regressions
using simulated kernel responses. Live Android behavior, actual kernel
permission/SELinux policy, shared-socket recovery and routing-table ownership
are still subject to device qualification. As of checkpoint 1.21 the certificate-store regression tests run directly
in the daemon derivation alongside the other Go package checks.

## Checkpoint 1.22 — bounded I/O and notification parsing

Routing requests have a single five-second monotonic I/O budget across send,
receive, shared socket lock acquisition and permitted interrupted-dump retries.
Use nonblocking I/O with polling rather than repeatedly resetting receive
timeouts. Old sequence replies cannot certify a new dump; mutation requests
are not replayed automatically. The marked route probes use fresh sockets
for each family, and the event monitor invalidates the address duplicate
cache after receive failure. Rule delete notifications decode real
fib_rule_hdr/FRA attributes, avoiding interpretation as route attributes and
truncation of extended Android table IDs. This is not a proof of recovery
from arbitrary shared kernel-socket corruption or Android notification loss.

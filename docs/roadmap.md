# Development roadmap — release and update amendment

**Decision (2026-12-31):** Decouple the Magisk module's release lifecycle from
that of the patched Tailscale runtime. This is a required part of the roadmap
before public stable distribution, not an optional convenience feature.
This amendment supplements the existing checkpoint sequence; it does not
renumber or mark any of the remaining functionality and qualification work
complete.

## Current baseline (checkpoint 1.25, complete)

On a Moto g84 5G running LineageOS 24 / Android 17 and Magisk 31.0 with
SELinux enforcing, the patched 1.104.7 build starts after reboot and has
successfully migrated the original node state and local Tailnet Lock
authority data. The existing tailnet address, account and authorization
were retained without another login or signature. The coordination
console reports Android 17, connected, and SSH enabled. Native Tailscale
SSH root access and a Nemo SFTP transfer of approximately 340 MB at
6.8–7.1 MB/s succeeded. This matches the user's recollection of the best
speeds from previous rooted Android modules, but does not demonstrate
long-term performance consistency or general device compatibility.
The local CLI still displays Linux for the local node; Android-wide
MagicDNS remains disabled pending its lifecycle review. These and the
remaining roadmap requirements are outside this device qualification.

On January 1, 2027, bidirectional IPv4 and IPv6, public connectivity,
DNS, direct peer connections, live DERP traffic and Wi-Fi/cellular
handoffs were verified. The graceful stop removed the tunnel and sockets,
and restarting with Magisk BusyBox restored SSH and the original addresses.
Two restart issues were identified: native Android shell permission
arithmetic and the full-table IPv6 filter capability probe failing on
Android vendor matches (quota2). The permission conversion now uses
explicit octal parsing and passed the protected-state fixtures under both
shells on the device. The IPv6 probe now checks only the INPUT and FORWARD
chains on Android. Source-level regression tests passed; the rebuilt
runtime still needs real-device verification of both firewall families
after graceful restart. The subsequent rebuilt runtime booted successfully,
retained its original IPv4/IPv6 addresses, and passed bidirectional ICMP,
direct peer connectivity, root-only LocalAPI, down/up and graceful daemon
shutdown/restart checks. IPv6 INPUT and FORWARD hooks were removed on stop
and restored on restart, and IPv6 traffic resumed. The restart exposed a
benign legacy ip6tables diagnostic when an already-removed jump target
returned exit status 2. Cleanup now requires both this exact target error
and a separate read-only confirmation that the owned chain is absent;
other errors remain visible.

**Final qualification (2027-01-01): PASS.** The build from commit
`03561ec140795e769b26dedb7dac5ab080709955` passed the configured CI suite
([run 53148909105](https://github.com/username227/tailscaled-android/actions/runs/53148909105))
and its Magisk ZIP was installed via USB ADB. The active binary SHA-256
matched the artifact (`0a7b5b30659770a9bf5fb2d7610d747c129f2864465f19e068681153bc851d56`).
On reboot the original node addresses and protected state were retained;
SELinux remained enforcing and non-root LocalAPI access was denied.
Graceful SIGTERM removed the tunnel and both IPv4/IPv6 INPUT and FORWARD
Tailscale chains. Starting the service again restored both families' hooks
and IPv6 routing without the previous missing-target cleanup diagnostic.
Bidirectional IPv4 and IPv6 ICMP succeeded with zero packet loss in the
short verification samples, and a direct peer connection was confirmed.
Checkpoint 1.25 is complete for this device and tested configuration;
this does not establish compatibility with other devices or long-term stability.

## Phase 2 — build infrastructure (original numbered sequence)

The original seven-phase roadmap remains controlling. Phase 1 was expanded
through 1.25; the independent runtime amendment is incorporated into the
remaining numbered checkpoints, not a parallel replacement roadmap.

| Checkpoint | Original objective | Status |
|---|---|---|
| 2.1 | Audit existing Nix configuration and GitHub workflows | **Complete** — [audit](build-infrastructure-audit.md) |
| 2.2 | Evaluate Nix versus conventional Go cross-compilation | **Complete** — [decision: retain Nix and native ARM64 CI](build-method-decision.md) |
| 2.3 | Reproducible ARM64 builds | **Complete** — [native ARM64 rebuild gate passed](arm64-reproducibility.md) |
| 2.4 | Android and 16 KiB page-size compatibility | **Complete** — [native CI and 4 KiB device smoke passed; 16 KiB runtime qualification untested](android-page-size.md) |
| 2.5 | Networking utilities | **Complete** — [audit, device checks and expanded native package smoke passed](networking-utilities.md) |
| 2.6 | GitHub Actions compilation and regression testing, including dedicated patch-applicability checks | **Complete** — [consolidated validation and dedicated patch gates passed native CI](ci-validation.md) |
| 2.7 | Latest stable Tailscale source and dependency pinning | In progress — [independent pin passed CI; 1.106.7 candidate rebased, native CI and device qualification pending](upstream-pinning.md) |
| 2.8 | Versioned Magisk ZIPs and independent runtime packaging/compatibility metadata | Pending |

Phase 2 acceptance: CI can produce a validated installable Magisk module
from pinned upstream source without end-user compilation. Produce separate
runtime payloads from the same validated inputs, with independent module
and runtime revisions; live runtime selection and secure updating are
subsequent module/release work, not prerequisites for the 2.1 audit.

## Release architecture (planned)

- **Module release:** Independent, monotonic Magisk module version and
  versionCode. Includes the installer, service/stop hooks, launchers,
  permissions, update verifier, compatibility information and a known-good
  initial Tailscale runtime. Update this ZIP only when module infrastructure
  or bundled non-Tailscale dependencies require a new version, not just
  because a new upstream Tailscale version exists. Provide the Magisk
  updateJson manifest for module updates.
- **Runtime release:** Independent upstream version plus a project patch/build
  revision; publish a signed, architecture-specific runtime payload.
  The current build uses a single multicall executable (tailscaled, with
  a tailscale alias). Preserve this pairing and dispatch behavior, or if
  the layout changes, treat the CLI and daemon as one indivisible versioned
  payload. Do not replace iptables, rsync or the module's scripts during
  ordinary runtime updates.
- Keep both release streams in this repository, with distinct tags,
  assets, metadata and compatibility checks. A module may bundle a newer
  runtime when it is itself released, but ordinary users should not need
  to reinstall or reboot for a routine binary upgrade. Build a fresh full
  installation ZIP containing the latest validated runtime for new users,
  without incrementing the module version/versionCode or triggering Magisk
  update notifications for binary-only changes. Keep published artifacts
  immutable by using distinct runtime-versioned installer assets.
- Keep the runtime outside the mounted Magisk system overlay in a
  root-owned, privately controlled location, separate from persistent node
  state, with stable module-provided entry points and a transactional
  version selector shared by the daemon and CLI. Retain a known-good
  fallback. Do not attempt to overwrite a mounted overlay executable in
  place or use binaries from Termux/user-writable directories as root.
  Confirm the layout, execution permissions and SELinux behavior on real
  devices before adopting it. Module installation, reinstallation and
  uninstallation must handle the runtime without damaging node state.

## Development checkpoints to incorporate into the existing sequence

Perform the release architecture and updater work within the original
numbered phases, after the relevant prerequisites and before stable
release. A–D below are acceptance-criteria groupings, not additional
execution checkpoints. Incorporate them without skipping original work:

- **A (packaging and compatibility):** 2.3/2.5/2.8 establish the build and
  artifact contract; Phase 3's module structure, secure installation,
  migration, identity preservation, boot, supervision and stop/uninstall
  (3.1–3.7) incorporate protected runtime storage and selection. 3.9 changes
  synchronized versioning to independent compatible versions; 3.10 keeps
  Magisk update metadata for module infrastructure releases only.
- **B (automated upstream integration):** existing Phase 5 (5.1–5.9) covers
  stable release detection, pinning, patch conflicts, regression checks,
  notes/checksums, immutable publication, separate signed runtime manifest
  and module metadata, failed-release refusal and rollback policy.
- **C (Magisk Action/updater):** Phase 3 module infrastructure (secure install,
  lifecycle, diagnostics, versioning and metadata) defines the trusted
  local interface; Phase 5 adds authenticated release fetching, transactional
  update/activation and rollback against the qualified release pipeline.
  Termux remains optional, not a dependency.
- **D (qualification/release gate):** Phase 6 still includes clean install,
  migration, identity, reboot/network transitions, Magisk update (6.5),
  rollback/disable/uninstall (6.6), resources/suspend, documentation and
  first production release. Expand 6.5–6.6 to test binary-only Magisk Action
  updates without reboot and failed-update recovery separately from module
  updates. Phase 4 Android networking/DNS and Phase 7 companion app remain
  unchanged by this amendment.

The original Phase 3, 4, 5, 6 and 7 checkpoints remain in force; this mapping
changes their relevant acceptance criteria only.

### A. Separate packaging and explicit compatibility contract

- Define the module/runtime compatibility version, supported architectures,
  minimum module version and state migration constraints; support a separate
  project build revision even when upstream version is unchanged.
- Build independently versioned runtime artifacts and the complete initial
  installation ZIP from the same pinned Nix inputs and patch set.
- Validate entry points, alias dispatch, ELF architecture, static linkage,
  patched version and exact archive metadata. Preserve licensing and source
  provenance. Add package, upgrade/install and negative compatibility tests.
- Implement root-controlled runtime selection, fallback and service wiring;
  maintain existing scoped daemon lifecycle and shared xtables lock.

### B. Automated upstream integration and release publication

- Run a scheduled and manually dispatchable GitHub Actions workflow that
  discovers new **stable** upstream Tailscale releases (not prereleases).
  Resolve and pin verified upstream source and dependencies, retaining
  reproducible build input records and the exact project patch revision.
- Apply all patches forward-only with zero fuzz; fail closed on patch,
  source verification, dependency, build, regression, package, security
  or compatibility failures. Do not silently drop patches or tests.
- Run the relevant upstream regressions, project tests, packaged lifecycle
  checks and upgrade tests. Require appropriate real-device qualification
  for changes outside the validated compatibility envelope. Automated host
  tests alone do not establish device compatibility.
- On success automatically publish an immutable runtime release, signed
  metadata (including payload digest, size, architecture, version,
  compatibility and provenance), checksums and release notes. Promote
  the update manifest only once all assets and validation are complete.
  Keep the last validated release available; failures must leave the
  previous manifest untouched and be visible as failed CI runs.
- Use protected release credentials and least-privilege workflows; ensure
  untrusted workflow inputs and pull requests cannot publish updates or
  obtain signing secrets. Define key rotation/revocation, anti-rollback
  policy and safe release withdrawal before enabling automatic publication.
  The independent Magisk update manifest is changed only for module releases.

### C. Magisk Action and optional Termux runtime updater

- Provide a module-owned `action.sh` as the primary user-facing binary update
  entry point in Magisk. It invokes the same secure updater as the optional
  command-line interface, displays progress, installed/latest versions,
  no-update status, success or failure and rollback results. No Termux
  installation or reboot is required for ordinary binary updates.
- Supply a module-owned root entry point (proposed command:
  `su -c tailscale-update`) for checking installed/latest versions,
  downloading and applying a compatible runtime. The user invokes the
  device update explicitly; automatic publication does not imply unattended
  installation on users' phones.
- Use trusted transport and verify authenticated release metadata against a
  trusted key or equivalent pinned release trust policy before accepting a
  payload. A checksum alone is not sufficient authentication. Verify asset
  size/digest, version, architecture, compatibility and expected contents.
  Reject untrusted paths, symlinks, special files, archive traversal and
  unapproved downgrades. Never execute a remotely downloaded shell script.
- Stage the complete versioned runtime on the same protected filesystem,
  using a private staging directory and an update lock. Do not allow
  concurrency with install, uninstall or another updater. Download and
  validate before stopping the working daemon. Do not trust the caller's
  PATH, environment or Termux-owned executable paths in the root operation.
- Use the authenticated scoped stop mechanism and acquire exclusive lifecycle
  ownership before changing the selected payload. Switch the entire version
  atomically, launch using the correct Magisk service environment, verify
  both CLI and daemon versions and local readiness, and confirm connectivity
  within defined bounds. Reboot should not be required for ordinary binary
  updates. Ensure the updater can finish or recover without depending on a
  live Tailscale SSH session (which will disconnect during restart).
- Preserve node identity, keys, Tailnet Lock data, SSH home/host identity,
  configuration, lock inode and filesystem protection. No automatic logout,
  key reset or weakening of authorization. Account for state-format changes:
  define supported rollback compatibility and protect pre-update state
  where needed. Never claim rollback safety merely because old executables
  can be restarted.
- On failed startup or verification, recover the last known-good runtime
  and safe compatible state using the same scoped lifecycle. Provide
  interruption/power-loss recovery, persistent status, explicit rollback
  and bounded errors; retain an independent recovery path.

### D. Qualification and public release gate

- Exercise normal upgrades, same-upstream patch revisions, version
  compatibility refusal, unknown architecture, bad signatures/digests,
  interrupted downloads and activation, concurrent operations,
  low storage, partial payload, daemon stop/start failures, failed
  health checks, rollback and recovery after reboot.
- On enforcing Android hardware, demonstrate an actual binary-only
  update without reboot or reauthentication/re-signing; verify the same
  node address, root-only LocalAPI, native SSH/SFTP, routing/firewall
  ownership, DNS behavior and continued service startup after reboot.
  Test independent module updates, retained runtime selection, reinstall
  and uninstall/rollback behavior. Document limitations on supported
  devices and architectures.
- Test the actual Magisk Action button on enforcing Android, including
  successful update, no update available, verification failure, interrupted
  execution and rollback. Verify parity with the optional Termux entry point.
- Document ordinary installation, runtime version checking/updating,
  separate module updates, safe local recovery, logs, security policy
  and release channels. Enable automatic publication only once the
  above gates and existing roadmap release requirements are satisfied.

No automatic publishing, updater implementation or release is enabled by
this roadmap amendment itself.

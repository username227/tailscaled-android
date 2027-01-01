# Upstream regression coverage — checkpoint 1.8

The pinned v1.104.5 source is patched by the Nix build before compilation. Mandatory checkPhase runs the existing Magisk tests and selected upstream regressions: all osuser tests; SSH policy, PATH template, root identity and environment transport/filtering tests; legacy iptables chain/hook/base/SNAT/loopback/CGNAT tests; pure router utilities and magicsock port updates.

This is an initial expansion, not full upstream suite qualification. The upstream router command-runner lifecycle tests (RouterStates, AddRemoveRules, RuleDeletedEvent, Set and CleanUp cases) require a netlink dependency seam and updated expected Android policy. Do not run those against the host kernel as a substitute for mocks. The UBNT-specific test is not meaningful for this Android-only build. nftables tests are outside the supported backend; the explicit rejection test remains mandatory. SSH integration/recording tests, full path override integration and privileged kernel tests are not yet qualified. Patch application is exercised by Nix; zero fuzz is not yet enforced. Track these gaps before marking checkpoint 1.8 fully complete. No upstream test source is deleted or weakened by this change.

Second expansion: enforce zero-fuzz patch application through Nix patchFlags and run upstream SSH authentication-flow and recording integration tests with a five-minute timeout. These exercise the Linux test harness, not the Android device. Router lifecycle adaptation and explicit override integration remain open. If strict patch application fails, refresh context against the pinned source rather than allowing fuzz.

Run 18 reached SSH integration tests with strict patch application enabled but failed with missing sleep and getent. Add native check-only coreutils/getent and use the Nix test PATH through the upstream Linux SSH PATH override. Android root sessions ignore that override by design. No runtime package additions or test exclusions. Revalidate in CI.

Run 19 resolved getent availability but the sandbox account has /noshell. A check-phase-only getent wrapper substitutes the real bash path only for the current build account's exact name/UID and /noshell field, preserving other results and exit status. No production account lookup changes. CI must verify the fixture and integration tests.

Run 20 passed all selected tests, including the five upstream SSH integration tests and zero-fuzz patch application.

Third expansion: add patch 0007, wiring a per-router policy backend and sysctl writer. Production still rejects the command-only backend and uses raw netlink and the real sysctl writer. Simulated router tests use a protocol-tag-capable kernel rule fixture; the expected Android marks, guarded connmark restore and policy identity replace desktop Linux fixtures. Run the upstream RouterStates, RuleDeletedEvent, AddRemoveRules, Set/address-orphan and cleanup helper tests. The former privileged RuleDeletedEvent and AddRemoveRules cases now exercise the actual router methods with simulated policy state, including assertions for preservation and restoration. Additional Magisk tests cover IPv6 change, duplicate Set, Close, delayed restoration after Close, and production command-backend refusal. The original privileged DelRouteIdempotent, live debug/feature probes, and UBNT-specific policy test remain outside this unprivileged Android-focused check phase. Real kernel and on-device verification are still outstanding.

The explicit state directory, state-file precedence, ephemeral state and socket flags now exercise the daemon's actual flag registration and state resolver; the CLI's real root flag parser verifies explicit socket-only selection. These are parser/resolver tests, not an end-to-end daemon startup or device connection. This expansion must pass CI before checkpoint 1.8 can be accepted.

## Checkpoint 1.24 — complete package CI gate

All fork-specific `TestMagisk*` tests in the patched packages are now
selected by prefix instead of maintaining a per-test allowlist, including
the vendor netlink tests, with verbose output and bounded timeouts. The
existing selected upstream suite and privileged LocalAPI host test are
retained. The development workflow additionally builds and validates the
full ZIP and its shipped hooks; see [package validation](package-validation.md)
for the scope and explicit real-device limitations.

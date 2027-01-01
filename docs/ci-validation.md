# Checkpoint 2.6 — strict patch applicability and CI validation

**Status (2027-01-01): complete.** Native ARM64 CI passed for commit
`5d9be20` ([run 53192891346](https://github.com/username227/tailscaled-android/actions/runs/53192891346)). This is validation, not an automated updater or
release workflow. The pinned upstream source and module version are
unchanged. Checkpoint 2.5's expanded utility gate passed on run 53191033542.

## One qualified CI path

Retain the existing SSH patch validation workflow filename and native
Ubuntu 24.04 ARM64 runner. Its single validation job covers development
integration branches, master on eventual integration, pull requests
targeting those branches, and manual dispatch. No release, schedule,
secrets, OIDC token, third-party Niks3 cache, force-push or lock-update bot
is involved. The two dormant inherited workflow files are removed on this
development branch so they will not provide an alternative unchecked
master/PR build or weekly staging operation after integration. There is no
change to repository settings, protected branches, existing master, or
external automation. Upstream version detection, lock updates, signing,
publication and rollback remain Phase 5 work.

- Actions are pinned to resolved 40-character commits of the previously
  used major tags (checkout v4, cachix/install-nix-action v31,
  upload-artifact v4); token permission is contents read, checkout does
  not persist credentials, and PRs use pull_request, not pull_request_target.
- The lock is never updated by build commands; the committed lock file is
  checked unchanged before artifact publication. Nix and runner patch
  versions still follow the installed tool/runner image; pinning action
  revisions is not independent runner-image reproducibility.
- The existing package and reproducibility tests, shell invariants, real
  privileged LocalAPI tests, fork-specific and selected upstream Go
  regressions, package smoke and isolated hook tests remain mandatory.
  No claim is made that the full upstream suite passed.
- Only successful non-PR validation jobs upload a module ZIP, labeled
  experimental. Patch and reproducibility evidence can be retained on
  failures or PRs; no release or update manifest is published.

## Dedicated checks before compilation

The flake exports two small JSON manifest derivations:

1. **patchSourceManifest:** The actual unpatched, fixed-output Nixpkgs
   Tailscale source, inherited upstream patches followed by the project's
   ordered main patch list, and the build's strict patch flags. Realize and
   check this first so a source conflict is reported before dependency
   vendoring/daemon compilation.
2. **patchVendorManifest:** The actual buildGoModule fixed-output
   goModules vendor tree, scoped to github.com/tailscale/netlink, and the
   same ordered vendor patches used by postConfigure. A vendor hash or
   realization failure fails the gate rather than downloading a substitute.

Both use the same pinned version, patch lists and flags as the real build.
A Nix assertion checks that all repository .patch files appear exactly
once in the explicit project or vendor inventory. The patched compilation
still applies those patches itself; the preflight cannot replace that
build, Go regressions, or later native package gates.

The Python checker copies the immutable input source to a temporary,
writable directory. It applies patches sequentially using GNU patch
with batch mode, -p1, --fuzz=0 and --forward. Exact-context offsets are
permitted (and reported); fuzzy, conflicted, reversed and already-applied
patches fail. Each patch has a SHA-256, stage/order, return code, status
and log. The first failing patch stops the gate; subsequent patches
remain not_attempted. Build input realization logs and JSON/per-patch
reports are uploaded before compilation, even on failures. A missing
manifest/failed fixed-output dependency realization is itself a hard
failure with the Nix realization log.

## Local evidence

- All nine strict-patch fixtures pass with real GNU patch, covering ordered
  application, exact-context offsets, conflicting/reversed/fuzzy patches,
  invalid flags, missing/duplicate/empty patch inventory, preserving the
  input and not attempting later conflicting patches.
- The cached pristine Tailscale v1.104.7 checkout, together with the two
  inherited GitHub commit diffs and the 20 project patches, passed the
  ordered source preflight (22 patches). Both vendor patches passed
  against the cached netlink module at 4d49adab4de7. The original
  Nixpkgs fetchpatch2-normalized bytes and actual fixed-output dependency
  tree must still be validated by native CI; the local evidence is not a
  replacement for that.
- Validated workflow YAML, trigger/permission structure, exact action
  commit pins, and explicit patch inventory. Nix is unavailable on the
  local Arch machine, so native evaluation and compilation were performed
  in the passing run 53192891346.

The release/compliance and branch protection policy are still open
requirements; no repository-level policy is changed during this checkpoint.

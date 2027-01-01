# Checkpoint 2.7 — independent upstream source and dependency pinning

**Status (2027-01-01): independent 1.104.7 pin passed native CI; latest
stable 1.106.7 candidate is rebased on a separate branch, with native CI
and device qualification pending.** The integration branch retains the
qualified 1.104.7 pin.

## Independent pin

[upstream/tailscale.json](../upstream/tailscale.json) is the single
reviewed upstream source/dependency pin:

- Canonical upstream repository, exact stable version/tag and peeled
  40-character Git commit, rather than a moving branch or tag-only ref.
- Nix fixed-output SHA-256 source and Go vendor hashes plus raw SHA-256
  checks of pristine go.mod and go.sum and the upstream VERSION.txt.
- Explicit ordered base patch commit/source hashes, followed by the same
  strict project and vendor patch inventories. The initial two inherited
  patches are retained using the exact pinned Nixpkgs recipe hashes; when a
  candidate already includes them, dropping them requires explicit review.
  No duplicate or incompatible inherited patch is silently skipped.

The integration baseline v1.104.7 annotated tag resolves to
`cbc74fe48ef1b1649f69a4d9a602319427e25102`. Its original source and vendor
hashes are carried over unchanged from the qualified
[pinned Nixpkgs recipe](https://github.com/NixOS/nixpkgs/blob/fdb172e03e6c52cf87946f380838e5ee65f4f856/pkgs/by-name/ta/tailscale/package.nix);
go.mod/go.sum hashes were independently read from that exact cached Git
commit. Nix now fetches the source by peeled commit and verifies its
content. Native CI run [53196203905](https://github.com/username227/tailscaled-android/actions/runs/53196203905) passed using the independent pin.

Nixpkgs remains locked to the current toolchain, build recipe, native
iptables/rsync dependencies and check infrastructure. Its Tailscale
package's version, source, vendor hash and inherited patch list are
overridden by the explicit pin. Upstream source upgrades do not require
a broad flake.lock change, and a separate reviewed Nixpkgs upgrade does
not implicitly select a different Tailscale source. The inherited Go
toolchain/build recipe must still be compatible with the source.

No Git submodule, committed upstream source tree or vendored dependency
checkout is needed; only the pin and fork patches are stored in this
repository. Nix fetches and verifies the content on a build.

## Stable candidate policy

Use the [official GitHub latest release record](https://api.github.com/repos/tailscale/tailscale/releases/latest)
and cross-check the Android version on the
[official stable package track](https://pkgs.tailscale.com/stable/).
Accept only a published, non-draft, non-prerelease numeric version
without suffix, with even minor number per
[Tailscale release track documentation](https://tailscale.com/docs/reference/tailscale-client-versions),
and matching stable track. Even-minor release candidates are also possible,
so parity alone is insufficient. If the sources disagree, fail closed.
An equal version is no update; never automatically downgrade.

January 1, 2027 observation: GitHub latest release v1.106.7
([release](https://github.com/tailscale/tailscale/releases/tag/v1.106.7)),
published 2026-12-16, is neither draft nor prerelease; official Android
stable package reports 1.106.7. Linux ARM64 packages on that page report
1.106.6, so platform rollouts need not have identical version numbers.
This Android project uses the Android stable track as its release
confirmation. The candidate tag peels to
`d2641f8fb86254fe12d145ff57e6846603ef0257`; its Go requirement remains
1.27.4 and its netlink module version remains 4d49adab4de7.

Downloaded only the candidate source by that commit to a temporary local
directory, then ran the strict project-patch preflight. The **first**
project patch, `0001-linuxfw-relocate-fwmark-bits-for-netd.patch`, failed
hunk 3 in `wgengine/router/osrouter/router_linux.go`; all subsequent
project patches were not attempted. This is a real conflict, not evidence
that all later patches would conflict. The unqualified candidate source
and Go hashes were not promoted or guessed. The new source needs a reviewed
rebase, regression qualification and fresh source/vendor content hashes
before eligibility. The independent pin deliberately preserves v1.104.7
on the integration branch.

### Candidate rebase

All 20 project patches and both netlink vendor patches now pass strict
forward application without fuzz against the 1.106.7 source and the
unchanged netlink revision. Five project patches (0001, 0007, 0010,
0011 and 0019) required rebasing. The merged router changes retain the
new upstream src_valid_mark opt-out and injectable sysctl writer; the
firewall changes preserve the upstream IPv4-only fallback when IPv6
backend initialization fails, alongside the Android-specific IPv6 filter
probe and iptables lock timeout. The remaining project patches were initially byte-identical.
Native CI [run 53200244424](https://github.com/username227/tailscaled-android/actions/runs/53200244424)
verified both patch stages and vendor hash, then found that the DNS
forwarder now returns a structured Response rather than raw bytes.
Patch 0015 now wraps successful Android DNS packets in that structure
without DoH metadata, preserving SERVFAIL/REFUSED racing semantics;
its regression test also checks the new response structure. A fresh
native run is required.
Both former inherited base fixes are present: a6cffd0 is an ancestor;
the empty supplementary-groups correction and its regression test are
incorporated in the new source. The new recipe needs neither base patch.
The candidate adds the upstream IPv6 initialization and empty-groups
regression tests to the mandatory check phase.

The candidate source/vendor hashes are taken from the exact
[Nixpkgs 1.106.7 recipe](https://github.com/NixOS/nixpkgs/blob/11059ad89cac3bcc4be50a035eeceb52e0545eec/pkgs/by-name/ta/tailscale/package.nix).
The source NAR hash and pristine go.mod/go.sum hashes were independently
verified against the downloaded commit. The local environment could not
fetch new Go modules, so native CI must verify the vendor hash and build
against the unchanged locked toolchain. No candidate phone installation
or promotion has occurred.

## Gates and later automation

- Validate the JSON schema, canonical hashes, commit/tag/version, exact
  version policy and base patch uniqueness. CI also cross-checks the raw
  source VERSION.txt and dependency hashes against the actual Nix source
  manifest before applying patches.
- Preserve the explicit pin in the patch evidence. The Nix package
  validator requires the ZIP filename version to match the pin; archive
  contents, CLI and daemon version output must agree exactly. Native
  compilation, strict patch/vendor preflight, actual package smoke,
  reproducibility and unchanged lock/pin files remain mandatory.
- The offline candidate-selection helper accepts a supplied upstream release
  JSON record and confirmed Android stable version. It neither contacts
  upstream nor changes the pin. Local fixtures test valid pins, malformed
  hashes, mismatched source content, stable candidate selection, no
  update, downgrades, unstable, draft/prerelease and disagreement.
- In Phase 5, the automation will query upstream, resolve the exact
  annotated tag to its commit, compute/verify new Nix source and Go vendor
  hashes from that candidate on a native builder, review inherited patch
  inventory, and propose a new pin on a candidate branch. An approved,
  successfully qualified candidate can be promoted; any patch, hash,
  test or packaging failure retains the last known-good pin. Computing
  content hashes for a new candidate is not a production fallback to a
  fake hash. No timer, release workflow, runtime updater or automatic
  promotion is implemented here.

The independent pin passed native CI on the integration branch. The
rebased latest stable candidate remains separate until native CI and
device qualification pass; promotion remains open.

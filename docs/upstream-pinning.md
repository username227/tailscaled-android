# Checkpoint 2.7 — independent upstream source and dependency pinning

**Status (2027-01-01): pinning and selection gate implemented, native CI
pending.** The qualified 1.104.7 baseline remains active. Latest stable
candidate 1.106.7 was checked and blocked by a patch conflict; it is not
built, published or installed as part of this checkpoint.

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

The active v1.104.7 annotated tag resolves to
`cbc74fe48ef1b1649f69a4d9a602319427e25102`. Its original source and vendor
hashes are carried over unchanged from the qualified
[pinned Nixpkgs recipe](https://github.com/NixOS/nixpkgs/blob/fdb172e03e6c52cf87946f380838e5ee65f4f856/pkgs/by-name/ta/tailscale/package.nix);
go.mod/go.sum hashes were independently read from that exact cached Git
commit. Nix now fetches the source by peeled commit and verifies its
content. Native CI must confirm the same source hash is valid for the
commit URL and realize the exact vendored dependencies.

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
before eligibility. The independent pin deliberately preserves v1.104.7.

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

The explicit pin mechanism and candidate rejection are implemented. The
active version is intentionally not the latest while the newer candidate
is blocked. Native CI is needed to confirm commit-based fetching and
the existing qualified build; actual latest-version migration remains open.

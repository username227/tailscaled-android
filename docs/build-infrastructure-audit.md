# Checkpoint 2.1 — audit existing Nix configuration and GitHub workflows

**Status: complete (2027-01-01).** Audit only: no build, installer, runtime,
workflow, GitHub settings or release behavior is changed by this checkpoint.
The audited baseline is `28ba567c848b8d8cd7514c8196051219ad51dfa4` on
`fix/android-firewall-marks`; the preceding physical-device qualification
used `03561ec140795e769b26dedb7dac5ab080709955`.

## Scope and evidence

- Inspected `flake.nix`, `flake.lock`, all three workflow definitions,
  module installation/lifecycle scripts, package validator, CI fixtures,
  and the locked [Nixpkgs Tailscale recipe](https://github.com/NixOS/nixpkgs/blob/fdb172e03e6c52cf87946f380838e5ee65f4f856/pkgs/by-name/ta/tailscale/package.nix).
- Checked remote branch divergence, Actions workflow registration and run
  status, repository workflow permissions and branch protection read-only.
- Both [qualification run 53148909105](https://github.com/username227/tailscaled-android/actions/runs/53148909105)
  and [roadmap-only follow-up run 53158524768](https://github.com/username227/tailscaled-android/actions/runs/53158524768)
  completed successfully. The former produced the device-qualified ZIP.
- Re-ran the 10 package-validator rejection/positive fixtures, shell
  lifecycle and SELinux invariants, and full structural validation on the
  downloaded qualification ZIP: all passed. Nix is not installed on the
  local Arch host, so no independent local Nix rebuild was performed.
  CI evidence is not a claim of a second independent bit-identical build.

## Nix baseline

| Area | Current implementation | Audit result |
|---|---|---|
| Locked inputs | Nixpkgs commit `fdb172e03e6c52cf87946f380838e5ee65f4f856` plus NAR hash `sha256-FKcFwQDYBpP/Du2RTIXeZiiQusrYANP09opFfNZqIHw=` | Pinned; retention and explicit upgrade policy still required. |
| Upstream source/dependencies | Recipe resolves Tailscale `1.104.7`, `buildGo127Module`, source hash `sha256-6bCZpWZY4IYF5Vz/a65naqAa83IIPvmk2yuqet317n8=`, vendor hash `sha256-IJ0m56UP0RyMBE5eQeQ082EMJZfvrgE37lfPHE2ujCA=`. Two inherited upstream patches are individually hashed. | Good provenance basis. The version is inherited from Nixpkgs, not an independent stable-release selection policy (2.7/5). |
| Architecture | Only `packages.aarch64-linux` exposed; `pkgsStatic`, Linux Go build, CGO disabled by upstream recipe; `ts_include_cli` multicall binary. | Working ARM64 build; no Android NDK or other architecture promised. Evaluate build approach and requirements at 2.2–2.4. |
| Patch application | 20 ordered project patches appended to Nixpkgs patches; `-p1 --fuzz=0 --forward`; two netlink vendor patches applied inside copied vendor tree with the same strict flags. | Working gate in native build; dedicated patch-applicability report/matrix and dependency-update failures belong to 2.6. |
| Regressions | Mandatory checkPhase selects `TestMagisk*` across affected packages, explicit upstream cases, DNS and SSH integration, and emits a separate privileged LocalAPI test output. | Configured tests passed. Not the full upstream suite; existing nftables fixture differences from relocated marks are outside the Android iptables-only backend and were reproduced on the pre-0020 baseline. Do not label the full upstream suite green. |
| Utilities | `xtables-legacy-multi` static, shared Android `/system/etc/xtables.lock` configured, static rsync with `--disable-idn`; Nix store references removed from daemon and rsync. Aliases and exact package list validated. | Device-tested on current phone; inventory versions, licensing, linkage and OS compatibility at 2.5. |
| Package | Sorted file list, fixed timestamps, `zip -X`, exact entry and mode validation, ELF static checks and reproducible-input intent. | Good baseline. No two independent clean rebuilds compared; no package-level 16 KiB verifier or provenance attestation; runtime and module versions coupled. |

### Binary observations from qualified artifact

Module ZIP `tailscaled-magisk-1.104.7.zip`, SHA-256
`e096ee9c650085b626369dd40bfe1fb444c19b7fe1186e9f35795d83dd66640d`.
GitHub Actions artifact ID `18406086528` is the outer artifact container,
not the same ZIP byte stream. The inner module contains 12 entries, all
with a normalized 1980-01-01 ZIP timestamp. All three program files passed
existing ELF architecture/static validation. The PT_LOAD headers of each
binary were inspected: alignment `0x10000` (64 KiB) and file offset/virtual
address congruence modulo 16 KiB for both load segments in each binary.
This is encouraging static evidence only; actual page-size/Android runtime
behavior and a mandatory compatibility test remain 2.4. No new phone test
was performed for this audit.

| File | Bytes | SHA-256 |
|---|---:|---|
| `tailscaled` | 41,951,304 | `0a7b5b30659770a9bf5fb2d7610d747c129f2864465f19e068681153bc851d56` |
| `xtables-legacy-multi` | 981,384 | `52c6e8b8292657389be24630622f8fcb9bce1cd5703b171d30e0f4151bb0aa28` |
| `rsync` | 6,975,080 | `463a266d801fe8f7e86cd32e04671a5156cd9c5883c8d161ba1b3a0f3873d476` |

## Workflow audit

| Workflow | Trigger and behavior | Findings |
|---|---|---|
| `ssh-patch-validation.yml` | Pushes to two development branches, manual dispatch; native Ubuntu ARM64 24.04; `contents: read`; locked Nix daemon/package/test-shell builds, real Unix-peer test, package rejection paths, version smoke and chroot hook checks, then experimental artifact upload. | Only workflow currently registered as active in Actions API. This is the working validation gate; it is branch-specific and not a universal PR/release gate. Actions referenced by version tags rather than immutable commit IDs, apt and runner image can vary, Nix substitutions may reuse an existing successful derivation rather than independently execute a fresh build. |
| `build.yml` | Inherited master push/PR/manual workflow; Ubuntu ARM64 26.04; Nix installer and third-party Niks3 cache, build default module, upload ZIP. | No run on master found in the retrieved history; not listed as registered active at audit time. Uses moving `@main` action refs, external `https://niks3.usertam.dev`, `id-token: write` including its PR trigger, and does not explicitly enforce unchanged lock file or execute the post-build privileged/packaged gate. Do not use as trusted release workflow without review; no evidence the upstream cache is configured for this fork. |
| `staging.yml` | Inherited weekly/manual lock update: GitHub App credentials, cherry-pick non-bot commits from `origin/staging`, `nix flake update`, force-push staging branch and create PR. | Not registered active in API at audit time, and no remote `staging` branch in clone. Upstream bot-name filter and App secret assumptions are inherited, not a proven fork setup. Missing staging ref/failed `git rev-list` in process substitution may be obscured by `mapfile` success. Broad lock updates do not guarantee detection of every latest stable Tailscale tag. No release publication, signing, last-good manifest or rollback. Do not run it as-is to test; redesign at 2.6/5. |

Repository Actions settings at audit time: enabled, actions allowed without
mandatory SHA pinning, default token permissions read, PR approval disabled.
Neither queried branch (`master`, `fix/android-firewall-marks`) was marked
protected by the branch API. No settings or secrets were changed. Whether
separate organization ruleset restrictions apply was not established. The
remote `master` at `31dbccf5aeaee0f04ff71e7269e7ef7449108a04` is 54 commits
behind the audited branch (no diverging master-only commits), and does not
contain Phase 1 corrections or the experimental validation workflow. All
qualified results apply to the development branch, not master. No merge,
release or publishing permission is implied by this audit.

## Gaps to address in the original numbered sequence

| Priority | Finding and acceptance action | Checkpoint |
|---|---|---|
| High | Select Nix vs ordinary Go cross-compilation with documented trade-offs; preserve the working build until a replacement is demonstrated. | 2.2 |
| High | Independently rebuild matching inputs; record toolchain, static dependencies, source/patch hashes and output digests; define what reproducible means (binary and archive). | 2.3 |
| High | Extend ELF validation for 16 KiB segment alignment and run appropriate Android runtime qualification; cannot infer full support from this artifact or one 4/16 KiB device. | 2.4 |
| Medium | Verify versions and exact required tool inventory, shared lock, licensing and static linkage for iptables and rsync; avoid replacing them during runtime-only updates. | 2.5 |
| High | Consolidate native ARM64 gate for PRs and intended integration branches; pin action SHAs/permissions and runner/toolchain assumptions, review/remove unneeded third-party cache and OIDC, enforce locked inputs and strict patch/applicability tests, separate release from validation. Establish review/protection policy before release; no silent fallback to unvalidated assets. | 2.6 / Phase 5 |
| High | Explicitly resolve stable upstream tags and pinned dependency/source hashes; do not rely solely on the broad Nixpkgs staging update. | 2.7 / 5.1–5.3 |
| High | Package immutable architecture-specific runtime payload separately; package module ZIP independently with compatible seed, exact manifests, version/revision and distinct archive names. Current `module.prop` uses upstream version and constant `versionCode=1`; current ZIP lacks license/notice entries despite notices in repo. Include appropriate notices in artifacts and validate exact archive metadata. | 2.8 / 3.9–3.10 |
| High | Root-controlled runtime selection, lifecycle, verified Magisk Action, preserved state, safe rollback; no Termux prerequisite or routine reboot. | Phase 3 / 5 / 6 |

Checkpoint 2.1's outcome is an evidence-based audit, not resolution of
all the identified gaps. Phase 2 remains open. The next numbered item is
2.2 (evaluation of build methods). See the updater amendment and explicit
phase mapping in [roadmap.md](roadmap.md).

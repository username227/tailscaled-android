# Checkpoint 2.2 — Nix versus conventional Go cross-compilation

**Status: complete (2027-01-01). Decision: retain Nix as the single canonical
build and release pipeline, with native ARM64 CI for qualification.** This
checkpoint evaluates the alternatives; it does not change the compiler,
workflow, runtime, updater or device installation. The basis is the 2.1
[audit](build-infrastructure-audit.md) at commit
`5f27d84265b3a70fe5c268589a5908a9cfe5e4fc`.

## What we are actually choosing

The options are not Nix versus Go as languages or compilers. Nix already
invokes the standard Go compiler for the daemon and includes the CLI via
`ts_include_cli`. The decision is whether to retain its pinned dependency,
patch, native utility, test and packaging orchestration or replace that
orchestration with conventional Go commands plus a separate ARM64 C build
and packaging environment. A hybrid (Go for the daemon, Nix for C tools and
packaging) is also possible, but the current Nix derivation already performs
that division within one graph. Splitting the authoritative artifact inputs
would add another integration boundary without a demonstrated benefit.

Preserve the existing Linux/ARM64 target, not `GOOS=android`. The chosen
rooted Linux implementation and its Linux-specific patches (including
`linux && !android` guards) were qualified under Android through Magisk.
A switch to the Android Go target or Android NDK changes build constraints
and potentially runtime behavior and is not an interchangeable build flag.

## Evidence and experimental build

The actual qualified 1.104.7 binary (SHA-256
`0a7b5b30659770a9bf5fb2d7610d747c129f2864465f19e068681153bc851d56`)
reports the following via `go version -m`, independently of the recipe:

| Property | Qualified daemon |
|---|---|
| Compiler | Standard Go (`gc`), Go 1.27.4 |
| Target | `GOOS=linux`, `GOARCH=arm64`, `GOARM64=v8.0` |
| CGO | Disabled (`CGO_ENABLED=0`) |
| Build | Executable, `-trimpath`, `ts_include_cli` |

The local x86-64 Arch host has Go `1.27.5-X:nodwarf5`, not the same toolchain;
Nix and an AArch64 C sysroot/compiler were not installed/available in the
session. Clang was available, but its presence alone proves no target C
runtime or dependency set. No software was installed for this evaluation.
The development source available locally was upstream v1.104.7 with the
20 project patches applied; the two inherited Nixpkgs patches and the two
vendor patches were not present in this exploratory source/cache setup.
It is therefore not a parity build.

A conventional candidate was attempted offline, using the available module
cache and preserving the existing target and CLI inclusion. Illustrative
command (from the patched upstream tree, with the locally available module
and build caches selected):

```sh
GOOS=linux GOARCH=arm64 GOARM64=v8.0 CGO_ENABLED=0 \
  GOTOOLCHAIN=local GOPROXY=off \
  go build -mod=readonly -trimpath -buildvcs=false -tags=ts_include_cli \
  -ldflags='-w -s -X tailscale.com/version.longStamp=1.104.7 -X tailscale.com/version.shortStamp=1.104.7' \
  -o candidate-tailscaled ./cmd/tailscaled
```

The full candidate could **not** be built: dependency resolution failed
because required modules were absent from the cache and module downloads
were disabled (examples: `tailscale/xnet`, `tailscale/wireguard-go`,
`gvisor.dev/gvisor`). This was an offline dependency limitation, not an
observed Go compilation failure on ARM64 or an argument that Go cannot
produce the daemon. No substitute dependencies or weaker patch/test set
were accepted as a release candidate.

A narrower direct cross-compilation did succeed using the same host Go,
Linux/ARM64/CGO-disabled environment and existing cache:

```sh
GOOS=linux GOARCH=arm64 GOARM64=v8.0 CGO_ENABLED=0 \
  GOTOOLCHAIN=local GOPROXY=off \
  go test -mod=readonly -trimpath -buildvcs=false -c \
  -o linuxfw-arm64.test ./util/linuxfw
```

The result was an AArch64 ELF64 little-endian executable, statically linked,
with Go build metadata matching the requested target (and the host Go's
`GOEXPERIMENT=nodwarf5`). It was compiled, **not executed**. This demonstrates
that a conventional cross-compile of a relevant patched Go package is
practical, not that a complete alternate package or privileged ARM64 test
suite works. There is no like-for-like build time or output digest comparison
against the production Nix build. Nothing from the experiment was installed
or published. Full bit-for-bit verification is checkpoint 2.3.

## Trade-offs for this project

| Criterion | Existing Nix / native ARM64 CI | Conventional Go cross-compile + separate toolchain |
|---|---|---|
| Daemon and CLI compilation | Already builds standard Go, statically, at the locked compiler and source version. | Simpler direct command for the pure Go component; pin exact Go distribution, module graph, version flags, ordered patches and vendor content independently. |
| Static iptables / rsync | Same graph supplies the qualified static legacy xtables and rsync, including Android lock and dependency configuration. | Go cannot build these C utilities. Requires a separate pinned ARM64 compiler/sysroot or native ARM64 C build, static dependency closures, exact configure options, and equivalent stripping/validation. Reusing the Nix utilities would retain Nix as a build dependency. |
| Patch provenance | Source hash, vendor hash, inherited patches and project patch ordering already captured in the locked recipe, with strict forward-only application. | Fully achievable with explicit source and dependency checks, vendor copy, ordered patch series and fail-closed scripts; would need new plumbing and qualification. |
| Reproducibility | Locked input graph, explicit target and packaging normalization offer a strong basis; same-input output equivalence not yet demonstrated. | Can be reproducible with pinned compiler/container/sysroot, vendored dependencies, normalized paths and timestamps; `go.sum` alone does not specify the C toolchain or archive. |
| Testing | Existing native ARM64 test execution, privileged LocalAPI and chroot fixtures, actual artifact validation. | Cross-compilation only proves code can be compiled. A native ARM64 runner (or separately qualified emulator for appropriate tests) is still needed for executable, privileged and packaged checks. No elimination of device tests. |
| Build speed | Existing cache can reduce repeated work; cold Nix builds may be expensive. | May simplify or speed local daemon-only development, but no measured comparable full-build improvement; separate C tools remain. |
| Maintenance | Existing device-qualified pipeline and one pinning/packaging model; requires Nix expertise and explicit stable upstream update policy (2.7). | Familiar Go tooling and easier local experimentation on Arch; replacing Nix would duplicate currently working checks and create more independently maintained artifact inputs. |
| Separate runtime/module releases | Same pinned graph can produce two independently versioned output artifacts at 2.8 without separate compilation systems. | Also possible, but package parity/provenance must be reestablished; no inherent advantage from the Go command for module lifecycle or updater trust. |
| End-user dependencies | Neither Nix nor Go is installed on the Android device; user gets validated ZIP/runtime binary. | Same when distributing binaries; no end-user benefit demonstrated by changing the build host orchestration. |

## Build policy and next acceptance gates

1. Keep `flake.nix` and `flake.lock` as the authoritative build input graph.
   Use native ARM64 CI for the complete production-candidate package and
   mandatory tests. Do not fall back to a raw Go build when a Nix build,
   patch, dependency, package or security regression fails.
2. Direct Go commands remain useful for local development, focused tests
   and compile probes, without a second supported release pipeline. Do
   not designate their outputs as compatible with the qualified module
   without equivalent full checks. No dedicated alternate build system
   is introduced.
3. At 2.3, record exact source/toolchain/patch and dependency provenance and
   compare the complete outputs of independent same-input builds. Nix's
   locked graph is not proof of bit-identical artifacts. Use a rebuild
   that actually compares outputs, not merely two cache hits, and report
   mismatches rather than dropping the reproducibility requirement.
4. Continue 2.4 through 2.8 in order. Explicitly verify 16 KiB alignment and
   runtime compatibility, utility versions/lock/ABI, native ARM64 CI gates
   and permissions, explicit stable upstream pinning, and independently
   versioned runtime and module artifacts. Nixpkgs updates must not be the
   only way to discover Tailscale releases. The secure Magisk Action update
   work remains in its mapped Phase 3/5/6 checkpoints.
5. Reconsider the build orchestrator only if a demonstrated blocker or a
   fully equivalent alternative with meaningful maintenance, reproducibility
   or speed improvements emerges. Require the same regression, static
   utility, package, provenance and physical-device gates before switching.

References: [Go cgo documentation](https://go.dev/cmd/cgo/),
[Nix flake lock documentation](https://nix.dev/manual/nix/2.34/command-ref/new-cli/nix3-flake.html),
[Nix rebuild comparison option](https://nix.dev/manual/nix/2.27/command-ref/new-cli/nix3-build.html),
and the [locked Nixpkgs recipe](https://github.com/NixOS/nixpkgs/blob/fdb172e03e6c52cf87946f380838e5ee65f4f856/pkgs/by-name/ta/tailscale/package.nix).

**Next actual checkpoint: 2.3 — reproducible ARM64 builds.**

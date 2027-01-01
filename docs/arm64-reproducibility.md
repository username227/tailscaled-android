# Checkpoint 2.3 — reproducible ARM64 builds

**Status: Complete (2027-01-01).** Native ARM64 CI passed at commit
`7e56b12b274bce5bafa4f4e249bc1e8dfcf51db9`
([run 53169098365](https://github.com/username227/tailscaled-android/actions/runs/53169098365)).
The earlier run for `fcc96e7` failed on versioned Nix derivation JSON;
the corrected parser and rejection-path tests, full validation job,
rebuild check and evidence upload succeeded. The experimental module and
`tailscaled-arm64-reproducibility` artifacts were published by that run.
This is the same-input, single-native-runner gate described below, not a
claim of independent cross-host or from-bootstrap reproducibility.
Checkpoint 2.2 selected Nix and native ARM64 CI. Reproducibility is a
separate requirement from pinning inputs, compiling successfully, or
running the existing test suite. No switch to a second build system.

## Acceptance gate

The existing native ARM64 validation workflow first builds and validates
its experimental module using the existing patched daemon, static legacy
xtables and rsync, all previous regression and packaged-hook tests. The
new `tests/reproducibility.py` gate then:

1. Requires a clean tracked checkout and native ARM64 host. Captures the
   exact Git commit/tree, flake and lock SHA-256, locked input metadata,
   every project and vendor patch SHA-256, Nix version and architecture.
2. Resolves and roots the four actual shipping output paths (`tailscaled`,
   `iptables`, `rsync`, `default`, explicit `out` outputs). Records their
   store metadata and the canonical recursive derivation graph SHA-256 and
   fixed-output input hashes (source/vendor/toolchain provenance). Both
   legacy flat and version-4 (Nix 2.33+) derivation JSON are supported;
   the report records the schema version and hashes the full original
   graph, including its envelope when present. Malformed or unsupported
   graphs and missing fixed-output evidence fail the gate. The
   locked Nixpkgs graph is authoritative; the existing audit documents its
   upstream source and vendor pins. A graph hash is not an output hash.
3. Hashes the actual validated complete module archive and every packaged
   binary. Verifies the archive is the precise `default` output and each
   binary's bytes match its respective derivation. Rejects duplicate or
   unexpected parallel module archives.
4. Runs **two separately executed Nix check-mode builds per shipping
   derivation**, sequentially, using `nix build --rebuild --no-link
   --no-update-lock-file --print-build-logs --print-out-paths`. Nix's
   rebuild comparison tests the new output against the previously built
   store output; a normal cached `nix build` returning the same path is
   not counted as a pass. Rebuild the three binaries individually, so a
   reproducible ZIP using cached binary inputs alone is insufficient.
5. Requires each check to succeed with the original output path and
   revalidates the original ZIP and binary hashes after each check. A
   failed Nix check, unexpected output path, mismatched binary/ZIP, missing
   output or dirty source is a hard failure. Never fall back to a cached
   archive after a check failure. The lock and tracked tree must remain
   unchanged.
6. Produces an Actions evidence artifact with a JSON report and per-check
   logs, including failure evidence. The experimental module upload runs
   only after this gate passes. Existing test gates are not weakened.

Nix compares the rebuilt derivation outputs, including their serialized
store-tree contents and relevant metadata, rather than retaining two
newly named binary files for us to compare manually. The reported file
hashes identify the accepted baseline, and each recorded successful
Nix check means the independent builder execution produced an output
matching that baseline. See the official [Nix rebuild option](https://nix.dev/manual/nix/2.32/command-ref/new-cli/nix3-build.html)
and [reproducibility checking](https://nix.dev/manual/nix/development/advanced-topics/diff-hook).

This answers **same-input artifact reproducibility on the native ARM64
CI runner**, with the pinned dependency closure reused. It is not a
from-bootstrap rebuild of all transitive dependencies, a cross-host or
cross-compiler guarantee, a signature/attestation, or Android 16 KiB
runtime qualification. Two executions are separate Nix check builds on
one runner, not builds on two different physical machines. The initial
baseline may be substituted; the two check-mode executions must both
match it. This does not establish that a different revision produces the
same output; build inputs (including source timestamps/commit metadata)
are part of the comparison. Report the exact tested commit and result.

## Local tests

`python3 tests/reproducibility-selftest.py` exercises two rounds on all
four targets, failure propagation, unexpected store paths, byte mismatch
between ZIP/member and derivation, changes to ZIP bytes alone, wrong or
multiple archives, malformed Nix path responses, legacy and version-4
derivation graph parsing, and rejection of missing or malformed provenance.
These are synthetic
fixtures, not actual Nix builder executions. Nix is not installed on the
local Arch host; the native CI check is required for closure.

Future independent runtime payloads from 2.8 must be added to the same
rebuild gate and evidence contract, alongside the independently versioned
module ZIP. This checkpoint does not change versioning or implement the
updater. Next numbered checkpoint after verified success: 2.4 (Android and
16 KiB page-size compatibility).

# Checkpoint 2.4 — Android 4 KiB and 16 KiB page-size compatibility

**Status: complete for available build and device evidence (2027-01-01);
16 KiB Android runtime qualification remains explicitly untested.** Keep the existing Nix/static AArch64 build. No
change to compiler/linker flags, bundled versions, installer or runtime
state is currently necessary.

## Mandatory package acceptance

Android 16 KiB kernels require compatible loadable ELF segments; see
[Android's page-size compatibility guidance](https://developer.android.com/guide/practices/page-sizes).
Our binaries are directly executed Linux ARM64 static ELF programs, not
shared libraries loaded from an APK, so APK zipalign and NDK application
packaging rules do not apply to the Magisk ZIP. The package validator
checks the bytes in the actual ZIP rather than assuming that a particular
linker, Nix toolchain or Go release generates compatible ELF.

For every PT_LOAD program header of tailscaled (including its tailscale
multicall alias), xtables-legacy-multi (iptables/ip6tables) and rsync,
require:

- a power-of-two p_align of at least 16384 bytes;
- file offset and virtual address congruent modulo p_align (therefore
  also congruent for both 4 and 16 KiB pages);
- file size not exceeding memory size, in addition to existing bounds,
  architecture, executable segment and static linkage checks.

The validator reports the number of load segments and minimum alignment
for each shipped binary. This gate runs during the Nix module build and
again on the validated artifact in the native ARM64 workflow. A violation
fails the build before experimental artifact publication. Negative tests
cover 4 KiB alignment on each binary, invalid power-of-two alignments,
offset/address incongruence, malformed segment sizes and a misaligned
non-executable load segment. A 16 KiB-aligned fixture passes as well as
the existing 64 KiB case. No new dependency is introduced.

## Evidence and limitations

The archive from the qualified checkpoint 1.25 artifact at `03561ec`
was rechecked using the new validator on January 1, 2027. All three
binaries have two load segments each, with p_align = 0x10000 and valid
offset/address congruence. The exact archive and binary hashes are
recorded in [the build infrastructure audit](build-infrastructure-audit.md).
The 16 validator fixture tests and 14 reproducibility fixture tests pass
locally. Native ARM64 CI passed for `f18bdb2` ([run 53185896731](https://github.com/username227/tailscaled-android/actions/runs/53185896731)) and the follow-up documentation commit `94b7032` ([run 53186827187](https://github.com/username227/tailscaled-android/actions/runs/53186827187)). The static gate, packaged version checks and reproducibility gate passed; neither runner is an Android 16 KiB runtime test.

Project patches and module scripts were inspected for literal 4096,
PAGE_SIZE, getpagesize, sysconf and mmap references; no matching
page-size assumptions were found. This targeted text review does not
establish absence of assumptions in upstream Tailscale, Go, musl,
iptables, rsync or their dependencies. Static ELF compatibility cannot
prove runtime compatibility on a 16 KiB kernel (for example, mmap offset,
alignment, allocation or kernel interface assumptions).
Do not confuse ARM64 native CI version smoke with Android kernel
qualification. Do not claim 16 KiB device runtime support based solely on
ELF alignment or 4 KiB hardware.

## Read-only Android runtime evidence

January 1, 2027: the smoke script was streamed over the existing root
SSH connection to the Moto g84 5G, without transferring files, restarting
services, or modifying the installed device. It exited successfully.

| Check | Observed result |
|---|---|
| Kernel page size / architecture | 4096 bytes / aarch64 |
| Android / SELinux | 17 / Enforcing |
| `tailscaled --version` and `tailscale version` | 1.104.7 (Go 1.27.4) |
| `iptables --version` and `ip6tables --version` | 1.8.13 (legacy) |
| `rsync --version` | 3.5.2, protocol 33 |
| Installed binary SHA-256 | All three exactly match the qualified `03561ec` artifact hashes in the build infrastructure audit |
| Smoke outcome | PASS — version smoke on Android 4 KiB kernel |

The exact qualified ZIP was also revalidated locally with the new gate:
all three binaries have two PT_LOAD segments and minimum alignment
0x10000. The 16 package validator and 14 reproducibility fixture tests
passed again. This establishes 4 KiB execution of the identical installed
binaries and static 16 KiB alignment, not runtime behavior on a 16 KiB
kernel. No 16 KiB Android test system was used in this checkpoint.

On an installed enforcing AArch64 Android device, execute
`tests/android-page-size.sh` using its root shell. For the 16 KiB test,
pass `--require-16k` to refuse a 4 KiB kernel. The script reports actual
kernel page size, architecture, Android release, SELinux mode and SHA-256
of the installed three binaries; it checks version dispatch of the
daemon, CLI, both legacy firewall aliases and rsync without restarting
Tailscale or touching its state. Compare all hashes to the exact
validated artifact. A failed command or unexpected platform fails the
smoke test. A 4 KiB smoke pass is explicitly not 16 KiB evidence.

Full runtime qualification on a 16 KiB Android kernel additionally
requires installation, boot/service startup, native SSH/SFTP, local API,
firewall and IPv4/IPv6 connectivity, Wi-Fi/cellular transitions and
graceful stop/restart, with retained state/identity. Use an enforcing
Android device or a representative Android 16 KiB environment for the
applicable checks, documenting any unavailable hardware or kernel
features. Results for the already qualified Moto g84 are not
automatically transferable to another page size. If a 16 KiB test system
is unavailable, keep this limitation explicit in the roadmap; do not mark
runtime 16 KiB qualification passed.

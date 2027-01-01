# Checkpoint 2.5 — bundled networking utilities

**Status (2027-01-01): complete for the checkpoint audit and available
qualification.** [Native ARM64 CI run 53191033542](https://github.com/username227/tailscaled-android/actions/runs/53191033542)
passed the expanded utility smoke and reproducibility gates for `b543d1f`. No utility version, runtime configuration,
upstream patch, installer or module version was changed.

## Pinned build and inventory

Keep the existing Nix static AArch64 build. The lock selects Nixpkgs
`fdb172e03e6c52cf87946f380838e5ee65f4f856`. The two utilities are separate
executables, not linked into the Tailscale Go binary.

| Utility | Pinned version / source hash | Effective project overrides |
|---|---|---|
| [iptables recipe](https://github.com/NixOS/nixpkgs/blob/fdb172e03e6c52cf87946f380838e5ee65f4f856/pkgs/by-name/ip/iptables/package.nix) | 1.8.13; `sha256-GvzTPano+ROs5qISZ4gWLiB+JvXV4pxlc8Dlgf/Fi5k=` | `pkgsStatic`; build with `--with-xt-lock-name=/system/etc/xtables.lock`; ship only `xtables-legacy-multi`, not nftables or compiler/test tools. The pinned recipe also applies its Linux headers 7.3 compatibility patch. |
| [rsync recipe](https://github.com/NixOS/nixpkgs/blob/fdb172e03e6c52cf87946f380838e5ee65f4f856/pkgs/by-name/rs/rsync/package.nix) | 3.5.2; `sha256-oQ1ZGCUlHgcPdMmN89qtGV3vTtgbSi3hYWkCauoz9sg=` | `pkgsStatic`; disable IDN, strip Nix references via `nuke-refs`, upstream check suite explicitly disabled by the fork. Pinned recipe enables IPv6 and external zlib, conditional ACL/LZ4/xxHash/Zstandard/OpenSSL support. |

The Magisk ZIP contains three regular executable files (daemon, legacy
xtables, rsync). Installer-created relative aliases `iptables` and
`ip6tables` both point at `xtables-legacy-multi`; aliases are not duplicated
binary files. The service and uninstaller put the module bin directory
first on PATH, force the iptables backend and set the Android shared
`XTABLES_LOCKFILE`. Startup refuses a missing shared lock; do not create a
private replacement. No additional iptables-save/restore or nftables
binary is needed by the present fork. Future runtime-only Tailscale
updates must not replace these module-owned utilities; changes require a
compatible module infrastructure release and renewed qualification.

## Actual installed-artifact evidence

Re-inspected the qualified `03561ec` module ZIP, with the exact SHA-256
values in [the build audit](build-infrastructure-audit.md), using readelf
and embedded strings. Both utility executables are ELF64 little-endian
AArch64 ET_EXEC, two PT_LOAD segments aligned to 64 KiB; no PT_INTERP,
dynamic section or external DT_NEEDED libraries. Both installed SHA-256
hashes matched the qualified ZIP on the Moto g84 on Android 17, enforcing,
4 KiB kernel.

Read-only device checks (no file writes, firewall edits or service restart):

- Both installed aliases resolve to the same relative multicall target and
  report 1.8.13 (legacy). Help queries in each address family succeeded for
  mark, connmark, conntrack, MARK, both CONNMARK save/restore options and
  MASQUERADE (14 checks). These prove the user-space extensions are
  available, not that every kernel match/target supports every revision.
  The actual Android firewall lifecycle was exercised at checkpoint 1.25.
- The compiled xtables binary contains the expected
  `/system/etc/xtables.lock` string, and the shared lock exists on the phone.
- Rsync reports 3.5.2, protocol 33; 64-bit files/inums/timestamps/long ints,
  symlinks/hardlinks, IPv6, ACLs, xattrs, iconv, inplace, append, secluded
  args and preallocation. It reports OpenSSL crypto, xxh128/xxh3/xxh64,
  MD5/MD4/SHA1, zstd/lz4/zlibx/zlib and daemon-auth algorithms. No IDN,
  socketpairs, SIMD-roll or assembly MD5 is advertised. These are compiled
  capabilities, not a guarantee that all Android filesystems support
  ACLs, xattrs, hardlinks or large files. No new SSH transfer was performed
  against personal files.
- Embedded rsync strings include the OpenSSL 3.5.9-specific
  `/nix/store/eeee...-openssl-static-aarch64-unknown-linux-musl-3.5.9/lib/ossl-modules`
  path, with the store hash deliberately nuked. This is not a usable
  Android external provider path. The default built-in crypto path needs
  functional checks; external providers, FIPS and rsync daemon TLS modes
  are not qualified or required for SSH-based file transfers. Do not
  interpret reference stripping as proof that every default path is usable.

## Regression gate

Extend the existing native ARM64 package validator's `--smoke` path
(without changing the workflow, module ZIP format or build dependencies).
Check the compiled shared-lock string, help output for required legacy
matches/targets on both aliases, expected rsync capabilities/checksums/
compressors, and a temporary local transfer with MD5/zstd followed by an
incremental xxh128/lz4 transfer of changed content with identical length
and mtime. Verify bytes, mode, timestamp and relative symlink. No SSH,
network connection, daemon, privileged firewall rule or user file is
involved. The test deliberately does not claim a full upstream rsync
suite or prove compression negotiation with a remote peer. Local rsync
3.5.3 exercised the fixture successfully; native CI run 53191033542
also passed with the exact shipped 3.5.2 binary. The validator now has 19 local
fixtures, including missing/negative feature cases; all pass, together
with 14 reproducibility fixtures and shell lifecycle/SELinux checks.

## Native dependency and redistribution audit

The recipe's candidate build inputs include libmnl, libnetfilter_conntrack,
libnfnetlink, libnftnl, libpcap and build tools for iptables; libiconv,
libidn2 (explicitly disabled in this project), zlib, popt and conditional
ACL, LZ4, OpenSSL, xxHash and Zstandard for rsync. Not every build input is
linked into a selected executable. Static ELF and version output alone do
not enumerate linked object files. Rsync's advertised algorithms and
embedded 1.4, 1.10.0, 1.5.7 and 3.5.9 version strings support the preliminary
inventory, but exact archive/object link provenance and all copyright
notices remain open. OpenSSL 3.5.9 and zlib 1.4 upstream license texts are
preserved from their respective tagged source trees in LICENSES/; see
[third-party notices](../THIRD_PARTY_NOTICES.md). The distinct GPLv2-family
iptables and GPLv3-or-later rsync licensing is unchanged.

Do not treat this audit as distribution clearance. Complete corresponding
source, exact dependency/link provenance, applicable notices and static
linking obligations remain an explicit release gate for both module and
runtime distribution. This checkpoint does not change the public artifact
packaging or mark those obligations fulfilled.

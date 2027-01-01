# Third-party notices and licensing

## Licensing scope

The modified project is distributed under **GPL-3.0-only** (see
[LICENSE](LICENSE)). This is not a relicensing of independent third-party
components or a withdrawal of permissions already granted on earlier versions.
The existing license and copyright notices in upstream files, including BSD
SPDX identifiers in Tailscale patch context and previously published files,
remain applicable to the material they cover. Do not remove them when applying
patches. New original project contributions are GPL-3.0-only unless a
different license is expressly identified and authorized. The GNU GPL text
may itself be copied verbatim; the version-only choice is made here and in the
README, not by editing the license text.

The original project was licensed under MIT, copyright (c) 2026 Samuel Tam.
Its complete original license and notice are retained verbatim in
[LICENSES/MIT-Samuel-Tam.txt](LICENSES/MIT-Samuel-Tam.txt). The original
MIT-licensed material remains available on those terms.

## Reviewed components and source provenance

Baseline: Nixpkgs revision `fdb172e03e6c52cf87946f380838e5ee65f4f856` in
[flake.lock](flake.lock), with overrides and patches in [flake.nix](flake.nix)
and [patches/](patches/). Versions below describe the 1.106.7 candidate using this locked toolchain,
not future automatically selected releases.

| Component | License / attribution | Version and source |
|---|---|---|
| Original tailscaled-android project | MIT; Samuel Tam, 2026. [Original notice](LICENSES/MIT-Samuel-Tam.txt) | [Inherited project baseline](https://github.com/username227/tailscaled-android/tree/31dbccf5aeaee0f04ff71e7269e7ef7449108a04) |
| Tailscale CLI and daemon (one multicall executable in the module) | BSD-3-Clause; Tailscale Inc & contributors. [Original license](LICENSES/BSD-3-Clause-Tailscale.txt) | [v1.106.7](https://github.com/tailscale/tailscale/tree/v1.106.7); [candidate hash reference recipe](https://github.com/NixOS/nixpkgs/blob/11059ad89cac3bcc4be50a035eeceb52e0545eec/pkgs/by-name/ta/tailscale/package.nix) |
| Patched `github.com/tailscale/netlink` | Apache-2.0; upstream copyright notices in source. [Original license](LICENSES/Apache-2.0-Netlink.txt) | [4d49adab4de7](https://github.com/tailscale/netlink/tree/4d49adab4de7), as specified by Tailscale's [go.mod](https://github.com/tailscale/tailscale/blob/v1.106.7/go.mod); local vendor patches |
| Go runtime/standard library | BSD-3-Clause; The Go Authors. [License](LICENSES/BSD-3-Clause-Go.txt), [patent grant](LICENSES/Go-PATENTS.txt) | [go1.27.4](https://github.com/golang/go/tree/go1.27.4), compiler used by the current Tailscale build |
| Magisk module installer (`module/META-INF/com/google/android/update-binary`) | GNU GPL v3; Magisk project and contributors. [GPL text](LICENSE) | [Magisk v31.0 installer](https://github.com/topjohnwu/Magisk/blob/v31.0/scripts/module_installer.sh); the copied script matches that version byte-for-byte. [Upstream license](https://github.com/topjohnwu/Magisk/blob/v31.0/LICENSE) |
| iptables / ip6tables (`xtables-legacy-multi`) | GNU GPL v2 family; netfilter project and contributors. [GPL v2 text](LICENSES/GPL-2.0.txt) | [1.8.13 source archive](https://www.netfilter.org/projects/iptables/files/iptables-1.8.13.tar.xz); [pinned recipe](https://github.com/NixOS/nixpkgs/blob/fdb172e03e6c52cf87946f380838e5ee65f4f856/pkgs/by-name/ip/iptables/package.nix); local xtables lock configuration and pinned Nixpkgs patch |
| rsync | GPL-3.0-or-later; Andrew Tridgell, Paul Mackerras, Wayne Davison and other contributors. [Original COPYING, including exception](LICENSES/rsync-COPYING.txt) | [v3.5.2](https://github.com/RsyncProject/rsync/tree/v3.5.2); [pinned recipe](https://github.com/NixOS/nixpkgs/blob/fdb172e03e6c52cf87946f380838e5ee65f4f856/pkgs/by-name/rs/rsync/package.nix); local build configuration |
| Nixpkgs (build definitions) | MIT; Eelco Dolstra and Nixpkgs/NixOS contributors. [Original notice](LICENSES/MIT-Nixpkgs.txt) | [Pinned revision](https://github.com/NixOS/nixpkgs/tree/fdb172e03e6c52cf87946f380838e5ee65f4f856) |

The pinned iptables recipe declares GPL-2.0-or-later, while the
[netfilter licensing page](https://www.netfilter.org/licensing.html) states
GPLv2-only as the general rule with file-specific exceptions. Preserve the
actual source-file terms; do not infer that every iptables file or its
statically linked dependencies may be relicensed under GPLv3. iptables and
rsync are separate executables in the module, not linked into the Tailscale
daemon. The GPLv3 license of this fork does not change their licenses.

Rsync's upstream COPYING includes a specific exception for **dynamic**
linking with OpenSSL and xxHash. The current recipe builds statically;
do not rely on that dynamic-link exception for static linking. Determine
compatibility from the applicable library and rsync licenses.

Tailscale publishes a version-specific [CLI/daemon dependency license index](https://github.com/tailscale/tailscale/blob/v1.106.7/licenses/tailscale.md), with links
to the upstream notices. A verbatim reference copy is included as
[LICENSES/Tailscale-v1.106.7-dependency-index.md](LICENSES/Tailscale-v1.106.7-dependency-index.md).
It lists MIT, BSD-2-Clause, BSD-3-Clause, Apache-2.0 and ISC dependencies,
including platform-dependent packages. It is not a substitute for an
inventory of this fork's exact static binary, and the separately verified
netlink license above is included even though that index does not list it.

The Magisk installer is copied into the module; the full Magisk application
is not bundled. The pinned BusyBox 1.37.0 package (GPL-2.0-only) is used for
CI hook testing and is not one of the shipped module executables. Build-only
tools and Nixpkgs itself are not bundled merely because the build uses them.

## Native static-library review

The iptables and rsync pinned recipes declare the following additional
native build inputs. This is a **candidate** dependency inventory, not a
claim that every listed library is linked into the shipped static
executables. Static build options, toolchain selection and linker results
must be checked against the actual artifact. Notably the local rsync recipe
disables IDN support, so libidn2 is not assumed to be linked.

| Candidate | License evidence / preserved text |
|---|---|
| libmnl 1.0.5, libnetfilter_conntrack 1.1.1, libnfnetlink 1.0.2, libnftnl 1.3.2 | Pinned Nixpkgs recipes declare LGPL-2.1-or-later, GPL-2.0-or-later, GPL-2.0, GPL-2.0-or-later respectively. [GPL v2](LICENSES/GPL-2.0.txt), [LGPL v2.1](LICENSES/LGPL-2.1.txt). Inspect each library's actual file notices and linkage. |
| libpcap 1.10.7 | BSD-3-Clause family; [upstream license](LICENSES/libpcap-LICENSE.txt); retain applicable source-file copyright notices. |
| musl 1.2.6 (if selected by the static toolchain) | MIT and embedded notices; [upstream COPYRIGHT](LICENSES/musl-COPYRIGHT.txt). |
| popt 1.19 | MIT; [upstream notice](LICENSES/popt-COPYING.txt). |
| LZ4 1.10.0, xxHash 0.8.4 | BSD-2-Clause libraries; CLI code can have separate GPL terms. [LZ4 library license](LICENSES/LZ4-lib-LICENSE.txt), [xxHash library license](LICENSES/xxHash-LICENSE.txt). |
| Zstandard 1.5.7 | BSD-3-Clause or GPL-2.0-only; pinned recipe selects BSD, [upstream BSD license](LICENSES/Zstandard-LICENSE.txt). |
| zlib 1.4 | Zlib license; [upstream v1.4 notice](LICENSES/zlib-1.4-LICENSE.txt). The artifact advertises zlib compression and contains the 1.4 version string; exact link provenance remains to be collected. |
| OpenSSL (pinned recipes 3.5.9 and 4.1.0) | Apache-2.0; the shipped rsync reports OpenSSL crypto and contains a 3.5.9-specific static musl provider directory string. [OpenSSL 3.5.9 license](LICENSES/OpenSSL-3.5.9-LICENSE.txt). Collect the remaining applicable copyright/NOTICE evidence and exact link provenance. |
| GNU libiconv 1.19, libidn2 2.3.8 | Pinned recipes declare LGPL-2.0-or-later for libiconv and LGPL-3.0-or-later / GPL-2.0-or-later / GPL-3.0-or-later for libidn2; actual per-file terms and use need confirmation. [LGPL v2](LICENSES/LGPL-2.0.txt), [LGPL v3](LICENSES/LGPL-3.0.txt). |
| ACL support (`acl`) and other compiler/runtime dependencies | Possible conditional or transitive inputs; exact versions, licenses and static linkage still need verification. |

See [checkpoint 2.5](docs/networking-utilities.md) for shipped-utility evidence,
including the distinction between advertised features, embedded version
strings and a complete static linker inventory.

## Distribution compliance (open release requirement)

The repository now preserves the primary upstream licenses and a preliminary
dependency inventory. This is a source-level license audit, **not a completed
binary distribution compliance determination**. The current module derivation
packages only the module directory and three executables; the license folder
and notice inventory are not yet installed in the ZIP. Publicly accessible
CI artifacts, as well as stable releases and binary-only updates, are
distributions for this purpose when conveyed to recipients.

Before further public binary distribution, for each exact build:

1. Resolve the final static dependency closure and file-specific terms
   (including Go packages, native libraries and compiler/runtime components).
   Verify license compatibility, including any GPLv2-only code and static
   LGPL linking requirements. Include all applicable copyright, license,
   attribution and NOTICE files; do not use a generic license text as a
   replacement for component-specific copyright notices.
2. Include this project's GPLv3 license and the applicable upstream licenses
   and notices with the Magisk ZIP and binary-only runtime distribution.
   Preserve original notices and add required modification notices.
3. Make complete corresponding source for GPL/LGPL-covered binaries
   available to recipients in a license-compliant way at the time of
   distribution, with the exact upstream versions, project and Nixpkgs patches,
   build/installation scripts and applicable linked-library source. Provide
   any required relinking materials or installation information. A link to
   the general upstream project or merely a lockfile is not by itself proof
   of compliance.
4. Validate the source and notice assets in the release workflow, and keep
   them available for the applicable distribution obligations. Apply this
   gate to both independent update channels, including accessible CI assets.

See the [GNU GPLv3](https://www.gnu.org/licenses/gpl-3.0.html),
[GNU GPLv2](https://www.gnu.org/licenses/old-licenses/gpl-2.0.html) and
[netfilter licensing guidance](https://www.netfilter.org/licensing.html).
No binary packaging or release automation was changed in this licensing
revision.

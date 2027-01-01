# tailscaled-android

A Magisk module that runs `tailscaled` on Android, with Tailscale SSH. This development branch is not device-qualified; Android-wide MagicDNS interception is temporarily disabled pending DNS lifecycle review. Everything is built declaratively and statically linked with Nix, so you can build it yourself:

```console
$ nix build .#packages.aarch64-linux.default
$ ls result/
tailscaled-magisk-1.104.7.zip
```

All the magic is in [patches/](patches/), [flake.nix](flake.nix) and the [module startup scripts](module/).

The development CI also builds and inspects the complete ZIP and runs isolated
[package and lifecycle validation](docs/package-validation.md). Passing host
checks does not establish compatibility on an enforcing Android device.

Thank you to the blog [Full-Featured Tailscale on Android and Remote Unlocking](https://www.kxxt.dev/blog/full-tailscale-on-android-and-remote-unlocking/#patching-tailscale-for-android) for pointers on ip rules and netd fwmarks.

## Install

```console
(in adb shell or termux)
$ su
# tailscale up --ssh
```

## License

This fork is distributed under the GNU General Public License, version 3 only
(`GPL-3.0-only`). See [LICENSE](LICENSE). Original project contributions
and modifications are licensed on these terms where the project has the
rights to do so; inherited material and independently licensed files and
components retain their applicable notices and license terms. This change
does not revoke permissions granted for previously published versions.

The original MIT copyright and permission notice, Copyright (c) 2026
Samuel Tam, is preserved in [LICENSES/MIT-Samuel-Tam.txt](LICENSES/MIT-Samuel-Tam.txt).
Tailscale, the Magisk installer, the patched netlink dependency, iptables,
rsync and other third-party components retain their respective licenses
and copyright notices. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)
and [LICENSES/](LICENSES/) for license texts, attribution, sources and
distribution requirements.

This is an independent, unofficial project. It is not affiliated with or
endorsed by Tailscale Inc. or the Magisk project.

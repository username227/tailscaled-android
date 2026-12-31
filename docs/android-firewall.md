# Android firewall policy

The initial Magisk build supports legacy iptables only. Startup requests iptables and the patched nftables constructor rejects use before opening a kernel connection. nftables connmark save/restore in the pinned upstream version overwrites unrelated bits.

The existing Tailscale mask is `0x1e000000` (bits 25–28), with subnet mark `0x08000000` and bypass mark `0x10000000`. AOSP [Fwmark.h](https://android.googlesource.com/platform/system/netd/+/refs/heads/main/include/Fwmark.h) reserves bits 21–28; this is not a guarantee of preservation. The reference Moto G84 kernel has legacy IPv4/IPv6 iptables enabled and NF_TABLES disabled. Observed Android ingress mask `0x7fefffff` overlaps the entire Tailscale mask; Qualcomm rules also use full-width masks. Do not modify vendor rules. Verify ordering and actual packet paths on hardware before declaring compatibility.

Upstream iptables connmark save and restore already use matching nfmask/ctmask and a nonzero source-mark condition. Regression expectations are updated for the relocated mask. Existing installation/cleanup and partial-rule detection concerns remain checkpoint 1.4; policy routing remains 1.5; socket marks remain 1.9. Existing device rules are diagnostic evidence, not proof of a throughput defect.

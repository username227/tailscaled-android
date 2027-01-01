# SELinux compatibility — checkpoint 1.16

The module retains Magisk's existing service execution context. No sepolicy.rule,
permissive domain, setenforce invocation, relabeling or additional policy grant
is introduced. Root UID does not imply SELinux authorization.

The service records enforcement mode, its current context and labels of the
TUN device, DNS proxy socket, xtables lock, state directories, socket and CA
stores before network setup. Missing paths may be normal at this stage;
diagnostic failure is nonfatal and does not change enforcement. The report
contains labels and paths only, not state contents or credentials.

Device qualification under enforcing mode must check actual daemon context
(after exec), TUN open/ioctl, route and rule netlink operations, socket marking,
legacy iptables and shared lock, DNS proxy exchange, certificate reads, state
writes/rename, LocalAPI bind/connect, and SSH shell execution. Correlate
failures with AVC records from logcat or dmesg and the actual source/target
contexts, class and permission. Do not infer denial from missing files alone.
Magisk and vendor policies vary; no compatibility claim is made until these
operations succeed on the reference device. Any additional policy must be
reviewed against a demonstrated denial and narrowly scoped.

CI checks shell syntax and guards against obvious policy mutation commands
and a shipped sepolicy.rule. This is a static guard, not an SELinux policy
emulator or proof of runtime authorization.

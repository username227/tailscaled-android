#!/usr/bin/env python3
"""Run the packaged shell hooks as root in a disposable chroot.

No Android mounts, real tailscaled, or kernel firewall operations are run.
The BusyBox applets are real; Magisk's installer functions and the daemon
are test doubles. Full Magisk/SELinux and kernel qualification is on-device.
"""
import argparse
import os
from pathlib import Path
import runpy
import shutil
import stat
import subprocess
import tempfile

check = runpy.run_path(str(Path(__file__).with_name("package-validation.py")))
require = check["require"]

INSTALLER = """#!/system/bin/sh
MODPATH=/module
set_perm() {
    [ ! -f /fail-permission ] || return 1
    chown "$2:$3" "$1" && chmod "$4" "$1"
}
abort() { echo "abort: $*" >&2; exit 1; }
. /module/customize.sh
"""
DAEMON = """#!/system/bin/sh
{
    printf '%s\n' "$@"
    printf 'PATH=%s\n' "$PATH"
    printf 'TMPDIR=%s\n' "${TMPDIR:-}"
    printf 'XTABLES_LOCKFILE=%s\n' "${XTABLES_LOCKFILE:-}"
    printf 'TS_DEBUG_FIREWALL_MODE=%s\n' "${TS_DEBUG_FIREWALL_MODE:-}"
    printf 'UMASK=%s\n' "$(umask)"
} > /invocation
case "$1" in
    --magisk-stop) [ ! -f /fail-stop ] || exit 23 ;;
    *) [ ! -f /fail-start ] || exit 24 ;;
esac
"""
APPS = ("sh", "id", "stat", "dirname", "mkdir", "chown", "chmod", "ln", "readlink", "ls")
ARGS = ["--statedir=/data/adb/tailscale", "--socket=/data/adb/tailscale/tailscaled.sock"]


def executable(path, content):
    path.write_text(content)
    path.chmod(0o755)


def run(root, script, expected=0, diagnostic=None):
    invocation = root / "invocation"
    invocation.unlink(missing_ok=True)
    command = [shutil.which("chroot"), str(root), "/system/bin/sh", script]
    result = subprocess.run(command, check=False, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, timeout=15,
                            env={"PATH": "/system/bin", "LC_ALL": "C"})
    require(result.returncode == expected,
            f"{script}: expected exit {expected}, got {result.returncode}: {result.stdout}")
    if diagnostic:
        require(diagnostic in result.stdout, f"{script}: missing diagnostic: {result.stdout}")
    return invocation.read_text().splitlines() if invocation.exists() else None


def check_invocation(lines, stop=False):
    require(lines is not None, "daemon was not executed")
    expected = (["--magisk-stop"] if stop else []) + ARGS
    require(lines[:len(expected)] == expected, f"unexpected daemon args: {lines}")
    env = dict(line.split("=", 1) for line in lines[len(expected):])
    require(env["PATH"] == "/module/system/product/bin:/system/bin:/system/xbin", "unsafe runtime PATH")
    require(env["XTABLES_LOCKFILE"] == "/system/etc/xtables.lock", "incorrect xtables lock")
    require(env["TS_DEBUG_FIREWALL_MODE"] == "iptables", "incorrect backend")
    require(int(env["UMASK"], 8) == 0o077, "incorrect umask")
    if not stop:
        require(env["TMPDIR"] == "/data/adb/tailscale/tmp", "incorrect private temporary directory")


def check_state(state):
    for path in (state, state / "home", state / "tmp"):
        info = path.lstat()
        require(stat.S_ISDIR(info.st_mode) and stat.S_IMODE(info.st_mode) == 0o700
                and info.st_uid == info.st_gid == 0, f"unsafe fixture state directory {path}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("module_source", type=Path)
    parser.add_argument("busybox", type=Path)
    args = parser.parse_args()
    require(os.geteuid() == 0, "module-hook fixtures require root for chroot and ownership tests")
    require(shutil.which("chroot"), "host chroot command missing")
    with tempfile.TemporaryDirectory(prefix="magisk-hooks-") as tmp:
        root = Path(tmp)
        module = root / "module"
        module.mkdir()
        check["verify_archive"](args.archive, args.module_source, module)
        bin_dir = module / check["BIN"]
        system_bin = root / "system/bin"
        system_bin.mkdir(parents=True)
        (root / "system/etc").mkdir()
        (root / "system/xbin").mkdir()
        (root / "data/adb").mkdir(parents=True)
        os.chown(root / "data", 1000, 1000)
        (root / "data").chmod(0o771)
        (root / "data/adb").chmod(0o755)
        # The fixture has no host /dev, /proc or Android mount paths.
        busybox = system_bin / "busybox"
        shutil.copyfile(args.busybox, busybox)
        busybox.chmod(0o755)
        for app in APPS:
            (system_bin / app).symlink_to("busybox")
        executable(system_bin / "getenforce", "#!/system/bin/sh\nprintf 'Enforcing\\n'\n")
        executable(root / "install.sh", INSTALLER)
        # Only the test double can execute during the root fixture.
        # Never invoke the actual daemon or network-related binaries as root.
        for binary in ("tailscaled", "xtables-legacy-multi", "rsync"):
            executable(bin_dir / binary, DAEMON if binary == "tailscaled" else "#!/system/bin/sh\nexit 99\n")

        state = root / "data/adb/tailscale"
        lock = root / "system/etc/xtables.lock"
        # Missing binary, permission failure and invalid alias all fail installation.
        (bin_dir / "rsync").unlink()
        run(root, "/install.sh", 1, "Missing or invalid packaged binary")
        require(not state.exists(), "missing binary created state")
        executable(bin_dir / "rsync", "#!/system/bin/sh\nexit 99\n")
        (root / "fail-permission").touch()
        run(root, "/install.sh", 1, "Cannot set executable permissions")
        require(not state.exists(), "permission failure created state")
        (root / "fail-permission").unlink()
        (bin_dir / "tailscale").mkdir()
        run(root, "/install.sh", 1, "Cannot install tailscale alias")
        (bin_dir / "tailscale").rmdir()

        run(root, "/install.sh")
        check_state(state)
        for name, target in (("tailscale", "tailscaled"), ("iptables", "xtables-legacy-multi"),
                             ("ip6tables", "xtables-legacy-multi")):
            require(os.readlink(bin_dir / name) == target, f"incorrect {name} alias")
        node = state / "tailscaled.state"
        node.write_bytes(b"fixture-only-node-identity\n")
        node.chmod(0o600)
        home = state / "home/keep"
        home.write_text("fixture-only-home")
        lifecycle_lock = state / ".magisk.lock"
        lifecycle_lock.touch(mode=0o600)
        inode = lifecycle_lock.stat().st_ino
        def preserved():
            check_state(state)
            require(node.read_bytes() == b"fixture-only-node-identity\n", "node state lost")
            require(home.read_text() == "fixture-only-home", "SSH home lost")
            require(lifecycle_lock.stat().st_ino == inode, "persistent lock replaced")
        run(root, "/install.sh")
        preserved()

        # Unsafe state blocks both the installation and startup.
        node.chmod(0o666)
        run(root, "/install.sh", 1, "Cannot secure Tailscale state")
        require(run(root, "/module/service.sh", 1, "unsafe state filesystem") is None, "unsafe state launched daemon")
        require(stat.S_IMODE(node.stat().st_mode) == 0o666, "unsafe state silently normalized")
        node.chmod(0o600)
        # Missing shared lock prevents daemon startup and uninstall cleanup.
        require(run(root, "/module/service.sh", 1) is None, "missing lock launched daemon")
        require(run(root, "/module/uninstall.sh", 1, "uninstall cleanup failed") is None, "missing lock attempted stop")
        require(not lock.exists(), "module created fallback xtables lock")
        preserved()
        lock.touch()
        lock_inode = lock.stat().st_ino

        (root / "fail-start").touch()
        check_invocation(run(root, "/module/service.sh", 24))
        preserved()
        (root / "fail-start").unlink()
        check_invocation(run(root, "/module/service.sh"))
        (root / "fail-stop").touch()
        check_invocation(run(root, "/module/uninstall.sh", 1, "uninstall cleanup failed"), stop=True)
        preserved()
        (root / "fail-stop").unlink()
        check_invocation(run(root, "/module/uninstall.sh"), stop=True)
        preserved()
        require(lock.stat().st_ino == lock_inode, "shared xtables lock replaced")
        require(os.stat(root / "data").st_uid == 1000 and stat.S_IMODE(os.stat(root / "data").st_mode) == 0o771,
                "Android data ancestor modified")
        print("Packaged installer, aliases, restart, failure propagation and uninstall preservation fixtures passed")


if __name__ == "__main__":
    main()

#!/system/bin/sh
# Read-only installed-runtime qualification; never start/stop the daemon.
set -eu

die() { echo "FAIL: $*" >&2; exit 1; }

bin_dir=/data/adb/modules/tailscaled/system/product/bin
required_page_size=
case "${1:-}" in
    "") ;;
    --require-16k) required_page_size=16384; shift ;;
    *) die "usage: $0 [--require-16k]" ;;
esac
[ "$#" -eq 0 ] || die "usage: $0 [--require-16k]"

page_size=$(getconf PAGESIZE 2>/dev/null || getconf PAGE_SIZE 2>/dev/null) ||
    die "cannot obtain kernel page size"
case "$page_size" in
    4096|16384) ;;
    *) die "unsupported or invalid page size: $page_size" ;;
esac
[ -z "$required_page_size" ] || [ "$page_size" = "$required_page_size" ] ||
    die "16 KiB kernel required; reported $page_size bytes"
machine=$(uname -m)
[ "$machine" = aarch64 ] || die "expected AArch64, got $machine"
printf 'Kernel page size: %s bytes\nArchitecture: %s\n' "$page_size" "$machine"
android_release=$(getprop ro.build.version.release) || die "could not query Android release"
[ -n "$android_release" ] || die "Android release is unknown"
selinux=$(getenforce) || die "could not query SELinux mode"
[ "$selinux" = Enforcing ] || die "SELinux must be enforcing; got $selinux"
printf 'Android release: %s\nSELinux: %s\n' "$android_release" "$selinux"

# Record the bytes actually installed, so the evidence can be tied to an
# already validated artifact. Do not access private node state.
for name in tailscaled xtables-legacy-multi rsync; do
    [ -x "$bin_dir/$name" ] || die "missing executable: $name"
    sha256sum "$bin_dir/$name" || die "could not hash $name"
done

smoke() {
    name=$1
    expected_pattern=$2
    shift 2
    version_output=$("$bin_dir/$name" "$@" 2>&1) ||
        die "$name version query failed: $version_output"
    case "$version_output" in
        $expected_pattern) printf '%s: %s\n' "$name" "$version_output" ;;
        *) die "$name unexpected version output: $version_output" ;;
    esac
}
smoke tailscaled '[0-9]*' --version
smoke tailscale '[0-9]*' version
smoke iptables '*(legacy)*' --version
smoke ip6tables '*(legacy)*' --version
smoke rsync 'rsync*' --version

if [ "$page_size" = 16384 ]; then
    echo "PASS: version smoke on Android 16 KiB kernel (not full lifecycle qualification)"
else
    echo "PASS: version smoke on Android 4 KiB kernel (16 KiB runtime untested)"
fi

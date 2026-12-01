#!/bin/bash
# Assemble the WM891S userspace image in a Linux build VM.
set -euo pipefail
if [[ $# != 4 || $EUID != 0 ]]; then
    echo "Usage: sudo bash build-rootfs.sh UBPORTS_ROOTFS HALIUM_TAR DEVICE_YAML OUTPUT.img.gz" >&2
    exit 2
fi
base=$(realpath -e "$1")
halium=$(realpath -e "$2")
profile=$(realpath -e "$3")
output=$(realpath -m "$4")
if [[ -e $output || -L $output ]]; then
    echo "Output already exists: $output" >&2
    exit 1
fi
printf '%s  %s\n' bd6dcae129e3b4ce31ceaa1a3f8b7c49a1e624e02e1e1e3b52f41d227cdcaaa6 "$base" \
    44d33327c659b044f98d6546149e6155d37868d4ea2be8c1fd45ab0ea20b1364 "$halium" | sha256sum -c -
work=$(mktemp -d "$(dirname "$output")/.onn-rootfs.XXXXXXXX")
root="$work/mount"
image="$work/rootfs.img"
mkdir "$root"
cleanup() {
    if mountpoint -q "$root"; then umount "$root" || return; fi
    rm -f -- "$image" "$work/rootfs.img.gz"
    rmdir "$root" "$work"
}
trap cleanup EXIT
truncate -s 5G "$image"
mkfs.ext4 -q -b 4096 -m 0 -L ubuntu-touch "$image"
mount -o loop "$image" "$root"
tar --numeric-owner --xattrs --xattrs-include='*' --same-permissions -xzf "$base" -C "$root"
tar --numeric-owner --same-permissions -xJf "$halium" -C "$root" --strip-components=1 system/var/lib/lxc/android/android-rootfs.img
install -Dm644 "$profile" "$root/etc/deviceinfo/devices/100135794.yaml"
test -x "$root/usr/bin/lomiri"
test -s "$root/var/lib/lxc/android/android-rootfs.img"
cmp "$profile" "$root/etc/deviceinfo/devices/100135794.yaml"
dpkg-query --admindir="$root/var/lib/dpkg" -W -f='${binary:Package} ${Version} ${Architecture} ${db:Status-Status}\n' lomiri
file "$root/usr/bin/lomiri" "$root/var/lib/lxc/android/android-rootfs.img"
if [[ -x /usr/bin/qemu-aarch64-static && $(uname -m) == x86_64 ]]; then
    test ! -e "$root/run/onn-build-qemu-aarch64"
    install -m755 /usr/bin/qemu-aarch64-static "$root/run/onn-build-qemu-aarch64"
    chroot "$root" /run/onn-build-qemu-aarch64 /bin/sh -ec \
        '. /etc/os-release; test "$VERSION_ID" = 24.04; test -x /usr/bin/lomiri; printf "ARM64 shell in %s\n" "$PRETTY_NAME"'
    rm "$root/run/onn-build-qemu-aarch64"
fi
df -h "$root"
umount "$root"
e2fsck -fn "$image"
sha256sum "$image"
gzip -1nc "$image" > "$work/rootfs.img.gz"
gzip -t "$work/rootfs.img.gz"
chmod 644 "$work/rootfs.img.gz"
ln "$work/rootfs.img.gz" "$output"
sha256sum "$output"

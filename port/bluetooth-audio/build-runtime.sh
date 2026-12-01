#!/bin/bash
# Build on x86_64 Linux with root, curl, cpio, kmod, binutils, Python 3, gzip and tar.
set -euo pipefail
test "$(id -u)" = 0
test "$(uname -m)" = x86_64
source_dir=$(cd "$(dirname "$0")" && pwd)
out=$(realpath -m "${1:-bluetooth-audio-runtime.tar.gz}")
work=$(mktemp -d)
cleanup() {
    if mountpoint -q "$work/bootstrap/proc"; then umount "$work/bootstrap/proc" || return; fi
    rm -rf "$work"
}
trap cleanup EXIT
cd "$work"
mirror=https://dl-cdn.alpinelinux.org/alpine/v3.24
for arch in x86_64 aarch64; do
    file="alpine-minirootfs-3.24.4-$arch.tar.gz"
    curl -fSL "$mirror/releases/$arch/$file" -o "$file"
done
kernel=linux-lts-6.18.66-r0.apk
curl -fSL "$mirror/main/aarch64/$kernel" -o "$kernel"
sha256sum -c <<'DIGESTS'
cdaa38cb8de3537967ee5b6c9b6cd00cc962da2b018e6eea48696bb274923012  alpine-minirootfs-3.24.4-x86_64.tar.gz
4b14c18f7e90a063b61462ea1462a5732c154bf6adad594974fe6487cd98a8de  alpine-minirootfs-3.24.4-aarch64.tar.gz
0666154dcd335479e23a41842bb33ff02b5cc05d8cc7f54b27a36f7ebb70471a  linux-lts-6.18.66-r0.apk
DIGESTS
mkdir -p bootstrap
tar xf alpine-minirootfs-3.24.4-x86_64.tar.gz -C bootstrap
mount -t proc -o nosuid,nodev,noexec proc bootstrap/proc
cp -L /etc/resolv.conf bootstrap/etc/resolv.conf
install -m 0644 /etc/ssl/certs/ca-certificates.crt bootstrap/etc/ssl/certs/ca-certificates.crt
for name in host guest; do
    dir=bootstrap/lab/$name
    mkdir -p "$dir"
    tar xf alpine-minirootfs-3.24.4-aarch64.tar.gz -C "$dir"
    case "$name" in
        host) packages=(qemu-system-aarch64=11.0.5-r0) ;;
        guest) packages=(bluez=5.86-r2 bluez-alsa=4.3.1-r0 bluez-alsa-utils=4.3.1-r0 dbus=1.16.2-r2 socat=1.8.1.3-r0 alsa-utils=1.2.15.2-r1) ;;
    esac
    chroot bootstrap /sbin/apk --root "/lab/$name" --arch aarch64 --no-scripts --no-cache add "${packages[@]}"
done
mkdir -p bootstrap/lab/kernel-only
install -m 0644 "$kernel" "bootstrap/lab/$kernel"
chroot bootstrap /sbin/apk --keys-dir /lab/guest/etc/apk/keys verify "/lab/$kernel"
chroot bootstrap /sbin/apk --keys-dir /lab/guest/etc/apk/keys extract --destination /lab/kernel-only "/lab/$kernel"
cp "$source_dir"/{guest-init,host-libs.py} .
bash "$source_dir/pack-runtime.sh" "$work"
install -m 0644 runtime.tar.gz "$out"

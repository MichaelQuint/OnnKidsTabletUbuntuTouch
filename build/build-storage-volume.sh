#!/bin/bash
# Package an already assembled Ubuntu Touch root into a new, regular image file.
set -euo pipefail
if [[ $# != 2 || $EUID != 0 ]]; then
    echo "Usage: sudo bash build-storage-volume.sh MOUNTED-UBUNTU-ROOT NEW-VOLUME.img" >&2
    exit 2
fi
source_root=$(realpath -e "$1")
output=$(realpath -m "$2")
halium=var/lib/lxc/android/android-rootfs.img
[[ -d $source_root && ! -e $output && ! -L $2 ]]
[[ -f $source_root/etc/deviceinfo/devices/100135794.yaml ]]
(cd "$source_root" && sha256sum -c - <<'EOF'
e2e939acda171bcd7ec06233a34665985e2ad2773129f5d67e858b5e567c1956  usr/bin/lomiri
8fcc092d37694a9038e60f5cf65629e5247534a85345f01a2f5cfacb736c0925  var/lib/lxc/android/android-rootfs.img
EOF
)
work=$(mktemp -d "$(dirname "$output")/.onn-volume.XXXXXXXX")
mkdir "$work/mnt"
cleanup() {
    if mountpoint -q "$work/mnt"; then umount "$work/mnt" || return; fi
    rm -f -- "$work/volume.img"
    rmdir -- "$work/mnt" "$work"
}
trap cleanup EXIT
truncate -s 3300M "$work/volume.img"
mkfs.ext4 -q -b 4096 -m 0 -L ONN-UT-DATA -U d0abf14b-c235-4807-bb30-075c15d01b94 "$work/volume.img"
mount -t ext4 -o loop,nodev,nosuid "$work/volume.img" "$work/mnt"
mkdir -p "$work/mnt/images" "$work/mnt/system-data/var/log"
mksquashfs "$source_root" "$work/mnt/images/ubuntu.squashfs" \
    -noappend -comp xz -b 256K -processors 3 -mem 384M -no-progress -e "$halium"
install -m 644 "$source_root/$halium" "$work/mnt/images/android-rootfs.img"
printf '%s\n' onn-100135794-ubuntu-touch-v1 > "$work/mnt/.onn-volume"
rsync -aHAX --numeric-ids "$source_root/var/log/" "$work/mnt/system-data/var/log/"
cmp "$source_root/$halium" "$work/mnt/images/android-rootfs.img"
df -B1 "$work/mnt"
umount "$work/mnt"
e2fsck -fn "$work/volume.img"
ln "$work/volume.img" "$output"
sha256sum "$output"

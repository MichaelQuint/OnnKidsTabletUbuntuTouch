#!/bin/sh
# Stage a new copy of the port's Halium image. It takes effect at the next boot.
set -eu
test "$(id -u)" = 0
test "$(device-info get DetectedName)" = 100135794
dir=/userdata/images
image=$dir/android-rootfs.img
backup=$dir/android-rootfs.before-onn-recorder.img
stock=8fcc092d37694a9038e60f5cf65629e5247534a85345f01a2f5cfacb736c0925
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
lib=libonn-camera-session.so
lib_hash=b139fe276be35594be90a58ae5795ef0dbff97b420fdf8b0350faafcda364755
check() { printf '%s  %s\n' "$1" "$2" | sha256sum -c --status; }
exec 9>/run/lock/onn-camera-recorder
flock -x 9
test -f "$image"
test ! -L "$image"
if [ -e "$backup" ]; then
    test -f "$backup"
    test ! -L "$backup"
    check "$stock" "$backup"
fi
if [ "${1:-}" = --restore ]; then
    test "$#" = 1
    if check "$stock" "$image"; then exit 0; fi
    check "$stock" "$backup"
    mv -fT "$backup" "$image"
    sync -f "$dir"
    echo "Original Halium image selected for next boot."
    exit 0
fi
test "$#" = 0
check "$lib_hash" "$base/$lib"
work=$(mktemp -d "$dir/.onn-recorder-XXXXXX")
mnt=$work/mnt
mkdir "$mnt"
cleanup() {
    if mountpoint -q "$mnt"; then umount "$mnt" || return 1; fi
    rm -f "$work/image"
    rmdir "$mnt" "$work"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
rc=system/etc/init/camera_service.rc
envline='    setenv LD_PRELOAD /system/lib/libonn-camera-session.so'
if ! check "$stock" "$image"; then
    check "$stock" "$backup"
    mount -o loop,ro,noload,noexec,nodev,nosuid "$image" "$mnt"
    check "$lib_hash" "$mnt/system/lib/$lib"
    grep -Fxq "$envline" "$mnt/$rc"
    echo "Camera recorder update is already staged."
    exit 0
fi
cp -p "$image" "$work/image"
truncate -s +16M "$work/image"
resize2fs "$work/image"
mount -o loop,rw,noexec,nodev,nosuid "$work/image" "$mnt"
check 40d031087ce2f6d7060afbbb481a59ee1801df62df132d3d1e0dac3cd12959b0 "$mnt/$rc"
install -m 0644 "$base/$lib" "$mnt/system/lib/$lib"
printf '\n%s\n' "$envline" >> "$mnt/$rc"
sync -f "$mnt"
umount "$mnt"
e2fsck -fn "$work/image"
mount -o loop,ro,noload,noexec,nodev,nosuid "$work/image" "$mnt"
check "$lib_hash" "$mnt/system/lib/$lib"
grep -Fxq "$envline" "$mnt/$rc"
umount "$mnt"
if [ ! -e "$backup" ]; then ln "$image" "$backup"; fi
mv -fT "$work/image" "$image"
sync -f "$dir"
echo "Camera recorder update selected for next boot. Original image retained."

#!/bin/sh
# Apply the recorder fix to a private, unmounted copy of the stock Halium image.
set -eu
test "$#" = 1 && test "$(id -u)" = 0
image=$(realpath -e "$1")
test -f "$image" && test ! -L "$1"
base=$(dirname "$(readlink -f "$0")")
check() { printf '%s  %s\n' "$1" "$2" | sha256sum -c --status; }
lib=libonn-camera-session.so
lib_hash=b139fe276be35594be90a58ae5795ef0dbff97b420fdf8b0350faafcda364755
check 8fcc092d37694a9038e60f5cf65629e5247534a85345f01a2f5cfacb736c0925 "$image"
check "$lib_hash" "$base/$lib"
mnt=$(mktemp -d)
cleanup() {
    if mountpoint -q "$mnt"; then umount "$mnt" || return; fi
    rmdir "$mnt"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
truncate -s +16M "$image"
resize2fs "$image"
mount -o loop,rw,noexec,nodev,nosuid "$image" "$mnt"
rc=$mnt/system/etc/init/camera_service.rc
check 40d031087ce2f6d7060afbbb481a59ee1801df62df132d3d1e0dac3cd12959b0 "$rc"
install -m 0644 "$base/$lib" "$mnt/system/lib/$lib"
line='    setenv LD_PRELOAD /system/lib/libonn-camera-session.so'
printf '\n%s\n' "$line" >> "$rc"
umount "$mnt"
e2fsck -fn "$image"
mount -o loop,ro,noload,noexec,nodev,nosuid "$image" "$mnt"
check "$lib_hash" "$mnt/system/lib/$lib"
grep -Fxq "$line" "$rc"

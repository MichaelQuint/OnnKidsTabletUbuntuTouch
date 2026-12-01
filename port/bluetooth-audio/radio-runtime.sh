#!/bin/bash
set -eu
umask 077
base=/userdata/onn-bluetooth-audio/program
state=/userdata/onn-bluetooth-audio/state
dir=/run/onn-bluetooth-audio
cd "$base"
disk="$state/pairing.ext4"
if [ ! -e "$disk" ]; then
    temp=$(mktemp "$state/.pairing.XXXXXX")
    truncate -s 16M "$temp"
    /sbin/mkfs.ext4 -q -m 0 -L onn-bt "$temp"
    mv "$temp" "$disk"
fi
test -f "$disk"
rm -f "$dir/hci.sock" "$dir/system.sock" "$dir/audio.sock"
bridge=
machine=
stop() {
    if [ -n "$bridge" ]; then kill "$bridge" 2>/dev/null || true; wait "$bridge" 2>/dev/null || true; fi
    if [ -n "$machine" ]; then kill "$machine" 2>/dev/null || true; wait "$machine" 2>/dev/null || true; fi
}
trap stop EXIT
trap 'exit 0' TERM INT
./ld-musl-aarch64.so.1 --library-path "$base/lib" "$base/qemu-system-aarch64" \
    -no-user-config -nodefaults -display none -monitor none -no-reboot \
    -machine virt,gic-version=2 -cpu cortex-a53 -accel tcg,thread=single,tb-size=16 -smp 1 -m 176M -nic none \
    -object rng-random,filename=/dev/urandom,id=rng -device virtio-rng-device,rng=rng \
    -drive file="$disk",if=none,id=keys,format=raw,cache=writethrough -device virtio-blk-device,drive=keys \
    -chardev socket,id=radio,path="$dir/hci.sock",server=on,wait=off -serial chardev:radio \
    -device virtio-serial-device \
    -chardev file,id=log,path="$dir/boot.log" -device virtconsole,chardev=log \
    -chardev socket,id=system,path="$dir/system.sock",server=on,wait=off -device virtserialport,chardev=system,name=ubuntu.bluetooth.system \
    -chardev socket,id=audio,path="$dir/audio.sock",server=on,wait=off -device virtserialport,chardev=audio,name=ubuntu.bluetooth.audio \
    -kernel "$base/Image.gz" -initrd "$base/guest.cpio.gz" -append "console=hvc0 quiet rdinit=/init panic=1 onn_epoch=$(date +%s)" &
machine=$!
/usr/bin/python3 -E -s -B -u "$base/bridge.py" "$dir/hci.sock" &
bridge=$!
while ! grep -q '^Bluetooth audio services started' "$dir/boot.log" 2>/dev/null; do
    kill -0 "$machine" "$bridge" || exit 1
    sleep 1
done
chmod g+w "$dir/system.sock"
systemd-notify --ready
wait -n "$machine" "$bridge" || true
exit 1

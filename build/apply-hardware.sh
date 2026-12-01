#!/bin/bash
# Apply to disposable, mounted copies of the clean v1 Ubuntu root and storage seed.
set -euo pipefail
if [[ $# != 2 || $EUID != 0 ]]; then
    echo "Usage: sudo bash build/apply-hardware.sh MOUNTED-UBUNTU-ROOT MOUNTED-STORAGE-SEED" >&2
    exit 2
fi
root=$(realpath -e "$1")
seed=$(realpath -e "$2")
repo=$(dirname "$(dirname "$(realpath "$0")")")
hw=$repo/port/hardware
bt=$repo/port/bluetooth-audio
for path in "$root" "$seed"; do
    [[ $path != / ]] && mountpoint -q "$path" || exit 1
done
[[ $root != "$seed" && $(cat "$seed/.onn-volume") == onn-100135794-ubuntu-touch-v1 ]]
[[ ! -e "$seed/user-data" && ! -e "$seed/android-data" && ! -e "$seed/images/ubuntu.ext4" ]]
cmp "$repo/build/100135794.yaml" "$root/etc/deviceinfo/devices/100135794.yaml"
[[ -x $root/usr/share/click/preinstalled/camera.ubports/4.2.1/lomiri-camera-app ]]
[[ -f $root/usr/lib/aarch64-linux-gnu/qt5/plugins/mediaservice/libgstmediaplayer.so ]]
[[ $(dpkg-query --admindir="$root/var/lib/dpkg" -W -f='${Version}' ayatana-indicator-bluetooth) == '26.6.1-1ubports1~20260614214408.10~66ea68e+ubports24.04.2' ]]
[[ $(stat -c %u "$root/home/phablet") == 32011 ]]
gid=$(awk -F: '$1=="bluetooth" {print $3}' "$root/etc/group")
[[ $gid =~ ^[0-9]+$ ]]
media=$root/usr/lib/onn-tablet-hardware
data=$seed/onn-bluetooth-audio
[[ ! -e $media && ! -e $data ]]
bash "$hw/patch-recorder-image.sh" "$seed/images/android-rootfs.img"
install -D -m 0644 "$hw/55-onn-microsd.rules" "$seed/system-data/etc/udev/rules.d/55-onn-microsd.rules"

# Keep program files on the read-only root. Pairing state is created on first use.
program=$media/bluetooth
install -d -m 0755 "$program" "$data/versions"
install -d -m 0700 -o 32011 -g "$gid" "$data/state"
while read -r digest name; do
    src=$bt/$name
    if [[ $name == bluetooth-audio-runtime.tar.gz ]]; then src=$repo/images/$name; fi
    printf '%s  %s\n' "$digest" "$src" | sha256sum -c --status
    if [[ $name == bluetooth-audio-runtime.tar.gz ]]; then
        tar --no-same-owner -xzf "$src" -C "$program"
    else
        install -m 0644 "$src" "$program/$name"
    fi
done < "$bt/SHA256SUMS"
chmod 0755 "$program/onn-bluetooth-indicator"
ln -s /usr/lib/onn-tablet-hardware/bluetooth "$data/program"

sys=$root/usr/lib/systemd/system
user=$root/usr/lib/systemd/user
install -m 0644 "$bt/onn-bluetooth-radio.service" "$bt/onn-bluetooth-settings.service" "$sys/"
install -d "$sys/multi-user.target.wants" "$sys/bluebinder.service.d"
for unit in onn-bluetooth-radio.service onn-bluetooth-settings.service; do
    ln -s "../$unit" "$sys/multi-user.target.wants/$unit"
done
printf '[Unit]\nConditionPathExists=/dev/vhci\n' > "$sys/bluebinder.service.d/50-onn-vhci.conf"
install -m 0644 "$bt/onn-bluetooth-output.service" "$user/"
install -d "$user/default.target.wants" "$user/ayatana-indicator-bluetooth.service.d"
ln -s ../onn-bluetooth-output.service "$user/default.target.wants/onn-bluetooth-output.service"
printf '[Service]\nExecStart=\nExecStart=/userdata/onn-bluetooth-audio/program/onn-bluetooth-indicator\n' > "$user/ayatana-indicator-bluetooth.service.d/70-onn-audio.conf"

install -m 0644 "$hw/onn-torch.py" "$media/"
install -m 0644 "$hw/onn-torch.socket" "$user/"
sed 's|%h/.local/share/onn-tablet-hardware|/usr/lib/onn-tablet-hardware|' "$hw/onn-torch.service" > "$user/onn-torch.service"
install -d "$media/deviceinfo" "$user/ayatana-indicator-power.service.d"
{ cat "$repo/build/100135794.yaml"; printf '\n  FlashlightSysfsPath: "/run/user/32011/onn-rear-torch"\n'; } > "$media/deviceinfo/100135794.yaml"
printf '[Unit]\nRequires=onn-torch.socket\nAfter=onn-torch.socket\n\n[Service]\nEnvironment=DEVICEINFO_DEVICE_PATH=/usr/lib/onn-tablet-hardware/deviceinfo\n' > "$user/ayatana-indicator-power.service.d/50-onn-torch.conf"
camera=$user/lomiri-app-launch--application-click--camera.ubports_camera_4.2.1--.service.d
install -d "$camera"
printf '[Service]\nEnvironment=QT_MULTIMEDIA_PREFERRED_PLUGINS=gstreamermediaplayer\n' > "$camera/50-onn-camera.conf"

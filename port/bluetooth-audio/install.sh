#!/bin/sh
# Run with sudo on the tablet. Put the downloaded runtime beside this file.
set -eu
test "$(id -u)" = 0
test "$(device-info get DetectedName)" = 100135794
test "$(id -u phablet)" = 32011
root=/userdata/onn-bluetooth-audio
base=$(dirname "$(readlink -f "$0")")
units=/etc/systemd/system
userdo() {
    runuser -u phablet -- env HOME=/home/phablet XDG_RUNTIME_DIR=/run/user/32011 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/32011/bus "$@"
}
if [ "${1:-}" = --remove ]; then
    userdo systemctl --user disable --now onn-bluetooth-output.service || true
    userdo sh -ec 'd="$HOME/.config/systemd/user"; rm -f "$d/onn-bluetooth-output.service" "$d/ayatana-indicator-bluetooth.service.d/70-onn-audio.conf"'
    userdo systemctl --user daemon-reload
    systemctl disable --now onn-bluetooth-settings.service onn-bluetooth-radio.service
    rm -f "$units/onn-bluetooth-settings.service" "$units/onn-bluetooth-radio.service"
    systemctl daemon-reload
    userdo systemctl --user restart ayatana-indicator-bluetooth.service
    exit 0
fi
test "$#" = 0
test ! -e /dev/vhci
test "$(dpkg-query -W -f='${Version}' ayatana-indicator-bluetooth)" = '26.6.1-1ubports1~20260614214408.10~66ea68e+ubports24.04.2'
install -d -m 0755 "$root" "$root/versions"
install -d -m 0700 -o phablet -g bluetooth "$root/state"
stage=$(mktemp -d "$root/versions/.new.XXXXXX")
trap 'if [ -n "${stage:-}" ]; then rm -rf "$stage"; fi' EXIT
# Copy as data, verify in a private root-owned directory, then unpack the verified distribution archive.
for file in radio-runtime.sh settings-service.py audio-output.py bridge.py radio_check.py onn-bluetooth-indicator onn-bluetooth-radio.service onn-bluetooth-settings.service onn-bluetooth-output.service bluetooth-audio-runtime.tar.gz SHA256SUMS; do
    install -m 0644 "$base/$file" "$stage/$file"
done
(cd "$stage" && sha256sum -c SHA256SUMS)
version=$(sha256sum "$stage/SHA256SUMS" | cut -c1-20)
target="$root/versions/$version"
if [ ! -d "$target" ]; then
    tar -xzf "$stage/bluetooth-audio-runtime.tar.gz" --no-same-owner -C "$stage"
    rm "$stage/bluetooth-audio-runtime.tar.gz"
    chmod 0755 "$stage" "$stage/onn-bluetooth-indicator"
    mv "$stage" "$target"
    stage=
fi
systemctl stop onn-bluetooth-settings.service onn-bluetooth-radio.service 2>/dev/null || true
ln -sfn "$target" "$root/program.next"
mv -Tf "$root/program.next" "$root/program"
install -m 0644 "$target"/onn-bluetooth-radio.service "$target"/onn-bluetooth-settings.service "$units/"
systemctl daemon-reload
systemctl enable --now onn-bluetooth-radio.service onn-bluetooth-settings.service
userdo sh -ec '
    d="$HOME/.config/systemd/user"
    mkdir -p "$d/ayatana-indicator-bluetooth.service.d"
    install -m 0644 /userdata/onn-bluetooth-audio/program/onn-bluetooth-output.service "$d/"
    printf "[Service]\nExecStart=\nExecStart=/userdata/onn-bluetooth-audio/program/onn-bluetooth-indicator\n" > "$d/ayatana-indicator-bluetooth.service.d/70-onn-audio.conf"
'
userdo systemctl --user daemon-reload
userdo systemctl --user enable --now onn-bluetooth-output.service
userdo systemctl --user restart onn-bluetooth-output.service ayatana-indicator-bluetooth.service
for unit in onn-bluetooth-radio onn-bluetooth-settings; do systemctl is-active "$unit"; done
for unit in onn-bluetooth-output ayatana-indicator-bluetooth; do userdo systemctl --user is-active "$unit"; done

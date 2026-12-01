#!/bin/sh
# Run as the logged-in Ubuntu Touch user on model 100135794.
set -eu
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
config="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
data="$HOME/.local/share/onn-tablet-hardware"
runtime="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
power="$config/ayatana-indicator-power.service.d/50-onn-torch.conf"
camera="$config/lomiri-app-launch--application-click--camera.ubports_camera_4.2.1--.service.d/50-onn-camera.conf"
if [ "$(id -u)" = 0 ]; then echo "Run as the graphical session user." >&2; exit 1; fi
if [ "${1:-}" = --remove ]; then
    rm -f "$power" "$camera"
    systemctl --user daemon-reload
    systemctl --user restart ayatana-indicator-power.service
    systemctl --user stop onn-torch.socket onn-torch.service || true
    rm -f "$config/onn-torch.socket" "$config/onn-torch.service" "$data/onn-torch.py" "$data/deviceinfo/100135794.yaml"
    systemctl --user daemon-reload
    exit 0
fi
test "$#" = 0
test "$(device-info get DetectedName)" = 100135794
test -x /usr/share/click/preinstalled/camera.ubports/4.2.1/lomiri-camera-app
test -f /usr/lib/aarch64-linux-gnu/qt5/plugins/mediaservice/libgstmediaplayer.so
profile=/etc/deviceinfo/devices/100135794.yaml
test -r "$profile"
/usr/bin/python3 "$base/onn-torch.py" --check
mkdir -p "$data/deviceinfo" "$(dirname "$power")" "$(dirname "$camera")"
install -m 644 "$base/onn-torch.py" "$data/onn-torch.py"
install -m 644 "$base/onn-torch.socket" "$base/onn-torch.service" "$config/"
{ cat "$profile"; printf '\n  FlashlightSysfsPath: "%s/onn-rear-torch"\n' "$runtime"; } > "$data/deviceinfo/100135794.yaml.tmp"
mv "$data/deviceinfo/100135794.yaml.tmp" "$data/deviceinfo/100135794.yaml"
cat > "$power" <<'EOF'
[Unit]
Requires=onn-torch.socket
After=onn-torch.socket

[Service]
Environment=DEVICEINFO_DEVICE_PATH=%h/.local/share/onn-tablet-hardware/deviceinfo
EOF
cat > "$camera" <<'EOF'
[Service]
Environment=QT_MULTIMEDIA_PREFERRED_PLUGINS=gstreamermediaplayer
EOF
systemctl --user daemon-reload
systemctl --user stop onn-torch.service
systemctl --user restart ayatana-indicator-power.service
systemctl --user is-active onn-torch.socket ayatana-indicator-power.service

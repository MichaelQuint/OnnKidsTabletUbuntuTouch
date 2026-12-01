#!/bin/sh
# Avoid repeated bridge startups on the WM891S kernel while its HCI device is absent.
set -eu
test "$(id -u)" = 0
test "$(device-info get DetectedName)" = 100135794
dir=/etc/systemd/system
file="$dir/bluebinder.service.d/50-onn-vhci.conf"
if [ "${1:-}" = --remove ]; then
    systemctl disable --now onn-bluebinder.path
    rm -f "$dir/onn-bluebinder.path" "$file"
    systemctl daemon-reload
    systemctl start --no-block bluebinder.service
    exit 0
fi
test "$#" = 0
mkdir -p "$dir/bluebinder.service.d"
printf '[Unit]\nConditionPathExists=/dev/vhci\n' > "$file"
cat > "$dir/onn-bluebinder.path" <<'EOF'
[Unit]
Description=Start the Bluetooth bridge when virtual HCI is available

[Path]
PathExists=/dev/vhci
Unit=bluebinder.service

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now onn-bluebinder.path
if [ ! -e /dev/vhci ]; then
    systemctl stop bluebinder.service
    systemctl reset-failed bluebinder.service
fi

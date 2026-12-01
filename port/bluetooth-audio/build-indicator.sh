#!/bin/bash
# Cross-build on Ubuntu 22.04 x86_64 against the mounted Ubuntu Touch system squashfs.
set -euo pipefail
test "$#" -ge 1
root=$(realpath "$1")
libs="$root/usr/lib/aarch64-linux-gnu"
out=$(realpath -m "${2:-onn-bluetooth-indicator}")
source_dir=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
git clone --quiet --depth 1 --branch 26.6.1 https://github.com/AyatanaIndicators/ayatana-indicator-bluetooth.git "$work/source"
cd "$work/source"
test "$(git rev-parse HEAD)" = a4c9d40d00c2d4821210651a105d7d4a4b814c06
git apply --unidiff-zero "$source_dir/indicator-rfkill.patch"
sed -e 's|@GETTEXT_PACKAGE@|ayatana-indicator-bluetooth|g' -e 's|@LOCALEDIR@|/usr/share/locale|g' config.h.in > config.h
mkdir -p gen includes
cp config.h gen/
ln -s /usr/include/libnotify includes/libnotify
valac -C --directory gen --target-glib=2.32 --vapidir=vapi --pkg config --pkg rfkill --pkg posix --pkg gio-2.0 --pkg gio-unix-2.0 --pkg libnotify --pkg AyatanaCommon src/*.vala
read -ra flags <<< "$(pkg-config --cflags gio-2.0 gio-unix-2.0 libnotify libayatana-common | sed 's@-I/usr/include/x86_64-linux-gnu @@g')"
aarch64-linux-gnu-gcc -O2 -fPIE -pie -include config.h -Wl,-z,relro,-z,now -Iincludes -I. "${flags[@]}" gen/src/*.c \
    "$libs"/lib{gio-2.0.so.0,gobject-2.0.so.0,glib-2.0.so.0,notify.so.4,ayatana-common.so.0} \
    -Wl,--allow-shlib-undefined -o "$work/indicator"
aarch64-linux-gnu-strip "$work/indicator"
install -m 0755 "$work/indicator" "$out"

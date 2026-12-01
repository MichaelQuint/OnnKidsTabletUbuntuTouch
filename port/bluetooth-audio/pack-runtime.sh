#!/bin/bash
set -euo pipefail
cd "${1:-$(dirname "$(readlink -f "$0")")}"
kernel=$PWD/bootstrap/lab/kernel-only
guest=$PWD/bootstrap/lab/guest
release=$(basename "$kernel"/lib/modules/*)
mkdir -p bundle "$guest/lib/modules/$release"
test -z "$(find "$guest/var/lib/bluetooth" -mindepth 1 -print -quit 2>/dev/null)"
python3 host-libs.py bootstrap/lab/host bundle
python3 - "$kernel/boot/vmlinuz-lts" <<'PY'
import gzip,struct,sys
from pathlib import Path
src=Path(sys.argv[1]).read_bytes()
assert src[4:8]==b'zimg' and src[24:28]==b'gzip'
offset,size=struct.unpack_from('<II',src,8)
kernel=src[offset:offset+size]
assert gzip.decompress(kernel)[56:60]==b'ARM\x64'
Path('bundle/Image.gz').write_bytes(kernel)
PY
for module in virtio_mmio virtio_console virtio_blk virtio_rng ext4 hci_uart rfkill bluetooth ecdh_generic algif_hash algif_skcipher cmac rfcomm hidp uhid uinput; do
    modprobe --show-depends -d "$kernel" -S "$release" "$module"
done | sort -u | while read -r kind src _; do
    [ "$kind" = insmod ] || continue
    rel=${src#"$kernel"/}
    mkdir -p "$(dirname "$guest/$rel")"
    case "$src" in
        *.gz) gzip -dc "$src" > "$guest/${rel%.gz}" ;;
        *) cp "$src" "$guest/$rel" ;;
    esac
done
cp "$kernel/lib/modules/$release"/modules.builtin{,.modinfo} "$guest/lib/modules/$release/"
touch "$guest/lib/modules/$release/modules.order"
depmod -b "$guest" "$release"
install -m755 guest-init "$guest/init"
(cd "$guest" && find . -print0 | cpio --quiet --null -o -H newc | gzip -1) > bundle/guest.cpio.gz
tar -czf runtime.tar.gz -C bundle .
du -sh bundle runtime.tar.gz

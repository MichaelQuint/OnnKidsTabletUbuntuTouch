"""Build the three slot B images for one WM891S data-only DSU allocation."""
import argparse
import gzip
import hashlib
import secrets
import struct
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PORT = ROOT / "port"
RAMDISK = ROOT / "build" / "ramdisk"
TEMPLATE_SHA = "e7ae68b032512c459ccb2bfda50fcec85bb9140b35a9c3d4e9a5709a5a20be8b"
BASE_SIZE = 6578440
BASE_SHA = "f2ce38149e19edcceaf6160c33ca177da76ccd7d9002be6735635f4373ea340f"
EXECUTABLE = {"onn/prepare-mappings", "onn/map-stock-vendor", "onn/prepare-board-userspace",
              "onn/provision-from-usb", "onn/install-kernel-root"}


def align(size, boundary):
    return (size + boundary - 1) // boundary * boundary


def newc(files):
    """Linux initramfs newc archive, with Unix modes independent of the build host."""
    archive = bytearray()
    directories = {p.as_posix() for name in files for p in Path(name).parents if p != Path(".")}
    entries = [(name, 0o40755, b"") for name in sorted(directories)]
    entries += [(name, 0o100755 if name in EXECUTABLE else 0o100644, data)
                for name, data in sorted(files.items())]
    entries.append(("TRAILER!!!", 0, b""))
    for ino, (name, mode, data) in enumerate(entries, 1):
        path = name.encode("ascii") + b"\0"
        fields = (ino, mode, 0, 0, 1, 0, len(data), 0, 0, 0, 0, len(path), 0)
        archive.extend(("070701" + "".join(f"{v:08x}" for v in fields)).encode())
        archive.extend(path)
        archive.extend(bytes(-len(archive) % 4))
        archive.extend(data)
        archive.extend(bytes(-len(archive) % 4))
    archive.extend(bytes(-len(archive) % 512))
    return gzip.compress(bytes(archive), compresslevel=6, mtime=0)


def template_components():
    image = (ROOT / "images/tested-boot_b.img").read_bytes()
    if hashlib.sha256(image).hexdigest() != TEMPLATE_SHA:
        raise ValueError("The reference boot image differs from the tested image. Check Git LFS.")
    kernel_size, _, rd_size, _, _, _, _, page, version = struct.unpack_from("<9I", image, 8)
    dt_size = struct.unpack_from("<I", image, 1648)[0]
    if (image[:8], page, version) != (b"ANDROID!", 2048, 2):
        raise ValueError("Expected an Android v2 boot header")
    rd_start = page + align(kernel_size, page)
    dt_start = rd_start + align(rd_size, page)
    base = image[rd_start:rd_start + BASE_SIZE]
    if hashlib.sha256(base).hexdigest() != BASE_SHA:
        raise ValueError("The allocation-independent base initramfs failed verification")
    return image[:page], image[page:page + kernel_size], base, image[dt_start:dt_start + dt_size]


def boot_image(header, kernel, ramdisk, device_tree):
    header = bytearray(header)
    digest = hashlib.sha1()  # Android v2 boot header image ID
    for part in (kernel, ramdisk, b"", b"", device_tree):
        digest.update(part)
        digest.update(struct.pack("<I", len(part)))
    struct.pack_into("<I", header, 16, len(ramdisk))
    header[576:608] = digest.digest() + bytes(12)
    return bytes(header) + b"".join(p + bytes(-len(p) % len(header)) for p in (kernel, ramdisk, device_tree))


def install_entry(command):
    return f"""
mountroot() {{
    /bin/busybox timeout -t 1800 /onn/{command} || wm_stop '{command} failed'
    /onn/lib/ld-musl-aarch64.so.1 --library-path /onn/lib /onn/bin/reboot-mode bootloader
    wm_stop 'installer reboot returned unexpectedly'
}}
""".encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("metadata", type=Path)
    parser.add_argument("key", type=Path, help="Your own RSA-2048 development key")
    parser.add_argument("output", type=Path, help="New output directory")
    args = parser.parse_args()
    key = args.key.resolve(strict=True)
    if args.output.exists():
        parser.error("Choose a new output directory")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    header, kernel, base, device_tree = template_components()
    avb = [sys.executable, str(ROOT / "tools/avbtool.py")]
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        stage = Path(tmp)
        metadata = args.metadata.read_bytes()
        meta = stage / "lp_metadata"
        meta.write_bytes(metadata)
        table = subprocess.check_output([sys.executable, str(PORT / "inspect-dsu-storage.py"),
                                         str(meta), "--volume-table"]).replace(b"\r\n", b"\n")
        files = {p.relative_to(RAMDISK).as_posix(): p.read_bytes()
                 for p in RAMDISK.rglob("*") if p.is_file()}
        files["vendor/firmware/Himax_firmware.bin"] = files["lib/firmware/Himax_firmware.bin"]
        files["onn/volume-metadata"] = metadata
        files["onn/volume-table"] = table
        output = stage / "images"
        output.mkdir()
        for name, entry in (("seed-install", "provision-from-usb"), ("root-install", "install-kernel-root"),
                            ("ubuntu-boot", None)):
            overlay = files.copy()
            if entry:
                for script in ("usb-transfer", entry):
                    overlay["onn/" + script] = (PORT / script).read_bytes()
                if entry == "provision-from-usb":
                    overlay["onn/populate-dsu-volume.py"] = (PORT / "populate-dsu-volume.py").read_bytes()
                overlay["onn/storage"] += install_entry(entry)
            # avbtool resolves the "boot" hash descriptor by this filename.
            dest = stage / "boot.img"
            dest.write_bytes(boot_image(header, kernel, base + newc(overlay), device_tree))
            subprocess.run(avb + ["add_hash_footer", "--image", str(dest), "--partition_name", "boot",
                                  "--partition_size", "33554432", "--algorithm", "SHA256_RSA2048",
                                  "--key", str(key), "--salt", secrets.token_hex(32),
                                  "--prop", "com.android.build.boot.os_version:12",
                                  "--prop", "com.android.build.boot.security_patch:2024-04-05"], check=True)
            subprocess.run(avb + ["verify_image", "--image", str(dest), "--key", str(key)], check=True)
            dest.rename(output / (name + ".img"))
        with (output / "SHA256SUMS").open("w", encoding="ascii", newline="\n") as sums:
            for path in sorted(output.glob("*.img")):
                sums.write(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n")
        output.rename(args.output)
        print("Built images for allocation", hashlib.sha256(metadata).hexdigest())


if __name__ == "__main__":
    main()

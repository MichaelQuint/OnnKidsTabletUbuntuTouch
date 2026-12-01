"""Provision the port's pinned Ubuntu filesystem into its dedicated DSU mapping."""
import gzip
import hashlib
import os
from pathlib import Path
import stat
import struct
import subprocess
import sys


ARCHIVE_SHA = "1a4f4dd026eee073e8dd1ab852122c246dd87f0ffb237d5d2d8dd24efe41440d"
IMAGE_SHA = "fe4158b09abef95119b8a2c514e3122bdc8aab0f5e73204329d2aec9b8e4fa3f"
IMAGE_BYTES = 8589934592
VOLUME_BYTES = 8589934592
BLOCK = 4096
CHUNK = 1024 * 1024


def read_hash(volume, size, prefix=b""):
    digest = hashlib.sha256(prefix)
    remaining = size
    while remaining:
        data = volume.read(min(remaining, CHUNK))
        if not data:
            raise OSError("Short read from Ubuntu volume")
        digest.update(data)
        remaining -= len(data)
    return digest.hexdigest()


def populate(archive, volume):
    if hashlib.file_digest(archive, "sha256").hexdigest() != ARCHIVE_SHA:
        raise ValueError("Unexpected Ubuntu archive")
    archive.seek(0)
    with gzip.GzipFile(fileobj=archive) as image:
        header = image.read(BLOCK)
        existing = volume.read(BLOCK)
        if existing != bytes(BLOCK):
            if existing == header and read_hash(volume, IMAGE_BYTES - BLOCK, header) == IMAGE_SHA:
                return
            raise ValueError("The allocation already contains a different filesystem")
        remaining = IMAGE_BYTES - BLOCK
        while remaining:
            data = image.read(min(CHUNK, remaining))
            if not data or volume.write(data) != len(data):
                raise OSError("Incomplete Ubuntu image write")
            remaining -= len(data)
        if image.read(1):
            raise ValueError("Ubuntu image was longer than expected")
    volume.flush()
    os.fsync(volume.fileno())
    # Android zeros the first 4 KiB of a fresh allocation. Commit that block
    # last, so interrupted writes can be retried before the volume is mounted.
    volume.seek(BLOCK)
    if read_hash(volume, IMAGE_BYTES - BLOCK, header) != IMAGE_SHA:
        raise OSError("Readback failed before committing the filesystem header")
    volume.seek(0)
    if volume.write(header) != BLOCK:
        raise OSError("Short filesystem header write")
    volume.flush()
    os.fsync(volume.fileno())
    volume.seek(0)
    if read_hash(volume, IMAGE_BYTES) != IMAGE_SHA:
        raise OSError("Committed filesystem readback failed")


def main(archive):
    import fcntl

    args = Path("/proc/cmdline").read_text().split()
    board = Path("/proc/device-tree/compatible").read_bytes().lower().split(b"\0")
    if b"mediatek,mt6768" in board and "androidboot.slot_suffix=_b" in args:
        backing = {"/dev/mmcblk0p45"}
    elif b"linux,dummy-virt" in board and {"onn.storage_test=1", "onn.dsu_test=1"} <= set(args):
        backing = {str(p) for p in Path("/dev").glob("vd[a-e]")
                   if (Path("/sys/class/block") / p.name / "size").read_text().strip() == str(21631041536 // 512)}
    else:
        raise ValueError("Expected the tablet's slot B or the virtual DSU test board")
    if len(backing) != 1:
        raise ValueError("Expected exactly one backing device")
    target = Path("/dev/mapper/onn_ubuntu_b").resolve(strict=True)
    node = target.stat()
    if not stat.S_ISBLK(node.st_mode):
        raise ValueError("Expected the dedicated Ubuntu block device")
    number = f"{os.major(node.st_rdev)}:{os.minor(node.st_rdev)}"
    name = Path("/sys/dev/block") / number / "dm/name"
    if name.read_text().strip() != "onn_ubuntu_b":
        raise ValueError("Unexpected device-mapper target")
    # The installer initramfs records the allocation table after checking
    # Android's metadata. Check the live mapping before opening it for writes.
    expected = Path("/run/onn-volume.table").read_text().splitlines()
    normalized = []
    for entry in expected:
        start, length, kind, path, offset = entry.split()
        if kind != "linear" or path not in backing:
            raise ValueError("Unexpected physical backing")
        device = os.stat(path).st_rdev
        normalized.append([start, length, kind, f"{os.major(device)}:{os.minor(device)}", offset])
    table = subprocess.check_output(["dmsetup", "table", "onn_ubuntu_b"], text=True)
    if not normalized or [line.split() for line in table.splitlines()] != normalized:
        raise ValueError("Live mapping differs from the verified allocation")
    with open(archive, "rb") as src:
        fd = os.open(target, os.O_RDWR | os.O_EXCL)
        with os.fdopen(fd, "r+b", buffering=0) as out:
            size = struct.unpack("=Q", fcntl.ioctl(fd, 0x80081272, bytes(8)))[0]
            if size != VOLUME_BYTES:
                raise ValueError("Expected the dedicated 8 GiB volume")
            populate(src, out)
    print(f"Ubuntu volume verified: {IMAGE_SHA}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: populate-dsu-volume.py VERIFIED-UBUNTU-ARCHIVE")
    main(sys.argv[1])

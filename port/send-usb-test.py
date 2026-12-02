"""Send verified OS images to the Ubuntu Touch diagnostic initramfs."""
import argparse
import hashlib
from pathlib import Path
import re
import sys
import time

import serial
from serial.tools import list_ports


IMAGES = (
    ("ubuntu.squashfs", 751960064, "33e7ba5253e49fc6ad309031ce985cd0ed77a1bde329857bc273d47fa2b40626"),
    ("storage.img.gz", 951883652, "2f520b48ad9fe795719cb4ff81bf3afe33235da7cb67f30c79ede3e013eec8f2"),
)


def find_port(seconds, usb_port=None):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        matches = [p.device for p in list_ports.comports()
                   if (p.vid, p.pid, p.serial_number) == (0x1D6B, 0x0104, "ONNUTBOOT01")
                   and (usb_port is None or p.device == usb_port)]
        if len(matches) > 1:
            raise RuntimeError("Connect only the target tablet for the USB installer")
        if matches:
            return matches[0]
        time.sleep(0.5)
    suffix = f" on {usb_port}" if usb_port else ""
    raise TimeoutError(f"The WM891S Ubuntu diagnostic USB interface did not appear{suffix}")


def wait_line(port, pending, expected, seconds, quiet=False):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        newline = pending.find(b"\n")
        if newline >= 0:
            if newline > 8192:
                raise ValueError("Unrecognized response from boot test")
            value = pending[:newline].decode(errors="replace").strip()
            del pending[:newline + 1]
            if not quiet or value != expected:
                print(value, flush=True)
            if value.startswith("ONN-UT ERROR"):
                raise RuntimeError(value)
            if value == expected:
                return
        elif len(pending) > 8192:
            raise ValueError("Unrecognized response from boot test")
        else:
            pending.extend(port.read(max(1, min(port.in_waiting, 16384))))
    raise TimeoutError(f"Waiting for {expected}, last partial line {bytes(pending[-200:])!r}")

def read_allocation(destination, emulator_port, usb_port=None):
    if destination.exists():
        raise FileExistsError(destination)
    endpoint = f"socket://127.0.0.1:{emulator_port}" if emulator_port else find_port(180, usb_port)
    with serial.serial_for_url(endpoint, baudrate=115200, timeout=30, write_timeout=10) as port:
        port.write(b"ONN-UT READ ALLOCATION\n")
        header = port.read_until(b"\n", 160).strip()
        match = re.fullmatch(rb"ONN-UT ALLOCATION ([0-9]+) ([a-f0-9]{64})", header)
        if not match:
            raise ValueError(f"Unexpected allocation response {header!r}")
        size = int(match[1])
        if not 4224 <= size <= 4 * 1024 * 1024:
            raise ValueError("Unexpected allocation metadata size")
        data = port.read(size)
        end = port.read_until(b"\n", 128).strip()
        if (len(data) != size or hashlib.sha256(data).hexdigest().encode() != match[2]
                or end != b"ONN-UT ALLOCATION END"):
            raise ValueError("Incomplete or corrupt allocation metadata")
        with destination.open("xb") as output:
            output.write(data)
        port.write(b"ONN-UT ALLOCATION SAVED\n")
    print(f"Read {size} allocation metadata bytes, SHA-256 {match[2].decode()}", flush=True)


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("ubuntu", type=Path, nargs="?")
    args.add_argument("image", type=Path, nargs="?", help="Dedicated storage seed archive")
    group = args.add_mutually_exclusive_group(required=True)
    group.add_argument("--install-volume", action="store_true", help="Populate the allocation bound to the booted installer")
    group.add_argument("--install-kernel-root", type=Path, metavar="ARCHIVE", help="Add the verified kernel-mountable Ubuntu system to the existing volume")
    group.add_argument("--read-allocation", type=Path, help="Save the allocation metadata from the read-only USB boot")
    connection = args.add_mutually_exclusive_group()
    connection.add_argument("--port", metavar="USB_PORT", help="USB serial port from python -m serial.tools.list_ports")
    connection.add_argument("--emulator-port", type=int, help="Local QEMU socket port")
    files = args.parse_args()
    if files.read_allocation:
        if files.ubuntu or files.image:
            args.error("The allocation reader takes only an output file")
        read_allocation(files.read_allocation, files.emulator_port, files.port)
        return
    if files.install_kernel_root:
        if files.ubuntu or files.image:
            args.error("The kernel root installer takes one gzip archive")
        paths = (files.install_kernel_root,)
        images = (("kernel-root.img.gz", 1224039945, "f42829eb43562f4f31f3198e930387d4516e3d67b91e703f65068a4865974c61"),)
    else:
        if not files.ubuntu or not files.image:
            args.error("The Ubuntu and second image paths are required for image transfer")
        paths = (files.ubuntu, files.image)
        images = IMAGES
    for path, (_, size, digest) in zip(paths, images):
        with path.open("rb") as stream:
            if path.stat().st_size != size or hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"Unexpected image {path}")
    endpoint = f"socket://127.0.0.1:{files.emulator_port}" if files.emulator_port else find_port(180, files.port)
    with serial.serial_for_url(endpoint, baudrate=115200, timeout=1, write_timeout=45) as port:
        pending = bytearray()
        if hasattr(port, "set_buffer_size") and not files.emulator_port:
            port.set_buffer_size(rx_size=262144, tx_size=65536)
        if files.install_kernel_root:
            port.write(b"ONN-UT INSTALL KERNEL ROOT\n")
        else:
            port.write(b"ONN-UT INSTALL DEDICATED VOLUME\n")
        for path, (name, size, _) in zip(paths, images):
            wait_line(port, pending, f"ONN-UT SEND {name} {size}", 180)
            started = time.monotonic()
            with path.open("rb") as stream:
                sent = 0
                while sent < size:
                    amount = min(8 * 1024 * 1024, size - sent)
                    wait_line(port, pending, f"ONN-UT BLOCK {sent} {amount}", 60, quiet=True)
                    block_start = time.monotonic()
                    remaining = amount
                    while remaining:
                        chunk = stream.read(min(32768, remaining))
                        if not chunk or port.write(chunk) != len(chunk):
                            raise IOError(f"Incomplete USB write at byte {sent}")
                        remaining -= len(chunk)
                        sent += len(chunk)
                        if not files.emulator_port and sent % 131072 == 0:
                            delay = (amount - remaining) / (12 * 1024 * 1024) - (time.monotonic() - block_start)
                            if delay > 0:
                                time.sleep(delay)
                    if sent % (128 * 1024 * 1024) == 0:
                        print(f"{name}: sent {sent} of {size} bytes", flush=True)
            print(f"Sent {size} bytes in {time.monotonic()-started:.1f}s", flush=True)
            wait_line(port, pending, f"ONN-UT VERIFIED {name}", 180)
        if files.install_kernel_root:
            wait_line(port, pending, "ONN-UT ROOT VERIFIED", 900)
        else:
            wait_line(port, pending, "ONN-UT VOLUME VERIFIED", 1500)


if __name__ == "__main__":
    if not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    main()

"""Flash one verified stage to boot_b on the selected, already unlocked tablet."""
import argparse
import hashlib
import re
import subprocess
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serial", required=True, help="Tablet serial from fastboot devices in bootloader mode")
    parser.add_argument("image", type=Path)
    args = parser.parse_args()
    if not args.serial.strip():
        parser.error("Enter the tablet serial shown by fastboot devices")
    image = args.image.resolve(strict=True)
    allowed = {"allocation-reader.img", "seed-install.img", "root-install.img", "ubuntu-boot.img"}
    if image.name not in allowed or image.stat().st_size != 33554432:
        parser.error("Expected the allocation reader or an image built for your tablet")
    with image.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if f"{digest}  {image.name}" not in (image.parent / "SHA256SUMS").read_text().splitlines():
        parser.error("Image failed SHA-256 verification")

    def fastboot(*cmd, timeout=45):
        result = subprocess.run(["fastboot", "-s", args.serial, *cmd], text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
        print(result.stdout.strip(), flush=True)
        result.check_returncode()
        return result.stdout

    def getvar(key):
        lines = fastboot("getvar", key).splitlines()
        return next((s[len(key) + 2:].strip() for s in lines if s.startswith(key + ": ")), None)

    for key, value in {"product": "tb8786p1_64_k419", "is-userspace": "no", "unlocked": "yes",
                       "slot-successful:a": "yes", "battery-soc-ok": "yes"}.items():
        if getvar(key) != value:
            raise SystemExit(f"Unexpected {key}. Stopping before writing.")
    if int(getvar("partition-size:boot_b") or "0", 16) != image.stat().st_size:
        raise SystemExit("Unexpected boot_b partition size")
    slot = getvar("current-slot")
    if slot not in ("a", "b"):
        raise SystemExit("Unknown current slot")
    result = fastboot("flash", "boot_b", str(image), timeout=120)
    if not re.search(r"Writing 'boot_b'\s+OKAY", result):
        raise SystemExit("The bootloader did not confirm the boot_b write")
    if slot == "a":
        fastboot("set_active", "b")
        fastboot("reboot", "bootloader")
        time.sleep(3)
    if getvar("current-slot") != "b" or getvar("slot-unbootable:b") != "no":
        raise SystemExit("Slot B is not ready. The tablet remains in the bootloader.")
    fastboot("reboot")


if __name__ == "__main__":
    main()

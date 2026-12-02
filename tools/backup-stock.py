"""Read the original 30 firmware images via an authorized, root-capable ADB guest."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serial", required=True, help="Tablet serial from adb devices -l in the development guest")
    parser.add_argument("directory", type=Path, help="Local backup directory, outside source control")
    args = parser.parse_args()
    if not args.serial.strip():
        parser.error("Enter the tablet serial shown by adb devices -l")
    adb = ["adb", "-s", args.serial]

    def shell(*cmd):
        return subprocess.check_output([*adb, "shell", *cmd], text=True).strip()
    if shell("id", "-u") != "0":
        parser.error("This readback requires an authorized root ADB session in the development guest")
    if shell("getprop", "ro.boot.slot_suffix") != "_a":
        parser.error("Expected the guest to be running on stock slot A")
    expected = json.loads((Path(__file__).resolve().parents[1] / "docs/stock-partitions.json").read_text())
    args.directory.mkdir(parents=True, exist_ok=True)
    for name, entry in expected.items():
        block = "/dev/block/by-name/" + name
        path = args.directory / entry["file"]
        size = int(shell("blockdev", "--getsize64", block))
        digest = shell("sha256sum", block).split()[0]
        if size != entry["bytes"] or digest != entry["sha256"]:
            raise ValueError(f"{name} differs from the tested firmware. Stop before installing this port.")
        if path.exists():
            with path.open("rb") as saved:
                if path.stat().st_size != size or hashlib.file_digest(saved, "sha256").hexdigest() != digest:
                    raise ValueError(f"Existing backup does not match: {path}")
        else:
            part = path.with_suffix(".partial")
            with part.open("xb") as stream:
                subprocess.run([*adb, "exec-out", "cat", block], stdout=stream, check=True)
            with part.open("rb") as stream:
                if part.stat().st_size != size or hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                    raise OSError(f"Incomplete readback of {name}; retained {part}")
            part.rename(path)
        print(f"Verified {name}: {size} bytes", flush=True)


if __name__ == "__main__":
    main()

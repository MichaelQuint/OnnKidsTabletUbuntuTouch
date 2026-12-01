"""Read an AOSP DSU lp_metadata file and report its block mappings in sectors."""
import argparse
import hashlib
import json
from pathlib import Path
import struct


def checked_digest(blob, field):
    expected = blob[field:field + 32]
    actual = hashlib.sha256(blob[:field] + bytes(32) + blob[field + 32:]).digest()
    if actual != expected:
        raise ValueError("Metadata checksum mismatch")


def read_dsu(data):
    if len(data) < 4224 or struct.unpack_from("<II", data) != (0x616C4467, 52):
        raise ValueError("Expected a DSU image metadata file")
    checked_digest(data[:52], 8)
    maximum, slots, block = struct.unpack_from("<III", data, 40)
    header = data[4096:4224]
    if (slots, block) != (1, 512) or struct.unpack_from("<IHHI", header) != (0x414C5030, 10, 0, 128):
        raise ValueError("Unexpected DSU metadata version or geometry")
    checked_digest(header, 12)
    tables = data[4224:]
    if len(tables) + len(header) > maximum or len(tables) != struct.unpack_from("<I", header, 44)[0]:
        raise ValueError("Invalid table size")
    if hashlib.sha256(tables).digest() != header[48:80]:
        raise ValueError("Table checksum mismatch")

    def table(index, size):
        start, count, stride = struct.unpack_from("<III", header, 80 + index * 12)
        if stride != size or start + count * size > len(tables):
            raise ValueError("Invalid table descriptor")
        return [tables[start + i * size:start + (i + 1) * size] for i in range(count)]

    devices = table(3, 64)
    if len(devices) != 1 or devices[0][24:60].rstrip(b"\0") != b"userdata":
        raise ValueError("Expected the DSU's physical userdata backing")
    first, _, _, size = struct.unpack_from("<QIIQ", devices[0])
    extents = table(1, 24)
    parts = {}
    occupied = []
    for entry in table(0, 52):
        name = entry[:36].rstrip(b"\0").decode("ascii")
        flags, begin, count, group = struct.unpack_from("<IIII", entry, 36)
        if not name.endswith("_gsi") or name in parts or group != 0 or begin + count > len(extents):
            raise ValueError("Unexpected DSU partition entry")
        mapped = []
        offset = 0
        for extent in extents[begin:begin + count]:
            sectors, kind, sector, device = struct.unpack("<QIQI", extent)
            if not sectors or kind != 0 or device != 0 or sector < first or (sector + sectors) * 512 > size:
                raise ValueError("Invalid linear extent")
            occupied.append((sector, sector + sectors))
            mapped.append([offset, sectors, sector])
            offset += sectors
        parts[name] = {"attributes": flags, "sectors": offset, "linear": mapped}
    ordered = sorted(occupied)
    if any(previous[1] > current[0] for previous, current in zip(ordered, ordered[1:])):
        raise ValueError("Overlapping DSU extents")
    return {"metadata_sha256": hashlib.sha256(data).hexdigest(), "backing_bytes": size, "partitions": parts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("metadata", type=Path)
    parser.add_argument("--volume-table", action="store_true", help="Emit the dedicated 8 GiB Ubuntu mapping")
    args = parser.parse_args()
    report = read_dsu(args.metadata.read_bytes())
    if args.volume_table:
        parts = report["partitions"]
        if set(parts) != {"userdata_gsi"} or report["backing_bytes"] != 21631041536:
            parser.error("Expected the WM891S dedicated data-only installation")
        part = parts["userdata_gsi"]
        if part["attributes"] != 0 or part["sectors"] != 16777216:
            parser.error("Expected one writable 8 GiB allocation")
        for extent in part["linear"]:
            print(*extent)
    else:
        print(json.dumps(report, indent=2))

#!/usr/bin/env python3
"""Bundle one calendar month of clouds, IMERG radar, and GFS wind into a tar.gz.

The previous calendar month is used unless MONTH=YYYY-MM is set.
Writes dist/lumw-archive-YYYY-MM.tar.gz and dist/lumw-archive-YYYY-MM-manifest.json.
Does not delete any live frames.
"""
import json
import os
import re
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist"

SOURCES = (
    ("clouds", "frames", re.compile(r"^(\d{8})_(\d{4})\.jpg$")),
    ("radar", "radar", re.compile(r"^(\d{8})_(\d{4})\.png$")),
    ("wind", "wind", re.compile(r"^(\d{8})_(\d{4})\.json$")),
)


def previous_month(now):
    year, month = now.year, now.month - 1
    if month == 0:
        year -= 1
        month = 12
    return f"{year:04d}-{month:02d}"


def parse_month(value):
    if not re.fullmatch(r"\d{4}-\d{2}", value or ""):
        raise SystemExit(f"month must be YYYY-MM, got {value!r}")
    month = int(value[5:7])
    if month < 1 or month > 12:
        raise SystemExit(f"month must be YYYY-MM, got {value!r}")
    return value


def collect(folder, pattern, month_key):
    directory = ROOT / folder
    if not directory.is_dir():
        return []
    picked = []
    for name in sorted(os.listdir(directory)):
        match = pattern.match(name)
        if not match:
            continue
        stamp = match.group(1)
        key = stamp[:4] + "-" + stamp[4:6]
        if key == month_key:
            picked.append(directory / name)
    return picked


def main():
    requested = os.environ.get("MONTH", "").strip()
    month = parse_month(requested) if requested else previous_month(datetime.now(timezone.utc))
    OUT.mkdir(exist_ok=True)

    groups = {}
    for label, folder, pattern in SOURCES:
        groups[label] = collect(folder, pattern, month)

    manifest = {
        "month": month,
        "createdUtc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "counts": {label: len(files) for label, files in groups.items()},
        "files": {
            label: [folder + "/" + path.name for path in files]
            for (label, folder, _), files in zip(SOURCES, groups.values())
        },
    }
    manifest_path = OUT / f"lumw-archive-{month}-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    archive_path = OUT / f"lumw-archive-{month}.tar.gz"
    prefix = f"lumw-archive-{month}"
    with tarfile.open(archive_path, "w:gz") as tar:
        tar.add(manifest_path, arcname=f"{prefix}/manifest.json")
        for label, folder, _ in SOURCES:
            for path in groups[label]:
                tar.add(path, arcname=f"{prefix}/{folder}/{path.name}")

    print("month", month)
    print("clouds", manifest["counts"]["clouds"], "radar", manifest["counts"]["radar"], "wind", manifest["counts"]["wind"])
    print("wrote", archive_path, archive_path.stat().st_size, "bytes")
    print("wrote", manifest_path)
    if sum(manifest["counts"].values()) == 0:
        print("No frames found for this month; archive still created so the release records the gap.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Plan one or more replay groups offline, without writing files or loading any model."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from restore import CACHE, catalog, resolve, valid


def estimate(data, packages, cache):
    """Charge each selected ZIP once. Do not infer free space from logical file sizes."""
    items = []
    for name in resolve(data, packages):
        info = data["files"][name]
        path = cache / (name + ".zip")
        part = path.with_suffix(".zip.partial")
        if path.is_symlink():
            state = "conflict"
        elif path.exists():
            state = "verified" if valid(path, info["bytes"], info["sha256"]) else "conflict"
        elif part.is_symlink():
            state = "conflict"
        elif part.exists():
            state = "partial" if part.is_file() and part.stat().st_size <= info["bytes"] else "conflict"
        else:
            state = "missing"
        items.append(dict(name=name, state=state, **info))
    return dict(archives=items,
                download_bytes=sum(m["bytes"] for m in items),
                uncached_bytes=sum(m["bytes"] for m in items if m["state"] != "verified"),
                expanded_bytes=sum(m["expanded"] for m in items),
                entries=sum(m["files"] for m in items))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("packages", nargs="+", help="same names as restore.py --list")
    cli.add_argument("--cache", type=Path, default=CACHE, help="ZIP directory used by restore.py")
    cli.add_argument("--json", action="store_true", help="include every archive SHA-256 and exact byte count")
    args = cli.parse_args()
    try:
        result = estimate(catalog(), args.packages, args.cache)
    except (OSError, ValueError) as e:
        cli.error(str(e))
    items = result["archives"]
    conflicts = [m["name"] for m in items if m["state"] == "conflict"]
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for m in items:
            print(f"{m['state']:9} {m['name']:<39} {m['bytes']/2**20:8.2f} MiB  {m['release']}")
        print(f"{len(items)} ZIPs, {result['entries']:,} file entries (may overlap)")
        for label, key in (("Selected ZIPs", "download_bytes"), ("Not verified in cache", "uncached_bytes"),
                           ("Expanded file bytes, counting overlaps", "expanded_bytes")):
            n = result[key]
            print(f"{label}: {n:,} bytes ({n/2**20:.2f} MiB)")
        if conflicts:
            print("Check conflicting files or choose a different --cache:", ", ".join(conflicts))
    return 1 if conflicts else 0


if __name__ == "__main__":
    raise SystemExit(main())

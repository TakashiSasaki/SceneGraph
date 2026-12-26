"""Package only the frozen out-of-tree diagnostics. Never relaunch servers."""
import argparse
import json
from pathlib import Path
import re
from zipfile import ZipFile

from build_evidence import OUT, ROOT, make, require, sha
from evidence_layout import AUXILIARY
from extend_evidence import extend
from extra_runs import load, verify
from restore import catalog, destination, restore


def records(package):
    if package == "016-order":
        # Keep both notices alongside the 24 YCB frames embedded in the request bodies.
        src = ROOT / "experiments/016/household_media/YCB_LICENSE.txt"
        copy = destination(ROOT, ".local/data/household016/sources/YCB_LICENSE.txt")
        body = src.read_bytes().replace(b"\r\n", b"\n")
        if not copy.exists():
            with copy.open("xb") as f:
                f.write(body)
        require(copy.read_bytes() == body and
                sha(copy) == "f19454c89728c0ef57ed9b9b9f9a91b753d9ad681c5a068114d206b6a4c82349",
                "different YCB notices")
        yield copy, sha(copy), copy.stat().st_size
    for tail in AUXILIARY[package]:
        folder = ROOT / "experiments" / tail
        for server in (folder / "servers").glob("*"):
            require({f.name for f in server.iterdir()} ==
                    {"start.json", "props.json", "ready.json", "stop.json", "server.log"}
                    and "utc" in load(server / "stop.json"), "incomplete service logs")
        for path in sorted(folder.rglob("*")):
            if path.is_dir() or path.name in ("writer.lock", "qa.lock"):
                continue
            relative = path.relative_to(ROOT).as_posix()
            require(path == destination(ROOT, relative), relative)
            yield path, sha(path), path.stat().st_size


def freeze(name, items, group):
    require(items and len({p for p, _, _ in items}) == len(items), "missing or duplicated records")
    make(name, items)
    meta = load(OUT / (name + ".json"))
    require(not (OUT / (name + ".review")).exists(), "unresolved release review " + name)
    path = OUT / (name + ".zip")
    with ZipFile(path) as z:
        require(json.loads(z.read("index.json")) ==
                [[p.relative_to(ROOT).as_posix(), h, n] for p, h, n in items], "stale index " + name)
    restore(path, meta, ROOT, verify=True)
    return name, meta, [group]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--tag", required=True)
    cli.add_argument("--output", type=Path, required=True)
    a = cli.parse_args()
    require(not a.output.exists() and re.fullmatch(r"evidence-diagnostics-[0-9]{8}", a.tag),
            "use a new destination and date")
    base = catalog()
    require(a.tag not in {v["release"] for v in base["files"].values()}, "existing tag")
    verify(list(AUXILIARY), pixels=True)
    additions, logs = [], []
    for name in AUXILIARY:
        items = list(records(name))
        logs.extend(item for item in items if item[0].suffix == ".log")
        additions.append(freeze(name, [item for item in items if item[0].suffix != ".log"],
                                "diagnostics"))
    require(len(logs) == 18, "wrong server count")
    additions.append(freeze("diagnostics-logs", logs, "logs"))
    with a.output.open("x", encoding="utf8", newline="\n") as f:
        json.dump(extend(base, a.tag, additions), f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()

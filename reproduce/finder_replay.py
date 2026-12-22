"""Rebuild Finder from its recorded inputs, independently of video codecs or model servers."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

from restore import ROOT, destination, require, sha, valid

EXP = ROOT / "experiments/016"
FINDER = EXP / "finder"
OUT = FINDER / ".local"
CASE = Path(__file__).resolve().parent / "cases/finder"
MANIFESTS = {
    "tum_sources.json": "4c48c8d83a329c8861767a817f583202352c0f3451c15fc7d48187ef93a2bf01",
    "ego_sources.json": "80bebd1a4bdbf293dc42fe4a174ceecfc267fd1313d8590349999ac5e282bf2f",
    "storage_media/sources.json": "c5d6f7c2de302bae16a4d31c739a869522aaff56c0f18cad7f173d747695c3a4",
    "storage_media/wrist_sources.json": "0d7e7e203eff7f23b24878749e37451a2bad6584766f58e0dfe56e2213c02853",
}


def digest(buf):
    return hashlib.sha256(buf).hexdigest()


def checked(path, expected):
    data = path.read_bytes()
    require(digest(data) == expected, "changed input: " + str(path))
    return data


def inventory():
    data = checked(CASE / "files.json.gz", "0cf8aef444025fdb55e0eb0cbff9bdf559d53c63033e5a35e5df77c88257bac8")
    sources = json.loads(gzip.decompress(data))
    paths = [sources["credit"], *sources["images"], *sources["records"]]
    require(len(sources["images"]) == 181 and len(sources["records"]) == 1582 and
            len({name.casefold() for name, *_ in paths}) == 1764, "finder inventory")
    return sources


def verify_files(sources):
    for name, key, size in [sources["credit"], *sources["images"], *sources["records"]]:
        require(valid(destination(ROOT, name), size, key), "missing or changed: " + name)


def receipt():
    buf = checked(FINDER / "receipt.json", "54bbb39c509cf70552995141398e4b13a860dd68e72833a2899a05145c484960")
    rec = json.loads(buf)
    for name, key in rec["code"].items():
        require(sha((EXP if name == "history.py" else FINDER) / name) == key, "changed code: " + name)
    return rec


def catalog(rec):
    buf = checked(CASE / "catalog.json.gz", "eaeb2e50817c2daaaaaee1239f4ec01380b3dbe55cc7e644439477e7e6e3c517")
    raw = gzip.decompress(buf)
    require(digest(raw) == rec["files"]["catalog.json"], "search catalog digest")
    rows = json.loads(raw)
    require(len(rows) == 3349 and Counter(row["family"] for row in rows) == rec["sources"], "search counts")
    return raw


def clips(name):
    return json.loads(checked(EXP / name, MANIFESTS[name]))["clips"]


def movie_metadata(folder, manifests):
    """Frame-only mode reads the pinned manifests. It never claims to verify missing movie bytes."""
    meta = {}
    for name in manifests:
        for clip in clips((folder / name).relative_to(EXP).as_posix()):
            filename = (folder / clip["path"]).resolve().relative_to(ROOT).as_posix()
            require(clip["clip_id"] not in meta, "duplicate clip")
            meta[clip["clip_id"]] = dict(video=filename, video_sha256=clip["sha256"])
    return meta


def check_anchors(rows, anchors, proof, pixels):
    fields = ("video", "video_sha256", "frame", "path", "sha256", "t", "play_ms")
    index = {a["frame"]: a for a in anchors}
    counts = Counter()
    for row in rows:
        for role, ref in (("direct", row), ("parent", row.get("lead"))):
            if not ref or "video" not in ref:
                continue
            key = ref["frame"]
            require(key in index and all(ref[f] == index[key][f] for f in fields), "anchor mismatch: " + key)
            counts[key, role] += 1
    require(len(index) == len(anchors) == proof["anchors"] and
            len({a["video"] for a in anchors}) == proof["sources"] and
            sum(counts.values()) == proof["links"], "anchor counts")
    for role in ("direct", "parent"):
        require(sum(counts[f, role] for f in index) == proof[role], "wrong number of " + role + " observations")
    for key, anchor in index.items():
        require(all(counts[key, role] == anchor[role] for role in ("direct", "parent"))
                and anchor["direct"] + anchor["parent"] > 0, "reference count: " + key)
        require(pixels(anchor["path"]) == anchor["rgb"], "anchor pixels: " + key)


def rgb(path):
    from PIL import Image
    with Image.open(ROOT / path) as image:
        require(image.mode == "RGB", "unexpected color mode: " + path)
        return digest(image.tobytes())


def audit_frames(rows, rec):
    folder = FINDER / "playback"
    proof = json.loads(checked(folder / "proof.json", "52a3fdc369de699e7716bcb4d8878c498ba1875b697c1d4f790df3814a6cc724"))
    require(proof["catalog"] == rec["files"]["catalog.json"] and
            proof["original"] == rec["files"]["index.html"], "playback revision")
    anchors = checked(folder / "anchors.jsonl", proof["files"]["anchors.jsonl"])
    check_anchors(rows, list(map(json.loads, anchors.splitlines())), proof, rgb)
    print("Recorded timestamps and RGB verified:", proof["anchors"], "frames,", proof["direct"],
          "direct links,", proof["parent"], "parent links. Movie bytes not checked in this mode.")


def markup(raw, rec):
    template = (FINDER / "template.html").read_text(encoding="utf8")
    inline = (FINDER / "query.js").read_text(encoding="utf8")
    root = os.path.relpath(ROOT, OUT).replace("\\", "/") + "/"

    def render(text):
        html = text.replace("/*QUERY_SOURCE*/", inline).replace("/*ROOT_PATH*/", json.dumps(root))
        return html.replace("/*SEARCH_ROWS*/", raw.decode().replace("<", "\\u003c")).encode()

    require(digest(render(template)) == rec["files"]["index.html"], "original HTML drift")
    for before, after in [
        ('if(r.video)link(refs,"映像の該当時刻",source(r.video)+"#t="+(r.play_ms/1000).toFixed(6));', ""),
        ("映像リンクは再生形式に対応したアプリで確認してください。", "記録した時刻の静止画を開けます。"),
        ("<h1>記録をさがす</h1>", "<h1>記録をさがす</h1><p>公開版　根拠画像181枚</p>"),
        ('href="../../MATERIALS.md"', 'href="credits.json"'),
        ('href="../../../RESULTS_IN_PROGRESS.md">比較の詳細', 'href="../../../../reproduce/cases/finder/README.md">追試の手順'),
    ]:
        require(template.count(before) == 1, "template drift")
        template = template.replace(before, after)
    return render(template)


def frame_copy(row):
    # The original validator checks all media referenced by a row. Keep video data on the
    # original rows for the independent anchor check. Only pass frame links to validate().
    out = {k: v for k, v in row.items() if k not in {"video", "video_sha256"}}
    if out.get("lead"):
        out["lead"] = frame_copy(out["lead"])
    return out


def reconstruct(raw, rec):
    sources = inventory()
    verify_files(sources)
    sys.path.insert(0, str(FINDER))
    import build
    import pictures
    import products
    # Only substitute the manifest reader here. build.py itself is pinned and still requires
    # all 29 full movies when run directly. The original bytes of both outputs are mandatory.
    with patch.object(build, "movies", movie_metadata):
        rows = [*build.graph_rows(), *pictures.rows(), *products.rows(), *build.fixture_rows()]
    require(build.pack(rows) == raw, "recomputed rows differ from the published search catalog")
    build.validate([frame_copy(row) for row in rows])
    paths = {r["path"] for row in rows for r in (row, row.get("lead")) if r}
    require(paths == {n for n, *_ in sources["images"]}, "image coverage")
    audit_frames(rows, rec)
    return markup(raw, rec)


def save_or_check(path, data, save):
    require(path.resolve() == path and not path.is_symlink(), "redirected output")
    if save and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
    require(path.is_file() and path.read_bytes() == data, "missing or changed output: " + str(path))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--catalog-only", action="store_true", help="read the Git snapshot without media or Python packages")
    cli.add_argument("--save", action="store_true", help="write only missing outputs, otherwise verify")
    args = cli.parse_args()
    rec = receipt()
    raw = catalog(rec)
    if not args.catalog_only:
        page = reconstruct(raw, rec)
        save_or_check(OUT / "frames.html", page, args.save)
        print(OUT / "frames.html", digest(page))
    save_or_check(OUT / "catalog.json", raw, args.save)
    print("Search catalog:", rec["sources"], digest(raw))


if __name__ == "__main__":
    main()

"""Reacquire the development-only public photographs and verify their exact bytes."""
import hashlib
import html
import json
import os
import time
import urllib.request
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MEDIA = ROOT / ".local/data/scene016"
PREVIOUS = ROOT / "experiments/015/dataset/evaluation"
LOCK = HERE / "assets.jsonl"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write(path, text):
    if path.exists():
        if path.read_text(encoding="utf8") != text:
            raise ValueError(f"Existing manifest differs: {path}")
    else:
        path.write_text(text, encoding="utf8", newline="\n")


def acquire(row):
    path = MEDIA / row["file"]
    if path.parent != MEDIA:
        raise ValueError("Unexpected media path")
    if not path.exists():
        req = urllib.request.Request(row["url"], headers={"User-Agent": "SceneGraphPhotoSample/1.0 (research asset indexing; Python urllib)"})
        with urllib.request.urlopen(req, timeout=60) as response:
            data = response.read()
        if digest(data) != row["sha256"]:
            raise ValueError(f"Source bytes changed for {row['id']}")
        with path.open("xb") as stream:
            stream.write(data)
        time.sleep(2)
    raw = path.read_bytes()
    with Image.open(path) as im:
        im.load()
        return {"bytes": len(raw), "width": im.width, "height": im.height,
                "exif_orientation": im.getexif().get(274, 1), "sha256": digest(raw)}


def main():
    MEDIA.mkdir(exist_ok=True, parents=True)
    data = [json.loads(line) for line in LOCK.read_text(encoding="utf8").splitlines()]
    old = json.loads((PREVIOUS / "summary.json").read_text(encoding="utf8"))
    screened = [json.loads(s) for s in (PREVIOUS / "screened-pool.jsonl").read_text(encoding="utf8").splitlines()]
    ids = set(old["previous_ids"]) | {r["id"] for r in screened}
    hashes = set(old["previous_hashes"]) | {r["sha256"] for r in screened}
    clips, views, credit = [], [], []
    for row in data:
        info = acquire(row)
        if any(row[k] != v for k, v in info.items()):
            raise ValueError(f"Asset changed: {row['id']}")
        if row["id"] in ids or row["sha256"] in hashes:
            raise ValueError(f"Duplicate: {row['id']}")
        ids.add(row["id"])
        hashes.add(row["sha256"])
        cid = "still_" + row["id"]
        rel = Path(os.path.relpath(MEDIA / row["file"], HERE)).as_posix()
        clips.append(dict(scene_id=cid, session_id="single", camera_id="unknown", clip_id=cid, kind="photos",
                          photos=[dict(path=rel, relative_ms=0, sha256=row["sha256"])], offset_ms=0,
                          time_scope="isolated photograph; no observed chronology, timestamps or continuity"))
        licence = f'[{row["license"]}]({row["license_url"]})' if row["license_url"] else row["license"]
        credit.append(f'- [{row["id"]}]({row["page"]})　{row["title"]}　{row["author"]}　{licence}　{row["variant"]}')
        views.append(f'<figure><a href="{rel}"><img src="{rel}" loading="lazy"></a><figcaption>'
                     f'<a href="{html.escape(row["page"])}">{row["id"]}</a>　{html.escape(row["note"])}</figcaption></figure>')
    manifest = {"split": "development", "clips": clips}
    write(HERE / "still_sources.json", json.dumps(manifest, indent=2) + "\n")
    write(HERE / "ATTRIBUTION.md", "# 開発用の静止画と出典\n\nOpen ImagesはCVDF配布のJPEG、Wikimedia Commonsは記載した原本または配布サムネイルをそのまま利用。各IDは元の作品ページを指す。\n\n" + "\n".join(credit) + "\n")
    write(HERE / "gallery.html", '<!doctype html><html lang="ja"><meta charset="utf-8"><title>016 公開写真・開発用</title>'
          '<style>body{font:16px sans-serif;display:grid;grid-template-columns:repeat(auto-fill,minmax(350px,1fr));gap:20px;margin:20px}'
          'figure{margin:0}img{width:100%;height:260px;object-fit:contain;background:#e7e7e7}figcaption{padding:7px}</style>'
          '<header style="grid-column:1/-1">016 開発用の独立した静止画。画像で原寸、IDで出典を開く。'
          '<a href="ATTRIBUTION.md">作者と利用条件</a></header>\n' + "\n".join(views) + "\n</html>\n")
    print(len(data), "verified photographs,", sum(r["bytes"] for r in data), "bytes")


if __name__ == "__main__":
    main()

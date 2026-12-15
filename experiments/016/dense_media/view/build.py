"""Create or compare the static inspection page. Local files only, no changes to input data."""
import argparse
from collections import Counter
from html import escape
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
MEDIA = HERE.parent
sys.path.insert(0, str(MEDIA))
import acquire

W, H = 1280, 720
SITE = "https://huggingface.co/datasets/zeredata/bin-picking"
LABELS = {"bottle":"ボトル", "box":"箱", "can":"缶", "pouch":"パウチ"}
INDEX = HERE / "index.html"


def check(test, why):
    if not test:
        raise ValueError(why)


def load(name, expected):
    data = (MEDIA / (name+".jsonl")).read_bytes()
    check(sha256(data).hexdigest() == expected, name + " changed")
    return [json.loads(line) for line in data.splitlines()]


def detail(obj, hidden):
    x,y,w,h = obj["bop_xywh"]
    coco = obj["coco_xywh"]
    a,b,c,d = coco
    check(c > 0 and d > 0 and 0 <= a < a+c <= W and 0 <= b < b+d <= H, "COCO range")
    if hidden:
        check([x,y,w,h] == [-1]*4 and all(k not in obj for k in ("bbox","mask","mask_sha256"))
              and obj["visible_fraction"] == obj["pixels"] == 0, "hidden instance")
        edges, delta, mode = None, None, "hidden"
    else:
        # The two saved widths span first to last pixel, not the half-open image edges.
        edges = [x,y,x+w+1,y+h+1]
        check(all(type(i) is int for i in [x,y,w,h,*coco]) and
              0 <= x < edges[2] <= W and 0 <= y < edges[3] <= H and
              0 < obj["pixels"] <= (w+1)*(h+1) and 0 < obj["visible_fraction"] <= 1 and
              all(math.isclose(u / n, v, rel_tol=0, abs_tol=1e-12)
                  for u,n,v in zip(edges,(W,H,W,H),obj["bbox"], strict=True)), "mask geometry")
        delta = [a-x,b-y,a+c-x-w,b+d-y-h]
        mode = "different" if any(delta) else "same"
    return dict(index=obj["index"], model=obj["model"], label=LABELS[obj["label"]],
                type=obj["label"], pixels=obj["pixels"], fraction=obj["visible_fraction"],
                bop=None if hidden else obj["bop_xywh"], mask_edges=edges, coco=coco,
                coco_id=obj["coco_id"], delta=delta, state=mode)


def dataset():
    # Reopen the local ZIP ranges, check the unmodified RGB bytes, every mask and the COCO records.
    acquire.build(save=False,download=False)
    proof = json.loads((MEDIA/"provenance.json").read_bytes())
    check(proof["license"] == "CC BY 4.0" and proof["author"] == "Umit Kavala"
          and proof["landing"] == SITE + "/resolve/" + proof["revision"] + "/", "source changed")
    src = load("inputs",proof["inputs"])
    ref = load("reference",proof["reference"])
    scenes = []
    for pic,r in zip(src,ref,strict=True):
        key = r["id"]
        check(key == pic["id"] == "z"+pic["sha256"][:16] and
              pic["path"] == ".local/data/dense016/images/"+key+".png" and
              (pic["width"],pic["height"]) == (W,H), "image pairing")
        file = acquire.ROOT / pic["path"]
        link = Path(os.path.relpath(file,HERE)).as_posix()
        check((HERE/link).resolve() == file.resolve() and file.is_file() and
              sha256(file.read_bytes()).hexdigest() == pic["sha256"], "original image")
        items = [detail(o,is_hidden) for is_hidden,k in ((False,"objects"),(True,"hidden")) for o in r[k]]
        items.sort(key=lambda o:o["index"])
        lo,hi = map(int,r["band"].split("-"))
        check([o["index"] for o in items] == list(range(len(items))) and lo<=len(items)<=hi, "scene IDs")
        scenes.append(dict(scene=r["scene"],frame=r["frame"],id=key,href=link,band=r["band"],
                           visible=len(r["objects"]),items=items))
    scenes.sort(key=lambda s:(len(s["items"]),s["scene"]))
    all_items = [o for s in scenes for o in s["items"]]
    counts = Counter(o["state"] for o in all_items)
    check(len({s["scene"] for s in scenes}) == len(scenes) == proof["photos"] == 32 and
          len({o["coco_id"] for o in all_items}) == len(all_items) == 696 and
          counts["different"] == proof["bbox_difference"] == 7 and
          counts["hidden"] == proof["hidden"] == 1 and
          counts["same"] + counts["different"] == proof["visible"] == 695, "dataset composition")
    return scenes


def cases(scenes):
    return sorted(((s,o) for s in scenes for o in s["items"] if o["state"] != "same"),
                  key=lambda p:(p[1]["state"],p[0]["scene"],p[1]["index"]))


def anchor(scene, obj):
    return f'#s{scene["scene"]}-i{obj["index"]}'


def generate(scenes):
    shortcuts = []
    for s,o in cases(scenes):
        mark = "非可視" if o["state"] == "hidden" else f'最大 {max(map(abs,o["delta"]))} px'
        shortcuts.append(f'<a class="issue {o["state"]}" href="{anchor(s,o)}">'
                         f'<b>{s["scene"]:04} · #{o["index"]:02}</b><span>{mark}</span></a>')
    gallery = []
    for lo,hi in acquire.BANDS:
        band = f"{lo}-{hi}"
        thumbs = []
        for s in scenes:
            if s["band"] != band:
                continue
            issue = [o for o in s["items"] if o["state"] != "same"]
            target = (issue or s["items"])[0]
            flag = ""
            if issue:
                mark = "非可視" if target["state"] == "hidden" else "枠差"
                flag = f'<em class="{target["state"]}">{mark} {len(issue)}</em>'
            url = escape(s["href"],quote=True)
            thumbs.append(f'<article><a class="thumb" href="{anchor(s,target)}">'
                          f'<img width="1280" height="720" loading="lazy" src="{url}" alt="場面 {s["scene"]}">'
                          f'{flag}<b>{s["scene"]:04}</b><span>可視 {s["visible"]} / {len(s["items"])}</span></a>'
                          f'<a class="original" href="{url}" target="_blank" rel="noopener">原画 ↗</a></article>')
        check(len(thumbs)==8, "incomplete band")
        gallery.append(f'<h3>{lo}〜{hi} 個体</h3><div class="thumbs">'+"\n".join(thumbs)+'</div>')
    # No fetch(), external fonts, remote scripts or embedded source images.
    payload = ",\n".join(json.dumps(s,ensure_ascii=False,separators=(",",":")) for s in scenes)
    page = (HERE/"page.html.in").read_text(encoding="utf-8")
    for tag,body in [("ISSUES","\n".join(shortcuts)),("GALLERY","\n".join(gallery)),
                     ("DATA","[\n"+payload.replace("<","\\u003c")+"\n]")]:
        check(page.count("@@"+tag+"@@") == 1, "template token")
        page = page.replace("@@"+tag+"@@",body)
    check(SITE in page and "CC BY 4.0" in page and "Umit Kavala" in page, "credit")
    return page.encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true",help="create missing index.html only")
    args = parser.parse_args()
    data = generate(dataset())
    if args.save and not INDEX.exists():
        with INDEX.open("xb") as out:
            out.write(data)
    check(INDEX.read_bytes()==data, "view has changed")
    print("32 scenes, 695 visible, 7 visible box differences, 1 hidden. Verified index.html",sha256(data).hexdigest())


if __name__ == "__main__":
    main()

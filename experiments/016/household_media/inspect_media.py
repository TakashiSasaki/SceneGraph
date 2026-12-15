"""Offline evidence page. Its labels never enter the inference input."""
import argparse
import json

from archive import DATA,HERE,digest,require,save


def build(check):
    pinned = json.loads((HERE/"summary.json").read_bytes())
    for name,key in pinned["hashes"].items():
        require(digest((HERE/name).read_bytes())==key,"changed inputs")
    rgb,annotations = [[json.loads(r) for r in (HERE/f).read_bytes().splitlines()]
                       for f in ("inputs.jsonl","truth.jsonl")]
    page = []
    for image,labels in zip(rgb,annotations,strict=True):
        require(image["id"]==labels["id"] and image["sha256"]==labels["sha256"],"mismatched frame")
        path = image["path"].removeprefix(".local/data/household016/")
        require(digest((DATA/path).read_bytes())==image["sha256"],"image changed")
        row = dict(id=labels["frame_id"],ms=labels["t_ms"],path=path,objects=[])
        for o in labels["objects"]:
            short = {k:o[k] for k in ("id","name","category","rect","full_rect","pixels","all_pixels",
                     "fraction","bop_fraction","outside_frame_pixels")}
            for field,hash_field in (("mask","mask_sha256"),("full_mask","full_sha256")):
                short[field] = o[field].removeprefix(".local/data/household016/")
                require(digest((DATA/short[field]).read_bytes())==o[hash_field],"wrong mask")
            row["objects"].append(short)
        page.append(row)
    src = (HERE/"inspection.template.html").read_text(encoding="utf8")
    payload = json.dumps(page,separators=(",",":")).replace("<","\\u003c")
    out = src.replace("%%DATA%%",payload).encode()
    path = DATA/"inspection.html"
    if check:
        require(path.read_bytes()==out,"inspection page changed")
    else:
        save(path,out)
    print(path)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    build(parser.parse_args().check)

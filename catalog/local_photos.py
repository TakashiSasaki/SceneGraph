"""Build a local, standalone copy of the catalog with the 40 + 60 reference JPEGs."""
import argparse
import base64
import io
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from condition_proof import ROOT, SRC, check, digest, table

HERE = SRC.parent
DEFAULT = ROOT/".local/reports/catalog-photos.html"
MARK = b"<!--LOCAL_PHOTOS-->"
BEGIN = b'<script type="application/json" id="localPhotos">'
END = b"</script>"


def encode(images, folder, dev):
    def safe(image_id, body):
        check(digest(body) == images[image_id]["image_sha256"], "different image " + image_id)
        return base64.b64encode(body).decode("ascii")
    meta, = (t for t in table((HERE/"packages.tsv").read_bytes()) if t["package"]=="test-images")
    f = folder/"test-images.zip"
    check(f.is_file(), "Use python -S reproduce/restore.py --download-only test-images")
    checked = f.read_bytes()
    check(len(checked)==int(meta["bytes"]) and digest(checked)==meta["sha256"], str(f))
    out = {}
    with ZipFile(io.BytesIO(checked)) as z:
        for image, v in images.items():
            check(len(image)==16 and all(c in "0123456789abcdef" for c in image), "image ID")
            if v["package"] == "test-images":
                data = z.read("sha256/"+v["image_sha256"])
            else:
                check(v["package"]=="git" and v["path"]==f"experiments/003/images/{image}.jpg", image)
                data = (dev/(image+".jpg")).read_bytes()
            out[image] = safe(image,data)
    check(len(out)==100, "image count")
    return json.dumps(out, sort_keys=True, separators=(",",":")).encode("ascii")


def build(folder, dev, dest, verify):
    source = (HERE/"index.html").read_bytes()
    check(source.count(MARK)==1, "source marker")
    imgs = {x["image_id"]:x for x in table((HERE/"scored-images.tsv").read_bytes())}
    data = encode(imgs, folder, dev)
    extra = b""
    if dest.resolve()==DEFAULT.resolve() and (DEFAULT.parent/"graphs-016.html").is_file():
        extra = b'<span hidden id="graphCopy"></span>'
    if dest.resolve()==DEFAULT.resolve() and (DEFAULT.parent/"box-history.html").is_file():
        extra += b'<span hidden id="boxCopy"></span>'
    if dest.resolve()==DEFAULT.resolve() and (DEFAULT.parent/"public-refined.html").is_file():
        extra += b'<span hidden id="refineCopy"></span>'
    html = source.replace(MARK, BEGIN+data+END+extra)
    if not verify:
        check(dest.suffix.lower()==".html" and (not dest.exists() or BEGIN in dest.read_bytes()),
              "output exists or is not an HTML report")
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(html)
    check(dest.read_bytes() == html, "different local HTML")
    embedded = json.loads(html.split(BEGIN,1)[1].split(END,1)[0])
    check(embedded.keys()==imgs.keys() and all(digest(base64.b64decode(v,validate=True))==
          imgs[k]["image_sha256"] for k,v in embedded.items()), "embedded images")
    print("100 JPEGs",len(html),"bytes",digest(html),dest)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archives",type=Path,default=ROOT/".local/downloads")
    p.add_argument("--dev",type=Path,default=ROOT/"experiments/003/images")
    p.add_argument("--out",type=Path,default=DEFAULT)
    p.add_argument("--check",action="store_true")
    a = p.parse_args()
    build(a.archives,a.dev,a.out,a.check)


if __name__=="__main__":
    try:
        main()
    except (OSError,ValueError,KeyError) as exc:
        sys.exit(str(exc))

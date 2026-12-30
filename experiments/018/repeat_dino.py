"""Same-device check of two existing recordings of the 60 box frames. No inference."""
import argparse
import gzip
import io
import json
from pathlib import Path
import zipfile
from archives import attempt_table,file_sha
from capture import RECORDS,ROOT,read,require,put,sha
from matched import baseline,times,validate

CLIP="ego_7115c084e3af"
BOX=RECORDS/"graphs/ego/box-k2-v1.jsonl.gz"
REPEAT=RECORDS/"pc-dino-ego-box.jsonl.gz"
TABLE=RECORDS/"pc-dino-box.tsv.gz"

def extract(cache):
    sources=read(ROOT/"reproduce/assets.json")["files"]
    for snapshot,prefix in [("016-inventory","experiments/016/runs/box-k2-v1/"),
                       ("k2-detector-ego",".local/k2-detectors-016/runs/ego-k2-v1/")]:
        p=cache/(snapshot+".zip")
        require(p.stat().st_size==sources[snapshot]["bytes"] and file_sha(p)==sources[snapshot]["sha256"],"wrong archive")
        with zipfile.ZipFile(p) as z:
            idx={name:h for name,h,n in json.loads(z.read("index.json"))}
            def grab(name):
                h=idx[prefix+name+".jsonl"]
                raw=z.read("sha256/"+h)
                require(sha(raw)==h,"archived file mismatch")
                return raw
            raw=grab("predictions")
            if snapshot=="016-inventory":
                require(gzip.decompress(BOX.read_bytes())==raw,"box predictions differ")
                put(TABLE,attempt_table(io.BytesIO(grab("artifacts")),io.BytesIO(grab("attempts"))),True)
            else:
                put(REPEAT,b"".join(line for line in raw.splitlines(True)
                                    if json.loads(line)["clip_id"]==CLIP),True)

def verify():
    a=validate(times(TABLE),300)
    b=validate([r for r in times(baseline("ego")) if r["task"].startswith("D/"+CLIP+"_")],300)
    require(a.keys()==b.keys() and {r["attempt"] for r in a.values()}.isdisjoint(r["attempt"] for r in b.values())
            and max(r["end_utc"] for r in a.values())<min(r["end_utc"] for r in b.values()),"not separate runs")
    require(all(a[k]["request_sha256"]==b[k]["request_sha256"] and
                a[k]["array_sha256"]==b[k]["array_sha256"] for k in a),"different request or array")
    def projections(p,name):
        rows=[json.loads(line) for line in gzip.decompress(p.read_bytes()).splitlines()]
        values={r["task_id"]:r for r in rows}
        require(len(values)==len(rows)==240 and all(r["run_id"]==name and r["clip_id"]==CLIP for r in rows)
                and len({r["frame_id"] for r in rows})==60 and
                {r["condition"] for r in rows}=={"R2-D","R2-geo","R2-low","R2-cap12"},"wrong records")
        return values
    x,y=projections(BOX,"box-k2-v1"),projections(REPEAT,"ego-k2-v1")
    require(x.keys()==y.keys() and all(x[k][f]==y[k][f] for k in x
            for f in ("sha256","frame_id","t_ms","condition","outcome","nodes","edges")),"different graph")
    print("PC repeat: 60 frames, 300 separate attempts per run, all requests, arrays and 240 graph pairs identical")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--extract",type=Path,help="reconstruct compact files from the released snapshots")
    args=p.parse_args()
    if args.extract:extract(args.extract)
    verify()

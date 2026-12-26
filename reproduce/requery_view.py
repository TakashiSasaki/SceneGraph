"""Build a standalone browser for the recorded last-box replies without calling a model."""
import argparse
import base64
import csv
import hashlib
import io
import json
from pathlib import Path
import sys

import requery_contrasts as qa
from requery_inputs import DEST, inputs, read, require

EXP = DEST.parents[2]/"experiments/016"
METHODS = {"desk":["I5-Q","I5-G"],
           "box":["I6-Q","I6-G","I6-D-Q","I6-D-G","I5-Q","I5-G"]}


def raw_table(path):
    with path.open(encoding="utf8",newline="") as stream:
        return list(csv.DictReader(stream,delimiter="\t"))


def inspect(group):
    folder,plan,answers,frames = qa.validate_register(group)
    photos = {r["task"].split("/")[-1]:(r["milliseconds"],r["rgb"]) for r in inputs(group)[1]}
    items = qa.answer_items(plan,answers,frames)
    methods = METHODS[group]
    require(set(frames)==set(methods),"method mismatch")
    ids = sorted(photos,key=lambda k:photos[k][0])
    require(len(ids)==(181 if group=="desk" else 570),"incomplete timeline")
    samples = set()
    limits = {s["method"]:s for s in raw_table(folder/"summary.tsv")}
    newest = {}
    for m in methods:
        valid = [k for k in ids if items[m,k]]
        require(len(valid)==int(limits[m]["nonempty"]) and
                photos[valid[-1]][0]==int(limits[m]["latest_ms"]),"wrong last candidate")
        newest[m] = valid[-1]
        samples.add(valid[-1])
    info = []
    paired = []
    for i in range(0,len(methods),2):
        a,b = methods[i:i+2]
        other = next(r for r in raw_table(folder/"overlap.tsv") if {r["a"],r["b"]}=={a,b})
        values = {k:qa.agreement(items[a,k],items[b,k]) for k in ids if k in frames[a] and k in frames[b]}
        require(len(values)==int(other["n"]) and all(sum(row[n] for row in values.values())==int(other[n])
                for n in ("both_nonempty","shared_box","shared_relation")),"different paired counts")
        for key in ("both_nonempty","shared_box","shared_relation"):
            hits = [k for k in values if values[k][key]]
            if hits:
                samples.add(hits[-1])
        paired.append([int(other[k]) for k in ("n","both_nonempty","shared_box","shared_relation")])
    for k in ids:
        cells = {}
        for m in methods:
            if k not in frames[m]:
                continue
            r = frames[m][k]
            require(r["time"]==photos[k][0] and r["status"] in ("ok","invalid","truncated"),"bad timing")
            state = r["status"]
            if state=="ok":
                state = "item" if items[m,k] else "empty"
            objects = [{s:o[s] for s in ("label","color","bbox","parent","predicate","parent_bbox","location")}
                       for o in items[m,k]]
            cells[m] = [state,r["attempt"],round(r["seconds"],3),objects]
        info.append(dict(id=k,t=photos[k][0],cells=cells))
    return dict(group=group,run=plan["run"],query=plan["question"],methods=methods,
                totals=[int(limits[m]["nonempty"]) for m in methods],last=[ids.index(newest[m]) for m in methods],
                pairs=paired,frames=info,samples=sorted(ids.index(k) for k in samples)),photos


def pictures(group,d,photos,all_frames):
    """Use the original decoder, check uncompressed pixels before encoding any preview."""
    sys.path.insert(0,str(EXP))
    import frames
    from PIL import Image
    dataset = "tum" if group=="desk" else "ego"
    source, = [s for s in read(EXP/(dataset+"_sources.json"))["clips"] if s["clip_id"]==d["query"]["segment"]]
    require(source["clip_id"]==d["frames"][0]["id"].split(":")[0],"wrong recording")
    wanted = {int(r["id"].split(":")[-1]):r for i,r in enumerate(d["frames"]) if all_frames or i in d["samples"]}
    decoded = 0
    for n,t,im,_ in frames.decode(EXP,source,d["query"]["at_ms"]):
        if n not in wanted:
            continue
        r = wanted[n]
        require(photos[r["id"]]==(t,hashlib.sha256(im.tobytes()).hexdigest()),"changed RGB or timestamp")
        preview = im.copy()
        preview.thumbnail((1000,800),Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        preview.save(buf,format="JPEG",quality=86,optimize=True,subsampling=0)
        r["picture"] = base64.b64encode(buf.getvalue()).decode("ascii")
        decoded += 1
        if decoded==len(wanted):
            break
    require(decoded==len(wanted) and all(r.get("picture") for r in wanted.values()),"missing preview")
    print(group,len(d["frames"]),"frames,",sum(len(f["cells"]) for f in d["frames"]),"responses,",decoded,"previews")


def render(data):
    page = Path(__file__).with_name("requery_view.html.in").read_text(encoding="utf8")
    require(page.count("__DATA__")==1,"template")
    dataset = json.dumps(data,ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False)
    return page.replace("__DATA__",dataset.replace("<","\\u003c")).encode("utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check",action="store_true",help="check all response fields and the built-in sample set")
    mode.add_argument("--output",type=Path,help="new standalone HTML file, never overwrites")
    parser.add_argument("--all",action="store_true",help="encode all 751 frames in a local copy")
    parser.add_argument("--pixels",action="store_true",help="also verify the JPEG previews against original videos")
    opt = parser.parse_args()
    require(not opt.all or opt.output,"use --all with --output")
    data = {}
    if opt.check:
        old = (DEST/"view.html").read_bytes()
        saved = json.loads(old.split(b'<script id="data" type="application/json">',1)[1].split(b'</script>',1)[0])
    for group in METHODS:
        d,photos = inspect(group)
        if opt.output or opt.pixels:
            pictures(group,d,photos,opt.all)
        else:
            for i in d["samples"]:
                pic = saved[group]["frames"][i]["picture"]
                jpg = base64.b64decode(pic,validate=True)
                require(jpg[:2]==b"\xff\xd8" and jpg[-2:]==b"\xff\xd9","bad JPEG")
                d["frames"][i]["picture"] = pic
        data[group] = d
    result = render(data)
    if opt.check:
        require(result==old,"view differs")
    else:
        with opt.output.open("xb") as f:
            f.write(result)
    print("verified",len(result),"bytes",hashlib.sha256(result).hexdigest())


if __name__=="__main__":
    main()

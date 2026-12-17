"""Review-only evidence. A mask may be shown only after verifying the stored rankings."""
import csv
import os
from pathlib import Path
import sys
import score_moves as s
from score_moves import OUT, HERE, pd, rm, packed, digest, sha, require, stable
import assess

NAME = "all-low-v1"
RULES = [("label","position_rgb"), ("label","histogram"), ("any","histogram"), ("any","combined")]


def assemble():
    s.sealed()
    receipt = pd.read(s.REPORTS/"receipt.json")
    require(receipt["predictions"]==sha(OUT/"proof.json") and
            all(sha(s.REPORTS/k)==v for k,v in receipt["files"].items()), "changed reappearance results")
    meta, specs = assess.ref.catalog()
    sources, *_ = rm.checked()
    frames = {f["id"]:f for crew in sources[NAME]["clips"].values() for f in crew["frames"]}
    nodes = {n["uid"]:n for f in frames.values() for n in f["nodes"]}
    ranks = {}
    for row in s.s.rows(OUT/"ranks.jsonl.gz"):
        rule = (row["gate"], row["measure"])
        if row["detector"] == NAME and row["reading"] == "none" and rule in RULES:
            ranks[row["before"],row["after"],rule] = row
    cases, photos, pins = [], {}, {}

    def photo(frame):
        if frame not in photos:
            item = assess.ref.sample(meta[frame],specs[frame])
            target = rm.image_file(frame)
            require(item["source"]["sha256"] == frames[frame]["sha256"] == sha(target), "picture changed")
            pins[frame] = [item["mask_sha256"],item["receipt_sha256"],sha(target)]
            photos[frame] = dict(seconds=item["source"]["time_s"],file=Path(os.path.relpath(target,HERE)).as_posix(),
                                 truth={k:dict(box=n["bbox"],name=n["name"],parent=n["parent"])
                                        for k,n in item["objects"].items() if n["pixels"]},
                                 nodes={n["uid"]:dict(box=n["bbox"],label=n["label"]) for n in frames[frame]["nodes"]})
        return photos[frame]

    for clip in s.s.rows(pd.folder(NAME)/"details.jsonl.gz"):
        for instance, obj in clip["target"].items():
            local = instance.split("/",1)[1]
            for t in obj["transitions"]:
                if not {"long","moved"}.issubset(t["tags"]):
                    continue
                a, b = t["before"], t["after"]
                left, right = t["left"], t["right"]
                for k, uid in ((a,left),(b,right)):
                    truth = photo(k)["truth"][local]
                    if uid:
                        require(clip["mapping"][uid] == instance and
                                assess.scoring.iou(nodes[uid]["bbox"], truth["box"]) >= .5, "bad assignment")
                require((t["status"]=="matched") == bool(left and right), "status drift")
                evidence = []
                for rule in RULES:
                    ids, gap, ties = ranks[a,b,rule]["forward"][left] if left else ([],None,0)
                    require(all(k in photos[b]["nodes"] for k in ids), "bad frame")
                    evidence.append(dict(ids=ids,gap=gap,ties=ties,rank=s.s.ordinal(ids,right)))
                cases.append(dict(instance=instance,key=local,**t,rules=evidence))

    with (s.REPORTS/"transitions.tsv").open(encoding="utf-8-sig",newline="") as source:
        totals = {(x["gate"],x["measure"]):x for x in csv.DictReader(source,delimiter="\t")
                  if x["detector"]==NAME and x["reading"]=="none" and x["tag"]=="moved"}
    require(len(cases)==119 and len({(x["instance"],x["before"],x["after"]) for x in cases})==119, "scope")
    for i, rule in enumerate(RULES):
        order = [x["rules"][i]["rank"] for x in cases]
        counts = dict(first=order.count(1), three=sum(r>0 for r in order),
                      matched=sum(x["status"]=="matched" for x in cases), visible=len(cases))
        require(all(int(totals[rule][field])==n for field,n in counts.items()), "rank totals changed")
    data = b"const moves="+packed(dict(cases=cases, photos=photos, rules=RULES))+b";\n"
    proof = dict(cases=len(cases),frames=len(photos),archive=sha(s.REPORTS/"receipt.json"),
                 code=sha(Path(__file__)), inputs=digest(pins), data=digest(data))
    return {"move-data.js":data,"view-proof.json":packed(proof)+b"\n"}


if __name__ == "__main__":
    for name, content in assemble().items():
        stable(HERE/name,content,"--save" in sys.argv)
        print(name,len(content),digest(content))

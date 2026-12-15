"""Sensitivity only. Fix rankings, assign the head proposal alone without competing boxes."""
from collections import defaultdict
import argparse
import gzip
import json
from pathlib import Path
from lexical_rank import p, search, sha, read, digest, require, zjson
from lexical_changes import CONTRASTS
from lexical_score import paired


def single(candidate, ref):
    """Maximum IoU then ascending physical ID. Category and the question play no role."""
    overlaps = []
    for key,box in ref["boxes"].items():
        rectangle = [val/ref["size"][i%2] for i,val in enumerate(box)]
        value = search.iou(candidate["bbox"], rectangle)
        if value >= .50:
            overlaps.append((-value,key))
    best = min(overlaps) if overlaps else None
    return (best[1],-best[0]) if best else (None,None)


def check_candidate(r, ref, truth):
    if not r["ranked"]:
        return None,None,False,False
    top = r["ranked"][0]
    fid = top["frame"]
    frame = ref[fid]
    ident, overlap = single(top,frame)
    mapping = {top["node"]:ident} if ident is not None else {}
    scene = dict(nodes={top["node"]:top})
    require(search.correspondence(scene,frame)==mapping, "single-head assignment drift")
    # Keep the exact original category, target ID, observation time and last-time tests.
    score = search.assess(dict(r,ranked=[top]),truth,ref,{fid:mapping})
    return ident,overlap,score["item_1"],score["when_1"]


def comparison(data):
    counts = {}
    for code,rows in data.items():
        diff = dict(images=len(rows),heads=sum(r["has_head"] for r in rows),
                    original=sum(r["original"] for r in rows),isolated=sum(r["isolated"] for r in rows),
                    original_when=sum(r["original_when"] for r in rows),isolated_when=sum(r["isolated_when"] for r in rows),
                    gained=[r["id"] for r in rows if r["isolated"] and not r["original"]],
                    lost=[r["id"] for r in rows if r["original"] and not r["isolated"]])
        require(diff["isolated"]-diff["original"]==len(diff["gained"])-len(diff["lost"]),"change accounting")
        counts[code]=diff
    return counts


def evaluate(root):
    seal,report = read(root/"frozen.json"),read(root/"summary.json")
    require(report["seal"]==sha(root/"frozen.json") and
            all(sha(root/k)==v for k,v in {**seal["files"],**report["artifacts"]}.items()),"different scores")
    def load(k):
        return json.loads(gzip.decompress((root/(k+".json.gz")).read_bytes()))
    rankings,graded = load("ranks"),load("search")
    references = {clip:search.reference(clip) for clip in search.SETS["all"]}
    answers = search.QUERIES/"script_answers.jsonl"
    require(report["reference"]==digest(references) and sha(answers)==report["truth"],"changed reference")
    gt = {r["query_id"]:r for r in search.stream_rows(answers)}
    data = defaultdict(list)
    for r,a in zip(rankings,graded,strict=True):
        require(all(a[k]==r[k] for k in ("id","condition","form","level","clip")), "mispaired query")
        if "item_1" not in a:
            continue
        name = f"{a['condition']}/{a['form']}/I{a['level']}"
        oid,overlap,item,when = check_candidate(r,references[r["clip"]],gt[r["id"]])
        head = r["ranked"][:1]
        row = dict(id=r["id"],original=a["item_1"],isolated=item,original_when=a["when_1"],isolated_when=when,
                   original_id=a["candidates"][0]["oid"] if head else None, isolated_id=oid,iou=overlap,
                   has_head=bool(head),candidate_sha256=digest(head))
        data[name].append(row)
    counts = comparison(data)
    require(len(counts)==80,"wrong number of method/form/level strata")
    for name,v in counts.items():
        require(v["images"]==120 and report["groups"][name+"/identity"]["item_1"]==v["original"],
                "wrong original or scope")
    paired_rows = {}
    for left,right in CONTRASTS:
        for form in ("queries","paraphrases"):
            for i in range(1,5):
                suffix = f"/{form}/I{i}"
                paired_rows[left+"_to_"+right+suffix] = {
                    k:paired(data[left+suffix],data[right+suffix],k) for k in ("original","isolated")}
    detailed = zjson(data)
    summary = dict(sensitivity_only=True,scope="Fixed top result only, maximum IoU >= 0.50, physical ID tie-break",
                   scripts={Path(k).name:sha(k) for k in (__file__,search.__file__)},
                   official=sha(root/"summary.json"),detail=digest(detailed),groups=counts,paired=paired_rows)
    return {"top_only_rows.json.gz":detailed,"top_only.json":(json.dumps(summary,indent=2,sort_keys=True)+"\n").encode()}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    action=parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--save")
    action.add_argument("--check")
    args=parser.parse_args()
    root=p.folder(args.save or args.check)
    files=evaluate(root)
    for k,v in files.items():
        if args.save:
            p.save(root/k,v)
        else:
            require((root/k).read_bytes()==v,"changed sensitivity "+k)
    for key,r in json.loads(files["top_only.json"])["groups"].items():
        if key.endswith("/queries/I4"):
            print(key,r["original"],r["isolated"],len(r["gained"]),len(r["lost"]))


if __name__=="__main__":
    main()

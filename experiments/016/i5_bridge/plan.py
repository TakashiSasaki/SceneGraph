"""Build a last-seen I4 seed from frozen TUM/EgoViz K2 records for the 12 non-D I5 variants."""
import csv
from io import BytesIO
from pathlib import Path
import re
import sys

from PIL import Image

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path[:0] = [str(EXP),str(EXP/"local_compare")]
import requery as rq
import find_history
from records import Source, Archive, require
from paired import indicators
from recognition import digest, read, sha, stream_rows

ARMS = {
    "Q-one":("R1","R1-Q"), "G-one":("R1","R1-G"),
    "Q-staged":("R1","R1-Q-staged-global"), "G-staged":("R1","R1-G-staged-global"),
    "D-Q":("R3","R3-Q"), "D-G":("R3","R3-G"),
    "Q+D-Q":("R4","R4-Q"), "G+D-G":("R4","R4-G"),
    "Q-D-Q":("R5","R5-Q-D-Q-global"), "G-D-G":("R5","R5-G-D-G-global"),
    "Q+G":("R6","R6-noD-Q","R6-noD-G"), "Q+G+D":("R6","R6-withD-Q","R6-withD-G"),
}
METHODS = ("I5-Q","I5-G")
EVIDENCE = ("frame_id","number","clip_id","t_ms","size","pts","time_base","rgb_sha256")


def ledger():
    archived = EXP/"coverage_plan/reports/progress-01/ledger.tsv"
    require(sha(archived)==read(archived.parent/"checksums.json")["ledger.tsv"],"changed audit")
    with archived.open(encoding="utf8",newline="") as f:
        data = [r for r in csv.DictReader(f,delimiter="\t") if r["判定"]=="起点未接続"]
    expected = {v:f"development/search/K2/{g[0]}/{v}/I5/lexical" for v,g in ARMS.items()}
    require(len(data)==12 and {r["variant"]:r["condition_id"] for r in data}==expected,"changed design")
    return expected


def recipes():
    extra = [HERE/"plan.py",HERE/"run.py",EXP/"find_history.py",EXP/"local_compare/records.py",
             EXP/"local_compare/paired.py",EXP/"staged.py"]
    return {p.relative_to(EXP).as_posix():sha(p) for p in extra}


def archive(name):
    root = rq.folder(name)
    man = read(root/"manifest.json")
    cfg = man["config"]
    require(cfg["dataset"] in ("tum","ego") and not cfg.get("mock"),"unsupported input")
    if "modes" in cfg:
        require(man["split"]=="exploratory","expected a registered staged run")
        return Archive(root)
    return Source(name)


def eligible(arm,view):
    family,*tags = ARMS[arm]
    if view=="local":
        require(arm.endswith("-staged") or family=="R5","local is a separate staged comparison")
        tags = [t.removesuffix("-global")+"-local" for t in tags]
    else:
        require(view=="global","unrecognized source view")
    return tags


def combine(pool,q,g):
    """Union of *approved* proposals from the same pool. Retain both readings and conflicting edges."""
    data = indicators(pool,q,g)["graphs"]["union"]
    nodes = []
    for n in data["nodes"]:
        values = list(n["readings"].values())
        merged = dict(id=n["id"],bbox=n["bbox"])
        for k in ("label","text","kind","color"):
            vals = {x.get(k) or "" for x in values}
            merged[k] = next(iter(vals)) if len(vals)==1 else ""
        merged["label"] = merged["label"] or n["original"]
        merged["kind"] = merged["kind"] or "item"
        nodes.append(merged)
    return nodes,data


def verified(src,arm,tags,ident,f):
    inputs = src.sources[ident]
    raw = src.raw(ident)
    require(all(inputs[k]==f[k] for k in ("t_ms","clip_id","frame_id")),"wrong frame")
    with Image.open(BytesIO(raw)) as image:
        require(list(image.size)==f["size"] and digest(image.convert("RGB").tobytes())==f["rgb_sha256"],
                "K2 image does not match video")
    supplied,refs,pools = [],{},[]
    for tag in tags:
        tid = tag+"/"+ident
        row = src.row(tid)
        require(row["condition"]==tag,"wrong condition")
        if isinstance(src,Source):
            if tag.startswith(("R3-","R4-","R6-")):
                pools.append(src.pool(tag,ident,raw))
            elif tag in ("R1-Q","R1-G"):
                src.verify_parent(tid,raw)
            else:
                raise ValueError("wrong type of upstream record")
        else:
            require("-staged-" in tag or tag.startswith("R5-"),"wrong staged condition")
        task = src.tasks[tid]
        ref = dict(frame_id=f["frame_id"],t_ms=f["t_ms"],task_id=tid,
                   outcome=row["outcome"],source_ref=row["source_ref"])
        if row["source_ref"]:
            aid = task["response_artifact_id"]
            ref.update(artifact_id=aid,sha256=src.art[aid]["sha256"])
        refs[tid] = ref
        supplied.append(row)
    if not all(r["outcome"]=="ok" for r in supplied):
        return None,refs,None
    if len(supplied)==1:
        return supplied[0],refs,None
    require(len(pools)==2 and pools[0]["nodes"]==pools[1]["nodes"] and
            pools[0]["pool_sha256"]==pools[1]["pool_sha256"],"unpaired R6 proposals")
    nodes,graph = combine(pools[0]["nodes"],*supplied)
    fid = f["frame_id"]
    evidence = dict(pool_sha256=pools[0]["pool_sha256"],graph=graph,tasks=list(refs))
    union = dict(supplied[0],condition="union/"+arm,task_id="union/"+ident,source_ref="union/"+fid,
                 nodes=nodes,edges=graph["edges"],text="")
    return union,refs,evidence


class Segment:
    def __init__(self,dataset,clip,deadline=None):
        manifest,table = rq.DATASETS[dataset]
        self.dataset = dataset
        self.source_hash = sha(manifest)
        self.clip, = [c for c in read(manifest)["clips"] if c["clip_id"]==clip]
        require(self.clip["kind"]=="video" and self.clip["offset_ms"]==0,"expected a single clip clock")
        path = EXP/("queries/"+dataset+".jsonl")
        self.catalog_hash = sha(path)
        self.questions = [q for q in stream_rows(path) if q["segment"]==clip]
        require(len({q["query_id"] for q in self.questions})==len(self.questions)==10,"expected ten fixed probes")
        limit, = {q["at_ms"] for q in self.questions}
        cutoff = limit if deadline is None else deadline
        frames = [r for r in stream_rows(table) if r["clip_id"]==clip and r["t_ms"]<=cutoff]
        require(0<=cutoff<=limit and frames and all(r["sources_sha256"]==self.source_hash for r in frames),
                "invalid deadline or source")
        self.prefix = rq.prefix_rows(frames,self.clip,cutoff)
        self.frames = {f["frame_id"]:{k:f[k] for k in EVIDENCE} for f in self.prefix}
        self.required = {f["frame_id"]:f for f in self.prefix if "K2" in f["selected"]}
        require(len(self.frames)==len(self.prefix) and self.required,"missing or duplicate frame")
        self.questions = [dict(q,at_ms=cutoff) for q in self.questions]

    def select(self,items):
        ids = [v["query_id"] for v in self.questions]
        prompts = [v["text"] for v in self.questions]
        output = []
        for key in items:
            if re.fullmatch("q[0-9]{2}",key):
                key = self.clip["clip_id"]+"-"+key
            require(key in ids or key in prompts,"use one exact registered question or ID")
            idx = ids.index(key) if key in ids else prompts.index(key)
            q = self.questions[idx]
            require(q not in output,"repeated question")
            output.append(q)
        require(bool(output),"empty question list")
        return output

    def decode_config(self):
        return dict(dataset=self.dataset,clip=self.clip,frames=self.frames,sources_sha256=self.source_hash)


def seed(src,seg,arm,view="global"):
    require(src.cfg["dataset"]==seg.dataset,"source mismatch")
    tags = eligible(arm,view)
    candidates = [x for x in src.sources.values() if x["frame_id"] in seg.required]
    require(len({r["frame_id"] for r in candidates})==len(candidates),"duplicate source frame")
    pred,refs,unions,failures,partial = {},{},{},[],[]
    for row in candidates:
        sid,fid = row["id"],row["frame_id"]
        found = [k for k in tags if k+"/"+sid in src.pred]
        if len(found)!=len(tags):
            if found:
                partial.append(fid)
            continue
        graph,pins,union = verified(src,arm,tags,sid,seg.required[fid])
        refs.update(pins)
        if graph is None:
            failures.append(fid)
            continue
        pred[fid] = graph
        if union is not None:
            unions[fid] = union
    missing = sorted(set(seg.required)-set(pred)-set(failures))
    events,_,issues = rq.bridge.convert(list(seg.required.values()),pred,"features")
    idx = rq.index_frames(seg.prefix,events,"K2")
    status = "absent" if not pred and not failures else "failed" if not pred else (
             "incomplete" if failures else "pilot" if missing else "full")
    meta = dict(run=src.name,condition=arm,view=view,tags=tags,index_id=idx["index_id"],
                sources=refs,issues=issues,unions=unions,required=len(seg.required),usable=len(pred),
                missing=missing,unpaired=partial,failed=failures,failed_frames=sorted(missing+failures),
                status=status)
    return idx,meta


def question(seg,seeded,q):
    idx,meta = seeded
    require(q in seg.questions,"unregistered question")
    parsed = find_history.parse(q["text"])
    require(parsed["mode"]=="last" and parsed["category"],"unsupported question")
    result = rq.bridge.answer(idx,q,4)
    for match in result["ranked"]:
        for link in match["links"]:
            fid = link["frame_id"]
            require(fid in seg.required and fid not in meta["failed_frames"]
                    and link["t_ms"]==seg.required[fid]["t_ms"]<=q["at_ms"],"unavailable I4 evidence")
    before = dict(meta,result=result,parsed=parsed)
    return rq.plan_question(q,seg.prefix,METHODS,before)


def authorize(meta,pilot):
    require(meta["status"]=="full" or pilot and meta["status"]=="pilot",
            f"cannot dispatch {meta['status']} input, usable {meta['usable']}/{meta['required']}")


def configure(src,seg,arm,view,questions,pilot,methods):
    require(methods and len(set(methods))==len(methods) and set(methods)<=set(METHODS),"invalid I5 requests")
    seeded = seed(src,seg,arm,view)
    authorize(seeded[1],pilot)
    plans = [question(seg,seeded,q) for q in seg.select(questions)]
    src.check_pin()
    return dict(**seg.decode_config(),plans=plans,methods=list(methods),box=.20,code=rq.recipes(),mock=False,
                question_catalog=seg.catalog_hash,bridge=dict(code=recipes(),arm=arm,view=view,
                condition_id=ledger()[arm],source=src.name,source_pin=src.pin,mode=seeded[1]["status"]))

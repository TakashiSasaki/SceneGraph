"""Audit K2 ranking and index outputs without loading any model. No accuracy labels."""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

from verify import HERE, read, sha, verify, check

PREFIX="experiments/016/"
ROOTS={"index":PREFIX+"index_compare/reports/tum-all-v1/",
       "rank":PREFIX+"k2_rank/reports/tum-all-vlm-v1/",
       "evidence":PREFIX+"k2_rank/.local/runs/tum-all-vlm-v1/"}
SAMPLES=("K0","K1","K2","K4")
MODELS=("Q","G")
GRAPH={"R1-Q","R1-G","R2-D","R2-geo","R3-Q","R3-G","R4-Q","R4-G"}
GRAPH.update("R6-"+variant+"-"+m for variant in ("noD","withD") for m in MODELS)
INDEX=GRAPH|{"R0-Q","R0-G"}
METHODS=("lexical","e5","siglip","fusion")


def packed(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def questions():
    ref=(HERE.parent/"016/queries/tum.jsonl").read_bytes()
    rows=[json.loads(s) for s in ref.splitlines()]
    q={r["query_id"]:r for r in rows}
    check(len(q)==len(rows)==60 and list(Counter(r["segment"] for r in rows).values())==[10]*6,"60 questions")
    return q


class Archive:
    def __init__(self,base,key,info,stack):
        path=base/(key+".zip")
        with path.open("rb") as f:
            check(path.stat().st_size==info["size"] and hashlib.file_digest(f,"sha256").hexdigest()==info["sha256"],
                  "wrong archive "+key)
        self.z=stack.enter_context(ZipFile(path))
        self.root=ROOTS[key]
        names=self.z.namelist()
        check(len(set(names))==len(names) and all(p.startswith(self.root) and "\\" not in p and
              ".." not in p.split("/") and not p.endswith("/") for p in names),"archive paths")
        self.names={p.removeprefix(self.root) for p in names}
    def data(self,name):
        return self.z.read(self.root+name)
    def json(self,name):
        return json.loads(self.data(name))
    def rows(self,name,digest=None):
        h=hashlib.sha256(b"[")
        with self.z.open(self.root+name) as f,gzip.GzipFile(fileobj=f) as g:
            for i,line in enumerate(g):
                if i:
                    h.update(b",")
                h.update(line.rstrip(b"\r\n"))
                yield json.loads(line)
        h.update(b"]")
        if digest is not None:
            check(h.hexdigest()==digest,"list digest "+name)


def verify_index(arc,out,qs):
    check(arc.names=={"summary.json","indexes.jsonl.gz","questions.jsonl.gz"},"index members")
    summary=arc.json("summary.json")
    spec=summary["spec"]
    check({k:spec[k] for k in out["index"]}==out["index"],"summary")
    clips=set(r["segment"] for r in qs.values())
    groups=set()
    for part in arc.rows("indexes.jsonl.gz",spec["index_sha256"]):
        key=part["clip"],part["sample"],part["condition"]
        check(key not in groups and sum(part["outcomes"].values())==len(part["tasks"]),str(key))
        groups.add(key)
    check(groups=={(f,s,c) for f in clips for s in SAMPLES for c in INDEX},"index coverage")
    keys=set()
    totals=defaultdict(Counter)
    for r in arc.rows("questions.jsonl.gz"):
        s,c,q,l=r["sample"],r["condition"],r["question"],r["level"]
        qid=q["query_id"]
        key=(s,c,qid,l)
        check(key not in keys and (r["clip"],s,c) in groups and q==qs[qid] and r["clip"]==q["segment"]
              and l in ([0] if c.startswith("R0") else [1,2,3,4]),"question coverage")
        keys.add(key)
        check(r["selected"]==("native" if l==4 else "find"),"question semantics")
        hits=r[r["selected"]]["ranked"]
        t=r["top"]
        check(t["item"]==(hits[0]["entity_id"] if hits else None),"missing top item")
        for answer in [r["native"],r["find"]]:
            for h in answer["ranked"]:
                check(h["last_seen_ms"]<=q["at_ms"] and all(e["t_ms"]<=q["at_ms"] for e in h["links"]),
                      "future evidence")
        m=totals[f"{s}/{c}/I{l}"]
        m["questions"]+=1
        m["hit"]+=int(t["item"] is not None)
        m["parent"]+=int(t["depth"]>0)
        m["nested"]+=int(t["depth"]>1)
        m["ambiguous"]+=int(t["state"]=="ambiguous")
        m["route_no_issues"]+=int(t["depth"]>0 and not t["issues"] and t["state"]=="confirmed")
        yield dict(sample=s,condition=c,query_id=qid,level="I"+str(l),mode=r["selected"],
                   native_state=r["native"]["state"],state=t["state"],candidates=len(hits),item=t["item"],
                   last_seen_ms=t["seen"],depth=t["depth"],issues=t["issues"],cited=t["cited"])
    check(len(keys)==12000 and set(totals)==set(summary["levels"]) and all(
          t["questions"]==60 and all(summary["levels"][k][col]==v for col,v in t.items()) for k,t in totals.items()),
          "index totals")


def verify_encoder(rank,raw,out):
    receipt=rank.json("receipt.json")
    meta=rank.json("registry.json")
    check(receipt["name"]=="tum-all-vlm-v1" and {k:receipt[k] for k in out["rank"]}==out["rank"] and
          sha(packed(meta))==receipt["config_sha256"],"encoder registry")
    check(meta["split"]=="development" and not meta["ground_truth"] and meta["cpu"] and
          meta["args"]["require_full"] and meta["args"]["source"]=="tum-k2-v1","source")
    check(rank.names==set(receipt["files"])|{"receipt.json"} and all(
          sha(rank.data(k))==h for k,h in receipt["files"].items()),"rank outputs")
    check(all(sha(raw.data(k))==h for k,h in receipt["ledger"].items()),"raw logs")
    check(raw.json("manifest.json")==dict(config=meta,run_id=receipt["name"],
          config_sha256=receipt["config_sha256"],split="development"),"raw configuration")
    plan=json.loads(gzip.decompress(rank.data("plan.json.gz")))
    check(sha(packed(plan))==meta["plan"] and meta["inputs"]=={k:len(v) for k,v in plan["inputs"].items()},
          "encoder inputs")
    count=sum(1 for _ in rank.rows("observations.jsonl.gz",meta["evidence"]))
    tasks={}
    for line in raw.data("tasks.jsonl").splitlines():
        r=json.loads(line)
        tasks[r["task_id"]]=r
    check(len(tasks)==receipt["tasks"],"task count")
    seen=set()
    names=set(receipt["ledger"])
    vectors={}
    with ZipFile(io.BytesIO(rank.data("vectors.npz"))) as arrays:
        for kind,inputs in plan["inputs"].items():
            width={"e5":384,"captions":768,"images":768}[kind]
            batch=meta["batch"]
            full=arrays.read(kind+".npy")
            offset=array_offset(full,len(inputs),width)
            vectors[kind]=len(inputs)
            for start in range(0,len(inputs),batch):
                tid=f"encode/{kind}/{start}"
                t=tasks[tid]
                aid=t["selected_attempt_id"]
                pref="raw/"+aid[:2]+"/"+aid+"/"
                req=raw.json(pref+"input.json")
                resp=raw.json(pref+"output.json")
                subset=inputs[start:start+batch]
                check(req["kind"]==kind and req["items"]==subset and t["outcome"]==resp["outcome"]=="ok" and
                      sha(packed([receipt["config_sha256"],req]))==t["request_sha256"]==resp["request_sha256"],
                      "batch request")
                buf=raw.data(pref+"embeddings.npy")
                skip=array_offset(buf,len(subset),width)
                check(sha(buf)==resp["result"]["sha256"] and
                      buf[skip:]==full[offset+start*width*4:offset+(start+len(subset))*width*4],"vector bytes")
                seen.add(tid)
                names.update(pref+x for x in ("input.json","output.json","embeddings.npy"))
    # snapshot() runs every 20 batches per kind, so summary.json may precede the final batch.
    snap=raw.json("summary.json")
    check(snap["run_id"]==receipt["name"] and 0<=len(tasks)-snap["attempt_ends"]<20 and
          snap["logical_tasks"]==len(tasks),"intermediate snapshot")
    check(seen==tasks.keys() and names|{"summary.json"}==raw.names,"unaccounted batch or file")
    return dict(inputs=vectors,observations=count,batches=len(tasks),loads=receipt["loads"],
                last_snapshot=snap["attempt_ends"]),meta


def array_offset(buf,rows,width):
    """Read only the bounded NPY header, never load a pickle."""
    import ast
    check(buf[:6]==b"\x93NUMPY" and buf[6] in (1,2,3),"NPY header")
    at=10 if buf[6]==1 else 12
    end=at+int.from_bytes(buf[8:at],"little")
    check(at<end<=16384 and len(buf)-end==4*rows*width,"NPY length")
    header=ast.literal_eval(buf[at:end].decode("ascii"))
    check(header==dict(descr="<f4",fortran_order=False,shape=(rows,width)),"float32 vectors")
    return end


def ranking_rows(rank,meta,qs):
    # Group files include observation histories. Keep only the candidate identifiers and queries here.
    pools={}
    for g in rank.rows("groups.jsonl.gz",meta["groups"]):
        info=g["info"]
        k=info["condition"],info["clip"]
        regions=g["regions"]
        check(k not in pools and len(g["queries"])==20 and sha(packed(regions))==info["pool_sha256"],
              "candidate pool")
        pools[k]=(info["pool_sha256"],[(r["event_id"],r["frame_id"],r["t_ms"]) for r in regions],
                  {(q["id"],q["level"]):q for q in g["queries"]})
    conditions={k[0] for k in pools}
    check(len(pools)==96 and GRAPH<=conditions and len(conditions)==16,"condition coverage")
    keys=set()
    for r in rank.rows("ranks.jsonl.gz"):
        c,clip,qid,level=r["condition"],r["clip"],r["id"],r["level"]
        key=(c,qid,level)
        check(key not in keys and level in ("I2","I4") and r["query"]==qs[qid]["text"] and
              clip==qs[qid]["segment"] and r["at_ms"]==qs[qid]["at_ms"],"rank query")
        keys.add(key)
        pool,regions,queries=pools[c,clip]
        check(pool==r["pool"] and all(r[k]==v for k,v in queries[qid,level].items()),"rank candidates")
        orders=r["orders"]
        ids=list(range(len(regions)))
        check(set(orders)==set(METHODS) and orders["lexical"]==r["lexical"] and
              len(set(r["lexical"]))==len(r["lexical"]) and set(r["lexical"])<=set(ids),"lexical")
        fusion=[0.]*len(ids)
        for method in METHODS[:3]:
            for position,i in enumerate(orders[method],1):
                fusion[i]+=1/(60+position)
        check(fusion==r["fusion"],"fusion score")
        top={}
        for method in METHODS:
            order=orders[method]
            if method!="lexical":
                check(len(r[method])==len(ids) and order==sorted(ids,key=lambda i:(-r[method][i],i)),method)
            detail=r["method"][method]
            check(detail["returned"]==len(order) and detail["top"]==(order[0] if order else None),"best rank")
            if order:
                check(regions[order[0]]==(detail["event"],detail["frame"],detail["t_ms"]) and
                      detail["t_ms"]<=r["at_ms"],"future or wrong event")
            top[method]=dict(event=detail.get("event"),frame=detail.get("frame"),
                             t_ms=detail.get("t_ms"),has_parent=detail.get("has_parent"),
                             issues=detail.get("issues"),tied=detail["tied"])
        yield dict(condition=c,query_id=qid,level=level,pool=pool,regions=len(ids),
                   literal_matches=len(r["lexical"]),top=top)
    check(len(keys)==1920,"rank count")


def summarize(index,ranks):
    counts=defaultdict(Counter)
    for row in index:
        k="/".join(row[f] for f in ("sample","condition","level"))
        m=counts[k]
        m["n"]+=1
        m["top"]+=int(row["item"] is not None)
        m["path"]+=int(row["depth"]>0)
        m["nested"]+=int(row["depth"]>1)
    ranking=defaultdict(Counter)
    for r in ranks:
        k=r["condition"]+"/"+r["level"]
        m=ranking[k]
        m["n"]+=1
        m["pool"]+=int(r["regions"]>0)
        m["literal"]+=int(r["literal_matches"]>0)
        for method in METHODS:
            t=r["top"][method]
            m[method+"_parent"]+=int(bool(t["has_parent"]))
            m[method+"_tie"]+=int(t["tied"]>1)
            m[method+"_same_as_literal"]+=int(bool(t["event"]) and t["event"]==r["top"]["lexical"]["event"])
    return dict(index=counts,ranking=ranking)


def tables(index,ranks):
    """One line per experimental setting. Question counts are not accuracy labels."""
    by_index=defaultdict(Counter)
    for r in index:
        k=(r["sample"],r["condition"],r["level"],r["mode"])
        row=by_index[k]
        row["n"]+=1
        row["top"]+=int(r["item"] is not None)
        row["parent"]+=int(r["depth"]>0)
        row["nested"]+=int(r["depth"]>1)
        row["ambiguous"]+=int(r["state"]=="ambiguous")
        row["native_unsupported"]+=int(r["native_state"]=="unsupported")
        row["path_confirmed_no_issues"]+=int(r["depth"]>0 and r["state"]=="confirmed" and not r["issues"])
    by_method=defaultdict(Counter)
    for r in ranks:
        ref=r["top"]["lexical"]
        for method,t in r["top"].items():
            k=(r["condition"],r["level"],method)
            row=by_method[k]
            row["n"]+=1
            row["pool_nonempty"]+=int(r["regions"]>0)
            row["literal"]+=int(ref["event"] is not None)
            row["returned"]+=int(t["event"] is not None)
            row["tied_top"]+=int(t["tied"]>1)
            row["parent_recorded"]+=int(bool(t["has_parent"]))
            if ref["event"] is not None and t["event"] is not None:
                row["comparable"]+=1
                row["same_event"]+=int(t["event"]==ref["event"])
                row["older"]+=int(t["t_ms"]<ref["t_ms"])
                row["same_time"]+=int(t["t_ms"]==ref["t_ms"])
                row["newer"]+=int(t["t_ms"]>ref["t_ms"])
    def as_tsv(groups,labels,fields):
        f=io.StringIO()
        w=csv.writer(f,delimiter="\t",lineterminator="\n")
        w.writerow([*labels,*fields])
        for key,r in sorted(groups.items()):
            check(r["n"]==60,"incomplete comparison")
            w.writerow([*key,*(r[k] for k in fields)])
        return f.getvalue().encode("utf8")
    check(len(by_index)==200 and len(by_method)==128,"condition counts")
    return {"indexes.tsv":as_tsv(by_index,["sample","condition","level","mode"],
                ["n","top","parent","nested","ambiguous","native_unsupported","path_confirmed_no_issues"]),
            "methods.tsv":as_tsv(by_method,["condition","level","method"],
                ["n","pool_nonempty","returned","tied_top","parent_recorded","literal","comparable",
                 "same_event","older","same_time","newer"])}


def inspect(archives,folder):
    check(verify(folder)=="verified","rank not verified")
    out=read(folder/"result.json")["outputs"]
    qs=questions()
    with ExitStack() as stack:
        z={k:Archive(archives,k,out["files"][k+".zip"],stack) for k in ROOTS}
        index=list(verify_index(z["index"],out,qs))
        desc,meta=verify_encoder(z["rank"],z["evidence"],out)
        ranks=list(ranking_rows(z["rank"],meta,qs))
    return dict(index=index,ranks=ranks,summary=dict(encoder=desc,**summarize(index,ranks)))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",required=True)
    p.add_argument("--archives",type=Path,required=True)
    p.add_argument("--write",action="store_true")
    args=p.parse_args()
    folder=HERE/"records"/args.run
    outputs=inspect(args.archives,folder)
    for name,data in tables(outputs["index"],outputs["ranks"]).items():
        path=folder/name
        if args.write and not path.exists():
            with path.open("xb") as f:
                f.write(data)
        check(path.read_bytes()==data,name)
    for name,obj in outputs.items():
        is_list=isinstance(obj,list)
        data=b"".join(packed(row)+b"\n" for row in obj) if is_list else packed(obj)+b"\n"
        path=folder/(name+(".jsonl.gz" if is_list else ".json"))
        if args.write and not path.exists():
            with path.open("xb") as f:
                f.write(gzip.compress(data,mtime=0) if is_list else data)
        check((gzip.decompress(path.read_bytes()) if is_list else path.read_bytes())==data,path.name)
    print(len(outputs["index"]),"index rows,",len(outputs["ranks"]),"rank rows,",outputs["summary"]["encoder"]["batches"],"batches")


if __name__=="__main__":
    main()

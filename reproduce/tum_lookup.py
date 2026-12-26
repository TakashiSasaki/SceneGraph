"""Join 016 TUM rankings by question and sampled frame, using only Git evidence."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
EX = HERE.parent / "experiments/016"
SUITES = {
    "prior": EX/"k2_rank/reports/tum-v1",
    "Q": EX/"stage_lookup/reports/tum-staged-q-v2-search",
    "G": EX/"stage_lookup/reports/tum-staged-g-v2-search",
}
DEST = HERE/"inventory/tum-stages"
RANKERS = ("lexical","e5","siglip","fusion")


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def fingerprint(value):
    return sha(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode())


def unique(items, *fields):
    results = {}
    for r in items:
        k = tuple(r[f] for f in fields)
        check(k not in results, "duplicate " + str(k))
        results[k] = r
    return results


def read_rows(folder,name):
    with gzip.open(folder/(name+".jsonl.gz"),"rt",encoding="utf8") as f:
        return [json.loads(line) for line in f]


def single_line(s):
    return " ".join(s.strip().split())


def rank_row(r,g,o,q,frame,method,source,pos):
    info, regions = g["info"], g["regions"]
    selected = r["method"][method]
    ordered = r["orders"][method]
    ids = set(range(len(regions)))
    level = r["level"]
    check(level in ("I2","I4") and (level=="I4" or r["native_state"]=="unsupported"),
          "unexpected history handling")
    check(r["pool"]==info["pool_sha256"] and r["condition"]==info["condition"]==o["condition"]
          and r["query"]==q["text"] and r["id"]==q["query_id"]
          and info["at_ms"]==q["at_ms"]==r["at_ms"] and r["clip"]==q["segment"]==frame["clip_id"]
          and frame["t_ms"]<=r["at_ms"] and o["frame_id"]==frame["frame_id"]
          and info["retained_frames"]==[o["frame_id"]], "wrong input "+r["id"])
    check(o["outcome"]=="ok" or not regions, "using failed record "+r["id"])
    if method=="lexical":
        check(ordered==r["lexical"], "lexical order")
    else:
        check(set(ordered)==ids,"unranked candidates")
    check(set(ordered)<=ids and len(ordered)==len(set(ordered))==selected["returned"]
          and selected["top"]==(ordered[0] if ordered else None), "ranking "+method)
    top = regions[ordered[0]] if ordered else {}
    if top:
        check(top["event_id"]==selected["event"] and top["frame_id"]==selected["frame"]==o["frame_id"]
              and top["t_ms"]==selected["t_ms"]==frame["t_ms"],"different top region")
        check(level=="I4" or selected["has_parent"] is None, "unavailable hierarchy")
    literal = bool(r["lexical"])
    agrees = (int(r["lexical"][0]==ordered[0]) if literal and ordered else "-")
    position = (ordered.index(r["lexical"][0])+1 if literal and ordered else "-")
    return dict(source=source, condition=r["condition"], clip=r["clip"], question=r["id"],
                text=single_line(r["query"]), target=r["target"], frame=frame["frame_id"],
                seen_ms=frame["t_ms"], query_ms=q["at_ms"], observation=o["outcome"],
                objects=len(o["nodes"]), edges=len(o["edges"]), pool=len(regions), level=level,
                intent="last" if level=="I4" else "find", native_state=r["native_state"],
                lexical_state=r["lexical_state"], lexical_return=int(literal), ranker=method,
                ranked=len(ordered), returned=int(bool(top)), first_tie=selected["tied"],
                top_entity=top.get("entity","-"), event=top.get("event_id","-"),
                label=single_line(top.get("features",{}).get("name") or "-"),
                has_parent=int(selected["has_parent"]) if top and level=="I4" else "-",
                issues="|".join(selected.get("issues") or []) or "-",
                same_as_lexical=agrees, lexical_first_rank=position,
                source_row=pos, pool_sha256=r["pool"])


def load(folder,source):
    receipt=json.loads((folder/"receipt.json").read_bytes())
    cfg=json.loads((folder/"registry.json").read_bytes())
    check(receipt["name"]==folder.name and receipt["config_sha256"]==fingerprint(cfg),"registry "+source)
    for f in ("registry.json","groups.jsonl.gz","observations.jsonl.gz","ranks.jsonl.gz","plan.json.gz","vectors.npz"):
        check(sha((folder/f).read_bytes())==receipt["files"][f],"changed "+f)
    p=cfg["provenance"]
    frames=unique(p["frames"].values(),"clip_id")
    qmap=unique(p["questions"],"query_id")
    check(not cfg["ground_truth"] and not p["complete_set"] and p["dataset"]=="tum" and
          len(frames)==6 and p["catalog_count"]==1185 and sum(p["expected"].values())==1185 and
          len(qmap)==60 and Counter(q["segment"] for q in p["questions"])=={k:10 for k, in frames},
          "expected six pilot images, 60 queries")
    rows=read_rows(folder,"ranks")
    groups=read_rows(folder,"groups")
    records=read_rows(folder,"observations")
    check(fingerprint(groups)==cfg["groups"] and fingerprint(records)==cfg["evidence"],"inputs")
    by_info=unique((g["info"] for g in groups),"condition","clip")
    indexed={(g["info"]["condition"],g["info"]["clip"]):g for g in groups}
    obs=unique(records,"condition","frame_id")
    count=24 if source=="prior" else 4
    check(len({k[0] for k in indexed})==count and len(by_info)==len(obs)==6*count,
          "scope "+source)
    check(len(unique(rows,"condition","id","level"))==len(rows)==receipt["rows"]==count*120,
          "ranking count")
    if source!="prior":
        proof=json.loads((folder/"proof.json").read_bytes())
        check(proof["rank_queries"]==len(rows) and proof["lexical"]==len(rows)*2
              and proof["stage"]==p["source_pins"],"source seal")
        for f in ("receipt.json","indexes.jsonl.gz","lexical.jsonl.gz","lexical.json"):
            check(sha((folder/f).read_bytes())==proof["files"][f],"changed "+f)
        checks=unique((dict(r,query_id=r["question"]["query_id"]) for r in read_rows(folder,"lexical")),
                      "condition","query_id","level")
        check(len(checks)==proof["lexical"],"different lexical scope")
    result=[]
    for n,r in enumerate(rows,1):
        g=indexed[r["condition"],r["clip"]]
        frame=frames[r["clip"],]
        record=obs[r["condition"],frame["frame_id"]]
        question=qmap[r["id"],]
        if source!="prior":
            trial=checks[r["condition"],r["id"],int(r["level"][1:])]
            require_ids=[g["regions"][k]["entity"] for k in r["lexical"]]
            check(require_ids==[h["entity_id"] for h in trial[trial["selected"]]["ranked"]],
                  "lexical input differs "+r["id"])
        for method in RANKERS:
            result.append(rank_row(r,g,record,question,frame,method,source,n))
    return result, (frames,qmap)


def grouped(rows,keys):
    result=defaultdict(list)
    for row in rows:
        result[tuple(row[k] for k in keys)].append(row)
    return result


def summarize(rows,clips=6):
    output=[]
    for (condition,level,ranker),group in sorted(grouped(rows,["condition","level","ranker"]).items()):
        one=group[0]
        check(len(group)==10*clips and len(unique(group,"question"))==10*clips,"incomplete question group")
        frames=grouped(group,["clip"])
        check(len(frames)==clips and all(len(r)==10 for r in frames.values()),"clip balance")
        head=[r[0] for r in frames.values()]
        for items in frames.values():
            check(len({(r["frame"],r["observation"],r["objects"],r["pool"]) for r in items})==1,
                  "inconsistent evidence within a clip")
        comparable=[r for r in group if r["same_as_lexical"]!="-"]
        output.append(dict(source=one["source"],condition=condition,level=level,ranker=ranker,
                       frames=len(head),ok=sum(t["observation"]=="ok" for t in head),
                       with_objects=sum(t["objects"]>0 for t in head),with_candidates=sum(t["pool"]>0 for t in head),
                       objects=sum(t["objects"] for t in head),candidates=sum(t["pool"] for t in head),
                       questions=len(group),returned=sum(r["returned"] for r in group),
                       lexical_return=sum(r["lexical_return"] for r in group),
                       ranked_without_lexical=sum(r["returned"] and not r["lexical_return"] for r in group),
                       ties=sum(r["first_tie"]>1 for r in group),
                       with_parent=sum(r["has_parent"]==1 for r in group) if level=="I4" else "-",
                       comparable=len(comparable),same_first=sum(r["same_as_lexical"] for r in comparable),
                       lexical_in_first3=sum(r["lexical_first_rank"]<=3 for r in comparable),
                       intent=one["intent"]))
    return output


def contrasts(rows):
    idx=grouped(rows,["condition","level","ranker"])
    for m in "QG":
        r1,r4="R1-"+m,"R4-"+m
        graph,hybrid=f"R1-{m}-staged-",f"R5-{m}-D-{m}-"
        for left,right in [(r1,graph+"global"),(r4,hybrid+"global"),
                           (graph+"global",graph+"local"),(hybrid+"global",hybrid+"local"),
                           (graph+"global",hybrid+"global"),(graph+"local",hybrid+"local")]:
            for level in ("I2","I4"):
                for ranker in RANKERS:
                    a,b=(unique(idx[k,level,ranker],"question") for k in (left,right))
                    check(len(a)==60 and a.keys()==b.keys(),"unmatched questions")
                    counts=Counter()
                    for q,l in a.items():
                        r=b[q]
                        check(all(l[k]==r[k] for k in ("text","clip","frame","query_ms","seen_ms","intent")),
                              "different question inputs")
                        counts[l["returned"],r["returned"]]+=1
                    yield dict(left=left,right=right,level=level,ranker=ranker,questions=len(a),
                               both_return=counts[1,1],left_only=counts[1,0],
                               right_only=counts[0,1],neither=counts[0,0])


def tsv(rows):
    text=io.StringIO()
    cols=list(rows[0])
    w=csv.DictWriter(text,fieldnames=cols,delimiter="\t",lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return text.getvalue().encode("utf8")


def tables():
    rows=[]
    expected=None
    for source,path in SUITES.items():
        values,dataset=load(path,source)
        if expected is None:
            expected=dataset
        check(expected==dataset,"different source photos or queries")
        rows.extend(values)
    check(len(rows)==15360 and len(unique(rows,"condition","level","question","ranker"))==len(rows),
          "ranking scope")
    return {"methods.tsv":tsv(summarize(rows)), "pairs.tsv":tsv(list(contrasts(rows))),
            "by-question.tsv.gz":tsv(rows)}


def write_or_verify(dest,outputs,save):
    if save:
        dest.mkdir(exist_ok=True,parents=True)
    for name,data in outputs.items():
        path=dest/name
        packed=path.suffix==".gz"
        if save and not path.exists():
            if packed:
                with path.open("xb") as f,gzip.GzipFile("", mode="wb", fileobj=f,mtime=0) as z:
                    z.write(data)
            else:
                path.write_bytes(data)
        old=gzip.decompress(path.read_bytes()) if packed else path.read_bytes().replace(b"\r\n",b"\n")
        check(old==data,"different table "+name)
        print(name,len(data.splitlines())-int(name.endswith((".tsv",".tsv.gz"))),sha(data))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true",help="create missing comparison tables")
    parser.add_argument("--check-prior",action="store_true",help="check just the historical 24 methods")
    args=parser.parse_args()
    if args.check_prior:
        values,_=load(SUITES["prior"],"prior")
        print("prior",len(summarize(values)),len(values))
    else:
        write_or_verify(DEST,tables(),args.save)


if __name__=="__main__":
    main()

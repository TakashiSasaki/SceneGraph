"""Read only sealed LOCO records. First construct all candidates, then import annotations."""
import argparse
from pool import (archive,baseline,rack,PLAN,BASE,DOC,EXP,MODES,t,w,sha,digest,read,require,lines,
                  ziprows,sheet,save,gzip,Counter,defaultdict)
from prompt_label import propose,fingerprints
from stages import inspect_raw,upper_rows,small,evaluate,limited


def paired(recovered,cases,docs):
    rows = []
    for name,settings in cases.items():
        for mode in MODES:
            for level in PLAN["scoring"]:
                for key in [settings["ref"],"prompt/"+name.split("/",1)[1].rsplit("-",1)[0]+"-20"]:
                    if key==name:
                        continue
                    for f,doc in docs.items():
                        tiny = {g["id"] for g in small(doc)}
                        a,b = recovered[key,mode,level,f],recovered[name,mode,level,f]
                        rows.append(dict(source=key,target=name,photo=f,profile=mode,iou=level,
                                         gained=sorted(b-a),lost=sorted(a-b),kept=sorted(a&b),
                                         small_gained=sorted((b-a)&tiny),small_lost=sorted((a-b)&tiny)))
    require(len(rows)==84*3*2*6,"missing transitions")
    return rows


def summary_rows(docs,projs,lookup,closest):
    output,examples = [],[]
    for doc in docs.values():
        for g in small(doc):
            for group in rack.GROUPS:
                key = group,doc["id"],g["id"]
                for name in ("full","two","four","all"):
                    factors = t.SOURCES[name]
                    best = max((closest[key+(f,)] for f in factors),key=lambda x:x["iou"])
                    visible = [s for s in projs if s["photo"]==doc["id"] and s["target"]==g["id"]
                               and s["factor"] in factors]
                    a,b = [limited(lookup[key],factors,q) for q in (.30,.50)]
                    e3,e5 = [max(items,default=None,key=lambda x:x["score"]) for items in (a,b)]
                    output.append(dict(photo=doc["id"],target=g["id"],category=g["category"],
                        short_px=min(g["xywh"][2:]),group=group,source=name,
                        full_windows=sum(s["coverage"]==1 for s in visible),
                        partial_windows=sum(0<s["coverage"]<1 for s in visible),
                        feasible03=sum(s["coverage"]>=.3 for s in visible),
                        feasible05=sum(s["coverage"]>=.5 for s in visible),
                        largest_projected_short=round(max(s["projected_short"] for s in visible),4),
                        max_iou=best["iou"],near_score=best["score"],overlap03=len(a),overlap05=len(b),
                        max_score03=e3["score"] if e3 else None,max_score05=e5["score"] if e5 else None))
                    examples.append(dict(photo=doc["id"],target=g["id"],group=group,source=name,
                                         closest=best,top03=e3,top05=e5))
    return output,examples


def load_after(bank,native,trial):
    # Commit to the identity, order and full trace of every proposed result before any reference is read.
    original = {key:dict(photos={fid:r for (k,fid),r in native.items() if k==key})
                for key in sorted({k for k,_ in native})}
    stamps = [*fingerprints(original),*fingerprints(trial)]
    require(len(stamps)==756+288 and len({(r["condition"],r["photo"]) for r in stamps})==len(stamps),
            "campaign coverage before truth")
    view = read(DOC/"rack-windows-view-v1.json")
    require(view["source"]==sha(EXP/"rack_tile_score.py") and view["version"]==sha(EXP/"rack_window_pairs.py")
            and view["parent"]==sha(w.BASE) and view["summary"]==sha(DOC/"rack-windows-paired-v1.csv")
            and view["delta"]==sha(t.DEST/"paired.jsonl.gz"),"published checksums")
    data,scores,docs,tests,meta = w.collect()
    require(data==native and sum(len(small(d)) for d in docs.values())==58 and
            sum(len(d["objects"]) for d in docs.values())==299,"different eligible population")
    for key,v in tests.items():
        original[key].update(group=v["group"],source=v["source"],code=v["level"],cut=BASE[v["level"]],
                            forced=False)
    pairs = list(w.load_gz(t.DEST/"paired.jsonl.gz",view["delta"]))
    require(len(pairs)==len({(r["condition"],r["photo"],r["profile"]) for r in pairs})==1512,
            "pair coverage")
    for row in pairs:
        key,photo,mode = row["condition"],row["photo"],row["profile"]
        base = tests[key]["baseline"]
        a,b = scores[base,photo],scores[key,photo]
        require(row["base"]==base and all(row[k]==v for k,v in w.pairwise(a,b,docs[photo],mode).items())
                and row["questions"]==w.qa(b,mode),"paired records changed")
    return original,stamps,scores,docs,meta


def main(create):
    bank,proof = archive(list(rack.GROUPS))
    native = baseline(bank,list(rack.GROUPS))
    single = {k:r for k,r in bank.items() if k[0]=="single"}
    trial,counts = propose(single,native)
    print("constructed three primary groups and separate single-word exploration",counts,flush=True)
    original,stamps,scores,docs,meta = load_after(bank,native,trial)
    proof.update(base=sha(w.BASE),view=sha(DOC/"rack-windows-view-v1.json"),gold=meta["reference"])
    projs,lookup,closest = inspect_raw(bank,docs,list(rack.GROUPS))
    views,examples = summary_rows(docs,projs,lookup,closest)
    print("verified archived proposals, paired records, windows",len(stamps),len(projs),flush=True)
    upper = upper_rows(lookup,docs,list(rack.GROUPS),False)
    detail,table,frames,recovered = evaluate(bank,original,docs,lookup,scores,meta)
    require(len(detail)==58*126*2*3 and len(frames)==126*3*6,"missing native data")
    raw = [dict(group=group,photo=fid,target=target,edges=edges)
           for (group,fid,target),edges in sorted(lookup.items())]
    files = {"upper.csv":sheet(upper),"funnel.csv":sheet(table),"photo.csv":sheet(frames),
             "projections.jsonl.gz":ziprows(projs),"targets.csv":sheet(views),"best.jsonl.gz":ziprows(examples),
             "details.jsonl.gz":ziprows(detail),"overlaps.jsonl.gz":ziprows(raw),"blind.jsonl.gz":ziprows(stamps[:756])}
    save("native-v1",files,proof,create)
    upper = upper_rows(lookup,docs,["single"],True)
    detail,table,frames,got = evaluate(bank,trial,docs,lookup,scores,meta)
    require(len(detail)==58*48*2*3 and len(frames)==48*3*6,"missing exploratory data")
    changes = paired({**recovered,**got},trial,docs)
    save("prompt-v1",{"upper.csv":sheet(upper),"funnel.csv":sheet(table),"photo.csv":sheet(frames),
                       "details.jsonl.gz":ziprows(detail),"changes.jsonl.gz":ziprows(changes),
                       "blind.jsonl.gz":ziprows(stamps[756:])},dict(proof,counts=counts),create)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true",help="create missing reports; never replace a result")
    main(parser.parse_args().save)

"""CPU-only catalog checks and optional first-packet replay for all 14 clips and four disjoint runs."""
import argparse
import csv
import io
from contextlib import closing

import run_stage as c

OUT=c.HERE/"plan"


def table(data):
    buf=io.StringIO()
    writer=csv.DictWriter(buf,fieldnames=list(data[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
    return buf.getvalue().encode()


def build(sample=False):
    plans=[]
    maps=[]
    checks=[]
    for dataset in c.ri.DATASETS:
        for clip in c.read(c.EXP/(dataset+"_sources.json"))["clips"]:
            cid=clip["clip_id"]
            _,parts=c.capture(dataset,cid)
            if sample:
                movie=(c.EXP/clip["path"]).resolve()
                c.require(movie.is_relative_to(c.s.ROOT) and c.sha(movie)==clip["sha256"],"video hash")
            shared=sorted([r for p in c.PARTS[:3] for r in parts[p]],key=lambda r:r["number"])
            for selection in c.ri.METHODS:
                pool=parts["shuffle"] if selection=="K4" else shared
                requested=[r for r in pool if selection in r["selected"]]
                required=["shuffle"] if selection=="K4" else [
                    p for p in c.PARTS[:3] if any(selection in row["selected"] for row in parts[p])]
                c.require(requested==c.ri.schedule(shared,selection),"method projection")
                maps.append(dict(dataset=dataset,clip=cid,selection=selection,parts="+".join(required),
                                 count=len(requested),input_order=c.digest([r["frame_id"] for r in requested]),
                                 ordered_png=c.digest([r["sha256"] for r in requested])))
            for part,rows in parts.items():
                for model in ("Q","G"):
                    name=c.run_name(dataset,cid,part,model)
                    c.location(name)
                    args=c.design(dataset,clip,part,model,rows)
                    plans.append(dict(dataset=dataset,clip_id=cid,part=part,model=model,run=name,
                                      frames=len(rows),planned_records=2*len(rows),
                                      conditions="|".join(args["conditions"]),ordered_ids=args["source_order_sha256"]))
                if sample:
                    with closing(c.entries(clip,rows[:1])) as stream:
                        packet,png,restored=next(stream)
                        c.require(next(stream,None) is None,"extra packet")
                    checks.append(dict(dataset=dataset,clip=cid,part=part,first=packet["frame_id"],
                                       t_ms=packet["t_ms"],png_bytes=len(png),sha256=packet["sha256"],
                                       rgb_sha256=rows[0]["rgb_sha256"]))
    c.require(len(plans)==len({p["run"] for p in plans})==112 and len(maps)==84,"matrix")
    data={"runs.tsv":table(plans),"methods.tsv":table(maps)}
    if sample:
        c.require(len(checks)==56,"packet coverage")
        data["samples.tsv"]=table(checks)
    return data


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    cli.add_argument("--samples",action="store_true")
    args=cli.parse_args()
    for name,raw in build(args.samples).items():
        dest=OUT/name
        if args.save:
            c.ri.write_once(dest,raw)
        c.require(dest.read_bytes()==raw,"different plan "+name)
        print(name,len(raw.splitlines())-1)

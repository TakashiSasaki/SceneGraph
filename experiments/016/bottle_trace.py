"""Pin an exploratory semantic false positive. Keep the original and code-removed question separate."""
from find_history import locate,load_run,HERE,sha,read,stream_rows
from render_search import reference,assess,correspondence,stored,packed,require
from pathlib import Path


def measure():
    q,=[q for q in stream_rows(HERE/"render3d_queries/queries.jsonl") if q["query_id"]=="r22-q07"]
    frames=reference(q["segment"])
    cut=q["at_ms"]
    out=dict(audit=sha(Path(__file__)),question=q,rows=[])
    for cond in ("R2-D","R2-geo","R2-low","R2-cap12"):
        scenes=load_run("render-pilot-v1",cond,"r22")
        by={s["frame_id"]:s for s in scenes}
        for key,text in [("original",q["text"]),("name_only",q["text"].replace("「P7」と記された",""))]:
            ans=locate(scenes,text,cut,4)
            require(ans==locate(scenes[:4],text,cut,4),"future contamination")
            tagged=[]
            for item in ans["ranked"]:
                fid=item["frame"]
                m=correspondence(by[fid],frames[fid])
                oid=m.get(item["node"])
                tagged.append(dict(**item,matched=oid,kind=frames[fid]["inv"][oid]["category"] if oid else None))
            out["rows"].append(dict(condition=cond,variant=key,text=text,status=ans["state"],evidence=tagged))
            print(cond,key,ans["state"],[(c["time"],c["node"],c["kind"]) for c in tagged[:3]])
    for s in scenes:
        if s["t_ms"]>cut:
            continue
        fid=s["frame_id"]
        require((s["t_ms"]<=700)==("focus" in frames[fid]["boxes"]),"unexpected visibility")
    out["through_visible_ms"]=max(f["time"] for f in frames.values() if f["time"]<=cut and "focus" in f["boxes"])
    stored(HERE/"measurements/bottle-trace-v1.json",packed(out)+b"\n")


if __name__=="__main__":
    measure()

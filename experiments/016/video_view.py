"""Render and verify dense video results locally. No independent judgments."""
import argparse
import json
import os
from pathlib import Path
import probe_video_rank as r
from probe_translated_rank import checked
from probe_segments import p
from protocol import require,load,rows,digest


def export(run,out):
    meta=load(run/"spec.json")
    src=p.run_folder(meta["index"])
    trans=p.run_folder(meta["translation"])
    r.score(src,trans,run)
    questions,keys=r.setup()
    import score as scoring
    targets,answers=scoring.references(keys)
    refs={c["query_id"]:c for c in rows(r.MEDIA/"probes/candidates.jsonl")}
    translations=checked(p.EXP/"runs"/load(trans/"manifest.json")["run"])
    texts={(x["query_id"],x["form"],x["method"]):x["english"] for x in translations}
    index=load(run/"frames.json")
    root=src/"thumbnails"
    bench=load(root/"done.json")
    require(bench["index"]==meta["index_sha256"] and len(bench["files"])==len(index),"wrong thumbnails")

    def local(path):
        return os.path.relpath(path,out).replace("\\","/")

    videos={}
    labels={a["clip_id"]:a for a in rows(r.MEDIA/"attribution.jsonl")}
    for c in load(r.MEDIA/"sources.json")["clips"]:
        cid=c["clip_id"]
        info=labels[cid]
        path=r.MEDIA/c["path"]
        require(digest(path)==info["sha256"]==c["sha256"],"source mismatch")
        videos[cid]=dict(url=local(path),title=info["title"],item=info["item_url"],
                         author=info["creator"],license=info["license_url"])
    for i,f in enumerate(index):
        path=root/(str(i)+".jpg")
        require(digest(path)==bench["files"][path.name],"modified thumbnail")
    result=dict(videos=videos,frames=[[c["clip_id"],c["t_ms"],c["number"]] for c in index],
                thumbs=local(root)+"/",cases=[],run=run.name)
    ranks={(v["query_id"],v["form"],v["method"]):v for v in rows(run/"rankings.jsonl")}
    saved=load(run/"scores.json")
    samples=p.inventory(p.SAMPLES)
    verified=0
    for q in questions:
        k=q["query_id"]
        ref=refs[k]
        target=targets[answers[k]["key"]]
        require(all(ref[key]==target[key] for key in ["clip_id","t_ms"]),"wrong reference")
        options={}
        for method in ["siglip_ja","siglip_en","Q-visual","G-visual","Q-literal","G-literal"]:
            ident=(k,q["form"],method)
            row=ranks[ident]
            measured=r.measure(row,index,target)
            require(measured in saved[q["form"]+"/"+method],"wrong time or ranking")
            scores=dict(zip(row["order"],row["scores"],strict=True))
            word=texts[ident] if ident in texts else q["ja" if method.endswith("_ja") else "en"]
            require(bool(word)==bool(row["order"]),"missing translation")
            options[method]=dict(text=word,rank=measured["rank"],top=measured["top"],
                          scores={i:round(scores[i],5) for ids in measured["top"].values() for i in ids})
            verified+=1
        result["cases"].append(dict(id=k,form=q["form"],question=q["ja"],label=ref["label"],hint=ref["visible"],
            caveat=ref["limit"],image=local(samples[answers[k]["key"]]),clip=ref["clip_id"],
            t=ref["t_ms"],options=options))
    require(len(ranks)==verified==432,"incomplete presentation")
    template=(p.EXP/"video_view.html").read_text("utf8")
    page=template.replace("/*EMBED*/{}",json.dumps(result,ensure_ascii=False).replace("<",r"\u003c"))
    dest=out/"index.html"
    out.mkdir(parents=True,exist_ok=True)
    if not dest.exists():
        dest.write_text(page,"utf8",newline="\n")
    require(dest.read_text("utf8")==page,"different previous build")
    print(dest,len(questions),verified,len(index),digest(dest))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    export(p.run_folder(args.run),args.out.resolve())

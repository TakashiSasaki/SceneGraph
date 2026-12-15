"""Produce a self-contained ranking viewer. Link media locally; never serve or upload it."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
from probe_segments import setup,p,SOURCE
from protocol import digest,load,rows,require
import score as scoring
from probe_translated_rank import checked


def export(translated,out):
    qs,keys=setup()
    prior,base_keys=scoring.verify_ranking(SOURCE)
    require(keys==base_keys,"different image inventory")
    frames,answers=scoring.references(keys)
    media=p.EXP/"independent_media"
    points=p.inventory(p.SAMPLES)
    clips={c["clip_id"]:c for c in load(media/"sources.json")["clips"]}
    attrs={a["clip_id"]:a for a in rows(media/"attribution.jsonl")}
    refs={r["query_id"]:r for r in rows(media/"probes/candidates.jsonl")}
    data=dict(questions=[],frames=[],clips={},run=translated.name)
    def url(path):
        return os.path.relpath(path,out).replace("\\","/")
    for cid,c in clips.items():
        a=attrs[cid]
        movie=media/c["path"]
        require(digest(movie)==a["sha256"]==c["sha256"],"changed video")
        data["clips"][cid]=dict(url=url(movie),author=a["creator"],license=a["license_url"],
                                 item=a["item_url"],title=a["title"])
    for k in keys:
        r=frames[k]
        data["frames"].append(dict(clip=r["clip_id"],t=r["t_ms"],n=r["source_frame"],image=url(points[k])))
    end=load(translated/"complete.json")
    for filename,h in end["outputs"].items():
        require(digest(translated/filename)==h,"changed translation ranks")
    cfg=load(translated/"manifest.json")
    require(cfg["parent"]==digest(SOURCE/"complete.json"),"unmatched benchmarks")
    translated_run=p.EXP/"runs"/cfg["run"]
    require(cfg["translations"]==digest(translated_run/"translations.jsonl"),"translation input drift")
    texts={(r["query_id"],r["form"],r["method"]):r for r in checked(translated_run)}
    scores=load(p.EXP/"measurements"/(translated.name+".json"))
    require(scores["seal"]==digest(translated/"complete.json"),"not verified")
    rank={(r["query_id"],r["form"],r["method"]):r for r in prior+load(translated/"ranking.json")}
    test_cases=Counter()
    for row in qs:
        q=row["query_id"]
        fid=keys.index(answers[q]["key"])
        ref=refs[q]
        options={}
        for (qid,form,method),result in rank.items():
            if qid!=q or form!=row["form"]:
                continue
            text=texts.get((q,form,method))
            query=(text["english"] if text else row["en" if method.endswith("_en") else "ja"])
            order=[keys.index(k) for k in result["order"]]
            options[method]=dict(text=query,order=order,vals=[round(v,5) for v in result["scores"]]
                               if method!="hash" else [])
            test_cases[form+"/"+method]+=int(order[:1]==[fid])
        require(len(options)==13,"missing variants")
        data["questions"].append(dict(id=q,form=row["form"],question=row["ja"],ref=fid,
            label=ref["label"],caveat=ref["limit"],bbox=ref["bbox"],options=options))
    official=load(SOURCE/"evaluation.json")
    for k,v in test_cases.items():
        source=official if k in official["summary"] else scores
        require(v==source["summary"][k]["frame"]["top1"],"ranking presentation error")
    data["top1"]=test_cases
    template=(p.EXP/"probe_view.html").read_text("utf8")
    page=template.replace("/*EMBED*/{}",json.dumps(data,ensure_ascii=False).replace("<",r"\u003c"))
    dest=out/"index.html"
    out.mkdir(parents=True,exist_ok=True)
    if dest.exists():
        require(dest.read_text("utf8")==page,"different output")
    else:
        dest.write_text(page,"utf8",newline="\n")
    print(dest,len(qs),len(rank),len(data["frames"]),digest(dest))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("translated")
    parser.add_argument("out",type=Path)
    a=parser.parse_args()
    export(p.run_folder(a.translated),a.out.resolve())

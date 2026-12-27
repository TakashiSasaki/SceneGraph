"""Make an offline viewer of the frozen 3D rankings and their supporting image regions."""
import argparse
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
from unittest.mock import patch

from render_refine import q,BASE,DEST,HERE,ALL,EARLIER,METHODS,require,blobs,read,sha
from render_queries import packed

EXAMPLE="r07"
VIEW=HERE/"view.html"
PHOTO=BASE/".local/render3d-v2"
PREVIEW=q.ROOT/".local/reports/render-preview.html"
LABELS=["棚","多物体の箱","部屋","机","本棚","倉庫ラック","複数の箱","多段収納"]


def library():
    texts={form:{v["query_id"]:v for v in q.stream_rows(q.search.QUERIES/(form+".jsonl"))}
           for form in q.FORMS}
    result={}
    truth={}
    for t in q.stream_rows(q.search.QUERIES/"script_answers.jsonl"):
        k=t["query_id"]
        require(k not in truth and all(texts[f][k]["at_ms"]==t["at_ms"]and
                texts[f][k]["segment"]==t["segment"]for f in texts),"different query")
        truth[k]=t
        targets=[p["item"]for p in t.get("paths",[])]
        result[k]=dict(clip=t["segment"],at=t["at_ms"],kind=t["task"],group=q.group_of(t["task"]),
                       text=[texts[f][k]["text"]for f in q.FORMS],targets=targets,
                       object=t.get("object"),count=t.get("count"),scope=t.get("scope"))
    require(len(result)==240 and all(Counter(x["group"]for x in result.values()if x["clip"]==clip)==q.COUNTS
            for clip in q.CLIPS),"question count")
    return result,truth


def picture_index(refs):
    group=read(BASE/"render3d_eval/reports/detectors-144-v1/summary.json")["inputs"]
    frames={}
    for clip,sequence in refs.items():
        for fid,x in sequence.items():
            key=fid.replace(":","_")
            require(x["size"]==[960,640]and key in group and fid not in frames,"unexpected reference")
            frames[fid]=dict(image=key+".png",sha=group[key]["image"],time=x["time"],boxes=x["boxes"],
                inv={k:[n["name"],n["parent"],n["relation"],n["category"]]for k,n in x["inv"].items()})
    require(len(frames)==144,"missing pictures")
    return frames


def picture_set(frames,save,preview):
    old=None
    if not save and not preview:
        old=encoded_photos(VIEW.read_text(encoding="utf8"))
    photos={}
    for fid,f in sorted(frames.items()):
        if not fid.startswith(EXAMPLE+":"):
            continue
        image=PHOTO/f["image"]
        raw=image.read_bytes()if old is None else base64.b64decode(old[fid],validate=True)
        require(hashlib.sha256(raw).hexdigest()==f["sha"],"picture hash")
        photos[fid]=base64.b64encode(raw).decode()
    require(len(photos)==6,"example selection")
    return photos


def encoded_photos(s):
    left='<script id="photos" type="application/json">'
    require(s.count(left)==1,"photo block")
    return json.loads(s.split(left,1)[1].split("</script>",1)[0])


def compact_record(act,answer,at):
    require(len(act["ranked"])==answer["proposed"] and act["state"]==answer["state"] and
            act["failures"]==answer["failed"],"ranking changed")
    candidates=[]
    for entry in act["ranked"]:
        require(entry["time"]<=at,"future candidate")
        candidates.append([entry["frame"],entry["node"],[n["id"]for n in entry["path"]],entry.get("members",[])])
    metrics=[k for k in q.METRICS[q.group_of(answer["task"])] if answer.get(k)]
    return [answer["state"],answer["failed"],metrics,candidates]


def checked_set(part,methods,plan,truth,refs):
    folder=DEST/part
    graphs=json.loads(blobs(folder/"scenes.json.gz"))
    q.check_frames(graphs,refs,methods)
    expected=read(folder/"complete.json")
    require(q.search.spec(methods,"all")==plan==read(folder/"plan.json")
            and expected["plan"]==sha(folder/"plan.json"),"different ranking plan")
    # Stored JSON sorts keys, but the original ranking visits queries before paraphrases.
    plan=q.search.spec(methods,"all")
    by={}
    for line in blobs(folder/"assessments.jsonl.gz").splitlines():
        x=json.loads(line)
        key=x["condition"],x["id"],x["form"],x["level"]
        require(key not in by,"duplicate answer")
        by[key]=x
    observed={}
    values={}
    positions={}
    with patch.object(q.search,"graph",lambda clip,c:graphs[clip][c]):
        for clip,c,batch in q.search.batches(plan):
            positions.setdefault(c,{})
            matches={}
            for scene in graphs[clip][c]:
                fid=scene["frame_id"]
                found=q.search.correspondence(scene,refs[clip][fid])
                matches[fid]=found
                nodes={k:[v["label"],v["bbox"],found.get(k),v["text"]]for k,v in scene["nodes"].items()}
                positions[c][fid]=[scene["outcome"],nodes,scene["links"]]
            rankings=list(q.search.generate(clip,c,batch))
            observed[clip+"_"+c+".jsonl"]=hashlib.sha256(b"".join(packed(x)+b"\n"for x in rankings)).hexdigest()
            for x in rankings:
                k=x["id"]
                at=truth[k]["at_ms"]
                y=by.pop((c,k,x["form"],x["level"]))
                require(q.search.assess(x,truth[k],refs[clip],matches)==y,"inconsistent score")
                key=k+"|"+c+"|"+str(q.FORMS.index(x["form"]))+"|"+str(x["level"])
                require(key not in values,"duplicate query condition")
                values[key]=compact_record(x,y,at)
    require(not by and observed==expected["files"] and len(values)==len(methods)*1920,
            "rankings or assessments missing")
    return positions,values


def encode(x):
    return json.dumps(x,ensure_ascii=False,separators=(",",":"),sort_keys=True,allow_nan=False).replace("<","\\u003c")


def page(save,preview):
    prompts,truth=library()
    ref=json.loads(blobs(DEST/"reference.json.gz"))
    book=picture_index(ref)
    photos=picture_set(book,save,preview)
    plans={k:(ms,read(DEST/k/"plan.json"))for k,(_,ms) in q.SETS.items()}
    if not preview:
        plans["refine"]=(METHODS,read(HERE/"protocol.json")["plan"])
    methods=EARLIER if preview else ALL
    frames={}
    scores={}
    for k,(group,plan)in plans.items():
        part,batch=checked_set(k,group,plan,truth,ref)
        frames.update(part)
        scores.update(batch)
    require(set(frames)==set(methods)and len(scores)==1920*len(methods),"missing comparisons")
    data=dict(methods=methods,scenes=LABELS,book=book,prompts=prompts,frames=frames,scores=scores)
    image_root="../../experiments/016/" if preview else "../../../../experiments/016/"
    tpl=Path(__file__).with_name("render-view.html.in").read_text(encoding="utf8")
    for key,val in (("IMAGE_ROOT",image_root),("DATA_JSON",encode(data)),("PHOTO_JSON",encode(photos))):
        require(tpl.count("@@"+key+"@@")==1,"invalid template field")
        tpl=tpl.replace("@@"+key+"@@",val)
    raw=tpl.encode()
    if preview:
        PREVIEW.parent.mkdir(exist_ok=True,parents=True)
        PREVIEW.write_bytes(raw)
    else:
        q.check_or_save(VIEW,raw,save)
    print("Checked",len(scores),"rankings,",len(book),"image references,",len(photos),"sample photos,",len(raw),"bytes")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    group=cli.add_mutually_exclusive_group()
    group.add_argument("--save",action="store_true")
    group.add_argument("--preview",action="store_true",help="six previously completed methods only")
    args=cli.parse_args()
    page(args.save,args.preview)

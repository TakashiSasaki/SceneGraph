"""Convert model outputs to provenance-linked observations, then query a frozen index."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re

from evaluate import iou
from frames import digest, lines, load, save
from history import PARENTS, fingerprint, index_frames, norm, query
from model_inputs import DATASETS, HERE

# A development lexicon, independent of image titles, survey records and questions.
LEXICON = {
    "本":["book","books","volume"], "本棚":["bookcase","bookshelf","bookshelves"],
    "棚":["shelf","shelves","rack","shelving","shelving unit"],
    "箱":["box","boxes","container","carton","bin","storage box","cardboard box"],
    "机":["desk","table","desktop","work desk"], "椅子":["chair","office chair"],
    "キーボード":["keyboard","computer keyboard"], "モニター":["monitor","screen","computer monitor"],
    "引き出し":["drawer","drawers","引出し"], "カップ":["cup","mug","coffee cup"],
    "ボトル":["bottle","water bottle"], "ケーブル":["cable","cord","wire","コード"],
    "ペン":["pen"],"定規":["ruler"],"クリップ":["clip","paper clip"],"消しゴム":["eraser"],
    "鍵":["key"], "リモコン":["remote","remote control"],"電池":["battery","batteries"],
    "アダプター":["adapter","adaptor"],"USBメモリ":["usb flash drive","usb drive"],
    "トレー":["tray"],"袋":["bag","pouch"],"テープ":["tape"],"引き出し棚":["cabinet"]
}
ALIAS = {norm(term):label for label,words in LEXICON.items() for term in [label,*words]}


def canonical(label):
    return ALIAS.get(norm(label), label.strip())


def segments(name):
    manifest, path=DATASETS[name]
    sources=digest(manifest)
    by_key=defaultdict(list)
    for f in lines(path):
        if f["sources_sha256"] != sources:
            raise ValueError(f"Changed source metadata: {path}")
        key=f["scene_id"] if name=="synthetic" else f["clip_id"]
        by_key[key].append(f)
    return by_key


def read_runs(path):
    source={}
    for dataset in DATASETS:
        if not (HERE/f"inputs/{dataset}.jsonl").is_file():
            continue
        for entry in lines(HERE/f"inputs/{dataset}.jsonl"):
            if entry["id"] in source:
                raise ValueError("Input ID collision")
            source[entry["id"]]=(dataset,entry)
    per_condition=defaultdict(dict)
    for r in lines(path):
        name,entry=source[r["id"]]
        if any(entry[k]!=r[k] for k in ("frame_id","clip_id","time_s","sha256","t_ms")):
            raise ValueError(f"Invalid output metadata {r['id']}")
        if not re.fullmatch("[A-Za-z0-9_.+-]+",r["condition"]):
            raise ValueError("Unsafe condition identifier")
        records=per_condition[(r["condition"],name)]
        if entry["frame_id"] in records:
            raise ValueError("Multiple predictions for the same condition and frame")
        records[entry["frame_id"]]=r
    return per_condition


def usable(raw):
    return raw.get("outcome") in ("ok","empty","ok_empty")


def convert(rows,predictions,tracking):
    """Strict within-source association. One camera jump cannot establish an identity."""
    events=[]
    associations=[]
    problems=Counter()
    prior={}
    for frame in sorted(rows,key=lambda x:(x["t_ms"],x["frame_id"])):
        fid=frame["frame_id"]
        r=predictions.get(fid)
        if r is None:
            continue
        if not usable(r):
            problems["failed"]+=1
            continue
        common=dict(frame_id=fid,condition=r["condition"],
                    source_ref={"task_id":r["task_id"],"path":r.get("source_ref")})
        if r.get("text") and not r.get("nodes"):
            events.append(dict(**common,event_id=fid+".caption",entity_id=fid+".caption",
                               kind="text",features={"name":"caption","text":r["text"]}))
        nodes={}
        duplicates={k for k,n in Counter(str(z["id"]) for z in r.get("nodes",[])).items() if n>1}
        for raw in r.get("nodes",[]):
            key=str(raw["id"])
            try:
                x,y,a,b=map(float,raw["bbox"])
                valid=0<=x<a<=1 and 0<=y<b<=1 and bool(raw["label"].strip()) and key not in duplicates
            except (KeyError,ValueError,TypeError,AttributeError):
                valid=False
            if not valid:
                problems["invalid_node"]+=1
                continue
            label=canonical(raw["label"])
            features={"name":label,"aliases":list(dict.fromkeys([raw["label"],*LEXICON.get(label,[])]))}
            for k in ("text","color","volume","serial","title","mark","number","shape"):
                if raw.get(k):
                    features[k]=str(raw[k])
            nodes[key]=dict(**common, event_id=fid+"."+key, features=features,bbox=[x,y,a,b],
                            kind={"container":"container","furniture":"place","area":"place"}.get(
                                raw.get("kind"),"item"))
        # Greedy one-to-one association; retain rejected alternatives for error analysis.
        choices=[]
        for key,event in nodes.items():
            if tracking=="independent":
                continue
            for ident,(when,cid,last) in prior.items():
                same_clip=cid==frame["clip_id"]
                dt=frame["t_ms"]-when
                if not (0<dt<=1500 and same_clip):
                    continue
                feat=event["features"]
                old=last["features"]
                if norm(feat["name"])!=norm(old["name"]) or event["kind"]!=last["kind"]:
                    continue
                overlap=iou(event["bbox"],last["bbox"])
                text_match=bool(feat.get("text")) and norm(old.get("text",""))==norm(feat["text"])
                if tracking=="features" and old.get("text") and feat.get("text") and not text_match:
                    continue
                if overlap>=.5 or tracking=="features" and text_match and overlap>=.15:
                    choices.append((-(overlap+.3*(tracking=="features" and text_match)),key,
                                    ident,overlap,text_match))
        used=set()
        ids={}
        for neg,key,ident,overlap,text_match in sorted(choices):
            take=key not in ids and ident not in used
            associations.append(dict(frame_id=fid,local_id=key,entity_id=ident,score=-neg,
                                     iou=overlap,text_match=text_match,accepted=take))
            if take:
                ids[key]=ident
                used.add(ident)
        for k,e in nodes.items():
            ids.setdefault(k,"track."+e["event_id"])
            e["entity_id"]=ids[k]
        parents=defaultdict(set)
        for edge in r.get("edges",[]):
            subject,obj=str(edge.get("subject_id")),str(edge.get("object_id"))
            pred=edge.get("predicate")
            if subject not in nodes or obj not in nodes or subject==obj:
                problems["invalid_edge"]+=1
            elif pred in PARENTS:
                parents[subject].add((pred,ids[obj]))
            elif pred in {"left_of","next_to","held_by"}:
                nodes[subject].setdefault("adjacent",[]).append([pred,ids[obj]])
            else:
                problems["other_edge"]+=1
        for key,event in nodes.items():
            if len(parents[key])==1:
                event["relation"],event["parent_id"]=next(iter(parents[key]))
            elif len(parents[key])>1:
                problems["multiple_parents"]+=1
                event["status"]="unknown"
                associations.append(dict(frame_id=fid,local_id=key,conflicts=sorted(parents[key])))
            # Do not treat the interval before another session as a confirmed location.
            event["valid_until_ms"]=frame["t_ms"]+1
            prior[ids[key]]=(frame["t_ms"],frame["clip_id"],event)
            events.append(event)
        prior={k:v for k,v in prior.items() if frame["t_ms"]-v[0]<=1500}
    return events,associations,dict(problems)


def build(predictions,folder,track,selection):
    if folder.exists():
        raise FileExistsError(folder)
    input_hash=digest(predictions)
    records=read_runs(predictions)
    if digest(predictions)!=input_hash:
        raise ValueError("Predictions changed during import, rerun with a stable copy")
    groups=[]
    if not records:
        raise ValueError("No predictions")
    assets={dataset:segments(dataset) for dataset in {key[1] for key in records}}
    for (condition,dataset), batch in sorted(records.items()):
        for part,rows in assets[dataset].items():
            selected=[f for f in rows if selection in f["selected"]]
            found=[f for f in selected if f["frame_id"] in batch]
            if not found:
                continue
            events,associations,problems=convert(found,batch,track)
            index=index_frames(rows,events,selection)
            path=Path(dataset)/condition/part
            save(folder/path/"observations.jsonl",events,many=True)
            save(folder/path/"associations.jsonl",associations,many=True)
            save(folder/path/"index.json",index)
            groups.append(dict(dataset=dataset,condition=condition,segment=part,
                     path=path.as_posix(),index_id=index["index_id"],expected=len(selected),
                     received=len(found),events=len(events),tracks=len(index["entities"]),
                     requested_frames=[f["frame_id"] for f in found],
                     observed_frames=[f["frame_id"] for f in found if usable(batch[f["frame_id"]])],
                     outcomes=dict(Counter(batch[f["frame_id"]]["outcome"] for f in found)),
                     problems=problems))
    if not groups:
        raise ValueError("No outputs on requested selection")
    save(folder/"indexes.json",dict(schema_version=1,predictions_sha256=input_hash,
            code_sha256=digest(Path(__file__)),tracking=track,condition=selection,groups=groups))
    print("Frozen index partitions",len(groups),"predicted observations",sum(g["events"] for g in groups))


def answer(index,question,level):
    q=dict(question)
    if "scope_name" in q:
        scopes=[k for k,h in index["entities"].items() if any(
                   e["t_ms"]<=q["at_ms"] and norm(e["features"]["name"])==norm(q["scope_name"])
                   for e in h)]
        if len(scopes)!=1:
            return dict(query_id=q["query_id"],at_ms=q["at_ms"],index_id=index["index_id"],
                        state="unknown",ranked=[],scope_unresolved=True)
        q["scope"]=scopes[0]
    if level==0:
        # Japanese and English literal alternatives for caption retrieval.
        key=next((k for k in LEXICON if norm(q["text"]).startswith(norm(k))),None)
        if key:
            hits={}
            for target in [key,*LEXICON[key]]:
                answer=query(index,dict(q,target=target,mode="find"),0)
                for hit in answer["ranked"]:
                    hits[hit["entity_id"]]=hit
            answer["ranked"]=sorted(hits.values(),key=lambda x:(-x["last_seen_ms"],x["entity_id"]))
            answer["parsed"]={"mode":"caption","target":key}
            answer["state"]="caption_only" if hits else "unknown"
            return answer
    return query(index,q,level)


def ask(folder,out):
    if out.exists():
        raise FileExistsError(out)
    frozen=load(folder/"indexes.json")
    stats=[]
    for g in frozen["groups"]:
        idx=load(folder/g["path"]/"index.json")
        if fingerprint({k:v for k,v in idx.items() if k!="index_id"})!=g["index_id"] or g["index_id"]!=idx["index_id"]:
            raise ValueError("Changed index")
        questions=HERE/f"queries/{g['dataset']}.jsonl"
        qs=[q for q in lines(questions) if q["segment"]==g["segment"]]
        for level in ([0] if g["condition"].startswith("R0") else [1,2,3,4]):
            answers=[answer(idx,q,level) for q in qs]
            rel=Path(g["path"])/f"I{level}.jsonl"
            save(out/rel,answers,many=True)
            stats.append(dict(dataset=g["dataset"],condition=g["condition"],segment=g["segment"],
                    level=level,path=rel.as_posix(),received=g["received"],expected=g["expected"],
                    question_sha256=digest(questions),index_id=g["index_id"],queries=len(qs),
                    returned=sum(bool(a["ranked"]) for a in answers),
                    with_path=sum(bool(a["ranked"] and a["ranked"][0].get("path")) for a in answers),
                    states=dict(Counter(a["state"] for a in answers))))
    save(out/"retrieval.json",dict(note="candidate availability, not correctness",
         indexes_sha256=digest(folder/"indexes.json"),by_partition=stats))
    print("Query outputs",sum(g["queries"] for g in stats),"partitions",len(stats))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    commands=cli.add_subparsers(required=True,dest="cmd")
    make=commands.add_parser("build")
    make.add_argument("predictions",type=Path)
    make.add_argument("folder",type=Path)
    make.add_argument("--track",choices=["independent","iou","features"],default="features")
    make.add_argument("--selection",default="K2")
    search=commands.add_parser("search")
    search.add_argument("folder",type=Path)
    search.add_argument("out",type=Path)
    args=cli.parse_args()
    if args.cmd=="build":
        build(args.predictions,args.folder,args.track,args.selection)
    else:
        ask(args.folder,args.out)

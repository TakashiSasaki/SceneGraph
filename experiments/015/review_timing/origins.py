"""Read-only 014/015 comparison on the eight identical development images."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
EXP=HERE.parent
OLD=EXP.parent/"014"
RUN=EXP/"runs/dev8-v1"
sys.path.insert(0,str(EXP))
import review_human as blind
from sg_log import ROOT, sha, digest, stream_rows, read, packed

LEGACY=("direct_qwen","choice_gemma","pair_qwen_to_gemma")
CURRENT=("A-OG-PG","A-OGD-PG")
METHODS=LEGACY+CURRENT


def require(ok,message):
    if not ok:
        raise ValueError(message)


def content(row):
    require(row["status"]=="ok" and row["finish_reason"]=="stop" and row["http_status"]==200,
            "failed model response")
    return json.loads(row["response_text"])["choices"][0]["message"]["content"]


def ref(path):
    return dict(path=path.relative_to(ROOT).as_posix(),sha256=sha(path))


def legacy(src,pairs,expected):
    i=src["id"]
    nodes_file=EXP.parent/"004/runs/direct1536"/(i+"-direct.json")
    frozen=read(nodes_file)
    require(frozen["status"]=="ok" and frozen["image_sha256"]==src["sha256"] and frozen["id"]==i,
            "different 004 source "+i)
    nodes=frozen["graph"]["nodes"]
    lookup={n["id"]:dict(n,uid=n["id"]) for n in nodes}
    require(len(lookup)==len(nodes) and len(pairs)==len(nodes)*(len(nodes)-1)//2,"candidate count "+i)
    found=set()
    direct=OLD/"runs/full_image_v2/qwen"/(i+"-direct.json")
    rec=read(direct)
    require(rec["mode"]=="direct" and rec["image_sha256"]==src["sha256"] and rec["image_id"]==i and
            json.dumps(nodes,separators=(",",":")) in rec["prompt"],"direct prompt mismatch "+i)
    cases=defaultdict(list)
    cases[LEGACY[0]].append((direct,rec,lookup,[]))
    for p in pairs:
        key=p["key"]
        crop=OLD/p["crop_path"]
        ids=[n["id"] for n in p["nodes"]]
        require(len(set(ids))==2 and frozenset(ids) not in found and p["image_sha256"]==src["sha256"]
                and p["nodes"]==[n for n in nodes if n["id"] in ids]
                and crop==OLD/"crops"/(key+".jpg") and sha(crop)==p["crop_sha256"],"crop mismatch "+key)
        found.add(frozenset(ids))
        data={k:lookup[k] for k in ids}
        base=OLD/"runs/pairs_v2"
        choice=base/"choice/gemma"/(key+".json")
        desc=base/"describe/qwen"/(key+".json")
        extracted=base/"extract_pair/qwen_to_gemma"/(key+".json")
        chosen=read(choice)
        text=read(desc)
        meta=dict(pair=key,crop_sha256=p["crop_sha256"])
        require(chosen["metadata"]==text["metadata"]==meta and
                json.dumps(p["crop_nodes"],separators=(",",":")) in chosen["prompt"],"different pair "+key)
        cases[LEGACY[1]].append((choice,chosen,data,[ref(crop)]))
        row=read(extracted) if extracted.exists() else None
        if row is not None:
            require(row["metadata"]["source"].replace(chr(92),"/")==desc.relative_to(OLD).as_posix()
                    and row["metadata"]["source_sha256"]==sha(desc) and
                    row["prompt"].endswith(json.dumps(p["crop_nodes"],separators=(",",":"))+
                                           "\nDescription: "+content(text)), "different description "+key)
        cases[LEGACY[2]].append((extracted,row,data,[ref(crop),ref(desc)]))
    for method in LEGACY:
        sources,edges=[],[]
        status=Counter()
        for path,row,scope,parents in cases[method]:
            state=row["status"] if row else "missing"
            status[state]+=1
            sources.append(dict(input=ref(path) if row else dict(path=path.relative_to(ROOT).as_posix()),
                                parents=parents,status=state))
            if state!="ok":
                continue
            for j,edge in enumerate(json.loads(content(row))["edges"]):
                require(edge["subject_id"] in scope and edge["object_id"] in scope,"foreign node")
                edges.append(dict(edge=edge,record=len(sources)-1,offset=j))
        want=expected[method]
        require(want["output_status"]==dict(status) and want["edge_count"]==len(edges),"014 replay "+method)
        yield method,lookup,edges,dict(nodes=ref(nodes_file),records=sources,status=dict(status))


def current(s,src,artifacts):
    i=src["id"]
    for method in CURRENT:
        tid="graph/"+method+"/"+i
        require(s.status(tid,False)=="ok", "missing assembly "+tid)
        g=s.load(tid)
        req=s.load(tid,True)
        require(req["condition"]["condition_id"]==method and
                req["condition"]["models"]==("G" if method==CURRENT[0] else "G+D"), "wrong model family")
        lookup={n["uid"]:n for n in g["nodes"]}
        require(len(lookup)==len(g["nodes"]) and (method!=CURRENT[0] or
                all(n["origin"]=="OG" for n in lookup.values())), "wrong candidate source")
        links={v["task_id"]:v for v in req["dependencies"]}
        edges,records=[],[]
        for j,e in enumerate(g["edges"]):
            t=e["task_id"]
            task=s.tasks[t]
            meta=task["meta"]
            require(task["outcome"]=="ok" and links[t]["response_artifact_id"]==task["response_artifact_id"]
                    and meta["original_sha256"]==src["sha256"] and t.startswith("link/G/P/"+i+"/"),
                    "foreign edge "+t)
            paths={}
            for aid in task["output_artifact_ids"]:
                a=artifacts[aid]
                fn=RUN/a["path"]
                require(fn.resolve().is_relative_to(RUN) and sha(fn)==a["sha256"]
                        and a["attempt_id"]==task["selected_attempt_id"], "wrong link artifact")
                paths[fn.name]=fn
            answer=read(paths["output.json"])
            require(answer["request_sha256"]==task["request_sha256"]==digest([s.fp,read(paths["input.json"])])
                    and answer["result"]["response_sha256"]==sha(paths["response.bin"]), "link content mismatch")
            raw=json.loads(read(paths["response.bin"])["choices"][0]["message"]["content"])
            require(raw==answer["result"]["data"] and any(
                d["predicate"]==e["predicate"] and all(meta["display"][d[k]]==e[k]
                for k in ("subject_id","object_id")) for d in raw["edges"]), "wrong pair direction")
            records.append(dict(task=t,output=ref(paths["output.json"]),response=ref(paths["response.bin"])))
            edges.append(dict(edge=e,record=j,offset=j))
        yield method,lookup,edges,dict(graph=tid,artifact=s.tasks[tid]["response_artifact_id"],
                                      output=ref(RUN/artifacts[s.tasks[tid]["response_artifact_id"]]["path"]),
                                      records=records,failed=g["failed"],issues=g["issues"])


def origins():
    s=blind.Snapshot(RUN)
    srcs=s.config["sources"]
    require(len(srcs)==len(set(v["sha256"] for v in srcs))==8 and s.run_id=="dev8-v1", "wrong cohort")
    old={r["id"]:r for r in stream_rows(EXP.parent/"003/images.jsonl")}
    pairs=defaultdict(list)
    for p in stream_rows(OLD/"pairs.jsonl"):
        pairs[p["image_id"]].append(p)
    expected={row["id"]:row["methods"] for row in read(OLD/"analysis_v2.json")["per_image"]}
    artifacts={a["artifact_id"]:a for a in stream_rows(RUN/"artifacts.jsonl")}
    for src in srcs:
        i=src["id"]
        require(sha(ROOT/src["path"])==old[i]["sha256"]==src["sha256"], "different image")
        for record in legacy(src,pairs[i],expected[i]):
            yield src,record
        for record in current(s,src,artifacts):
            yield src,record


if __name__=="__main__":
    stats=Counter()
    for src,(method,lookup,edges,provenance) in origins():
        stats[method]+=len(edges)
    print(stats)

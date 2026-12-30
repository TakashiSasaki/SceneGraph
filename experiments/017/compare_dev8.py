"""Read immutable Windows and Kaggle artifacts. Pair only identical messages within each image."""
import argparse
import base64
from collections import Counter, defaultdict
from contextlib import ExitStack
import csv
from datetime import datetime
import gzip
import hashlib
import io
import json
from pathlib import Path
from statistics import median
from zipfile import ZipFile
from verify import HERE, check, read, sha, verify

ROOT=HERE.parents[1]
PREFIX="experiments/015/runs/dev8-v1/"
GROUPS=("D","Q","G","linksQ","linksG","assemble")


def payload_hash(spec,raw):
    """Independently reconstruct the exact JSON given to the local HTTP client."""
    contents=[]
    if raw is not None:
        check(sha(raw)==spec["image_sha256"],"wrong input JPEG")
        url="data:image/jpeg;base64,"+base64.b64encode(raw).decode("ascii")
        contents.append(dict(type="image_url",image_url=dict(url=url)))
    else:
        check(spec["image_sha256"] is None,"missing JPEG")
    contents.append(dict(type="text",text=spec["prompt"]))
    message=dict(model="local",messages=[dict(role="user",content=contents)],**spec["settings"])
    if spec["schema"]:
        message["response_format"]=dict(type="json_schema",json_schema=dict(name="scene",schema=spec["schema"]))
    return sha(json.dumps(message,ensure_ascii=False,sort_keys=True,
                          separators=(",",":"),allow_nan=False).encode())


def graph_record(result):
    def fingerprint(data):
        return sha(json.dumps(sorted(data),sort_keys=True,ensure_ascii=False,
                              separators=(",",":"),allow_nan=False).encode())
    nodes=[(r["uid"],r["label"],r["bbox"]) for r in result["nodes"]]
    edges=[(r["subject_id"],r["predicate"],r["object_id"]) for r in result["edges"]]
    check(len(nodes)==result["counts"]["n"] and len(edges)==result["counts"]["e"],"graph counts")
    return dict(nodes=len(nodes),edges=len(edges),nodes_sha256=fingerprint(nodes),
                edges_sha256=fingerprint(edges),labels_sha256=fingerprint([n[1] for n in nodes]))


def utilization(records):
    """Unweighted observations, not a continuous busy-time measurement."""
    devices=defaultdict(list)
    failures=0
    for row in records:
        if "values" not in row or row.get("fields")!=["MiB","percent","C"]:
            failures+=1
            continue
        values=list(csv.reader(row["values"].splitlines()))
        if not values or not all(len(fields)==3 for fields in values):
            failures+=1
            continue
        for gpu,(mem,util,temp) in enumerate(values):
            devices[gpu].append([int(x.strip()) if x.strip().isdigit() else None for x in (mem,util,temp)])
    info=[]
    for gpu,values in sorted(devices.items()):
        mem=[m for m,u,t in values if m is not None]
        pct=[u for m,u,t in values if u is not None]
        check(all(0<=n<=100 for n in pct),"utilization out of range")
        info.append(dict(gpu=gpu,n=len(values),util_samples=len(pct),zero_samples=pct.count(0),
                         mean_pct=sum(pct)/len(pct) if pct else None,
                         median_pct=median(pct) if pct else None,
                         peak_observed_mib=max(mem) if mem else None))
    return dict(polls=len(records),failed_polls=failures,devices=info)


def file_hash(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def reference(folder,stack):
    with (ROOT/"catalog/packages.tsv").open(encoding="utf-8-sig") as f:
        known={r["package"]:r for r in csv.DictReader(f,delimiter="\t")}
    paths={}
    for tag in ("raw","crops","records"):
        name="dev8-v1-"+tag
        p=folder/(name+".zip")
        check(known[name]["sha256"]==file_hash(p),name)
        z=stack.enter_context(ZipFile(p))
        for full,h,size in json.loads(z.read("index.json")):
            rel=full.removeprefix(PREFIX)
            check(full.startswith(PREFIX) and rel not in paths,"unexpected file "+full)
            paths[rel]=(z,h,size)
    def get(rel):
        z,h,size=paths[rel]
        b=z.read("sha256/"+h)
        check(len(b)==size and sha(b)==h,rel)
        return b
    return get


def classify(tid):
    p=tid.split("/")
    if p[0]=="D00":
        return "D",p[1],"query" if len(p)==3 else "reduce"
    if p[0] in ("Q","G"):
        return p[0],p[2],p[1]
    if p[0]=="link":
        return "links"+p[1],p[3],p[2]
    if p[0]=="graph":
        return "assemble",p[2],p[1]
    return None


def entries(get,run):
    def rows(name):
        return [json.loads(b) for b in get(name+".jsonl").splitlines()]
    events=rows("attempts")
    starts={a["attempt_id"]:a for a in events if a["event"]=="start"}
    ends={a["attempt_id"]:a for a in events if a["event"]=="end"}
    check(len(events)==2*len(starts) and starts.keys()==ends.keys(),"unfinished or duplicate attempts")
    files={}
    for item in rows("artifacts"):
        key=item["path"]
        check(item["run_id"]==run and key not in files,"file provenance")
        files[key]=item
    manifest=json.loads(get("manifest.json"))
    check(manifest["run_id"]==run,"wrong manifest")
    def checked(path,aid):
        data=get(path)
        record=files[path]
        check(record["attempt_id"]==aid and len(data)==record["size"] and
              sha(data)==record["sha256"],"wrong bytes "+path)
        return data
    records=[]
    used=set()
    originals={}
    for aid,end in ends.items():
        tid=end["task_id"]
        group=classify(tid)
        if group is None:
            continue  # The Windows DX-only probes are not part of the paired comparison.
        stage,image,kind=group
        start=starts[aid]
        check(start["run_id"]==end["run_id"]==run and start["task_id"]==tid and
              start["request_sha256"]==end["request_sha256"] and end["duration_s"] is not None,tid)
        folder=end["log_ref"]
        request=checked(folder+"/input.json",aid)
        saved=json.loads(checked(folder+"/output.json",aid))
        check(all(saved[k]==end[k] for k in ("duration_s","outcome","request_sha256")),tid)
        result=saved["result"] or {}
        usage=result.get("usage") or {}
        payload=result.get("payload_sha256")
        response=result.get("response_sha256")
        timing={}
        if payload:
            spec=json.loads(request)
            check(spec["model"]==stage[-1],"wrong model")
            raw=None
            if kind=="P":
                raw=checked(folder+"/crop.jpg",aid)
            elif spec["image_sha256"]:
                check(len(image)==16 and all(c in "0123456789abcdef" for c in image),"image id")
                if image not in originals:
                    originals[image]=(ROOT/"experiments/003/images"/(image+".jpg")).read_bytes()
                raw=originals[image]
            check(payload==payload_hash(spec,raw),"payload hash "+tid)
        if response:
            binary=checked(folder+"/response.bin",aid)
            check(sha(binary)==response,tid)
            if end["outcome"]=="ok":
                reply=json.loads(binary)
                choice=reply["choices"][0]
                check(choice["message"]["content"]==result["text"] and reply["usage"]==usage and
                      choice["finish_reason"]==result["finish_reason"],"response "+tid)
                timing=reply.get("timings",{})
        records.append(dict(stage=stage,image=image,kind=kind,task=tid,attempt=aid,
                    end=end["utc"],seconds=end["duration_s"],outcome=end["outcome"],
                    request=sha(request),payload=payload,http_s=result.get("seconds"),
                    prompt_tokens=usage.get("prompt_tokens"),completion_tokens=usage.get("completion_tokens"),
                    cache=timing.get("cache_n"),prompt_ms=timing.get("prompt_ms"),decode_ms=timing.get("predicted_ms"),
                    finish=result.get("finish_reason"),server=result.get("server"),
                    first_on_server=bool(result.get("server") and result["server"] not in used),
                    answer=sha(result["text"].encode()) if isinstance(result.get("text"),str) else None))
        if result.get("server"):
            used.add(result["server"])
        if stage=="assemble":
            records[-1]["graph"]=graph_record(result)
    check(len({r["task"] for r in records})==len(records),"multiple attempts require explicit handling")
    checks=rows("checks")
    polls=rows("gpu")
    check(all(p["run_id"]==run for p in polls),"device sample provenance")
    summary={}
    for g in GROUPS:
        data=[r for r in records if r["stage"]==g]
        stage="DX" if g=="D" and run=="dev8-v1" else g
        first,last=[r for r in checks if r["stage"]==stage]
        check(first["event"]=="start" and last["event"]=="end",g)
        times=[r["http_s"] for r in data if r["http_s"] is not None]
        stop=last["utc"] if stage!="DX" else max(r["end"] for r in data)
        elapsed=(datetime.fromisoformat(stop)-datetime.fromisoformat(first["utc"])).total_seconds()
        devices=utilization([r for r in polls if r["stage"]==stage and first["utc"]<=r["utc"]<=stop])
        servers={r["server"] for r in data if r["server"]}
        ready={s:json.loads(get("servers/"+s+"/ready.json"))["seconds"] for s in servers}
        summary[g]=dict(attempts=len(data),elapsed_s=elapsed,attempt_s=sum(r["seconds"] for r in data),
                        outcomes=dict(Counter(r["outcome"] for r in data)),http_count=len(times),
                        http_s=sum(times),servers=ready,device_samples=devices,
                        completion_tokens=sum(r["completion_tokens"] or 0 for r in data))
    check([summary[g]["attempts"] for g in GROUPS[:3]]==[88,24,24],"core inputs")
    return records,summary


def pairing(left,right):
    def group(items):
        m=defaultdict(list)
        for r in items:
            if r["payload"]:
                m[r["stage"],r["kind"],r["image"],r["payload"]].append(r)
        return m
    p,q=group(left),group(right)
    common=sorted(p.keys()&q.keys())
    pairs=[]
    for k in common:
        if len(p[k])!=1 or len(q[k])!=1:
            continue
        a,b=p[k][0],q[k][0]
        if not (a["outcome"]==b["outcome"]=="ok" and a["http_s"] and b["http_s"]):
            continue
        pairs.append(dict(stage=k[0],kind=k[1],image=k[2],payload=k[3],pc=a["attempt"],kaggle=b["attempt"],
            pc_s=a["http_s"],kaggle_s=b["http_s"],same_text=a["answer"] is not None and a["answer"]==b["answer"],
            after_first=not a.get("first_on_server") and not b.get("first_on_server"),
            equal_tokens=all(a[x] is not None and a[x]==b[x] for x in ("completion_tokens","prompt_tokens"))))
    return pairs


def speed(pairs):
    result={}
    for group in ("Q","G","linksQ","linksG","Q+G","linksQ+linksG"):
        rows=[p for p in pairs if p["stage"] in group.split("+")]
        result[group]={}
        for tag,subset in (("matched",rows),("after_first",[p for p in rows if p["after_first"]]),
                           ("same_text",[p for p in rows if p["same_text"]]),
                           ("equal_tokens",[p for p in rows if p["equal_tokens"]])):
            a=sum(r["pc_s"] for r in subset)
            b=sum(r["kaggle_s"] for r in subset)
            result[group][tag]=dict(n=len(subset),pc_s=a,kaggle_s=b,ratio=b/a if a else None,
                median_ratio=median(p["kaggle_s"]/p["pc_s"] for p in subset) if subset else None)
    return result


def graphs(left,right,rows):
    def indexed(data):
        return {(r["kind"],r["image"]):r["graph"] for r in data if r["stage"]=="assemble"}
    pc,kg=indexed(left),indexed(right)
    check(len(pc)==len(kg)==len(rows)==288 and pc.keys()==kg.keys(),"graph pairing")
    values=[]
    for r in rows:
        key=(r["condition"],r["image"])
        a,b=pc[key],kg[key]
        check(a["edges"]==r["source"]["e"] and b["edges"]==r["kaggle"]["e"],"edge counts")
        values.append(dict(condition=key[0],image=key[1],pc_nodes=a["nodes"],kaggle_nodes=b["nodes"],
                           pc_edges=a["edges"],kaggle_edges=b["edges"],
                           same_node_labels=a["labels_sha256"]==b["labels_sha256"],
                           same_nodes=a["nodes_sha256"]==b["nodes_sha256"],
                           same_edge_ids=a["edges_sha256"]==b["edges_sha256"],
                           same_graph=a==b,same_scores=r["source"]==r["kaggle"],
                           pc_hit=r["source"]["hit"],kaggle_hit=r["kaggle"]["hit"],
                           pc_both=r["source"]["both"],kaggle_both=r["kaggle"]["both"]))
    totals={k:sum(r[k] for r in values) for k in values[0] if k not in ("image","condition")}
    for field in ("hit","both"):
        totals[field+"_gained"]=sum(r["kaggle_"+field] and not r["pc_"+field] for r in values)
        totals[field+"_lost"]=sum(r["pc_"+field] and not r["kaggle_"+field] for r in values)
    return totals,values


def review_rows(folder,cases):
    """Give reviewers condition/image keys even where hit is unchanged."""
    raw=(HERE.parent/"015/dataset/evaluation/dev40-annotations.jsonl").read_bytes()
    annotation={a["id"]:a for a in map(json.loads,raw.splitlines())}
    pc=read(HERE.parent/"015/measurements/dev8-v1.json")
    kg=json.loads(gzip.decompress((folder/"scores.json.gz").read_bytes()))
    check(sha(raw)==pc["annotation_sha256"]==kg["annotation_sha256"],"review annotations")
    def by_key(report):
        return {(k,r["id"]):r for k,group in report["selected"]["rows"].items() for r in group}
    original,rerun=by_key(pc),by_key(kg)
    keys={(r["condition"],r["image"]) for r in cases}
    check(len(keys)==len(cases)==288 and keys==original.keys()==rerun.keys(),"review keys")
    buf=io.StringIO()
    out=csv.writer(buf,delimiter="\t",lineterminator="\n")
    measures=("hit","both","endpoints","direction","reverse","e","normal_empty","state")
    extra=("pc_nodes","kaggle_nodes","same_node_labels","same_nodes","same_edge_ids","same_graph","same_scores")
    out.writerow(["image","condition","subject","predicate","object","hit_change",
                  *(side+"_"+k for k in measures for side in ("pc","kaggle")),*extra])
    for r in sorted(cases,key=lambda r:(r["image"],r["condition"])):
        key=(r["condition"],r["image"])
        a,b=original[key],rerun[key]
        gt=annotation[r["image"]]
        check(all(r[side+"_"+k]==s[k] for side,s in (("pc",a),("kaggle",b)) for k in ("hit","both")),
              "review score mismatch")
        out.writerow([r["image"],r["condition"],gt["subject"]["label"],gt["predicate"],
                      gt["object"]["label"],int(b["hit"])-int(a["hit"]),
                      *(s[k] for k in measures for s in (a,b)),*(r[k] for k in extra)])
    return buf.getvalue().encode("utf8")


def compare(archives,folder,archive):
    check(verify(folder)=="verified","Kaggle trial not verified")
    expected=read(folder/"result.json")["outputs"]["archive"]
    check(archive.stat().st_size==expected["size"] and file_hash(archive)==expected["sha256"],"GPU archive")
    with ExitStack() as stack:
        ref=reference(archives,stack)
        left,pc=entries(ref,"dev8-v1")
        z=stack.enter_context(ZipFile(archive))
        check(len(z.namelist())==len(set(z.namelist())),"duplicate GPU archive members")
        right,kg=entries(z.read,folder.name)
        samples={key:[json.loads(x) for x in getter("gpu.jsonl").splitlines()]
                 for key,getter in (("pc",ref),("kaggle",z.read))}
    pairs=pairing(left,right)
    scores=json.loads(gzip.decompress((folder/"pairs.json.gz").read_bytes()))
    totals,comparisons=graphs(left,right,scores)
    return (dict(pc=pc,kaggle=kg,matched=speed(pairs),graphs=totals),
            dict(pc=left,kaggle=right,pairs=pairs,graphs=comparisons,samples=samples))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives",type=Path,required=True)
    parser.add_argument("--run",required=True)
    parser.add_argument("--gpu-archive",type=Path,required=True)
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    folder=HERE/"records"/args.run
    report,rows=compare(args.archives,folder,args.gpu_archive)
    tsv=review_rows(folder,rows["graphs"])
    path=folder/"graphs.tsv"
    if args.write and not path.exists():
        with path.open("xb") as f:
            f.write(tsv)
    check(path.read_bytes()==tsv,"graph review table")
    for name,obj in (("timing.json",report),("calls.json.gz",rows)):
        path=folder/name
        data=(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        if args.write and not path.exists():
            with path.open("xb") as f:
                f.write(gzip.compress(data,mtime=0) if name.endswith(".gz") else data)
        actual=path.read_bytes()
        check((gzip.decompress(actual) if name.endswith(".gz") else actual)==data,name)
    print(json.dumps(report["matched"],indent=2))


if __name__=="__main__":
    main()

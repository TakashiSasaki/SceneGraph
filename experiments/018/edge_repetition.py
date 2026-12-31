"""Inspect complete directed triples preceding a truncated graph. No completion or repair."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import io
import json
import re

from capture import HERE, require, sha, read
from direct import EGO, GAP, pack, repeat


def triples(text):
    """Read only a top-level edges array, ignoring the final unfinished object."""
    read = json.JSONDecoder().raw_decode
    edges = []
    def space(i):
        while i < len(text) and text[i].isspace():
            i += 1
        return i
    i = space(0)
    if text[i:i+1] != "{":
        return [], "unread"
    try:
        while True:
            key, i = read(text, space(i+1))
            i = space(i)
            if text[i:i+1] != ":":
                return [], "unread"
            i = space(i+1)
            if key == "edges":
                break
            _, i = read(text, i)
            i = space(i)
            if text[i:i+1] != ",":
                return [], "unread"
    except json.JSONDecodeError:
        return [], "unread"
    if text[i:i+1] != "[":
        return [], "unread"
    i = space(i+1)
    while text[i:i+1] != "]":
        try:
            edge, i = read(text, i)
        except json.JSONDecodeError:
            return edges, "open"
        if not isinstance(edge, dict) or set(edge) != {"subject_id", "predicate", "object_id"} or not all(
                isinstance(v,str) for v in edge.values()):
            return edges, "invalid"
        edges.append((edge["subject_id"],edge["predicate"],edge["object_id"]))
        i = space(i)
        if text[i:i+1] != ",":
            break
        i = space(i+1)
    return edges, "closed" if text[i:i+1] == "]" else "open"


def cycles(edges):
    """Longest suffix of full cycles (at least four cycles), shortest period on ties."""
    best = (0, 0, 0)
    for p in range(1, len(edges)//4+1):
        periods = 1
        while p*(periods+1) <= len(edges) and edges[-p*(periods+1):-p*periods] == edges[-p:]:
            periods += 1
        if periods>=4 and p*periods>best[0]:
            best = p*periods, p, periods
    return best


def responses(source=EGO):
    for path in sorted(source.dest.glob("[QG]-*.jsonl.gz")):
        with gzip.open(path,"rb") as f:
            for row in map(json.loads, f):
                if row["task"]["task_id"].startswith("R1-"):
                    final=row["trials"][-1]
                    yield path,final["end"],final["artifacts"]
    for path in sorted((source.dest/"refinement").glob("verify?-*.jsonl.gz")):
        with gzip.open(path,"rb") as f:
            next(f)
            for row in map(json.loads,f):
                if row["events"]:
                    yield path,row["events"]["end"],row["artifacts"]


def stop(usage, finish, requested, context):
    if finish!="length":
        return "-"
    generated=usage.get("completion_tokens")
    prompt=usage.get("prompt_tokens")
    output=generated is not None and generated==requested
    window=prompt is not None and generated is not None and context is not None and prompt+generated==context
    if output and window:return "both_limits"
    if output:return "max_tokens"
    if window:return "context_limit"
    return "other_length"


def records(source=EGO):
    seen,contexts=set(),{}
    for path, trial, files in responses(source):
        key=trial["task_id"]
        require(key not in seen,"duplicate response")
        seen.add(key)
        for item in files:
            require(sha(item["text"].encode())==item["metadata"]["sha256"],"response hash")
        data={a["metadata"]["kind"]:a["text"] for a in files}
        request=json.loads(data["request"])
        if request.get("no_candidates"):
            continue
        arm,unit=key.split("/")
        raw=json.loads(data["raw"]) if "raw" in data else {}
        choice=(raw.get("choices") or [{}])[0]
        text=choice.get("message",{}).get("content") or ""
        usage=raw.get("usage",{})
        server=(json.loads(data["response"])["result"] or {}).get("server")
        if server and server not in contexts:
            require(re.fullmatch("[QG]-[0-9a-f]{12}",server),"invalid server")
            info=read(source.dest/f"server-{server}.json")
            require(info["server"]==server and info["context"]==8192 and info["slots"]==1,"changed context")
            contexts[server]=info["context"]
        context=contexts.get(server)
        requested=request["settings"]["max_tokens"]
        reason=stop(usage,choice.get("finish_reason"),requested,context)
        edges,state=triples(text)
        n,p,k=cycles(edges)
        model_in={s:request[s] for s in ("model","image_sha256","prompt","settings","schema")}
        yield dict(arm=arm,unit=unit,outcome=trial["outcome"],finish=choice.get("finish_reason") or "-",
                   prompt=usage.get("prompt_tokens","-"),generated=usage.get("completion_tokens","-"),
                   max_tokens=requested,context=context or "-",limit_reason=reason,server=server or "-",
                   seconds=round(trial["duration_s"],4),old_period_chars=repeat(text),edge_array=state,
                   edges=len(edges),distinct=len(set(edges)),repeated_edges=n,period_edges=p,cycles=k,
                   self_in_cycle=sum(s==o for s,_,o in edges[-p:]) if p else 0,
                   flagged=int(n>=16),input_sha256=sha(pack(model_in)),content_sha256=sha(text.encode()),
                   source=path.relative_to(HERE).as_posix(),attempt=trial["attempt_id"])


def output(filename, rows, write, columns=None):
    buf=io.StringIO()
    writer=csv.DictWriter(buf,fieldnames=columns if columns is not None else rows[0],
                          delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    data=buf.getvalue().encode()
    path=HERE/"paired"/filename
    if write:
        path.write_bytes(data)
    require(path.read_bytes()==data,"stale "+filename)


def table(write=False,source=EGO):
    totals=defaultdict(Counter)
    selected=[]
    for r in records(source):
        c=totals[r["arm"],r["outcome"]]
        c["calls"]+=1
        for name in ("max_tokens","context_limit","both_limits","other_length"):
            c[name]+=int(r["limit_reason"]==name)
        old=int(r["old_period_chars"]>0)
        flag=r["flagged"]
        c["old"]+=old
        c["flagged"]+=flag
        c["both"]+=old*flag
        c["open_flagged"]+=int(r["edge_array"]=="open")*flag
        c["self_only_flagged"]+=int(r["self_in_cycle"]==r["period_edges"])*flag
        if r["outcome"]=="truncated" or old or flag:
            selected.append(r)
    rows=[dict(arm=a,outcome=o,**c) for (a,o),c in sorted(totals.items())]
    stem = "edge-repetition" if source.number==477 else "box-gap-edge-repetition"
    output(stem+".tsv",sorted(selected,key=lambda r:(r["arm"],r["unit"])),write)
    output(stem+"-counts.tsv",rows,write)
    print(source.number,"graph requests",sum(r["calls"] for r in rows),"review rows",len(selected))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--write",action="store_true")
    cli.add_argument("--number",type=int,choices=(477,482),default=477)
    args=cli.parse_args()
    table(args.write, {477:EGO,482:GAP}[args.number])

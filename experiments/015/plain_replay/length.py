"""Read complete and cut-off source texts and extractions without turning them into graph inputs."""
import argparse
from collections import Counter, defaultdict
from statistics import median
from replay import HERE, RUN, LOCK, core, check, read, packed, sha, digest


def section(t, m):
    key = t["task_id"].split("/")
    if key[:2] == ["solo",m] and (key[3] in ("X09","X11") or key[3:5] == ["X08","evidence"]):
        return key[3],key[4],"extra"
    if key[:2] in ([m,"description"],[m,"joint"]):
        return "X11",("desc" if key[1]=="description" else "joint")+"4096","core"
    if t.get("outcome")=="truncated" and key[:2]==["solo",m]:
        return key[3],key[4],"extra"
    return None


def repeats(text):
    words = text.split()
    freq = Counter(tuple(words[i:i+8]) for i in range(len(words)-7))
    return dict(words=len(words), repeated=sum(freq.values())-len(freq), max_occurrences=max(freq.values(),default=0))


def collect(m):
    check(any(x.get("stage")=="solo"+m and x["event"]=="end" for x in core.prefix(RUN/"checks.jsonl")),
          "unfinished single-model work")
    fp = read(RUN/"manifest.json")["config_sha256"]
    check(sha(RUN/"manifest.json")==read(LOCK)["manifest"],"wrong parent")
    tasks = {x["task_id"]:x for x in core.prefix(RUN/"tasks.jsonl")}
    selected = {k:section(t,m) for k,t in tasks.items() if section(t,m)}
    wanted = {tasks[k].get("selected_attempt_id") for k in selected}
    art = {x["artifact_id"]:x for x in core.prefix(RUN/"artifacts.jsonl") if x["attempt_id"] in wanted}
    for k,group in sorted(selected.items()):
        t = tasks[k]
        family, variant, origin = group
        row = dict(task=k, image=t["unit_id"], family=family, variant=variant, origin=origin,
                   stage=t["stage"], status=t.get("outcome",t["state"]), reused=t["state"]=="reused")
        if t["state"]=="upstream_failed":
            yield row
            continue
        check(t["state"] in ("finished","reused") and t["config_sha256"]==fp, "open request")
        aid = t["selected_attempt_id"]
        folder = RUN/"raw"/aid[:2]/aid
        files = set()
        for key in t["output_artifact_ids"]:
            a = art[key]
            path = RUN/a["path"]
            check(path.parent==folder and a["attempt_id"]==aid and a["task_id"]==t.get("reused_from",k), "invalid origin")
            if path.name in ("input.json","response.bin","output.json"):
                check(a["sha256"]==sha(path),"hash change")
                files.add(path.name)
        spec = read(folder/"input.json")
        out = read(folder/"output.json")
        check({"input.json","output.json"} <= files and out["outcome"]==row["status"] and
              t["request_sha256"]==out["request_sha256"]==digest([fp,spec]) and spec["model"]==m,
              "wrong attempt")
        data = out.get("result") or {}
        if "text" in data:
            check("response.bin" in files and data["response_sha256"]==sha(folder/"response.bin") and
                  read(folder/"response.bin")["choices"][0]["message"]["content"]==data["text"], "changed raw response")
        yield dict(row, attempt=aid, settings=spec["settings"], seconds=out["duration_s"],
                   finish=data.get("finish_reason"), tokens=(data.get("usage") or {}).get("completion_tokens"),
                   text_sha256=digest((data.get("text") or "").encode()), **repeats(data.get("text") or ""))


def report(m, save):
    rows = list(collect(m))
    groups = defaultdict(list)
    for row in rows:
        groups["/".join((row["family"],row["variant"],row["stage"]))].append(row)
    details = b"".join(packed(r)+b"\n" for r in rows)
    summary = "condition\tn\tok\ttruncated\tother\tmedian_tokens\tcut_at_limit\tcut_with_repeated_8grams\tmax_8gram_frequency_on_cut\treused\n"
    for key,xs in sorted(groups.items()):
        valid = sum(x["status"]=="ok" for x in xs)
        cut = [x for x in xs if x["status"]=="truncated"]
        tokens = [x["tokens"] for x in xs if x.get("tokens") is not None]
        summary += "\t".join(map(str,[key,len(xs),valid,len(cut),len(xs)-valid-len(cut),
            median(tokens) if tokens else "-",sum(x["tokens"]==x["settings"]["max_tokens"] for x in cut),
            sum(x["repeated"]>0 for x in cut),max((x["max_occurrences"] for x in cut),default=0),
            sum(x["reused"] for x in xs)]))+"\n"
    for n, content in [("length.jsonl",details),("length.tsv",summary.encode())]:
        file = HERE/m/n
        if save and not file.exists():
            file.parent.mkdir(exist_ok=True)
            with file.open("xb") as f:
                f.write(content)
        check(file.read_bytes() == content, "different "+n)
    bad = [x for x in rows if x["status"]=="truncated" and x["origin"]=="extra"]
    print(m, len(rows),digest(details), Counter(x["stage"] for x in bad),
          len(bad),sum(x["repeated"]>0 for x in bad), Counter(x["finish"] for x in bad))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", choices=["Q","G"])
    p.add_argument("--save", action="store_true")
    args = p.parse_args()
    report(args.model,args.save)

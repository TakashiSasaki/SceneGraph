"""Identify run registrations, older snapshots, and published ledgers without a standard summary."""
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
import re
from zipfile import ZipFile


def check(ok, message):
    if not ok:
        raise ValueError(message)


def retain(target, package, members):
    for path, digest, size in members:
        if path.endswith(("/manifest.json","/config.json","/complete.json","/seal.json",
                          "/tasks.jsonl","/attempts.jsonl")):
            if path in target:
                check(target[path][:2] == (digest,size), "conflicting evidence " + path)
                target[path][2].append(package)
            else:
                target[path] = (digest,size,[package])


def payload(directory, kept, path):
    digest,size,packs = kept[path]
    with ZipFile(directory / (packs[0] + ".zip")) as z:
        data = z.read("sha256/" + digest)
    check(len(data)==size and hashlib.sha256(data).hexdigest()==digest, "changed " + path)
    return data


def journal(data, attempts):
    events = [json.loads(x) for x in data.splitlines()]
    check(events and [x["event_seq"] for x in events]==list(range(1,len(events)+1)), "event gap")
    tasks = {x["task_id"]:x for x in events}
    states = Counter(x["state"] for x in tasks.values())
    log = [json.loads(x) for x in attempts.splitlines()] if attempts is not None else []
    end = {x["attempt_id"]:x for x in log if x["event"]=="end"}
    start = {x["attempt_id"]:x for x in log if x["event"]=="start"}
    check(end.keys() <= start.keys() and len(log)==len(end)+len(start), "inconsistent attempts")
    outcomes = Counter()
    for key, t in tasks.items():
        if t["state"]=="finished":
            if attempts is not None:
                a = end[t["selected_attempt_id"]]
                check(a["task_id"]==key and a["outcome"]==t["outcome"],"attempt mismatch")
            outcomes[t["outcome"]] += 1
    check(len(tasks)==sum(states.values()), "task counts")
    return dict(tasks=len(tasks), finished=states["finished"], reused=states["reused"],
                upstream_failed=states["upstream_failed"],
                open=sum(v for k,v in states.items() if k not in ("finished","reused","upstream_failed")),
                ok=outcomes["ok"], failed=outcomes["failed"], attempts=len(start),
                unclosed=len(start)-len(end), utc=events[-1]["utc"])


def details(directory, kept, summaries):
    roots = {r["path"].rsplit("/",1)[0] for r in summaries}
    configs = {p.rsplit("/",1)[0]:p for p in kept if p.endswith("/manifest.json")}
    for folder in roots - set(configs):
        config = folder+"/config.json"
        check(config in kept, "missing registration "+folder)
        configs[folder] = config
    anchors, extra = [], []
    for folder,p in sorted(configs.items()):
        digest,_,sources = kept[p]
        anchors.append(dict(root=folder, registration=p, sha256=digest, packages=" ".join(sorted(sources))))
    common = "tasks finished reused upstream_failed open ok failed attempts unclosed utc".split()
    for path in sorted(kept):
        root, name = path.rsplit("/",1)
        if name == "tasks.jsonl" and root not in roots:
            check(root in configs,"journal without registration")
            if root+"/attempts.jsonl" in kept:
                info = journal(payload(directory,kept,path), payload(directory,kept,root+"/attempts.jsonl"))
                kind = "events"
            else:
                check(kept[path][2]==["first-retry-source"],"missing attempts "+path)
                info = journal(payload(directory,kept,path),None)
                info.update(attempts="-", unclosed="-")
                kind = "excerpt"
            measure, n = "タスク", info["tasks"]
        elif name in ("complete.json","seal.json"):
            data = json.loads(payload(directory,kept,path))
            info = dict.fromkeys(common,"-")
            kind = "seal"
            # Units on these receipts differ. Never add rankings to frames.
            measure, n = "記録","-"
            for k,v in (("rankings","順位列"),("total","画像"),("n","件")):
                if type(data.get(k)) is int:
                    measure,n = v,data[k]
                    break
            if "clips" in data and "manifest" in data:
                check(kept[configs[root]][0]==data["manifest"],"video index manifest")
                for c in data["clips"]:
                    clip = root+"/"+c["clip_id"]+"/complete.json"
                    check(kept[clip][0]==c["sha256"],"changed video index clip")
                check(sum(c["count"] for c in data["clips"])==n,"video index total")
            if "/video-index-v1/" in root and "parts" in data:
                # These per-clip receipts are covered by the root index.
                continue
        else:
            continue
        digest,_,sources = kept[path]
        extra.append(dict(root=root, path=path, kind=kind, sha256=digest,
                          package=sorted(sources)[0], measure=measure, n=n, **info))
    return anchors, extra


def merge_copies(rows, registrations, originals, assets):
    """One result per identical manifest and summary, regardless of extraction path."""
    registered = {x["root"]:x["sha256"] for x in registrations}
    local = {x["root"]:x["sha256"] for x in originals}
    groups = defaultdict(list)
    for row in rows:
        root = row["path"].rsplit("/",1)[0]
        token = (registered if row["source"] in assets else local)[root]
        # Two absent summaries never constitute evidence of identical results.
        key = (token,row["sha256"]) if row["sha256"]!="-" else ("missing",root)
        groups[key].append(row)
    for copies in groups.values():
        first = copies[0]
        for row in copies[1:]:
            check(row["path"].split("/")[-2:] == first["path"].split("/")[-2:]
                  and all(row[k]==first[k] for k in first if k not in ("path","source","study")),
                  "conflicting duplicate summary")
        ordered = sorted(copies, key=lambda r:(r["source"] not in assets,
                                               assets.get(r["source"],{}).get("bytes",0),
                                               r["source"],r["path"]))
        packages = list(dict.fromkeys(r["source"] for r in ordered if r["source"] in assets))
        links = list(dict.fromkeys(r["study"] for r in ordered))
        yield dict(ordered[0],summary_packages=" ".join(packages) or "-",linked_studies=" ".join(links))


def attach(runs, anchors, alternate, originals, packages):
    refs = {r["root"]:r for r in anchors}
    local = {r["root"]:r for r in originals}
    notes = {r["root"]:r for r in alternate}
    check(len(refs)==len(anchors) and len(notes)==len(alternate) and len(local)==len(originals),
          "duplicate run metadata")
    for r in anchors:
        check(set(r["packages"].split()) <= packages, "archive with unknown registration")
    check(all(x["package"] in packages for x in notes.values()), "unknown supplemental archive")
    by_identity = defaultdict(list)
    for r in runs:
        root = r["path"].rsplit("/",1)[0]
        if r["source"] in ("local","no-summary"):
            token = local[root]["sha256"]
        else:
            token = refs[root]["sha256"]
        check(re.fullmatch(r"[a-f0-9]{64}",token), "registration hash "+root)
        same = root in refs and token==refs[root]["sha256"]
        r.update(registration_sha256=token, registration_packages=refs[root]["packages"] if same else "-",
                 archive=r["source"] if r["source"] in packages else "-", record_type="summary",
                 evidence_path=r["path"], evidence_sha256=r["sha256"], extra_n="-", extra_unit="-")
        if r["source"]=="no-summary":
            if same and root in notes:
                row = notes[root]
                r.update(archive=row["package"], record_type=row["kind"], evidence_path=row["path"],
                         evidence_sha256=row["sha256"], extra_n=row["n"], extra_unit=row["measure"])
            else:
                r.update(record_type="registration", evidence_path=root+"/manifest.json", evidence_sha256=token)
        by_identity[token].append(r)
    for history in by_identity.values():
        check(len({x["path"].split("/")[-2] for x in history})==1,"unrelated registrations")
        if len(history)>1:
            check(all(x["utc"]!="-" for x in history),"undated snapshots")
            history.sort(key=lambda x:datetime.fromisoformat(x["utc"]))
            check(len({x["utc"] for x in history})==len(history), "ambiguous time")
        latest = history[-1]
        public = next((x for x in reversed(history) if x["archive"]!="-"),None)
        for i, row in enumerate(history,1):
            row.update(version=i, versions=len(history), latest=int(row is latest),
                       newest_source=latest["source"], newest_path=latest["path"],
                       newest_archive=public["archive"] if public is not None else "-")

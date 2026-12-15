"""Read-only task coverage audit. No Journal constructor, model runtime or output in any run."""
from collections import Counter,defaultdict
import argparse
import csv
import io
import json
from pathlib import Path
import re

import ledger as L
from ledger import HERE,EXP,ROOT,SOLO,read,digest,sha

RESULTS={"finished","reused"}
DIAG=("blank","gold","legacy")


def require(test,msg):
    if not test:
        raise ValueError(msg)


def taken(path):
    if not path.is_file():
        return
    with path.open("rb") as f:
        length=path.stat().st_size
        while f.tell()<length:
            line=f.readline(length-f.tell())
            if not line.endswith(b"\n"):
                break
            yield json.loads(line)


def validate_plan():
    payload=L.files()
    for k,v in payload.items():
        require((HERE/k).read_bytes()==v,"Definition or protocol changed: "+k)
    rows=list(csv.DictReader(io.StringIO(payload["requirements.tsv"].decode()),delimiter="\t"))
    ids=defaultdict(list)
    for row in csv.DictReader(io.StringIO(payload["populations.tsv"].decode()),delimiter="\t"):
        ids[row["scope"]].append(row["image_id"])
    return rows,ids


class Trial:
    def __init__(self,path):
        self.path=path.resolve()
        info=read(path/"manifest.json")
        self.cfg=info["config"]
        self.fp=info["config_sha256"]
        require(info["run_id"]==path.name and self.fp==digest(self.cfg),"Corrupt manifest "+path.name)
        self.seq=0
        self.tasks={}
        for t in taken(path/"tasks.jsonl"):
            self.seq+=1
            require(t["event_seq"]==self.seq and t["config_sha256"]==self.fp and
                    t["run_id"]==path.name,"Incorrect event sequence or recipe "+path.name)
            self.tasks[t["task_id"]]=t
        self.begin={}
        self.ends={}
        self.first={}
        self.art={}
        for a in taken(path/"attempts.jsonl"):
            require(a["run_id"]==path.name,"Mixed attempt journal")
            require(a["event"] in ("start","end"),"Unexpected attempt event")
            store=self.begin if a["event"]=="start" else self.ends
            require(a["attempt_id"] not in store,"Duplicate attempt event")
            store[a["attempt_id"]]=a
            if a["event"]=="start":
                if a["attempt_no"]==1:
                    require(a["retry_of"] is None and a["task_id"] not in self.first,"Duplicate first trial")
                    self.first[a["task_id"]]=a["attempt_id"]
                else:
                    prior=self.ends[a["retry_of"]]
                    require(prior["task_id"]==a["task_id"] and prior["request_sha256"]==a["request_sha256"]
                            and prior["attempt_no"]+1==a["attempt_no"] and prior["retryable"],"Invalid retry")
        for a in taken(path/"artifacts.jsonl"):
            require(a["run_id"]==path.name and a["artifact_id"] not in self.art,"Mixed artifact journal")
            self.art[a["artifact_id"]]=a
        self.blobs=set()
        self.counts=Counter()
        self.values={}
        self.control=None
        self.parents={}
        self.models={}
        self.ids={r["id"] for r in self.cfg.get("sources",[])}
        self.drift=[n for n,s in self.cfg.get("code",{}).items() if not (EXP/n).exists() or sha(EXP/n)!=s]
        for row in self.cfg.get("sources",[]):
            if self.cfg.get("kind")=="blank":
                for ext in ("png","jpg"):
                    self.check_file(self.path,row[ext])
            else:
                self.check_file(ROOT,row)
        if self.cfg.get("kind")=="blank" and (path/"report.json").is_file():
            report=read(path/"report.json")
            require(report["config_sha256"]==self.fp and report["run_id"]==path.name
                    and report["event_seq"]==self.seq,"Incompatible diagnostic report")
            self.control=report["selected"]
        for k,t in self.tasks.items():
            if t["state"] not in RESULTS:
                continue
            self.verify(k,t)
        for aid,end in self.ends.items():
            require(aid in self.begin and all(self.begin[aid][k]==end[k] for k in
                    ("task_id","attempt_no","request_sha256","parent_attempt_ids","retry_of")),
                    "Attempt start/end mismatch")
            if end["task_id"] in self.tasks and self.tasks[end["task_id"]]["state"] in RESULTS:
                for key in end["output_artifact_ids"]:
                    self.verify_artifact(key,aid)
        for code,tid in ((t["condition_id"],k) for k,t in self.tasks.items()
                         if t["stage"] in ("graph","majority") and k in self.values):
            expected=SOLO.get(code)
            if code.startswith("X"):
                expected=code.split("-")[1]
            if expected:
                models=self.lineage(tid)
                require(not (models-{expected}),"Other model in solo dependency "+tid+" "+str(models))
                require(models or self.values[tid].get("failed") or self.values[tid].get("unknown_nodes"),
                        "No model evidence for solo graph "+tid)
                for n in self.values[tid].get("nodes",[]) or []:
                    origin=n.get("origin","")
                    require(not origin or origin in ("O"+expected,"J"+expected,code) or
                            origin.startswith("X") and origin.split("-")[1]==expected,
                            "Other model in solo candidates "+tid)
                self.counts["solo_checked"]+=1
        self.report=self.report_data()

    @staticmethod
    def check_file(root,s):
        p=(root/s["path"]).resolve()
        require(p.is_relative_to(root.resolve()) and p.is_file() and
                ("size" not in s or p.stat().st_size==s["size"]) and sha(p)==s["sha256"],
                "Changed source "+str(s["path"]))

    def verify_artifact(self,key,aid):
        a=self.art[key]
        require(a["attempt_id"]==aid and key==digest([aid,a["path"]]),"Crossed attempt/artifact")
        if key not in self.blobs:
            self.check_file(self.path,a)
            self.blobs.add(key)
            self.counts["files"]+=1
            self.counts["bytes"]+=a["size"]
            if a["path"].endswith(("raw.npz","response.bin")):
                self.counts[Path(a["path"]).name]+=1
        return self.path/a["path"]

    def verify(self,k,t):
        aid=t["selected_attempt_id"]
        start,end=self.begin[aid],self.ends[aid]
        producer=t.get("reused_from",k)
        require(start["task_id"]==end["task_id"]==producer and
                start["request_sha256"]==end["request_sha256"]==t["request_sha256"]
                and end["outcome"]==t["outcome"] and end["output_artifact_ids"]==t["output_artifact_ids"]
                and end["response_artifact_id"]==t["response_artifact_id"],"Attempt mismatch "+k)
        if t["state"]=="reused":
            require(self.tasks[producer]["state"]=="finished" and self.tasks[producer]["cacheable"]
                    and self.tasks[producer]["selected_attempt_id"]==aid,"Invalid reuse "+k)
        parents=self.tasks[producer]["parent_task_ids"]
        require(start["parent_attempt_ids"]==[self.tasks[p]["selected_attempt_id"] for p in parents],
                "Missing parent evidence "+k)
        if k.startswith("solo/") and "/X12/" in k:
            require(t["state"]!="reused" and not t.get("cacheable"),"Cached repeated trial "+k)
        files={}
        for key in t["output_artifact_ids"]:
            require(self.art[key]["task_id"]==producer,"Artifact producer changed "+k)
            p=self.verify_artifact(key,aid)
            files[p.name]=p
        req=read(files["input.json"])
        ans=read(files["output.json"])
        require(self.art[t["response_artifact_id"]]["path"]==files["output.json"].relative_to(self.path).as_posix(),
                "Wrong response file "+k)
        require(digest([self.fp,req])==t["request_sha256"]==ans["request_sha256"] and
                ans["outcome"]==t["outcome"],"Request fingerprint changed: "+k)
        payload=ans.get("result") or {}
        if t["outcome"]=="ok":
            if t["stage"]=="dino_query":
                require("raw.npz" in files and payload["raw_sha256"]==sha(files["raw.npz"])
                        and payload["image_sha256"]==req["image_sha256"],"DINO raw missing "+k)
            elif req.get("model") in ("Q","G"):
                require("response.bin" in files and payload["response_sha256"]==sha(files["response.bin"]),
                        "VLM raw missing "+k)
        if t["stage"]=="dino_postprocess" and t["outcome"]=="ok":
            refs=[self.tasks[p].get("response_artifact_id") for p in parents]
            require(req["responses"]==refs and req["tasks"]==parents,"DINO input chain mismatch "+k)
            ident=t["unit_id"]
            base=f"D00/{ident}"
            family=t["condition_id"]
            if family=="D00":
                require(parents==[f"{base}/{j}" for j in range(10)],"Incomplete D00 "+k)
            else:
                expected=dict(D01=3,D02=15,D03=1,D04=1,D05=1,D06=1,D07=41,
                              D08=1+min(4,len(self.values[base]["nodes"])))
                if family in expected:
                    require(len(set(parents))==expected[family] and base in parents,
                            "Missing detector controls "+k)
        own=req.get("model")
        if own or t["stage"]=="dino_query":
            self.models[k]="D" if t["stage"]=="dino_query" else own
        deps=list(t.get("parent_task_ids",[]))
        if t["state"]=="reused":
            deps.append(producer)
        for entry in req.get("dependencies",[]):
            if isinstance(entry,dict):
                before=self.tasks[entry["task_id"]]
                require(entry.get("response_artifact_id",entry.get("response"))==
                        before.get("response_artifact_id"),"Mixed dependency "+k)
                deps.append(before["task_id"])
        self.parents[k]=list(dict.fromkeys(deps))
        if t["stage"] in ("graph","consensus","majority","dino_postprocess","objects","joint") or (
                self.cfg.get("kind")=="gold" and t["stage"] in ("F","P")):
            self.values[k]=payload

    def lineage(self,key,seen=None):
        seen=seen or set()
        if key in seen:
            return set()
        seen.add(key)
        ids={self.models[key]} if key in self.models else set()
        for parent in self.parents.get(key,[]):
            ids.update(self.lineage(parent,seen))
        return ids

    def report_data(self):
        states=Counter(t["state"] for t in self.tasks.values())
        outcomes=Counter(t["outcome"] for t in self.tasks.values() if "outcome" in t)
        return dict(run=self.path.relative_to(EXP).as_posix() if self.path.is_relative_to(EXP) else self.path.name,
                    fingerprint=self.fp,events=self.seq,tasks=len(self.tasks),states=dict(states),
                    outcomes=dict(outcomes),selected_attempts=len({t["selected_attempt_id"] for t in self.tasks.values()
                                                                 if "selected_attempt_id" in t}),
                    attempts=len(self.begin),finished_attempts=len(self.ends),
                    retries=sum(a["attempt_no"]>1 for a in self.begin.values()),
                    first_outcomes=dict(Counter(self.ends.get(a,{}).get("outcome","running")
                                                 for a in self.first.values())),
                    attempted_outcomes=dict(Counter(a["outcome"] for a in self.ends.values())),
                    files=dict(self.counts),recipe_drift=self.drift)

    def state(self,r,i):
        key=r["task"].format(id=i)
        if r.get("kind")=="report":
            deps=[key.replace("*",str(j)) for j in range(10)] if "*" in key else [key]
            if not all(self.tasks.get(d,{}).get("outcome")=="ok" for d in deps):
                return "upstream_failed" if any(d in self.tasks for d in deps) else "not_planned"
            if not self.control:
                return "not_planned"
            if "*" in key:
                rows=self.control["conditions"][r["condition"]]["rows"]
                value,=[a for a in rows if a["id"]==i]
                return "partial" if value["state"]!="ok" else "empty" if value["normal_empty"] else "ok"
            prompt=self.tasks[key]["meta"]["query"]
            value,=[a for a in self.control["replay_002"] if a["prompt"]==prompt
                    and a["threshold"]==float(r["field"])]
            return "partial" if value["state"]!="ok" else "empty" if not value["count"] else "ok"
        t=self.tasks.get(key)
        if not t:
            return "not_planned"
        require(t["unit_id"]==i,"Wrong unit "+key)
        if t["state"] not in RESULTS:
            return t["state"]
        if t["outcome"]!="ok":
            return "failure"
        obj=self.values.get(key,{})
        if self.cfg.get("kind")=="gold":
            obj=obj.get("data",obj)
        if obj.get("failed") or obj.get("unknown_nodes") or obj.get("counts",{}).get("missing"):
            return "partial"
        if r["family"]=="V03":
            pairs=obj["pairs"]
            raw=[a for a in t["parent_task_ids"] if a.startswith("V03/")]
            require(len(raw)==10*len(pairs),"V03 pair count mismatch "+key)
            if not pairs:
                return "empty"
            # Verify all two directions x five texts; a noun-only query has 'and' in both directions.
            for n in range(len(pairs)):
                for d in (0,1):
                    for pred in ("holding","wearing","riding","on","and"):
                        sub=f"V03/{i}/{n}-{d}-{pred}"
                        require(sub in raw and self.tasks[sub].get("outcome")=="ok",
                                "V03 missing directional control "+sub)
            return "ok"
        if r["field"]:
            for part in r["field"].split("."):
                require(isinstance(obj,dict) and part in obj,"Missing secondary output "+key+" "+part)
                obj=obj[part]
                if isinstance(obj,dict) and (obj.get("failed") or obj.get("counts",{}).get("missing")):
                    return "partial"
            if r["family"]=="D08" and not obj:
                return "empty"
        if isinstance(obj,dict) and obj.get("status")=="invalid":
            return "partial"
        if isinstance(obj,dict) and ("edges" in obj and not obj["edges"] or
                                     "nodes" in obj and not obj["nodes"]):
            return "empty"
        if isinstance(obj,list) and not obj:
            return "empty"
        return "ok"


def negative(row,ids):
    part="dev" if row["phase"]=="dev40" else "test"
    root=EXP/"dataset/evaluation"
    kind=row["task"]
    klass=kind=="absent-class"
    candidates=list(taken(root/f"{part}-negative-candidates.jsonl"))
    lookup={"reverse":"reverse","other-instance":"alternate_object","other-predicate":"predicate"}
    vals=[r for r in candidates if r["kind"]==lookup.get(kind)]
    require(len({r["image_id"] for r in vals})==len(vals),"Duplicate negative candidate")
    reviews=root/f"{part}-{'class' if klass else 'relation'}-review.csv"
    with reviews.open(encoding="utf-8-sig",newline="") as f:
        data=list(csv.DictReader(f))
    if klass:
        expected={(i,c) for i in ids for c in L.CLASS}
        review={(r["image_id"],r["class"]):r for r in data}
        require(len(review)==len(data) and set(review)==expected,"Class roster mismatch")
    else:
        missing=set()
        if kind=="other-instance":
            missing={r["id"] for r in taken(root/f"{part}-missing-alternates.jsonl") if r.get("reason")}
        have={r["image_id"] for r in vals}
        require(have|missing==set(ids) and not have&missing,"Missing candidate/explanation")
        expected={r["candidate_id"] for r in vals}
        review={r["candidate_id"]:r for r in data}
        require(len(review)==len(data) and expected<=set(review),"Missing candidate review")
    ready=sum(bool(review[k]["judgement"] and review[k]["reviewer"] and review[k]["date"]) for k in expected)
    return dict(recorded=len(expected),signed=ready,review_pending=len(expected)-ready,
                no_alternate=0 if klass else len(missing))

SAFE={"ok","empty"}
STATES=["ok","empty","partial","failure","upstream_failed","running","planned","not_planned",
        "not_started","conditional","not_selected","incomplete_timing","invalid_timing","not_applicable"]


def audit_timing(root,phase,ids,selection):
    """Only an isolated closed campaign can supply a comparable cost."""
    timing,proof={},{}
    manifest=root/"manifest.json"
    if not manifest.is_file():
        return timing,proof,selection
    m=read(manifest)
    cfg=m["config"]
    require(m["run_id"]==root.name and digest(cfg)==m["config_sha256"] and
            cfg["phase"]=={"time8":"dev8","time_test":"test"}[phase] and
            [s["id"] for s in cfg["sources"]]==ids,"Wrong timing campaign")
    chosen=[c["condition_id"] for c in cfg["conditions"]]
    require(len(set(chosen))==len(chosen),"Duplicate isolated conditions")
    if phase=="time_test":
        require(selection and sorted(chosen)==sorted(selection) and
                cfg["selection"]["selected"]==chosen,"Changed BUD3 selection")
    proof.update(run=root.name,finished=False,conditions=chosen,children={})
    measures={}
    if (root/"summary.json").is_file():
        summary=read(root/"summary.json")
        require(summary["finished"] and summary["config_sha256"]==m["config_sha256"] and
                all(summary["sha256"][n]==sha(root/n) for n in
                    ("all_times.json","comparison.json","timings.json")),"Changed timing tables")
        all_times=read(root/"all_times.json")
        measures={t["condition_id"]:t for t in all_times}
        require([t["condition_id"] for t in all_times]==chosen and
                [t for t in all_times if t["valid_for_comparison"]]==read(root/"timings.json"),
                "Timing selection mismatch")
        proof["finished"]=True
    for code in chosen:
        folder=root/"conditions"/(digest(root.name)[:12]+"-"+code)
        item=measures.get(code)
        if not (folder/"manifest.json").is_file():
            require(not measures,"Missing timing child")
            continue
        trial=Trial(folder)
        require(trial.cfg["condition"]["condition_id"]==code and trial.cfg["campaign"]==root.name
                and trial.cfg["campaign_sha256"]==m["config_sha256"] and trial.ids==set(ids)
                and not any(t.get("cacheable") or t["state"]=="reused" for t in trial.tasks.values()),
                "Unisolated timing child "+code)
        if item:
            require(item==read(folder/"measurement.json") and item["run_id"]==folder.name
                    and item["ids"]==ids and item["isolated"] and not item["uses_cache"]
                    and item["seconds"]>0 and all(item["includes_"+k] for k in ("startup","shutdown","save")),
                    "Timing value mismatch "+code)
        proof["children"][code]=trial.report
        timing[code]=(trial,item)
    if phase=="time8" and measures:
        selection=[]
        tables=read(root/"comparison.json")
        for model in "QG":
            ref=f"A-O{model}-P{model}"
            seconds={k:t["seconds"] for k,t in measures.items()
                     if t["model"]==model and t["valid_for_comparison"]}
            band=sorted(k for k,v in seconds.items() if k!=ref and ref in seconds and .8<=v/seconds[ref]<=1.2)
            require(tables[model]["within_20pct"]==band and tables[model]["seconds"]==seconds,
                    "Wrong timing band")
            if band:
                selection.extend([ref,*band])
        proof["eligible"]=selection
    return timing,proof,selection


def run_dir(p,name):
    require(re.fullmatch(r"[A-Za-z0-9_-]{1,60}",name),"Invalid run name")
    return EXP/("diagnostics/"+p if p in DIAG else "runs")/name


def measurements(trial):
    evidence=[]
    files=sorted((EXP/"measurements").glob(trial.path.name+"*.json"))
    if (trial.path/"report.json").is_file():
        files.append(trial.path/"report.json")
    for file in files:
        a=read(file)
        if a.get("run_id")!=trial.path.name or a.get("config_sha256")!=trial.fp:
            continue
        seq=a.get("event_seq",a.get("last_event"))
        evidence.append(dict(path=file.relative_to(EXP).as_posix(),sha256=sha(file),
                             event=seq,current_event=seq==trial.seq))
    return evidence


def datasets(scopes):
    data=EXP/"dataset"
    image_hashes={}
    groups={}
    for p,images,labels,n in (("dev40","dev40.jsonl","dev40-annotations.jsonl",10),
                              ("test","images.jsonl","annotations.jsonl",15)):
        roster=list(taken(data/images))
        require([r["id"] for r in roster]==scopes[p],"Image roster mismatch")
        for src in roster:
            image=(data/src["path"]).resolve()
            require(image.is_relative_to(ROOT) and sha(image)==src["sha256"] and
                    src["sha256"] not in image_hashes.values(),"Changed or duplicate image "+src["id"])
            image_hashes[src["id"]]=src["sha256"]
        targets=list(taken(data/"evaluation"/labels))
        require(sorted(t["id"] for t in targets)==sorted(scopes[p]),"Wrong positive roster")
        groups[p]=dict(Counter(t["group"] for t in targets))
        require(groups[p]=={g:n for g in ("object_on","holding","wearing","person_on")},
                "Changed class allocation")
        sample=scopes["sample8" if p=="dev40" else "sample20"]
        expected=2 if p=="dev40" else 5
        require(Counter(t["group"] for t in targets if t["id"] in sample)==
                {g:expected for g in groups[p]},"Wrong review subset")
    require(set(scopes["sample8"])==set(scopes["dev8"]),"Different dev8 scopes")
    screening=read(data/"evaluation/screening.json")
    legacy=read(L.LEGACY)
    ident=legacy["image_id"]
    require(ident not in image_hashes and legacy["image_sha256"] not in image_hashes.values()
            and sha(EXP.parent/"001/images/openimages"/(ident+".jpg"))==legacy["image_sha256"],
            "Unexpected legacy input")
    image_hashes[ident]=legacy["image_sha256"]
    return image_hashes,dict(checked_files=len(image_hashes),counts=groups,legacy=ident,
                             split=screening["split"],screening=screening["reviewer"])


def coverage(runs):
    rows,scopes=validate_plan()
    sources,dataset=datasets(scopes)
    trials={}
    timing={}
    selected=None
    details={}
    for p,name in runs.items():
        path=run_dir(p,name)
        if p.startswith("time"):
            continue
        if (path/"manifest.json").is_file():
            tr=trials[p]=Trial(path)
            require(tr.cfg.get("kind",tr.cfg.get("phase"))==p and tr.ids==set(scopes[p])
                    and len(tr.cfg["sources"])==len(scopes[p]),"Run registered for wrong phase "+p)
            if p!="blank":
                require(all(s["sha256"]==sources[s["id"]] for s in tr.cfg["sources"]),
                        "Unexpected image in "+p)
            if p not in DIAG:
                require(tr.cfg["conditions"]==list(L.catalog()),"Run uses another catalog "+p)
                require(all(not ({"subject","object","predicate","group","nodes"}&set(s))
                            for s in tr.cfg["sources"]),"Target annotation present in sources "+p)
            details[p]=dict(tr.report,measurements=measurements(tr))
        else:
            details[p]=dict(run=path.relative_to(EXP).as_posix(),state="no_manifest")
    for p in ("time8","time_test"):
        path=run_dir(p,runs[p])
        timing[p],entry,selected=audit_timing(path,p,scopes[p],selected)
        details[p]=entry or dict(run=path.relative_to(EXP).as_posix(),state="no_manifest")
    states={}
    units=[]
    human={}
    decisions={}
    for r in rows:
        k,p,c=r["key"],r["phase"],r["condition"]
        ids=scopes[r["population"]]
        if r["kind"]=="decision":
            decisions[k]=r["detail"]
            continue
        if r["kind"]=="judgment":
            human[k]=negative(r,ids)
            continue
        tr=trials.get(p)
        if p in timing:
            tr,item=timing[p].get(c,(None,None))
        states[k]={}
        for i in ids:
            tid=r["task"].format(id=i)
            t=tr.tasks.get(tid,{}) if tr else {}
            status=tr.state(r,i) if tr else "not_started"
            if p in timing and tr and status in SAFE:
                if item is None:
                    status="incomplete_timing"
                elif not item["valid_for_comparison"]:
                    status="invalid_timing"
            if r["kind"]=="candidate" and not t:
                status="conditional"
            if p=="time_test" and selected is None:
                status="conditional"
            elif p=="time_test" and c not in selected:
                status="not_selected"
            require(status in STATES,"Unexpected task state "+status)
            states[k][i]=status
            first=tr.first.get(t.get("reused_from",tid)) if tr else None
            units.append(dict(key=k,image_id=i,task_id=tid,status=status,
                              attempt=t.get("selected_attempt_id",""),event=t.get("event_seq",""),
                              first_attempt=first or "",first_outcome=tr.ends.get(first,{}).get("outcome","") if first else "",
                              outcome=t.get("outcome",""),reused_from=t.get("reused_from","")))
    table=[]
    counts=defaultdict(Counter)
    for r in rows:
        k,p=r["key"],r["phase"]
        sample=states.get(k,{})
        ready={i for i,z in sample.items() if z in SAFE}
        paired=ready.copy()
        for other in r["controls"].split("|"):
            if other:
                paired.intersection_update(i for i,z in states[p+"/"+other].items() if z in SAFE)
        n=Counter(sample.values())
        if sample:
            counts[p+"/"+r["family"]].update(n)
            flag="measured" if len(ready)==len(sample) else "incomplete"
            if n["conditional"]==len(sample): flag="conditional"
            if n["not_selected"]==len(sample): flag="not_selected"
        elif k in human:
            flag="review_pending" if human[k]["review_pending"] else "review_recorded"
        else:
            flag="manual_check"
        table.append(dict(key=k,kind=r["kind"],command=r["command"],status=flag,
                          expected=len(sample),usable=len(ready),paired=len(paired),
                          **{s:n[s] for s in STATES},
                          **{s:human.get(k,{}).get(s,"") for s in
                             ("recorded","signed","review_pending","no_alternate")}))
    freeze=EXP/"dataset/evaluation/freeze.json"
    roots=[EXP/"runs"]+[EXP/"diagnostics"/p for p in DIAG]
    matched={run_dir(p,name) for p,name in runs.items()}
    unassigned=sorted(f.relative_to(EXP).as_posix() for base in roots for f in base.glob("*/manifest.json")
                      if f.parent not in matched)
    report=dict(ledger=read(HERE/"sources.json")["ledger"],audit_sha256=sha(HERE/"audit.py"),
                dataset=dataset,unassigned_manifests=unassigned,
                requirements=len(rows),by_row=dict(Counter(r["status"] for r in table)),
                runs=details,by_family={k:dict(v) for k,v in counts.items()},reviews=human,
                freeze_sha256=sha(freeze) if freeze.is_file() else None,manual_checks=decisions)
    return report,table,units


def export(folder,report,table,units):
    require(re.fullmatch(r"[A-Za-z0-9_-]{1,60}",folder),"Invalid output name")
    p=HERE/folder
    p.mkdir(exist_ok=False)
    for name,raw in [("status.tsv",L.tsv(table)),("image_tasks.tsv",L.tsv(units)),
                     ("audit.json",(json.dumps(report,ensure_ascii=False,indent=2)+"\n").encode())]:
        with (p/name).open("xb") as f:
            f.write(raw)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--run",action="append",default=[],metavar="PHASE=RUN")
    cli.add_argument("--save",metavar="NEW_FOLDER")
    args=cli.parse_args()
    runs=L.RUNS.copy()
    for override in args.run:
        key,value=override.split("=",1)
        require(key in runs,"Unknown phase "+key)
        runs[key]=value
    result,table,units=coverage(runs)
    if args.save:
        export(args.save,result,table,units)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()

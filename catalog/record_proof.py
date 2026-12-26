"""Rebuild the public 016 per-image and answer inventories directly from the ZIPs.

No extraction, server, network connection or model loading. The repository only
stores aggregate dimensions, IDs, digests and locations; predictions stay in the
original archives. Earlier snapshots are never silently added to the last one.
"""
import argparse
from collections import Counter, OrderedDict
import csv
import gzip
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
BASE = HERE / "src"
PAYLOAD = BASE / "record_proof.json.gz"
SIGNALS = {"predictions.jsonl","record_status.json","answer_status.json"}
HEADERS = SIGNALS | {"manifest.json","sources.jsonl","requests.jsonl","answers.jsonl",
                     "conditions.jsonl","summary.json","tasks.jsonl"}
STATES = {"ok","incomplete","invalid","truncated","upstream_failed"}


def require(ok, message):
    if not ok:
        raise ValueError(str(message))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def compact(data):
    return json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()


def tab(name):
    with (BASE / (name+".tsv")).open(encoding="utf8",newline="") as f:
        return list(csv.DictReader(f,delimiter="\t"))


def indexed(rows,key):
    result = {}
    for pos,r in enumerate(rows,1):
        k = key(r)
        require(k not in result,"duplicate export or request "+str(k))
        result[k] = (pos,r)
    return result


class Store:
    def __init__(self, folder, files, all_runs, validate=False):
        self.folder, self.opened, self.items = folder,OrderedDict(),{}
        self.roots = set()
        prefixes = {r["path"].rsplit("/",1)[0] for r in all_runs}
        for meta in files:
            name = meta["package"]
            path = self.folder / (name+".zip")
            if validate:
                with path.open("rb") as f:
                    require(hashlib.file_digest(f,"sha256").hexdigest()==meta["archive_sha256"],name)
            with ZipFile(path) as z:
                body = z.read("index.json")
                require(sha(body)==meta["index_sha256"],"changed ZIP index "+name)
                for p,d,n in json.loads(body):
                    if p.endswith("/output.json") and "/raw/" in p:
                        root = p.partition("/raw/")[0]
                        if root not in prefixes or "016" not in root:
                            continue
                    else:
                        root,_,tail = p.rpartition("/")
                        if tail not in HEADERS:
                            continue
                        if tail in SIGNALS:
                            require(root in prefixes,"missing summary for "+root)
                            self.roots.add(root)
                    if p in self.items:
                        require(self.items[p][:2]==(d,n),"different copies "+p)
                    else:
                        self.items[p] = (d,n,name)

    def get(self,path):
        h,n,name = self.items[path]
        if name not in self.opened:
            if len(self.opened)>=3:
                self.opened.popitem(last=False)[1].close()
            self.opened[name] = ZipFile(self.folder/(name+".zip"))
        self.opened.move_to_end(name)
        body = self.opened[name].read("sha256/"+h)
        require(len(body)==n and sha(body)==h,"wrong ZIP content "+path)
        return body

    def close(self):
        for z in self.opened.values():
            z.close()


def raw_link(t, r):
    if t["state"]=="upstream_failed":
        require(r["outcome"]=="upstream_failed" and not r.get("source_ref") and
                not t.get("selected_attempt_id"),"unexpected output for failed dependency")
        return ""
    aid = t["selected_attempt_id"]
    require(t["state"]=="finished" and t["outcome"]==r["outcome"] and
            re.fullmatch("[0-9a-f]{32}",aid),"wrong outcome or attempt")
    path = "raw/"+aid[:2]+"/"+aid+"/output.json"
    require(sha(compact([aid,path]))==t["response_artifact_id"] and
            r.get("source_ref",path)==path,"record links to another attempt")
    return path


class Run:
    def __init__(self,store,root):
        self.s = store
        self.root = root
        self.name = root.split("/")[-1]
        self.inputs = {}
        self.reg = self.read("manifest.json")
        self.cfg = self.reg["config"]
        self.summary = self.read("summary.json")
        self.pin = sha(compact(self.cfg))
        require(self.reg.get("run_id",self.name)==self.name and self.summary["run_id"]==self.name and
                self.reg["config_sha256"]==self.pin,"registration "+root)

    def has(self, filename):
        return self.root+"/"+filename in self.s.items

    def data(self,filename):
        path = self.root+"/"+filename
        self.inputs[filename] = self.s.items[path]
        return self.s.get(path)

    def read(self,filename):
        return json.loads(self.data(filename))

    def stream(self,base):
        name = base+".jsonl"
        if not self.has(name):
            return
        raw = self.data(name)
        require(not raw or raw.endswith(b"\n"),self.name+" partial "+name)
        for line in raw.splitlines():
            row = json.loads(line)
            require(row.get("run_id",self.name)==self.name, "foreign "+name+" "+self.name)
            yield row

    def registration(self):
        src = self.cfg["sources"]
        sources = {r["id"]:r for r in src}
        fields = self.cfg.get("conditions",self.cfg.get("arms"))
        names = [c if isinstance(c,str) else c.get("name",c.get("condition")) for c in fields]
        require(names and len(names)==len(set(names)) and len(sources)==len(src)>0, "duplicate inputs "+self.name)
        require(all(isinstance(k,str) and k for k in names), "bad condition")
        require(all(re.fullmatch("[0-9a-f]{64}",s["sha256"]) for s in src), "bad source digest")
        if self.has("sources.jsonl"):
            for r,s in zip(self.stream("sources"),src,strict=True):
                require(all(r.get(k)==v for k,v in s.items()),self.name+" source order")
        if self.has("conditions.jsonl"):
            cond = [r.get("condition",r.get("name")) for r in self.stream("conditions")]
            require(sorted(cond)==sorted(names),"condition order "+self.name)
        plan = {c+"/"+uid:(c,uid) for c in names for uid in sources}
        require(len(plan)==len(names)*len(src), "colliding task IDs")
        if self.has("record_status.json"):
            registered = indexed(self.stream("requests"),lambda r:r["task_id"])
            require(registered.keys()==plan.keys() and all(t["state"]=="planned" and
                    (t["condition"],t["unit_id"])==plan[k] for k,(_,t) in registered.items()),
                    "request coverage "+self.name)
        return sources,names,plan

    def final_tasks(self,plan):
        current = {}
        events = 0
        self.after = []
        prefix = {}
        for pos,t in enumerate(self.stream("tasks"),1):
            events = pos
            require(t["event_seq"]==pos and t["config_sha256"]==self.pin,"changed journal "+self.name)
            key = t["task_id"]
            if pos>self.summary["events"]:
                require(key not in plan,"unresolved export after summary "+self.name)
                self.after.append([pos,key,t["stage"],t["state"],t.get("outcome","-"),t["utc"]])
                continue
            prefix[key] = t
            if key in plan:
                require((t["condition_id"],t["unit_id"])==plan[key],"task identity "+self.name)
                current[key] = t
        require(events==self.summary["events"]+len(self.after) and
                self.summary["states"]==dict(Counter(x["state"] for x in prefix.values())) and
                self.summary["outcomes"]==dict(Counter(x.get("outcome","pending") for x in prefix.values())),
                "summary boundary "+self.name)
        require(self.has("record_status.json") or current.keys()==plan.keys(),
                "missing registered tasks "+self.name)
        return current

    def prediction(self,t,r):
        require(r["outcome"] in STATES,"unexpected status")
        path = raw_link(t,r)
        pkg = output_hash = "-"
        if path:
            physical = self.root+"/"+path
            output_hash,_,pkg = self.s.items[physical]
            saved = json.loads(self.s.get(physical))
            require(saved["outcome"]==r["outcome"] and saved["request_sha256"]==t["request_sha256"],
                    "raw output does not match "+physical)
            data = saved["result"] if r["outcome"]=="ok" else {}
            require(r["nodes"]==data.get("nodes",[]) and r["edges"]==data.get("edges",[]) and
                    (not r.get("text") or r["text"]==data["text"]),"different prediction "+physical)
            if r.get("direct_count") is not None:
                require(r["direct_count"]==data["count"] and r.get("class_counts")==data.get("class_counts"),
                        "changed direct count")
        else:
            require(not r["nodes"] and not r["edges"] and not r.get("text"),"unexplained prediction")
        return [r["outcome"],len(r["nodes"]),len(r["edges"]),len(r.get("text","")),
                r.get("direct_count") if r.get("direct_count") is not None else "-",
                int(bool(r.get("imported"))),t.get("selected_attempt_id","-"),pkg,output_hash,sha(compact(r))]

    def image_data(self):
        sources,names,plan = self.registration()
        final = self.final_tasks(plan)
        exports,counts = [],Counter()
        seen = set()
        for r in self.stream("predictions"):
            key = r["task_id"]
            c,i = r["condition"],r["id"]
            require(key not in seen and plan[key]==(c,i) and
                    r.get("sha256",r.get("image"))==sources[i]["sha256"], "prediction identity "+key)
            seen.add(key)
            counts[r["outcome"]] += 1
            exports.append([c,i,*self.prediction(final[key],r)])
        require(all(t["state"]=="planned" for k,t in final.items() if k not in seen),
                "terminal record without export "+self.name)
        if self.has("record_status.json"):
            expected = dict(planned_records=len(plan),exported_records=len(seen),
                            pending_records=len(plan)-len(seen),outcomes=dict(counts))
            require(expected==self.read("record_status.json"),"inconsistent export counts "+self.name)
        files = [[s["id"],s["sha256"],s.get("clip_id","-"),s.get("t_ms","-"),s["path"]]
                 for s in sources.values()]
        return dict(kind="image",sources=files,methods=names,records=exports,after=self.after)

    def answers(self):
        info = self.read("answer_status.json")
        requested = indexed(self.stream("requests"),lambda r:(r["query_id"],r["method"]))
        summary = indexed(info["questions"],lambda r:(r["query_id"],r["method"]))
        exports = indexed(self.stream("answers"),lambda r:(r["question"]["query_id"],r["method"]))
        require(info["expected"]==len(requested) and info["exported"]==len(exports) and
                exports.keys()<=requested.keys()==summary.keys() and
                set(self.cfg["methods"])=={m for k,m in requested}, "answer coverage")
        counts = Counter()
        details = []
        for key,(_,r) in requested.items():
            _,s = summary[key]
            require(s["expected"]==r["planned_frames"] and 0<=s["pending"]<=s["expected"]
                    and r["state"]=="planned","answer request")
            pos,count,token = "-","-","-"
            if key in exports:
                pos,v = exports[key]
                require(v["state"]==s["state"] and v["scope_frames"]==s["expected"] and not s["pending"],
                        "changed answer")
                token,count = sha(compact(v)),len(v["ranked"])
            else:
                require(s["state"]=="pending","missing answer")
            counts[s["state"]] += 1
            details.append([*key,s["state"],s["expected"],s["pending"],pos,count,token])
        require(info["states"]==dict(counts),"answer status")
        return dict(kind="answer",records=details)

    def capture(self):
        data = self.answers() if self.has("answer_status.json") else self.image_data()
        return dict(**data,root=self.root,inputs=self.inputs)


def gather(store):
    results = []
    for root in sorted(store.roots):
        trial = Run(store,root).capture()
        results.append(trial)
    return results


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archives",type=Path,required=True)
    cli.add_argument("--hash-zips",action="store_true",help="verify the entire ZIP in addition to indices and selected members")
    cli.add_argument("--write",action="store_true",help="update the derived receipt")
    a = cli.parse_args()
    store = Store(a.archives,tab("archive_indices"),tab("archive_runs"),a.hash_zips)
    try:
        results = gather(store)
    finally:
        store.close()
    body = compact(results)
    if a.write:
        PAYLOAD.write_bytes(gzip.compress(body,mtime=0))
    require(gzip.decompress(PAYLOAD.read_bytes())==body, "archive proof differs")
    print("archive snapshots",len(results),"before merging",Counter(r["kind"] for r in results))
    print("export rows",sum(len(r["records"]) for r in results if r["kind"]=="image"))
    print("answer slots",sum(len(r["records"]) for r in results if r["kind"]=="answer"))


if __name__=="__main__":
    main()

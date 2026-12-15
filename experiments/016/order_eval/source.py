"""Read only the r22 subset of the order-v1 log. Never instantiate a writer or inference server."""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0,str(EXP/"render3d_eval"))
from reference import Archive,ROOT,base,catalog,digest,part,read,require,sample,sha
import schema_order as order

BASE = "render-pilot-v1"
RUN = "order-v1"
PIN = "a1cfcdc2a30e32077142b13de414055527081a5033f94bb68cc236b5832c0abc"
ARMS = ("baseline","root","fields","root_and_fields")
PENDING = {"planned","running","unplanned"}


def keyed(entries,key):
    result = {}
    for item in entries:
        require(item[key] not in result,"duplicate "+key)
        result[item[key]] = item
    return result


class Ledger(Archive):
    """The trials have no predictions.jsonl. Read tasks first so a later completion is not selected."""
    def __init__(self):
        self.name = RUN
        self.folder = (EXP/"runs"/RUN).resolve()
        man = read(self.folder/"manifest.json")
        self.cfg = man["config"]
        self.fp = digest(self.cfg)
        require(man["run_id"]==RUN and man["experiment"]=="016-order" and
                self.fp==man["config_sha256"]==PIN,"unexpected experiment configuration")
        require(self.cfg["arms"]==list(order.ARMS) and self.cfg["node"]==list(order.NODE)
                and self.cfg["edge"]==list(order.EDGE),"unknown treatment")
        for file,key in self.cfg["code"].items():
            current = EXP/file if (EXP/file).is_file() else EXP.parent/"015"/file
            require(sha(current)==key,"changed execution code "+file)
        allowed = {f'{m}/{p["frame"]["id"]}/{arm}' for m in "QG" for p in self.cfg["parents"][m]
                   for arm in order.ARMS}
        require(len(allowed)==72,"wrong study size")
        self.tasks,self.verified = {},{}
        for seq,t in enumerate(self.entries("tasks"),1):
            tid = t["task_id"]
            require(tid in allowed and t["event_seq"]==seq and t["config_sha256"]==self.fp,
                    "different trial or broken journal sequence")
            old = self.tasks.get(tid,{}).get("state")
            require((old,t["state"]) in {(None,"planned"),("planned","running"),("running","finished")},
                    "unexpected state transition "+tid)
            self.tasks[tid] = t
        attempts = list(self.entries("attempts"))
        self.ends = keyed((e for e in attempts if e["event"]=="end"),"attempt_id")
        self.starts = keyed((e for e in attempts if e["event"]=="start"),"attempt_id")
        self.art = keyed(self.entries("artifacts"),"artifact_id")

    def entries(self,stem):
        journal = self.folder/(stem+".jsonl")
        if not journal.exists():
            return
        # An incomplete tail is not an event. Prior complete lines remain readable during inference.
        data = journal.read_bytes()
        for line in data.splitlines(keepends=True):
            if not line.endswith(b"\n"):
                break
            row = json.loads(line)
            require(row["run_id"]==RUN,"foreign run")
            yield row


def desired_order(wire):
    props = json.loads(wire)["response_format"]["json_schema"]["schema"]["properties"]
    return dict(root=list(props),fields={k:list(v["items"]["properties"]) for k,v in props.items()},
                sha256=digest(wire))


def verify_wire(req,order_spec,key,wire,files,folder,answer):
    require(req==order_spec and req["wire_sha256"]==wire["sha256"],"trial request mismatch "+key)
    require("wire.json" in files and read(folder/"wire.json")==wire==answer["wire"],
            "actual serialization order mismatch "+key)
    # vision.py hashes its input before schema_order.py rewrites only the outgoing serialization.
    require(answer["payload_sha256"]==req["origin"]["wire"],"wrong pre-serialization hash "+key)


def emitted(content):
    first = re.search(r'"(edges|nodes)"\s*:',content or "")
    return first[1] if first else None


def schema_valid(data):
    if not isinstance(data,dict) or set(data)!={"nodes","edges"}:
        return False
    nodes,edges = data["nodes"],data["edges"]
    if not isinstance(nodes,list) or not isinstance(edges,list) or len(nodes)>len(base.NAMES) or len(edges)>192:
        return False
    return all(isinstance(n,dict) and set(n)==set(order.NODE)
               and all(isinstance(n[k],str) for k in ("id","label","kind","color","text"))
               and isinstance(n["bbox"],list) for n in nodes) and all(
               isinstance(e,dict) and set(e)==set(order.EDGE) and all(isinstance(v,str) for v in e.values())
               for e in edges)


def unique_fields(pairs):
    names = dict(pairs)
    if len(pairs)!=len(names):
        raise ValueError("duplicate JSON key")
    return names


def interpret(model,outcome,result,raw):
    """Strict status. Even schema-valid empty objects and filtered bad edges earn no credit."""
    diag = dict(journal_outcome=outcome,finish=result.get("finish_reason"),reported_error=result.get("error"),
                first=emitted(result.get("text")),tokens=(result.get("usage") or {}).get("completion_tokens"))

    def finish(state,decoded=None):
        return dict(status=state,diagnostic=diag,nodes=decoded["nodes"] if decoded else [],
                    edges=decoded["edges"] if decoded else [])

    if outcome in PENDING or outcome in {"interrupted","failed","http_error","cancelled"}:
        return finish(outcome)
    if outcome=="truncated" or result.get("finish_reason") not in (None,"stop"):
        return finish("truncated")
    if not raw or not 200<=result.get("http_status",0)<300:
        return finish("missing_response")
    try:
        choice = raw["choices"][0]
        text = choice["message"]["content"]
        if choice["finish_reason"]!="stop":
            return finish("truncated")
        if not isinstance(text,str) or not text.strip():
            return finish("empty_response")
        data = json.loads(text,object_pairs_hook=unique_fields)
    except (KeyError,TypeError,ValueError,IndexError):
        return finish("invalid_json")
    require(result.get("text")==text and result.get("data")==data,"stored decoding disagrees with raw data")
    if not schema_valid(data):
        return finish("invalid_schema")
    nodes,edges = data["nodes"],data["edges"]
    diag.update(raw_nodes=len(nodes),raw_edges=len(edges),
                duplicate_ids=len(nodes)-len({n["id"] for n in nodes}),
                blank_labels=sum(not n["label"].strip() for n in nodes),
                called_node_order=list(nodes[0]) if nodes else None,called_edge_order=list(edges[0]) if edges else None)
    if outcome!="ok" or result.get("_outcome") or result.get("finish_reason")!="stop":
        return finish("invalid")
    try:
        parsed = base.decode(model,data)
    except (ValueError,KeyError,TypeError,AttributeError,IndexError):
        return finish("invalid")
    require(all(result.get(k)==v for k,v in parsed.items()),"stored normalized graph mismatch")
    diag.update(rejected_edges=parsed["issues"])
    if parsed["issues"]:
        return finish("invalid_edges")
    if not parsed["nodes"]:
        return finish("empty_graph")
    return finish("usable",parsed)


def load_one(arc,tid,model,wire,required_spec,trial=False):
    t = arc.tasks.get(tid)
    state = t["state"] if t else "unplanned"
    record = dict(source=arc.name,task=tid,state=state,order=wire)
    if state in PENDING:
        return dict(**record,**interpret(model,state,{},None))
    require(state=="finished","unplanned cache or dependency "+tid)
    aid = t["selected_attempt_id"]
    if trial:
        require(arc.starts[aid]["task_id"]==tid and arc.starts[aid]["request_sha256"]==t["request_sha256"]
                and not t["cacheable"],"incorrect attempt or cache")
    req,ans,ref,duration = arc.evidence(tid)
    folder = (arc.folder/ref).parent
    files = {Path(arc.art[k]["path"]).name:arc.art[k]["sha256"] for k in t["output_artifact_ids"]}
    require(req==required_spec,"different prompt/image/settings "+tid)
    expected_raw = t["outcome"] in {"ok","truncated","invalid"}
    if expected_raw:
        require("response.bin" in files and files["response.bin"]==ans["response_sha256"],
                "missing original response "+tid)
        if trial:
            verify_wire(req,required_spec,tid,wire,files,folder,ans)
        else:
            require(ans["payload_sha256"]==wire["sha256"],"baseline serialization mismatch")
    raw = None
    if expected_raw:
        try:
            raw = read(folder/"response.bin")
        except (ValueError,UnicodeError):
            require(t["outcome"]=="invalid","broken raw response")
    parsed = interpret(model,t["outcome"],ans,raw)
    return dict(**record,**parsed,selected_attempt=aid,duration_s=duration,ref=ref,
                request=t["request_sha256"],hashes=files)


def collected():
    frames,inputs = catalog()
    units = {k:sample(frames[k],inputs[k]) for k in sorted(part(frames,BASE))}
    pilot,trial = Archive(EXP/"runs"/BASE),Ledger()
    require(trial.cfg["assets"]==pilot.cfg["assets"],"different model assets")
    rows = []
    for m in "QG":
        links = [p for p in trial.cfg["parents"][m] if p["frame"]["clip_id"]=="r22"]
        require([p["frame"] for p in links]==pilot.cfg["sources"]==[u["source"] for u in units.values()],
                "different pilot images")
        for link in links:
            frame,origin = link["frame"],link["origin"]
            key = frame["id"]
            raw = pilot.raw(key)
            req = base.graph_request(m,raw)
            canonical = order.canonical_payload(req,raw)
            source = f"R1-{m}/{key}"
            parent = pilot.row(source)
            a = load_one(pilot,source,m,desired_order(canonical),req)
            require(origin==dict(source=BASE,task=source,state=parent["outcome"],request=a["request"],
                    output=a["ref"],output_sha256=a["hashes"]["output.json"],wire=digest(canonical),
                    binary=a["hashes"]["response.bin"]),"frozen baseline differs")
            rows.append(dict(model=m,arm="baseline",id=key,**a))
            for arm in ARMS[1:]:
                tid = m+"/"+key+"/"+arm
                actual = desired_order(order.wire(canonical,arm))
                spec = dict(req,order=arm,wire_sha256=actual["sha256"],origin=origin)
                task = trial.tasks.get(tid)
                if task:
                    require(task["condition_id"]==m+"-"+arm and task["stage"]=="order"
                            and task["unit_id"]==key and task["input_artifact_ids"]==[frame["sha256"]]
                            and task["meta"]==dict(order=arm,wire=actual["sha256"],parent=origin["request"]),
                            "foreign task or treatment")
                rows.append(dict(model=m,arm=arm,id=key,**load_one(trial,tid,m,actual,spec,True)))
    pilot.check_pin()
    require(len(rows)==len({(r["model"],r["arm"],r["id"]) for r in rows})==48,"unpaired trial")
    return units,rows

"""The only intervention is the ordering of edges.items.properties in the HTTP body."""
from collections import Counter
import contextlib
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import requests

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
ROLES = EXP/"pair_roles"
SIXTEEN = EXP.parent/"016"
sys.path[:0] = list(map(str, (ROLES, SIXTEEN, SIXTEEN/"schema_order")))
import probe as roles
import pair_report
from baseline import (MODES, collect, require, payload_sha, verify_files, first, classify, load_evidence, ec)
from sg_log import read, packed, digest, sha, write, ROOT
import vision
import order_transport as transport
import order_probe as raw_order

PARENT = "dev8-roles-v1"
SOURCE = ROLES/".local"/"runs"/PARENT
REPORT = ROLES/"reports"/PARENT
TRIAL = "dev8-schema-v1"
DEST = HERE/".local"/"runs"/TRIAL
SOURCE_KEYS = ["object_id","predicate","subject_id"]
TARGET_KEYS = list(transport.original.EDGE)
PATH = "response_format.json_schema.schema.properties.edges.items.properties"


def lines(seq):
    return b"".join(packed(x)+b"\n" for x in seq)


def changed(canonical):
    body = json.loads(canonical)
    require(packed(body)==canonical, "unsorted source")
    schema = body["response_format"]["json_schema"]["schema"]
    items = schema["properties"]["edges"]["items"]
    props = items["properties"]
    require(list(schema["properties"])==schema["required"]==["edges"]
            and list(props)==SOURCE_KEYS and items["required"]==TARGET_KEYS
            and props["subject_id"]["enum"]==props["object_id"]["enum"]==["A","B"]
            and props["predicate"]["enum"]==["on","holding","wearing","riding"], "unexpected source schema")
    items["properties"] = {k:props[k] for k in TARGET_KEYS}
    out = json.dumps(body,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()
    verify_diff(canonical,out)
    return out


def verify_diff(canonical,wire):
    """Require byte equality outside one contiguous property map, including all arrays."""
    obj = json.loads(canonical)
    require(canonical==packed(obj)==packed(json.loads(wire)) and len(wire)==len(canonical) and
            wire!=canonical, "canonical content changed or unchanged request")
    for key in PATH.split("."):
        obj = obj[key]
    old = packed(obj)
    new = json.dumps({k:obj[k] for k in TARGET_KEYS},ensure_ascii=False,
                     allow_nan=False,separators=(",",":")).encode()
    require(list(obj)==SOURCE_KEYS and canonical.count(old)==1 and wire==canonical.replace(old,new,1),
            "change outside edge member order")
    require(transport.layout(wire)==dict(transport.layout(canonical),fields={"edges":TARGET_KEYS}),
            "other key order changed")


def prepare(spec,data):
    before = transport.original.canonical_payload(spec,data)
    require(digest(before)==payload_sha(spec,data) and digest(data)==spec["image_sha256"], "parent bytes")
    after = changed(before)
    info = dict(canonical_sha256=digest(before),wire_sha256=digest(after),bytes=len(after),
                before=transport.layout(before),after=transport.layout(after),changed_path=PATH)
    return before,after,info


def send(server,folder,req,data):
    """Mirror 016/order_transport.send for a P request with a single schema object."""
    spec = dict(req)
    info = spec.pop("transport")
    before,after,expected = prepare(spec,data)
    require(server.m==spec["model"] and info==expected, "different transport plan")
    write(folder/"crop.jpg",data)
    old = server.client.post
    receipts = []
    def post(url,**opts):
        require(not receipts and opts["data"]==before, "unexpected canonical bytes")
        wire = changed(opts["data"])
        require(wire==after, "wrong sent body")
        write(folder/"wire.bin",wire)
        response = old(url,**dict(opts,data=wire))
        require(response.request.body==wire, "HTTP transport changed request")
        receipts.append(dict(info,prepared_body_sha256=digest(response.request.body)))
        write(folder/"wire.json",receipts[0])
        return response
    server.client.post = post
    try:
        result = server.call(folder,spec,data,"P")
    finally:
        server.client.post = old
    require(len(receipts)==1 and result["payload_sha256"]==digest(before), "missing canonical request")
    return dict(result,transport=receipts[0])


def source():
    parent,units,matrix = collect()
    cfg,plan = roles.protocol(parent,units,matrix)
    extra = roles.replay(SOURCE,cfg,units,plan)
    # Read-only verification re-derives all six report files from the first attempts.
    with contextlib.redirect_stdout(StringIO()):
        pair_report.report(PARENT,cfg,plan,matrix,units,extra,True)
    original = [json.loads(x) for x in (REPORT/"evidence.jsonl").read_bytes().splitlines()]
    evidence = {(r["case"],r["mode"]):r for r in original}
    require(len(units)==23 and len(extra)==69 and len(original)==len(evidence)==92 and
            len({r["ident"] for r in original})==7, "unexpected development coverage")
    work = []
    for job,previous in zip(roles.jobs(units),plan,strict=True):
        unit,mode,spec = job["unit"],job["mode"],job["spec"]
        r = evidence[unit["id"],mode]
        before,after,info = prepare(spec,unit["data"])
        require(r["first_status"]=="ok" and r["attempts"]==1 and r["model"]==spec["model"] and
                r["crop_sha256"]==spec["image_sha256"] and r["display"]==job["meta"]["display"]
                and r["wire_sha256"]==previous["wire_sha256"]==digest(before)
                and r["task"]==(unit["parent"] if mode=="original" else job["id"])
                and r["run"]==("dev8-v1" if mode=="original" else PARENT), "source mismatch")
        folder = (roles.SRC if mode=="original" else SOURCE)
        response = folder/r["raw_file"]
        require(response.resolve()==response and response.is_relative_to(folder) and sha(response)==r["raw_sha256"]
                and (response.parent/"crop.jpg").read_bytes()==unit["data"]
                and read(response.parent/"input.json")==spec
                and read(response.parent/"output.json")["result"]["payload_sha256"]==digest(before),
                "original files changed")
        code = "pair-schema-"+spec["model"]+"-"+mode
        tid = code+"/"+unit["id"]
        ticket = dict(task_id=tid,case=unit["id"],mode=mode,model=r["model"],ident=r["ident"],
                      condition=code,reference={k:r[k] for k in ("run","task","attempt","artifact",
                                "raw_file","raw_sha256","request_sha256","wire_sha256")},
                      crop_sha256=digest(unit["data"]),spec_sha256=digest(spec),
                      prompt_sha256=digest(spec["prompt"].encode()),candidates_sha256=digest(r["candidates"]),
                      meta_sha256=digest(job["meta"]),transport=info)
        work.append(dict(job,ticket=ticket,req=dict(spec,transport=info),base=r,raw_path=response))
    tickets = [j["ticket"] for j in work]
    require(len({r["task_id"] for r in tickets})==len(tickets)==92 and
            len({(r["model"],r["transport"]["wire_sha256"]) for r in tickets})==92 and
            Counter(t["model"] for t in tickets)=={"Q":48,"G":44}, "duplicate or missing pairs")
    files = [HERE/k for k in ("schema_probe.py","pair_wire.py","schema_scores.py")]
    files += [ROLES/k for k in ("baseline.py","probe.py","pair_report.py")]
    files += [SIXTEEN/k for k in ("schema_order.py","schema_order/order_transport.py","schema_order/order_probe.py")]
    files += [EXP/k for k in ("sg_log.py","evaluate_core.py","graphs.py","run_core.py","vision.py",
                              "role_probe.py","isolation/replay.py")]
    config = dict(phase="dev8",scope="post-hoc oracle-selected pairs only",independent=False,
                  normal_graph=False,training=False,first_attempt_only=True,cacheable=False,run=TRIAL,
                  source=PARENT,source_config_sha256=digest(cfg),parent_report_sha256=sha(REPORT/"summary.json"),
                  original_report_sha256=sha(ROLES/"reports/initial/summary.json"),weights=cfg["weights"],
                  changed_path=PATH,source_order=SOURCE_KEYS,target_order=TARGET_KEYS,planned=92,images=7,
                  models=Counter(r["model"] for r in tickets),modes=list(MODES),
                  requests_sha256=digest(lines(tickets)),
                  code={f.relative_to(ROOT).as_posix():sha(f) for f in files})
    return config,work


def exercise(job,folder):
    """Offline dry run of the real serializer, client wrapper and requests.prepare. No socket."""
    spec,data = job["req"],job["unit"]["data"]
    content = job["raw_path"].read_bytes()
    def post(url,**opts):
        response = requests.Response()
        response.status_code = 200
        response._content = content
        response.request = requests.Request("POST",url,data=opts["data"],headers=opts["headers"]).prepare()
        return response
    server = SimpleNamespace(m=spec["model"],folder=folder,client=SimpleNamespace(post=post),
                             url="http://localhost.invalid")
    server.call = lambda *a:vision.Server.call(server,*a)
    res = send(server,folder,spec,data)
    require(server.client.post is post and res.get("_outcome","ok")=="ok"
            and res["text"]==job["base"]["raw_text"]
            and res["response_sha256"]==job["base"]["raw_sha256"]
            and sha(folder/"wire.bin")==read(folder/"wire.json")["prepared_body_sha256"]
            ==spec["transport"]["wire_sha256"], "mock preflight mismatch")


def offline(work):
    folder = HERE/".local"
    folder.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=folder) as tmp:
        for i,j in enumerate(work):
            exercise(j,Path(tmp)/str(i))

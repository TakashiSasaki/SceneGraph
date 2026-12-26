"""Pair original, concise-prompt and repetition-penalty attempts without changing the queue."""
import argparse
from collections import Counter
from copy import deepcopy
import gzip
from itertools import combinations
import json
from pathlib import Path
import sys

import diagnose_recognition as audit
from diagnose_recognition import BASE, compare, digest, require, tsv

OUT = Path(__file__).resolve().parent/"inventory/repetition"
OLD = OUT.parent/"recognition"
SAMPLES = {
    "household": ("household-common-v1", "storage-household",
                  ("y049_00000300","y050_00000240","y059_00000233")),
    "tum": ("tum-pilot-v1", "reference", tuple(sorted("freiburg"+name for name in (
        "1_desk_00000300","1_desk2_00000300","2_desk_00001308","3_cabinet_00000487",
        "3_cabinet_validation_00000486","3_long_office_household_00001240")))),
    "render": ("render-pilot-v1", "reference", tuple(f"r22_{k:08d}" for k in range(6))),
}
BRIEF = " Be concise. Mention each item and each relationship only once."
PENALTY = dict(repeat_penalty=1.10,repeat_last_n=128)
SETTINGS = ("original","brief","penalty")


def variant(source,setting):
    spec = deepcopy(source)
    cfg = spec["settings"]
    require(setting in SETTINGS and cfg["max_tokens"]==4096 and cfg["repeat_penalty"]==1.0 and
            cfg["temperature"]==0 and "repeat_last_n" not in cfg,"wrong baseline")
    if setting=="brief":
        spec["prompt"] += BRIEF
    elif setting=="penalty":
        cfg.update(PENALTY)
    return spec


def load(folder,run,conditions,ids,decode):
    table = audit.from_table(folder/"tasks.tsv")
    with gzip.open(folder/"responses.jsonl.gz","rb") as stream:
        raw = [json.loads(line) for line in stream]
    audit.compare(folder,{"summary.tsv":tsv(list(audit.summarize(table))),
                          "servers.tsv":tsv(list(audit.servers(table)))})
    if decode:
        import replay_recognition as replay
        replay.validate(raw,table)
    records = {}
    for wire,r in zip(raw,(x for x in table if x["kind"]=="reply"),strict=True):
        require(all(wire[k]==r[k] for k in ("run","task","attempt")) and
                digest(wire["raw"].encode())==r["response"],"wrong response")
        c,ident = r["task"].split("/",1)
        if r["run"]!=run or c not in conditions or ident not in ids:
            continue
        require((c,ident) not in records and r["outcome"] in ("ok","invalid","truncated"),"unpaired reply")
        req = wire["request"]
        require(req["model"]==audit.model_of(c) and (req["schema"] is None)==c.startswith("R0"),"wrong task")
        body = json.loads(wire["raw"])
        reply, = body["choices"]
        features = audit.features(reply["message"]["content"],c.startswith("R1"))
        require(str(body["usage"]["completion_tokens"])==r["tokens"] and
                reply["finish_reason"]==r["finish"] and all(r[k]==v for k,v in features.items()),
                "wrong repetition measurements")
        records[c,ident] = (wire,r)
    require(records.keys()=={(c,i) for c in conditions for i in ids},"incomplete response set")
    if conditions==audit.REPEATS:
        require(len(table)==len(records),"extra repeat records")
    return records


def baseline(set_name,decode=False):
    parent,folder,ids = SAMPLES[set_name]
    return load(OLD/folder,parent,audit.DIRECT,ids,decode)


def plan(name,base):
    parent,_,ids = SAMPLES[name]
    tasks = []
    for ident in ids:
        images = set()
        for command in sorted(audit.DIRECT):
            rec,_ = base[command,ident]
            images.add(rec["request"]["image_sha256"])
            for setting in SETTINGS:
                tasks.append(dict(id=ident,method=command,setting=setting,
                                  request_sha256=digest(variant(rec["request"],setting))))
        require(len(images)==1,"source mismatch among baseline arms")
    return dict(parent=parent,run=name+"-repeat-v1",tasks=tasks)


def check_plan(save):
    scope = {k:plan(k,baseline(k)) for k in SAMPLES}
    compare(OUT,{"protocol.json":json.dumps(scope,sort_keys=True,indent=2).encode()+b"\n"},save=save)
    return scope


def align(scope,base,changed):
    paired = {}
    for item in scope["tasks"]:
        i,c,setting = item["id"],item["method"],item["setting"]
        original = base[c,i]
        candidate = original if setting=="original" else changed[c+"-"+setting,i]
        wire,row = candidate
        require(wire["request"]==variant(original[0]["request"],setting) and
                digest(wire["request"])==item["request_sha256"],"treatment or image changed")
        require((c,i,setting) not in paired,"repeated key")
        paired[c,i,setting] = candidate
    require(len(paired)==3*len(base)==len(base)+len(changed),"not all planned requests")
    return paired


def indicators(row):
    out = row["outcome"]
    values = dict(ok=out=="ok",truncated=out=="truncated",invalid=out=="invalid")
    if row["condition"].startswith("R1"):
        values.update(nonempty=out=="ok" and row["nodes"]>0,
                      has_edge=out=="ok" and row["edges"]>0)
    return values


def comparisons(data,ids):
    for c in sorted(audit.DIRECT):
        for a,b in combinations(SETTINGS,2):
            left = {i:indicators(data[c,i,a][1]) for i in ids}
            right = {i:indicators(data[c,i,b][1]) for i in ids}
            for metric in left[ids[0]]:
                pairs = Counter((left[i][metric],right[i][metric]) for i in ids)
                yield dict(method=c,a=a,b=b,metric=metric,n=len(ids),
                           both=pairs[True,True],only_a=pairs[True,False],
                           only_b=pairs[False,True],neither=pairs[False,False])

def visible_edges(details):
    visible = {x["truth_id"] for x in details if x["pixels"]>0}
    return sum(x["pixels"]>0 and x["parent"] in visible for x in details)


def geometry(data,ids):
    import replay_recognition as replay
    sys.path.insert(0,str(BASE/"render3d_eval"))
    from reference import catalog, sample
    from scoring import score
    frames,hashes = catalog()
    samples = {i:sample(frames[i],hashes[i]) for i in ids}
    for (c,i,setting),(wire,r) in sorted(data.items()):
        if not c.startswith("R1"):
            continue
        audit.verify_pixels(samples[i]["source"],wire["request"],wire["payload"])
        result = dict(condition=r["condition"],outcome=r["outcome"])
        if r["outcome"]=="ok":
            text = json.loads(wire["raw"])["choices"][0]["message"]["content"]
            result.update(replay.r.decode(audit.model_of(c),json.loads(text)))
        scored = score(samples[i],result)
        item = scored["breakdown"]["item"]
        all_obs = scored["breakdown"]["all"]
        yield dict(method=c,setting=setting,image=i,outcome=r["outcome"],
                   items=item["visible"],eligible=item["eligible"],box=item["matched"],
                   named=item["named"],typed=item["matched_typed_assignment"],
                   parents=visible_edges(scored["details"]),edge_eligible=all_obs["parent_visible"],
                   edge=all_obs["edge_correct"])


def report(name,scope,decode=False,masks=False,save=False):
    require(not masks or name=="render","only render has synthetic masks")
    folder = OUT/name
    ids = SAMPLES[name][2]
    base = baseline(name,decode or masks)
    changed = load(folder,scope["run"],audit.REPEATS,ids,decode or masks)
    data = align(scope,base,changed)
    totals = list(audit.summarize([row for _,row in data.values()]))
    pairs = list(comparisons(data,ids))
    files = {"totals.tsv":tsv(totals),"pairs.tsv":tsv(pairs)}
    if masks:
        mask_rows = list(geometry(data,ids))
        require(len(mask_rows)==36,"expected six views by six graph settings")
        files["masks.tsv"] = tsv(mask_rows)
    compare(folder,files,save=save)
    print(name,len(data),"matched responses,",len(totals),"conditions,",len(pairs),"paired metrics",
          "with original masks" if masks else "")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("samples",nargs="*")
    cli.add_argument("--save",action="store_true",help="write absent files only")
    cli.add_argument("--decode",action="store_true",help="decode replies using the original recognition code")
    cli.add_argument("--masks",action="store_true",help="compare render localization using the restored images")
    opt = cli.parse_args()
    require(set(opt.samples)<=SAMPLES.keys() and len(opt.samples)==len(set(opt.samples)),"unexpected sample")
    require(not opt.masks or "render" in opt.samples,"include render for mask evaluation")
    protocol = check_plan(opt.save)
    print("Checked",sum(len(p["tasks"]) for p in protocol.values()),"planned requests including controls")
    for dataset in opt.samples:
        report(dataset,protocol[dataset],opt.decode,opt.masks and dataset=="render",opt.save)

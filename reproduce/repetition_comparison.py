"""Recheck the existing repetition intervention on identical inputs. No new inference."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import generation_limits as gl
from generation_limits import audit, check, ev, td, timing, tsv, unique, write_or_verify
from recheck_after_cut import pool

DEST = gl.HERE/"penalty"
SAMPLES = {"tum-pilot-v1":"tum","render-pilot-v1":"render","household-common-v1":"household"}
BRIEF = " Be concise. Mention each item and each relationship only once."


def change(base, variant):
    check(base["settings"]["temperature"]==0 and base["settings"]["repeat_penalty"]==1.0
          and base["settings"]["max_tokens"]==4096 and "repeat_last_n" not in base["settings"],
          "unexpected baseline")
    if variant=="brief":
        return dict(base, prompt=base["prompt"]+BRIEF)
    check(variant=="penalty", "not a matched intervention")
    return dict(base, settings=dict(base["settings"],repeat_penalty=1.1,repeat_last_n=128))


def arms(original):
    key, unit = original["task"].split("/")
    check(key==original["condition"], "missing reference")
    yield "base", (original["run"],original["task"])
    for variant in ("brief","penalty"):
        yield variant, (original["repeat"],key+"-"+variant+"/"+unit)
    if key.startswith("R1-"):
        yield "dino",(original["run"],"R3-"+key[-1]+"/"+unit)


def measure(validate, capture, write):
    jobs, raw, source = timing.get_data(validate)
    tasks = unique(jobs,"run","task")
    selected = gl.read_table(timing.COST/"repeats.tsv")
    check(len(unique(selected,"condition","source"))==60 and
          Counter(SAMPLES[r["run"]] for r in selected)=={"tum":24,"household":12,"render":24},
          "wrong matched groups")
    subset = [tasks[key] for x in selected for _,key in arms(x)]
    check(len(unique(subset,"attempt"))==210, "unexpected reuse")
    props = gl.servers([(None,None,subset,None,None)],capture,write,dest=DEST)
    actual = unique(td.rows(td.BASE/"Q/through-6/calls.tsv.gz"),
                    "condition","source")
    rows, examples = [], []
    for x in selected:
        cid = x["condition"]
        base = raw[x["run"],x["task"]]["request"]
        sample = SAMPLES[x["run"]]
        for variant,key in arms(x):
            t, r = tasks[key],raw[key]
            q = r["request"]
            check(t["kind"]=="reply" and q["model"]==base["model"]==cid[-1]
                  and q["image_sha256"]==base["image_sha256"]==x["source"], "unmatched photo")
            if variant in ("brief","penalty"):
                check(q==change(base,variant), "multiple request changes")
            if variant=="dino":
                check(q["settings"]==base["settings"] and pool(r),"other settings in R3")
            folder = timing.COST if source[key]=="supplement" else ev.SOURCE/source[key]
            context = int(props[t["run"],t["server"]]["n_ctx"])
            v = timing.call(t,r,sample,False,context=context)
            if variant!="dino":
                check(all(str(v[k])==x[variant+"_"+k] for k in ("tokens","nodes","edges","call_us","status")),
                      "original intervention table differs")
            boundary = timing.finish_limit(v["finish"],v["outcome"],v["tokens"],4096,v["prompt_tokens"],context)
            text = json.loads(r["raw"])["choices"][0]["message"]["content"]
            graph = v["output"]=="graph"
            detail = gl.graph_details(text if graph else "")
            blank = sum(not n["label"].strip() for name,n in gl.complete_objects(text) if name=="nodes") if graph else 0
            body = audit.digest(text.encode())
            repeated = "-"
            if variant=="base" and sample=="tum" and cid.endswith("-Q"):
                other = actual[cid,x["source"]]
                check(other["payload"]==r["payload"], "different wire request in follow-up")
                repeated = int(body == other["body"])
            row = dict(sample=sample,condition=cid,variant=variant,source=x["source"],base_status=x["base_status"],
                       status=v["status"],run=t["run"],task=t["task"],attempt=t["attempt"],server=t["server"],
                       prompt=v["prompt_tokens"],output=v["tokens"],cap=4096,context=context,
                       spare=context-v["prompt_tokens"]-v["tokens"],boundary=boundary,finish=v["finish"],
                       nodes=v["nodes"],edges=v["edges"],raw_edges=detail["complete_edges"],
                       self_edges=detail["self_edges"],last_edge=detail["last_edge"],edge_run=detail["edge_run"],
                       blank=blank,top4=v["top4"],call_us=v["call_us"],body=body,
                       same_in_main=repeated,response=t["response"],payload=r["payload"],
                       raw_file=(folder/"responses.jsonl.gz").relative_to(audit.ROOT).as_posix())
            rows.append(row)
            examples.append({**row, "text":text})
    return rows,examples


def summarize(rows):
    groups = defaultdict(list)
    for r in rows:
        for sample in ("all", r["sample"]):
            groups[sample,r["condition"],r["variant"]].append(r)
    for (group,c,variant),a in sorted(groups.items()):
        check(len(unique(a,"source"))=={"all":15,"tum":6,"render":6,"household":3}[group],"incorrect denominator")
        b = [r for r in a if r["base_status"]=="truncated"]
        hits = Counter(r["status"] for r in b)
        yield dict(sample=group,condition=c,variant=variant,n=len(a),
                   cut=sum(r["status"]=="truncated" for r in a),invalid=sum(r["status"]=="invalid" for r in a),
                   empty=sum(r["status"]=="empty" for r in a),
                   has_nodes=sum(r["status"] in {"nodes","edges"} for r in a),
                   has_edges=sum(r["status"]=="edges" for r in a),
                   nodes=sum(int(r["nodes"] or 0) for r in a),edges=sum(int(r["edges"] or 0) for r in a),
                   originally_cut=len(b),still_cut=hits["truncated"],now_invalid=hits["invalid"],
                   now_empty=hits["empty"],now_nodes_only=hits["nodes"],now_edges=hits["edges"],
                   now_caption=hits["description"],new_cut=sum(r["base_status"]!="truncated" and
                   r["status"]=="truncated" for r in a),total_tokens=sum(r["output"] for r in a),
                   total_us=sum(r["call_us"] for r in a))


def render(examples):
    template = Path(__file__).with_name("repetition-comparison.html.in").read_text(encoding="utf8")
    check(template.count("__CASES__")==1,"template missing")
    data = json.dumps(examples,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    return template.replace("__CASES__",data).encode()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    p.add_argument("--validate",action="store_true")
    p.add_argument("--capture",action="store_true")
    args = p.parse_args()
    rows,examples = measure(args.validate,args.capture,args.write)
    tables = {"calls.tsv":tsv(rows),"summary.tsv":tsv(list(summarize(rows))),"view.html":render(examples)}
    write_or_verify(DEST,tables,args.write)


if __name__ == "__main__":
    main()

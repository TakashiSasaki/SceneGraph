"""Compare fixed parent directions and attribute position losses without changing the base report."""
from collections import Counter, defaultdict
import argparse
import csv
import io
import json

import source_graph as src
from source_graph import D,Q,G,HERE,check,sha,digest,t
from roots import MODES
from trial import lines

OUTPUT = HERE/"reports"


def encode(rows):
    def cell(v):
        if isinstance(v,(tuple,list,dict)):
            return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":"))
        return "-" if v is None else int(v) if isinstance(v,bool) else v
    buf = io.StringIO()
    writer = csv.DictWriter(buf,fieldnames=list(rows[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k:cell(v) for k,v in row.items()})
    return buf.getvalue().encode("utf-8")


def root_state(x,y):
    if not x or not y:
        return "Q_only" if x else "G_only" if y else "neither"
    return "same" if x==y else "different"


def edge_stats(edges):
    valid = [e for e in edges if e["decoded"]]
    tags = Counter(r["reason"] for r in edges)
    fields = ("missing_node","self","duplicate","no_root","outgoing","other","multiple_parents","cycle","accepted")
    check(sum(tags[k] for k in fields)==len(edges),"unaccounted edge")
    return dict(raw=len(edges),decoded=len(valid),images=len({r["id"] for r in valid}),
                **{k:tags[k] for k in fields},inward=tags["accepted"]+tags["cycle"]+tags["multiple_parents"],
                target_larger=sum(e["larger_enclosing_target"] for e in valid),
                subject_larger=sum(e["larger_enclosing_subject"] for e in valid),
                outgoing_subject_larger=sum(e["reason"]=="outgoing" and e["larger_enclosing_subject"] for e in valid),
                accepted_target_larger=sum(e["reason"]=="accepted" and e["larger_enclosing_target"] for e in valid))


def original(positions,ids,scores,ident,model):
    result = scores[ident,model,"all"]
    x = result["localization"]["0.5"]
    positions[model+"/all"] = {v["object_id"]:v["candidate"] for v in x["pairs"]}
    ids[model+"/all"] = result["support"]


def score(item,nodes,doc,assign,baseline,head,positions,ids):
    model = item["condition"]
    main = item["variants"]["native"]["root"]
    for mode in MODES:
        key = model+"/"+mode
        variant = item["variants"][mode]
        root,support = variant["root"],variant["support"]
        ids[key] = support
        check((root is None)==(support is None) and root not in (support or ()),"bad selection")
        chosen = [nodes[k] for k in support or ()]
        result = assign(doc["objects"],chosen,.5) if root else None
        if mode=="native":
            ref = baseline["localization"]
            check(baseline["support"]==support and (ref["0.5"] if ref else None)==result,
                  "native attribution changed")
        pairs = result["pairs"] if result else []
        positions[key] = {r["object_id"]:r["candidate"] for r in pairs}
        size = len(support) if root else None
        check(len(positions[key])==len(pairs),"duplicated reference")
        present = set(variant["direct"])
        inward = {n for n in present if "inside" in variant["direct"][n]}
        rejected = Counter(reason for n,reason in variant["conflicts"].items() if n in inward)
        check(len(inward)==len(chosen)+sum(rejected.values()),"incoming edge mismatch")
        yield dict(**head,condition=model,mode=mode,root=root,label=nodes[root]["label"] if root else None,
            different_root=root!=main,eligible=root in item["options"],inward=len(inward),
            multiple_parents=rejected["multiple_parents"],cycle=rejected["cycle"],support=support,
            count=size,matched=len(pairs),unassigned=len(chosen)-len(pairs),exact=size==doc["quantity"],
            error=abs(size-doc["quantity"]) if root else None,assigned=positions[key])


def image_stats(rows):
    available = [r for r in rows if r["count"] is not None]
    return dict(images=len(rows),instances=sum(r["expected"] for r in rows),available=len(available),
         unavailable=len(rows)-len(available),zero=sum(r["count"]==0 for r in rows),
         nonzero=sum(bool(r["count"]) for r in rows),exact=sum(r["exact"] for r in rows),
         supported_exact=sum(r["exact"] and r["matched"]==r["count"] for r in rows),
         changed_root=sum(r["different_root"] for r in rows),outside=sum(not r["eligible"] for r in available),
         inward=sum(r["inward"] for r in rows),multiple=sum(r["multiple_parents"] for r in rows),
         cycle=sum(r["cycle"] for r in rows),proposed=sum(r["count"] for r in available),
         matched=sum(r["matched"] for r in rows),unassigned=sum(r["unassigned"] for r in rows),
         absolute_error=sum(r["error"] for r in available))


def paired(units,base,test):
    hit = [r for r in units if r[base] and r[test]]
    return dict(instances=len(units),base_matched=sum(bool(r[base]) for r in units),
                test_matched=sum(bool(r[test]) for r in units),kept=len(hit),
                same_node=sum(r[base]==r[test] for r in hit),changed_node=sum(r[base]!=r[test] for r in hit),
                gain=sum(not r[base] and bool(r[test]) for r in units),
                loss=sum(bool(r[base]) and not r[test] for r in units))


def selection_stats(nodes,roots):
    kept = [n for n in nodes if n["kept"]]
    central = [n for n in kept if n["central"]]
    eligible = [n for n in central if n["rank"]]
    check(sum(len(r["options"]) for r in roots)==len(eligible),"wrong candidate count")
    return dict(images=len(roots),dino=len(nodes),retained=len(kept),central=len(central),
                eligible=len(eligible),retained_images=len({n["id"] for n in kept}),
                central_images=len({n["id"] for n in central}),
                eligible_images=len({n["id"] for n in eligible}),
                multiple_options=sum(len(r["options"])>1 for r in roots),
                selected_by_name=sum(r["via"]=="name" for r in roots),
                selected_by_kind=sum(r["via"]=="kind" for r in roots),
                peer_retained=sum(r["peer_retained"] for r in roots),
                peer_eligible=sum(r["peer_eligible"] for r in roots))


def contrasts():
    for m in (Q,G):
        all_nodes,base,flip = [m+"/"+k for k in ("all","native","flip_all")]
        yield D+"/all",all_nodes
        for target in (base,flip):
            yield D+"/all",target
            yield all_nodes,target
        for mode in MODES[1:]:
            yield base,m+"/"+mode
        for mode in ("peer_flip","vote_flip","unrestricted_flip","flip_inside"):
            yield flip,m+"/"+mode
    yield Q+"/all",G+"/all"
    yield Q+"/native",G+"/native"
    yield Q+"/native",G+"/flip_all"


def attribute(plans,records,docs,scores,assign):
    index = {(plan["id"],plan["condition"]):plan for plan in plans}
    check(len(index)==len(plans)==60,"plan coverage")
    groups = defaultdict(list)
    for ident in sorted(records):
        doc = docs[ident]
        models = records[ident]
        parent_ids = [index[ident,c]["variants"]["native"]["root"] for c in (Q,G)]
        state = root_state(*parent_ids)
        meta = dict(id=ident,tag=models[D]["tag"],scene=doc["scene"],view=doc["view"],root_agreement=state)
        head = dict(**meta,expected=doc["quantity"])
        positions,ids = {},{}
        reasons = {}
        for c in (D,Q,G):
            original(positions,ids,scores,ident,c)
            if c==D:
                continue
            item = index[ident,c]
            nodes = {n["id"]:n for n in models[c]["nodes"]}
            check(set(nodes)==set(ids[c+"/all"]),"different retained candidates")
            groups["modes"].extend(score(item,nodes,doc,assign,scores[ident,c,"inside"],head,positions,ids))
            groups["edges"].extend(dict(**meta,condition=c,**e) for e in item["edges"])
            groups["candidates"].extend(dict(**meta,condition=c,**n) for n in item["candidates"])
            reasons[c] = {r["node"]:r["reason"] for r in item["candidates"]}
            main = item["variants"]["native"]["root"]
            selected = next((n for n in item["candidates"] if n["main"]),None)
            groups["roots"].append(dict(**head,condition=c,retained=len(nodes),
                options=item["options"],root=main,label=selected["label"] if selected else None,
                via=("name" if selected["named"] else "kind") if selected else None,
                other_root=item["peer"],peer_retained=item["peer"] in nodes,
                peer_eligible=item["peer"] in item["options"],
                inside_in=selected["inside_in"] if selected else None,
                inside_out=selected["inside_out"] if selected else None))
        for obj in sorted(doc["objects"],key=lambda x:x["id"]):
            k = obj["id"]
            origin = positions[D+"/all"].get(k)
            detail = {}
            for c in (Q,G):
                detail[c+"_reason"] = reasons[c].get(origin) if origin else None
                detail[c+"_flip_kept"] = origin in (ids[c+"/flip_all"] or []) if origin else None
            groups["positions"].append(dict(**meta,object_id=k,**detail,**{name:x.get(k) for name,x in positions.items()}))
    return groups

def summarize(groups):
    flow,stats,losses,transitions,selection = [],[],[],[],[]
    for name in ("all","wisdom","armbench","same","different","Q_only","G_only","neither"):
        pick = lambda r:name in ("all",r["tag"],r["root_agreement"])
        units = [r for r in groups["positions"] if pick(r)]
        for c in (Q,G):
            candidates,roots = [[r for r in groups[k] if r["condition"]==c and pick(r)]
                                for k in ("candidates","roots")]
            selection.append(dict(scope=name,condition=c,**selection_stats(candidates,roots)))
            for predicate in ("inside","on"):
                edges = [r for r in groups["edges"] if r["condition"]==c and r["predicate"]==predicate and pick(r)]
                flow.append(dict(scope=name,condition=c,predicate=predicate,**edge_stats(edges)))
            for mode in MODES:
                rows = [r for r in groups["modes"] if r["condition"]==c and r["mode"]==mode and pick(r)]
                stats.append(dict(scope=name,condition=c,mode=mode,**image_stats(rows)))
            by_reason = defaultdict(list)
            for r in units:
                if r[D+"/all"]:
                    by_reason[r[c+"_reason"]].append(r)
            for reason,group in sorted(by_reason.items()):
                losses.append(dict(scope=name,condition=c,reason=reason,d_matched=len(group),
                    retained_same=sum(r[c+"/all"]==r[D+"/all"] for r in group),
                    retained_any=sum(bool(r[c+"/all"]) for r in group),
                    native_same=sum(r[c+"/native"]==r[D+"/all"] for r in group),
                    native_any=sum(bool(r[c+"/native"]) for r in group),
                    flip_selected=sum(r[c+"_flip_kept"] for r in group),
                    flip_same=sum(r[c+"/flip_all"]==r[D+"/all"] for r in group),
                    flip_any=sum(bool(r[c+"/flip_all"]) for r in group)))
        for base,test in contrasts():
            transitions.append(dict(scope=name,base=base,test=test,**paired(units,base,test)))
    return dict(flow=flow,summary=stats,losses=losses,transitions=transitions,selection_steps=selection)


def run(save):
    predictions,records = src.source()
    first = lines(predictions)
    # Seal the predictions, IDs and child sets before reading reference boxes or prior scores.
    t.store(OUTPUT/"selection.jsonl",first,save)
    docs,scores,assign = src.ground_truth(records)
    groups = attribute(predictions,records,docs,scores,assign)
    check(lines(predictions)==first,"prediction seal changed")
    outputs = {k+".tsv":encode(v) for k,v in {**groups,**summarize(groups)}.items()}
    receipt = dict(base=src.PIN,selection=digest(first),truth=src.read(src.BASE/"summary.json")["truth"],
                   files={key:digest(value) for key,value in outputs.items()},
                   code={name:sha(HERE/name) for name in ("PLAN.md","roots.py","source_graph.py","diagnose.py")},
                   predictions=len(predictions),objects=len(groups["positions"]),variants=len(groups["modes"]))
    outputs["receipt.json"] = (json.dumps(receipt,indent=2,sort_keys=True)+"\n").encode()
    for k,data in outputs.items():
        t.store(OUTPUT/k,data,save)
    check({p.name for p in OUTPUT.iterdir()}==set(outputs)|{"selection.jsonl"},"unrecognized report")
    print("verified",len(predictions),"R3 responses",len(scores),"original score rows",digest(outputs["receipt.json"]))


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true",help="create missing files, reject changed existing content")
    run(p.parse_args().save)

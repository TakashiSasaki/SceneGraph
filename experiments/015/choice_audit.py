"""Verify X06 and X07 output directions against the actual displayed order, independent of candidate IDs."""
import argparse
from collections import Counter, defaultdict

from sg_log import HERE, digest, packed, read, stream_rows
from summary_solo import check, ec, table, OUT, TEMP, scores


def emitted(a, b, pred, answer):
    if a == b or answer not in ("forward","reverse","both","none","uncertain","yes","no"):
        raise ValueError("invalid response")
    edges = set()
    if answer in ("forward","both","yes"):
        edges.add((a,pred,b))
    if answer in ("reverse","both"):
        edges.add((b,pred,a))
    return edges


def classify_order(a, b, pair):
    if a!=b and (a,b)==pair:
        return "AB"
    if (b,a)==pair and a!=b:
        return "BA"
    raise ValueError("unexpected candidates")


def orientation_table(report, valid, records):
    result = []
    cases = []
    for model in "QG":
        sides = {r["id"]:r["correct_order"] for r in records if r["condition"]==f"X06-{model}-direction4"}
        for method in ("X06-@-list","X07-@-reverse-input","X07-@-swap-id","X07-@-reverse-predicate",
                       "X06-@-direction4","X07-@-reverse-options","X06-@-binary8","X07-@-reverse-options:binary8"):
            key = method.replace("@",model)
            counts = Counter()
            for x in sorted(report["first"]["rows"][key],key=lambda r:r["id"]):
                i = x["id"]
                side = sides[i]
                check(bool(x["target_in_scope"])==(side!="outside"),key)
                bucket = Counter()
                for a,p,b in x["order_test_edges"] or []:
                    pair = valid[model,i,tuple(sorted((a,b)))][:2]
                    bucket[classify_order(a,b,pair)] += 1
                check(sum(bucket.values())==x["e"],"edge mismatch")
                cases.append(dict(condition=key,id=i,correct_order=side,positive=int(x["hit"]),
                                 opposite=int(x["reverse"]),AB_edges=bucket["AB"],BA_edges=bucket["BA"]))
                for order in ("AB","BA","mixed"):
                    counts[order+"_cases"] += int(side==order)
                    counts[order+"_hit"] += int(side==order and x["hit"])
                    counts[order+"_opposite"] += int(side==order and x["reverse"])
                counts.update({k+"_edges":bucket[k] for k in ("AB","BA")})
            result.append(dict(condition=key,**counts))
    check(len(cases)==640,"missing cases")
    return table(result),table(cases)


def verify(report):
    check(scores(report)[-1] == read(OUT/"hashes.json")["first_rows"], "different view")
    gt = {r["id"]:r for r in stream_rows(HERE/"dataset/evaluation/dev40-annotations.jsonl")}
    run = HERE/"runs/dev40-v1"
    tasks = {}
    for row in stream_rows(run/"tasks.jsonl"):
        if row["event_seq"]>176290:
            break
        if row["task_id"].startswith("solo/") and row["meta"].get("question") in ("direction4","binary8"):
            tasks[row["task_id"]] = row
    check(len(tasks)==8160,"wrong request count")
    answers, edges, valid, seen = defaultdict(Counter), defaultdict(set), {}, {}
    hashes = []
    for tid,t in sorted(tasks.items()):
        i = t["unit_id"]
        k = t["condition_id"]
        m = t["meta"]
        binary = m["question"]=="binary8"
        reversed_options = k.startswith("X07")
        if reversed_options and binary:
            k += ":binary8"
        u = t["selected_attempt_id"]
        folder = run/"raw"/u[:2]/u
        req, reply = read(folder/"input.json"), read(folder/"output.json")
        check(reply["outcome"]==t["outcome"]=="ok" and
              digest([t["config_sha256"],req])==t["request_sha256"]==reply["request_sha256"],tid)
        ans = reply["result"]["data"]["answer"]
        opts = ["yes","no","uncertain"] if binary else ["forward","reverse","both","none","uncertain"]
        if reversed_options:
            opts.reverse()
        check(opts==req["schema"]["properties"]["answer"]["enum"]==m["options"] and ans in opts, tid)
        model = k.split("-")[1]
        check(req["model"]==model and req["source_scope"]==["single-model",model,i],tid)
        A,B = m["display"]["A"],m["display"]["B"]
        u,v = m["direction"]
        check(A!=B and ((u,v)==(A,B) or (binary and (u,v)==(B,A))),tid)
        pred = m["predicate"]
        q = (f"Does {'A' if u==A else 'B'} have the relation {pred} to {'B' if v==B else 'A'}? " if binary
             else f"For {pred}, forward means A to B and reverse means B to A. ")
        check(q+"Answer with one of "+", ".join(opts)+". Candidates: " in req["prompt"],tid)
        cell = (k,i)
        answers[cell][ans] += 1
        edges[cell].update(emitted(u,v,pred,ans))
        key = (model,i,tuple(sorted((A,B))))
        entry = (A,B,req["image_sha256"],req["prompt"].split(". Candidates: ",1)[1])
        check(valid.setdefault(key,entry)==entry,"different candidates or crop "+tid)
        pair = (model,i,A,B,pred,binary,u)
        check((pair,reversed_options) not in seen,tid)
        seen[pair,reversed_options] = ans
        hashes.append([tid,digest(req),digest(reply)])
    check(len(seen)==8160 and all((key,not rev) in seen for key,rev in seen),"unpaired options")
    records, totals = [], []
    for k in sorted({k for k,_ in answers}):
        model = k.split("-")[1]
        binary = k.endswith("binary8")
        counts = Counter()
        for r in sorted(report["first"]["rows"][k],key=lambda a:a["id"]):
            i = r["id"]
            cell = (k,i)
            pairs = [(A,B) for (mod,ident,_),(A,B,_,_) in valid.items() if mod==model and ident==i]
            check(len(pairs)==r["groups"],"missing pair")
            n = sum(answers[cell].values())
            check(n==len(pairs)*(8 if binary else 4) and edges[cell]=={tuple(e) for e in r["order_test_edges"] or []},
                  f"answer mismatch {cell}")
            check(answers[cell]==Counter({a[7:]:v for a,v in r["factors"].items() if a.startswith("answer_")}),"counts")
            sides = set()
            for A,B in pairs:
                p = ec.norm(gt[i]["predicate"],predicate=True)
                hits, reverse, _, _ = ec.match(gt[i],r,[dict(subject_id=A,predicate=p,object_id=B)])
                if hits:
                    sides.add("AB")
                if reverse:
                    sides.add("BA")
            check(bool(sides)==r["target_in_scope"],"coverage")
            side = ("mixed" if len(sides)>1 else next(iter(sides),"outside"))
            rec = dict(condition=k,id=i,group=r["group"],correct_order=side,result=r["direction"],
                       trials=n,**{a:answers[cell][a] for a in ("forward","reverse","both","none","uncertain","yes","no")})
            records.append(rec)
            for a,v in rec.items():
                if isinstance(v,int):
                    counts[a] += v
            if sides:
                counts[side] += 1
                counts[side+"_hit"] += int(r["hit"])
                counts[side+"_only"] += int(r["hit"] and not r["reverse"])
                counts[side+"_opposite"] += int(r["reverse"])
        flips = sum(a!=seen[pair,True] for (pair,rev),a in seen.items()
                    if not rev and pair[0]==model and pair[-2]==binary)
        for s in ("AB","BA","mixed"):
            for suffix in ("","_hit","_only","_opposite"):
                counts[s+suffix]+=0
        totals.append(dict(condition=k,option_flips=flips,**dict(sorted(counts.items()))))
    check(len(records)==320 and sum(r["trials"] for r in records)==8160,"unaccounted requests")
    axis, detail = orientation_table(report,valid,records)
    return {"by_order.tsv":table(totals),"order_cases.tsv":table(records),
            "orientation.tsv":axis,"orientation_cases.tsv":detail,
            "choices.json":packed(dict(request_and_reply_hashes=digest(hashes),requests=len(hashes),
                                       tables=[digest(table(t)) for t in [totals,records]]))+b"\n"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--preliminary",action="store_true")
    p.add_argument("--save",action="store_true")
    args = p.parse_args()
    report = read(TEMP if args.preliminary else HERE/"measurements/dev40-v1-extras.json")
    check(report["event_seq"]==176290 if args.preliminary else report["complete"],"wrong checkpoint")
    for name,content in verify(report).items():
        path = OUT/name
        if args.save and not path.exists():
            with path.open("xb") as f:
                f.write(content)
        check(path.read_bytes()==content,"changed "+name)
    print(read(OUT/"choices.json")["request_and_reply_hashes"])


if __name__=="__main__":
    main()

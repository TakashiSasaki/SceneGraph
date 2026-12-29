"""Look beyond exactly periodic endings of Gemma's archived TUM graph outputs."""
import argparse
from collections import Counter,defaultdict
import gzip
import json
import re

from direct_patterns import numeric, STRING, structure
from generation_limits import audit, check, complete_objects, td, tsv, unique, write_or_verify
from tum_text_periods import wider, inside_field


def repeated_word(text):
    """Largest count of one ASCII letter sequence in one label, color or text value."""
    best = (0,0,"-","-")
    for m in STRING.finditer(text):
        chunk = m[2]
        words = Counter(re.findall("[a-z]+",chunk.lower()))
        if words:
            word,n = words.most_common(1)[0]
            best = max(best, (n,len(chunk),m[1],word))
    return best


def numbered_edges(edges):
    """Longest consecutive increase by one in subject ID for a fixed predicate and parent."""
    best = current = 0
    prev = None
    for e in edges:
        key = (e["predicate"],e["object_id"])
        v = int(e["subject_id"][1:])
        current = current+1 if prev==(key,v-1) else 1
        prev = (key,v)
        best = max(current,best)
    return best


def analyze(r, p, rec, validate=False, cases=None):
    check(all(r[k]==rec[k] for k in ("task","run","attempt")) and
          r["response"]==audit.digest(rec["raw"].encode()),"source mismatch")
    text = json.loads(rec["raw"])["choices"][0]["message"]["content"]
    check(audit.digest(text.encode())==r["body"],"response content mismatch")
    span,copies,width = wider(text)
    field = inside_field(text,span)
    check((span,copies,width,field)==(int(p["span"]),int(p["copies"]),int(p["width"]),p["field"]),
          "changed period classification")
    n,length,token_field,word = repeated_word(text)
    sequence = numeric(text,True)
    items = list(complete_objects(text))
    nodes = [value for k,value in items if k=="nodes"]
    edges = [value for k,value in items if k=="edges"]
    check(int(r["complete_edges"])==len(edges) and int(r["complete_nodes"])==len(nodes),
          "changed structural parsing")
    objects = structure(nodes,edges,"G",validate)
    ids = {obj["id"] for obj in nodes}
    used = {e[k] for e in edges for k in ("subject_id","object_id")}
    row = dict(clip=r["clip"],frame=r["frame"],task=r["task"],attempt=r["attempt"],
                outcome=r["outcome"],boundary=r["boundary"],generated=r["generated"],spare=r["spare"],
                exact_field=field,period=width,copies=copies,**sequence,
                occurrences=n,value_chars=length,word_field=token_field,word=word,
                consecutive_subjects=numbered_edges(edges),nodes=len(nodes),edges=len(edges),
                endpoint_ids=len(used),not_written=len(used-ids),blocked=objects["prefix_blocked"],
                node_run=r["node_run"],top_edge=r["top_edge"])
    if cases is not None and r["outcome"]=="truncated" and not width:
        fields = ("clip","frame","attempt","boundary","generated","spare","nodes","edges",
                  "consecutive_subjects","not_written","counter","occurrences","word","blocked")
        cases.append(dict(((k,row[k]) for k in fields),blank=objects["blank"],
                          degenerate=objects["degenerate"],outside=objects["outside"],
                          other=objects["duplicate_or_bad"],unique_boxes=len({tuple(n["bbox"]) for n in nodes}),
                          distinct_edges=len({(e["subject_id"],e["predicate"],e["object_id"]) for e in edges})))
    return row


def scan(n,validate,cases=None):
    base = td.BASE/"paired"/f"through-{n}"
    calls = [r for r in td.rows(base/"calls.tsv.gz") if r["condition"]=="R1-G"]
    period = unique(td.rows(base/"period-calls.tsv.gz"),"attempt")
    index = unique(calls,"attempt")
    check(Counter(r["clip"] for r in calls)=={c:td.CLIPS[c] for c in td.indices(n)}, "different TUM sample")
    selected = {}
    for clip in td.indices(n):
        src = td.where("G",clip)/"responses.jsonl.gz"
        with gzip.open(src,"rb") as f:
            for rec in map(json.loads,f):
                key = rec["attempt"]
                if (key,) not in index:
                    continue
                r = index[key,]
                check(key not in selected and clip==r["clip"] and
                      src.relative_to(audit.ROOT).as_posix()==r["raw_file"],"wrong source clip")
                selected[key] = analyze(r,period[key,],rec,validate,cases)
    check(len(selected)==len(calls),"missing graph")
    return [selected[r["attempt"]] for r in calls]


def aggregate(rows):
    by = defaultdict(list)
    for r in rows:
        for clip in ("all",r["clip"]):
            by[clip,r["outcome"]].append(r)
    for (clip,outcome),a in sorted(by.items()):
        def count(fn):
            return sum(bool(fn(x)) for x in a)
        yield dict(clip=clip,outcome=outcome,frames=len(a),
                   periodic=count(lambda r:r["period"]),in_label=count(lambda r:r["exact_field"]=="label"),
                   in_text=count(lambda r:r["exact_field"]=="text"),without_period=count(lambda r:not r["period"]),
                   numbered=count(lambda r:r["counter"]),numbered_no_period=count(lambda r:r["counter"] and not r["period"]),
                   longest_counter=max(r["counter"] for r in a),max_word=max(r["occurrences"] for r in a),
                   longest_subject_run=max(r["consecutive_subjects"] for r in a),
                   blocked=count(lambda r:r["blocked"]))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--through",type=int,required=True,choices=range(3,7))
    p.add_argument("--validate",action="store_true")
    p.add_argument("--write",action="store_true")
    args = p.parse_args()
    cases = []
    rows = scan(args.through,args.validate,cases)
    check(len(cases)==sum(r["outcome"]=="truncated" and not r["period"] for r in rows), "missing exception")
    base = td.BASE/"paired"/f"through-{args.through}"
    write_or_verify(base,{"pattern-summary.tsv":tsv(list(aggregate(rows))),
                          "pattern-details.tsv.gz":tsv(rows),"nonperiodic.tsv":tsv(cases)},args.write)


if __name__=="__main__":
    main()

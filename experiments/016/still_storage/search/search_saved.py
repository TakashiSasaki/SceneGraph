"""Compare one and three evidence cards on unmodified single-image graphs."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
S = HERE.parent
sys.path.insert(0,str(S/"visibility"))
import detail as d
from detail import c,m,digest,packed,require,save_or_check,sha,stream_rows

INPUTS = {"all":"baseline", "transfer":"transfer", "vocabulary":"vocabulary/plan", "subject":"transfer"}
METHODS = dict(all=14,transfer=12,vocabulary=16,subject=12)
POLICIES = ("top1","top3","single_route","hint")
TOTAL = ("available","has_candidate","shown","cards","target","guided","guides","first","full",
         "review","review_cards","bad_first","bad_path","bad_cards","ambiguous","cycles")
MODES = dict(current=("all","transfer","vocabulary"),subject=("subject",))


def lines(rows):
    return gzip.compress(b"".join(packed(x)+b"\n" for x in rows),mtime=0)


def plan():
    refs,qs = c.refs()
    where = {q["image"]:q for q in qs if q["kind"]=="where"}
    require(len(where)==len(refs)==24 and where.keys()==refs.keys() and len(qs)==36 and
            len({q["id"] for q in where.values()})==24, "questions")
    sources = {r["id"]:r for r in stream_rows(S/"panel/inputs.jsonl")}
    require(sources.keys()==refs.keys() and len({r["sha256"] for r in sources.values()})==24, "inputs")
    scenes = Counter((r["medium"],r["scene"]) for r in refs.values())
    require(len(scenes)==16 and all(v==(2 if a=="real" else 1) for (a,_),v in scenes.items()), "sites")
    tasks = []
    for family,folder in INPUTS.items():
        units = list(stream_rows(S/folder/"units.jsonl"))
        keys = [(u["id"],u.get("condition",u.get("arm"))) for u in units]
        codes = {k for i,k in keys}
        require(len(codes)==METHODS[family] and len(keys)==len(set(keys))==24*len(codes) and
                set(keys)=={(i,k) for i in where for k in codes}, "incomplete "+family)
        for i,k in sorted(keys):
            q = where[i]
            for policy in POLICIES:
                tasks.append(dict(family=family,image=i,sha256=sources[i]["sha256"],condition=k,
                                  question=q["id"],policy=policy))
    return refs,qs,tasks


def supports(node,code,hint):
    if code and not m.code_in(node,code):
        return False
    if hint in m.COLORS:
        return bool(m.COLORS[hint].intersection(re.findall(r"\w+",m.norm(node.get("color")))))
    return True


def candidates(g,label,code,hint,adjacent):
    """No reference or target identifiers are available to routing."""
    nodes = {n["id"]:n for n in g["nodes"]}
    order = m.rank_query(g["nodes"],label,code,hint)
    edges = {(e["subject_id"],e["predicate"],e["object_id"]) for e in g["edges"] if e["predicate"] in m.ASKED}
    cards = []
    for rank,key in enumerate(order[:3],1):
        path,links,status = m.route(key,edges,adjacent)
        cards.append(dict(rank=rank,path=path,links=links,status=status,hint_ok=supports(nodes[key],code,hint),
                          boxes=[nodes[k]["bbox"] for k in path]))
    return order,cards


def select(cards,policy):
    require(policy in POLICIES,"unsupported policy")
    if policy=="top3":
        return cards
    if policy=="single_route":
        valid = [x for x in cards if x["status"]=="answered"]
        return valid if len(valid)==1 else []
    return cards[:1] if policy=="top1" or cards and cards[0]["hint_ok"] else []


def judge(card,expected,predicates,complete):
    path,links = card["path"],card["links"]
    target = path[0]==expected[0]
    guide = card["status"]=="answered"
    first = guide and path[:2]==expected[:2] and links[0]==predicates[0]
    full = first and path[:len(expected)]==expected and links[:len(predicates)]==predicates and (
        not complete or len(path)==len(expected))
    return dict(rank=card["rank"],target=target,guide=guide,first=first,full=full,
                review=not complete and guide and not full,bad_first=complete and guide and not first,
                bad_path=complete and guide and not full)


def result(cards,selected,expected,predicates,complete,ok):
    values = [judge(card,expected,predicates,complete) for card in selected]
    def count(field):
        return sum(r[field] for r in values)
    stats = dict(available=int(ok),has_candidate=int(bool(cards)),shown=int(bool(values)),cards=len(values),
                 guides=count("guide"),review_cards=count("review"),bad_cards=count("bad_path"),
                 ambiguous=sum(c["status"]=="ambiguous" for c in selected),
                 cycles=sum(c["status"]=="cycle" for c in selected))
    for field in ("target","guide","first","full","review","bad_first","bad_path"):
        stats["guided" if field=="guide" else field] = int(count(field)>0)
    require(set(stats)==set(TOTAL) and stats["full"]<=stats["first"]<=stats["guided"] and
            stats["guides"]==count("full")+stats["review_cards"]+stats["bad_cards"],"guide totals")
    return stats,values


def audit(g,ref,questions,prior):
    q, = (r for r in questions if r["kind"]=="where")
    order,cards = candidates(g,q["label"],q["code"],q["hint"],q["predicates"][0]=="left_of")
    chosen = {p:select(cards,p) for p in POLICIES}
    original = m.score(g,ref,questions,.5)
    require(packed(original)==packed(prior),"original graph or score changed")
    old, = (a for a in original["answers"] if a["id"]==q["id"])
    require(ref["complete"]==(ref["medium"]=="synthetic") and old["candidate_order"]==order,"order")
    predictions,tables = {},{}
    for policy,selection in chosen.items():
        counts,values = result(cards,selection,old["expected"],q["predicates"],ref["complete"],g["outcome"]=="ok")
        tables[policy],predictions[policy] = counts,values
    base = tables["top1"]
    for k,old_k in (("target","found"),("guided","guide"),("first","first"),("full","full"),
                    ("bad_first","misdirected"),("bad_path","wrong_chain")):
        require(base[k]==old[old_k], "top1 mismatch "+k)
    require(base["review"]==(old["status"]=="needs_review") and
            tables["top3"]["target"]==old["found3"], "candidate mismatch")
    if cards:
        require(cards[0]["path"]==old["reported"] and cards[0]["links"]==old["relations"],"route drift")
    trace = dict(order=order,cards=cards,expected=old["expected"],predicates=q["predicates"],
                 query={k:q[k] for k in ("ja","label","code","hint")},
                 nodes=[n for n in g["nodes"] if any(n["id"] in v["path"] for v in cards)],
                 predictions=predictions,graph=digest(g))
    return tables,trace


def load(family):
    if family in ("all","transfer"):
        gs,old,src = d.load(family)
        return gs,old,[src/"receipt.json"]
    subject = family=="subject"
    folder = S/("subject_order/reports" if subject else "vocabulary/reports/comparison")
    source = folder/("receipt.json" if subject else "evidence.json")
    seal = json.loads(source.read_bytes())
    require(all(sha(folder/k)==v for k,v in seal["files"].items()),"artifact mismatch")
    gs,scores = (c.unpack(folder/(k+".jsonl.gz")) for k in ("graphs","details"))
    paths = [source]
    if subject:
        prior = S/"reports/transfer/receipt.json"
        require(sha(prior)==seal["prior"] and seal["responses"]==4829 and
                len(scores)==len(gs)==seal["graphs"]==864,"subject proof")
        paths.append(prior)
        gs = [g["graph"] for g in gs if g["variant"]=="subject"]
        scores = [{k:v for k,v in r.items() if k!="variant"} for r in scores if r["variant"]=="subject"]
    else:
        receipt = folder/"receipt.json"
        require(sha(receipt)==seal["scores"] and digest(gs)==seal["graphs"] and all(
            sha(folder/k)==v for k,v in json.loads(receipt.read_bytes())["sha256"].items()), "vocabulary proof")
        paths.append(receipt)
    old = {(r["id"],r["condition"]):r for r in scores}
    require(len(gs)==len(old)==len(scores)==METHODS[family]*24 and
            {(g["id"],g["condition"]) for g in gs}==old.keys(),"missing output")
    return gs,old,paths

def summarize(details):
    results,changes = [],[]
    batches = defaultdict(list)
    for row in details:
        batches[row["family"],row["condition"],row["medium"]].append(row)
    for (family,cond,medium),rows in sorted(batches.items()):
        group = dict(family=family,condition=cond,medium=medium)
        def get(policy):
            batch = [r for r in rows if r["policy"]==policy]
            panel = {r["image"]:r for r in batch}
            require(len(batch)==len(panel)==(16 if medium=="real" else 8),"wrong denominator")
            return panel
        base = get("top1")
        for policy in POLICIES:
            other = get(policy)
            require(other.keys()==base.keys(),"unpaired")
            totals = {field:sum(r[field] for r in other.values()) for field in TOTAL}
            for field in ("target","guided","first","full","review","bad_first","bad_path"):
                gain = [k for k in sorted(base) if other[k][field]>base[k][field]]
                loss = [k for k in sorted(base) if other[k][field]<base[k][field]]
                totals[field+"_gain"],totals[field+"_loss"] = len(gain),len(loss)
                if policy!="top1":
                    changes.append(dict(**group,policy=policy,metric=field,
                                        gain="|".join(gain) or "-",loss="|".join(loss) or "-"))
            results.append(dict(**group,policy=policy,images=len(base),**totals))
    return results,changes


def run(mode,save):
    refs,questions,tasks = plan()
    ledger = HERE/"plan.tsv.gz"
    save_or_check(ledger,gzip.compress(c.as_tsv(tasks),mtime=0),save and mode=="plan")
    if mode=="plan":
        print("plan",len(tasks),sha(ledger))
        return
    grouped = defaultdict(list)
    for q in questions:
        grouped[q["image"]].append(q)
    selected = [t for t in tasks if t["family"] in MODES[mode]]
    def key(family,i,cond,policy):
        return family,i,cond,policy
    expected = {key(t["family"],t["image"],t["condition"],t["policy"]):t for t in selected}
    paths = [Path(__file__),Path(c.__file__),Path(m.__file__),Path(d.__file__),S/"evaluation/lock.json",
             S/"panel/inputs.jsonl",HERE/"PROTOCOL.md",ledger]
    details,traces = [],[]
    for family in MODES[mode]:
        gs,old,files = load(family)
        paths.extend(files)
        paths.append(S/INPUTS[family]/"units.jsonl")
        for g in sorted(gs,key=lambda x:(x["condition"],x["id"])):
            i,cond = g["id"],g["condition"]
            values,proof = audit(g,refs[i],grouped[i],old[i,cond])
            meta = dict(medium=refs[i]["medium"],scene=refs[i]["scene"],outcome=g["outcome"])
            for policy,row in values.items():
                item = expected.pop(key(family,i,cond,policy))
                require(item["sha256"]==g["image"],"wrong source photograph")
                details.append(dict(**item,**meta,**row))
            traces.append(dict(family=family,condition=cond,image=i,question=item["question"],
                               sha256=item["sha256"],**meta,**proof))
    require(not expected and len(selected)==len(details)==4*len(traces),"coverage")
    summary,changes = summarize(details)
    out = {"summary.tsv":c.as_tsv(summary),"changes.tsv":c.as_tsv(changes),
           "cases.tsv.gz":gzip.compress(c.as_tsv(details),mtime=0),"evidence.jsonl.gz":lines(traces)}
    seal = dict(mode=mode,graphs=len(traces),cases=len(details),methods=len(summary)//8,
                sources={p.relative_to(S).as_posix():sha(p) for p in paths},
                files={k:digest(v) for k,v in out.items()})
    out["receipt.json"] = packed(seal)+b"\n"
    for k,v in out.items():
        save_or_check(HERE/"reports"/mode/k,v,save)
    print(mode,len(traces),len(details),len(summary),digest(seal))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("plan",*MODES))
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    run(args.mode,args.save)

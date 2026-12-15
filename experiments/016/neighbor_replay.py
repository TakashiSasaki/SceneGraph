"""Pair diagnostics with geometric correspondence before and after row filtering."""
from collections import Counter,defaultdict
import gzip
import json
from pathlib import Path
import render_neighbors as n
from render_neighbors import HERE,ROOT,NAME,read,sha,require,digest,s,packed,stored


def ids(record,matches):
    answer={}
    for a,b,x,y,tag in record["details"]:
        require(matches.get(a)==x and matches.get(b)==y,"assignment drift")
        answer[(a,b)]=(x,y,tag)
    return answer


def replay():
    lock=read(ROOT/"lock.json")
    summary=read(HERE/"measurements"/(NAME+".json"))
    require(summary["lock"]==sha(ROOT/"lock.json") and sha(ROOT/"cases.jsonl.gz")==summary["details"] and
            sha(ROOT/"graphs.jsonl.gz")==lock["predictions"],"source archive drift")
    require(all(sha(HERE/f)==v for f,v in lock["config"]["code"].items()),"program drift")
    def records(file):
        return map(json.loads,gzip.decompress((ROOT/file).read_bytes()).splitlines())
    samples=[]
    counts=defaultdict(Counter)
    frames={clip:s.reference(clip) for clip in n.SHELVES}
    for r,case in zip(records("graphs.jsonl.gz"),records("cases.jsonl.gz"),strict=True):
        require(all(r[k]==case[k] for k in ("frame","clip","condition")),"misaligned source")
        clip=r["clip"]
        if clip not in n.SHELVES:
            continue
        frame=frames[clip][r["frame"]]
        require(digest(frames[clip])==summary["truth"][clip],"frame drift")
        index=sorted(v["time"] for v in frames[clip].values()).index(frame["time"])
        spec=s.read(s.DATA/f"{clip}_{index:08d}.json")
        layout=n.layout(spec)
        require(s.correspondence(r,frame)==case["match"],"original assignment")
        inv=frame["inv"]
        by_pos={v:k for k,v in layout.items()}
        for mode in n.MODES:
            name=mode+"/front"
            pr=r["nearby"][name]
            selected={a:r["nodes"][a] for g in pr["rows"] for a in g}
            require(len(selected)==sum(map(len,pr["rows"])),"duplicate node")
            require(all(p[1]=="next_to" for p in r["nearby"][mode+"/unknown"]["pairs"]) and
                    {tuple(sorted([a,b])) for a,_,b,_ in pr["pairs"]}==
                    {(a,b) for a,_,b,_ in r["nearby"][mode+"/unknown"]["pairs"]},"direction leak/loss")
            old=case["methods"][name]
            before=ids(old,case["match"])
            mapping=s.correspondence(dict(nodes=selected),frame)
            new=n.assess_nearby(pr,mapping,layout,set(frame["boxes"]))
            after=ids(new,mapping)
            require(set(before)==set(after),"proposals changed")
            by_group=Counter(new["counts"])
            by_group["before_ok"]=old["counts"].get("ok",0)
            changed=[]
            for (a,b),(x,y,tag) in after.items():
                prev=before[(a,b)]
                if prev!=(x,y,tag):
                    by_group["different_match"]+=1
                if prev[2]=="ok" and tag!="ok":
                    by_group["loss"]+=1
                if prev[2]!="ok" and tag=="ok":
                    by_group["gain"]+=1
                if tag=="ok":
                    same=all(selected[k]["category"]==inv[o]["category"] for k,o in [(a,x),(b,y)])
                    by_group["both_categories"]+=int(same)
                    by_group["both_labels"]+=int(all(selected[k]["label"]==inv[o]["category"] for k,o in [(a,x),(b,y)]))
                lost=[]
                if tag=="nonconsecutive":
                    (row,p),(_,q)=layout[x],layout[y]
                    lost=[by_pos[(row,i)] for i in range(min(p,q)+1,max(p,q))]
                    by_group["visible_intervening"]+=int(any(i in frame["boxes"] for i in lost))
                changed.append(dict(a=a,b=b,prev=prev,current=[x,y,tag],intervening=lost))
            require(by_group["before_ok"]+by_group["gain"]-by_group["loss"]==by_group["ok"],"bad changes")
            for group in ("all","shelf" if spec["scene"]==0 else "books","wide" if spec["view"]==0 else "close"):
                counts["/".join([r["condition"],mode,group])].update(by_group)
            samples.append(dict(frame=r["frame"],clip=clip,condition=r["condition"],mode=mode,
                                after=mapping,counts=by_group,pairs=changed))
    require(len(samples)==432,"incomplete")
    for key,c in counts.items():
        if key.endswith("/all"):
            require(c["before_ok"]==summary["counts"][key.replace("/all","/front/all")]["ok"],"wrong baseline")
            print(key," ".join(f"{k}={c[k]}" for k in
                        ["before_ok","ok","gain","loss","unresolved","both_categories","both_labels",
                         "level_ok","ok_level","nonconsecutive","visible_intervening"]))
    blob=gzip.compress(b"".join(packed(x)+b"\n" for x in samples),mtime=0)
    stored(ROOT/"after.jsonl.gz",blob)
    stored(HERE/"measurements/neighbor-replay-v1.json",packed(dict(counts=counts,details=digest(blob),
              baseline=sha(HERE/"measurements"/(NAME+".json")),code=sha(Path(__file__))))+b"\n")


if __name__=="__main__":
    replay()

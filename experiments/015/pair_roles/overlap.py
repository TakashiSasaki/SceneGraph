"""Audit potential overlap with X06/X07. Compare prompts, crops and schemas, never run a model."""
import argparse
import json
from baseline import HERE, EXP, ROOT, collect, digest, g, ec, payload_sha, variants, require, sha
from detector_extras import fixed_pairs
from solo_extras import _pair_cases


def audit():
    s,units,_ = collect()
    selected = {u["parent"]:u for u in units}
    gt,_ = ec.targets(s)
    output = {}
    for m in "QG":
        matching = []
        planned = 0
        for src,target in zip(s.config["sources"],gt,strict=True):
            ident = target["id"]
            raw = (ROOT/src["path"]).read_bytes()
            nodes = ec.pools(s,target,True)[0]["O"+m]
            for pair in fixed_pairs(ident,nodes):
                planned += 1
                key = g.link_id(m,"P",ident,"O"+m,pair)
                if key not in selected:
                    continue
                u = selected[key]
                original = {mode:payload_sha(spec,u["data"]) for mode,spec,meta in variants(u["spec"],u["meta"])}
                extra = {}
                for family,variant,stage,spec,image,meta in _pair_cases(m,ident,raw,pair):
                    if (family,variant) in (("X06","list"),("X07","swap-id"),("X07","reverse-input"),
                                            ("X07","reverse-predicate")):
                        extra[family+"-"+variant] = payload_sha(spec,image)
                require(len(extra)==4,"X07 protocol changed")
                exact = [[a,b] for a,x in original.items() for b,y in extra.items() if x==y]
                matching.append(dict(parent=key,case=u["id"],ours=original,other=extra,equal=exact))
        output[m] = dict(fixed_sample_pairs=planned,intersecting_pairs=len(matching),
                         same_new_calls=sum(a!="original" for row in matching for a,b in row["equal"]),
                         rows=matching)
    return dict(scope="Prospective X06/X07 dev8 subset only; no inference or task reuse",result=output,
                scripts={p.name:sha(p) for p in (HERE/"overlap.py",EXP/"solo_extras.py",EXP/"detector_extras.py")})


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    result = audit()
    data = (json.dumps(result,indent=2,sort_keys=True)+"\n").encode()
    path = HERE/"reports/overlap.json"
    if p.parse_args().save:
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as f:
            f.write(data)
    require(path.read_bytes()==data,"overlap audit differs")
    for m,s in result["result"].items():
        print(m,s["fixed_sample_pairs"],s["intersecting_pairs"],s["same_new_calls"],
              [r["equal"] for r in s["rows"]])

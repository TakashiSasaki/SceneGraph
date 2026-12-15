"""Post-hoc truncation control. Use the original image index; only encode new full-character text pieces."""
from pathlib import Path
import os
import argparse
from video_index import (HERE, EXP, LOCAL, MODEL, BATCH, OUT, setup, load, require, read, fixed, lock, sha, digest,
                         validate, np, blob, utc, rerank)
from search import RANK, FORMS, replay, questions
from probe_segments import segment, LIMIT

os.environ["OMP_THREAD_LIMIT"]="2"
SUPP=HERE/"whole"
METHODS=("mean","max")


def settings():
    return dict(program=sha(Path(__file__)),splitter=sha(EXP/"probe_segments.py"),
                primary=sha(RANK/"complete.json"),index=sha(OUT/"complete.json"),limit=LIMIT,
                methods=list(METHODS),exploratory=True)


def prepare():
    require(setup()==read(OUT/"settings.json")["settings"],"encoder setup")
    models=rerank.init_models(MODEL)
    require(all(q.device.type=="cpu" for q in models[1].parameters()),"non CPU")
    def length(s):
        return len(models[0](s,padding=False,truncation=False,verbose=False)["input_ids"])
    parts=[]
    unique=set()
    for r in questions():
        split=segment(r["text"],length)
        if len(split)>1:
            unique.update(split)
        parts.append(dict(key=r["key"],pieces=split,lengths=[length(s) for s in split]))
    inputs=sorted(unique,key=lambda s:digest(s.encode()))
    plan=dict(parts=parts,inputs=inputs)
    fixed(SUPP/"parts.json",plan)
    vec=np.concatenate([rerank.vectors(models,"captions",inputs[i:i+BATCH]) for i in range(0,len(inputs),BATCH)])
    validate(vec,len(inputs))
    fixed(SUPP/"pieces.npz",blob(text=vec))
    print(len(inputs),"new inputs",sum(len(x["pieces"])>1 for x in parts),"long questions",flush=True)


def calculate():
    frames,vectors=load()
    plan=read(SUPP/"parts.json")
    with np.load(SUPP/"pieces.npz",allow_pickle=False) as data:
        vec=data["text"]
    validate(vec,len(plan["inputs"]))
    with np.load(RANK/"vectors.npz",allow_pickle=False) as data:
        main=data["text"]
    direct=questions()
    validate(main,len(direct))
    by_text=dict(zip(plan["inputs"],vec,strict=True))
    coords=np.asarray([r["key"] for r in frames])
    order=np.argsort(coords)
    images=vectors[order].astype("float64")
    ranks={method:[] for method in METHODS}
    for item,prompt,v in zip(plan["parts"],direct,main,strict=True):
        require(item["key"]==prompt["key"] and "".join(item["pieces"])==prompt["text"]
                and len(item["pieces"])==len(item["lengths"]) and 0<max(item["lengths"])<=LIMIT,
                "piece reconstruction")
        snippets=[v] if len(item["pieces"])==1 else [by_text[s] for s in item["pieces"]]
        cos=np.stack([images@piece.astype("float64") for piece in snippets])
        for method,values in (("mean",cos.mean(axis=0)),("max",cos.max(axis=0))):
            require(np.isfinite(values).all(),"bad similarities")
            ranks[method].append(order[np.lexsort((coords[order],-values))])
    return {k:np.stack(v).astype("int32") for k,v in ranks.items()}


def build():
    with lock(LOCAL/"writer.lock"):
        require(not (SUPP/"complete.json").exists(),"sealed supplementary run")
        replay()
        fixed(SUPP/"settings.json",settings())
        if not (SUPP/"pieces.npz").exists():
            prepare()
        fixed(SUPP/"order.npz",blob(**calculate()))
        keys=("settings.json","parts.json","pieces.npz","order.npz")
        fixed(SUPP/"complete.json",dict(files={k:sha(SUPP/k) for k in keys},utc=utc()))


def verify(save):
    frames,primary=replay()
    receipt=read(SUPP/"complete.json")
    require(read(SUPP/"settings.json")==settings() and all(sha(SUPP/k)==v for k,v in receipt["files"].items()),
            "changed supplementary run")
    ranks=calculate()
    with np.load(SUPP/"order.npz",allow_pickle=False) as data:
        require(all(np.array_equal(data[m],ranks[m]) for m in METHODS),"changed ranks")
    from score_video import annotated,measure,aggregate,tsv
    lookup={digest(q[form].encode()):(q,form) for q in annotated()[0] for form in FORMS}
    cases=[]
    for i,part in enumerate(read(SUPP/"parts.json")["parts"]):
        q,form=lookup[part["key"]]
        for method in METHODS:
            ordered=[frames[j] for j in ranks[method][i]]
            if len(part["pieces"])==1:
                require([r["key"] for r in ordered]==primary[i]["order"],"single-piece control")
            cases.append(measure(q,form+"_"+method,"all",ordered))
    for name,table in (("cases.tsv",cases),("summary.tsv",aggregate(cases))):
        if save:
            fixed(SUPP/name,tsv(table))
        require((SUPP/name).read_bytes()==tsv(table),"changed secondary table")
    print("checked",len(cases),"supplementary rankings")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=["build","verify"])
    action=cli.parse_args().action
    if action=="build":
        build()
    verify(action=="build")

"""Check the amount of output and examine changed graph fields without scoring correctness."""
import argparse
import base64
import gzip
import json
from pathlib import Path

import compare as c

TEXTS=c.HERE/"direct-pc.json.gz"


def originals(archives):
    texts={}
    if archives:
        with c.ExitStack() as ctx:
            src=c.reference(archives,ctx)
            for r in c.direct_pc():
                a=r["attempt"]
                raw=src(f"raw/{a[:2]}/{a}/response.bin")
                texts[a]=json.loads(raw)["choices"][0]["message"]["content"]
    else:
        texts=json.loads(gzip.decompress(TEXTS.read_bytes()))
    c.check(len(texts)==16 and all(c.sha(texts[r["attempt"]].encode())==r["pc"]["text"]
                                   for r in c.direct_pc()),"changed PC graph")
    return texts


def without_rectangles(graph):
    c.check(set(graph)=={"nodes","edges"} and all(set(n)=={"id","label","bbox"} for n in graph["nodes"]),
            "graph schema")
    return [(x["id"],x["label"]) for x in graph["nodes"]],graph["edges"]


def fields(side,answers):
    out=[]
    for raw,r in zip(answers,c.direct_pc(),strict=True):
        a=r["attempt"]
        c.check(raw["attempt"]==a,"wrong PC request")
        other=json.loads(base64.b64decode(raw["raw"],validate=True))["choices"][0]["message"]["content"]
        pc,col=map(json.loads,(side[a],other))
        x,y=without_rectangles(pc),without_rectangles(col)
        difference=("identical" if side[a]==other else "format" if pc==col else
                    "boxes" if x==y else "labels_or_edges")
        out.append(dict(model=r["model"],image=r["image"],attempt=a,pc_nodes=len(x[0]),colab_nodes=len(y[0]),
                        pc_edges=len(x[1]),colab_edges=len(y[1]),same_id_labels=x[0]==y[0],same_edges=x[1]==y[1],
                        difference=difference))
    return out


def restrict(rows):
    data=[]
    for task in ("serial","direct"):
        for model in ("Q","G","QG"):
            group=[r for r in rows if r["mode"]==task and r["model"] in model]
            for subset in ("all","same_counts","same_text","both"):
                sample=[r for r in group if subset=="all" or
                        ((r["same_counts"] and r["same_text"]) if subset=="both" else r[subset])]
                s,t=[sum(r[key]["http_s"] for r in sample) for key in ("pc","colab")]
                data.append(dict(task=task,model=model,subset=subset,n=len(sample),
                                 pc_s=s,colab_s=t,pc_speed_ratio=t/s if s else "-"))
    return data


def verify(rid,archives=None,write=False):
    root=c.HERE/"records"/rid
    pc=json.loads(gzip.decompress(c.PC.read_bytes()))
    c.compare_pc(pc)
    c.audit(rid,pc)
    texts=originals(archives)
    if write and not TEXTS.exists():
        c.check(archives,"get the original PC replies first")
        c.frozen(TEXTS,gzip.compress(c.encoded(texts),mtime=0),True)
    c.check(gzip.decompress(TEXTS.read_bytes())==c.encoded(texts),"PC response content changed")
    direct=c.read(root/"direct.json")
    checks=fields(texts,direct)
    segments=c.join(pc,c.read(root/"trace.json"),(root/"responses.b64.gz").read_bytes())
    segments+=c.join_direct(direct,c.read(root/"result.json")["outputs"]["direct_seconds"])
    subset=restrict(segments)
    c.frozen(root/"equal-length.tsv",c.tsv(subset),write)
    c.frozen(root/"direct-fields.tsv",c.tsv(checks),write)
    print(rid,len(checks),"whole images",sum(r["difference"]=="identical" for r in checks),
          "identical",sum(r["difference"]=="boxes" for r in checks),"boxes only")
    for row in subset:
        if row["model"]=="QG" and row["subset"]=="same_counts":print(row)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives",type=Path)
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    records=sorted((c.HERE/"records").glob("sg022-*/receipt.json"))
    c.check(records,"no Colab runs")
    for receipt in records:verify(receipt.parent.name,args.archives,args.write)

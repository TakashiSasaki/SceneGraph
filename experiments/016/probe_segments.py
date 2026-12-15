"""Post-hoc truncation check. Keep the registered run immutable and pool over text chunks."""
from pathlib import Path
from collections import defaultdict
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent/"independent_media/probe_eval"))
import rank as p
import numpy as np

SOURCE=p.run_folder("probe-v1")
METHODS=["head_ja","tail_ja","mean_ja","max_ja","mean_en"]
LIMIT=64

def segment(s,length):
    # Each chunk is tokenized independently, preserving complete Unicode characters.
    result=[]
    i=0
    while i<len(s):
        end=i+1
        while end<len(s) and length(s[i:end+1])<=LIMIT:
            end+=1
        part=s[i:end]
        if length(part)>LIMIT:
            raise ValueError("no valid boundary")
        result.append(part)
        i=end
    if "".join(result)!=s or not result:
        raise ValueError("incomplete prompt")
    return result


def setup():
    plan=p.verified_plan()
    frozen=p.load(SOURCE/"complete.json")
    for name,sha in frozen["files"].items():
        p.require(p.digest(SOURCE/name)==sha,"corrupted parent")
    keys=plan["configuration"]["image_sha256"]
    p.require(keys==p.load(SOURCE/"manifest.json")["image_order"],"unpaired images")
    qs=p.prompts(p.rows(p.QUESTIONS),p.rows(p.HERE/"english.jsonl"))
    return qs,keys


def split(qs):
    sys.path[:0]=[str(p.EXP/".local/encoder")]
    from transformers import AutoTokenizer
    tok=AutoTokenizer.from_pretrained(str(p.ROOT/".local/weights/016"/p.SIGLIP),local_files_only=True)
    def length(s):
        return len(tok(s,padding=False,truncation=False,verbose=False)["input_ids"])
    return [dict(query_id=q["query_id"],form=q["form"],ja=segment(q["ja"],length),
                 en=segment(q["en"],length)) for q in qs]


def rankings(folder,keys,parts):
    images=np.load(SOURCE/"images.npy",allow_pickle=False)
    emb=np.load(folder/"chunks.npy",allow_pickle=False)
    cursor=0
    reference_en=np.load(SOURCE/"siglip_en.npy",allow_pickle=False)
    for idx,row in enumerate(parts):
        nj,ne=len(row["ja"]),len(row["en"])
        p.require(ne==1,"changed English control")
        seg=emb[cursor:cursor+nj]
        s=seg@images.T
        en=emb[cursor+nj]
        p.require(np.allclose(en,reference_en[idx],rtol=2e-4,atol=1e-5),"English control embedding differs")
        cursor+=nj+ne
        for method,v in zip(METHODS,[s[0],s[-1],s.mean(0),s.max(0),images@en],strict=True):
            scored=dict(zip(keys,v.tolist(),strict=True))
            order=p.ordered(scored)
            yield dict(query_id=row["query_id"],form=row["form"],method=method,
                       order=order,scores=[scored[k] for k in order])
    p.require(cursor==len(emb),"extra chunks")


def metadata():
    return dict(parent_sha256=p.digest(SOURCE/"complete.json"),code_sha256=p.digest(Path(__file__)),
                methods=METHODS,limit=LIMIT,scope="Exploratory follow-up to the Japanese truncation finding")


def infer(folder):
    qs,keys=setup()
    p.check_weights()
    folder.mkdir(parents=True,exist_ok=False)
    p.create(folder/"manifest.json",dict(**metadata(),start=p.now()))
    parts=split(qs)
    p.create(folder/"chunks.json",parts)
    texts=[s for row in parts for lang in ["ja","en"] for s in row[lang]]
    import torch
    torch.manual_seed(p.SEED)
    torch.set_num_threads(2)
    timing={}
    _,counts=p.encode(folder,p.SIGLIP,{"chunks":texts},{},timing)
    p.require(not any(t["truncated"] for t in counts["chunks"]),"unexpected truncation")
    p.create(folder/"counts.json",counts)
    result=list(rankings(folder,keys,parts))
    p.create(folder/"ranking.json",result)
    p.create(folder/"seal.json",dict(files={k.name:p.digest(k) for k in sorted(folder.iterdir())},
                                     timings=timing,finish=p.now(),n=len(result)))
    print(len(result),"ranks",len(texts),"chunks")

def score(folder):
    qs,keys=setup()
    seal=p.load(folder/"seal.json")
    p.require(set(seal["files"])=={"chunks.json","chunks.npy","counts.json","ranking.json","manifest.json"},
              "missing files")
    for name,sha in seal["files"].items():
        p.require(p.digest(folder/name)==sha,"changed output")
    src=p.load(folder/"manifest.json")
    p.require(all(src[k]==v for k,v in metadata().items()),"different comparison")
    parts=p.load(folder/"chunks.json")
    for q,r in zip(qs,parts,strict=True):
        p.require(q==dict(form=r["form"],query_id=r["query_id"],ja="".join(r["ja"]),en="".join(r["en"])),
                  "unmatched question")
    result=list(rankings(folder,keys,parts))
    p.require(result==p.load(folder/"ranking.json"),"rank mismatch")
    import score as scoring
    prior,ordered_keys=scoring.verify_ranking(SOURCE)
    p.require(keys==ordered_keys,"input change")
    english={(r["query_id"],r["form"]):r["order"] for r in prior if r["method"]=="siglip_en"}
    for r in result:
        if r["method"]=="mean_en":
            p.require(r["order"]==english[r["query_id"],r["form"]],"control order changed")
    frames,answers=scoring.references(keys)
    groups=defaultdict(list)
    for r in prior+result:
        groups[r["form"]+"/"+r["method"]].append(scoring.measure(r,frames,answers[r["query_id"]]))
    summary={s:scoring.summarize(items) for s,items in groups.items()}
    diff={s:scoring.paired(groups[s.split("/")[0]+"/siglip_ja"],items)
          for s,items in groups.items() if s.split("/")[1] in METHODS}
    out=dict(**metadata(),seal=p.digest(folder/"seal.json"),results=summary,paired_ja=diff)
    report=p.EXP/"measurements"/(folder.name+".json")
    if report.exists():
        p.require(out==p.load(report),"different scores")
    else:
        p.create(report,out)
    for k,v in sorted(summary.items()):
        if k.split("/")[1] in METHODS+["siglip_ja"]:
            print(k,*(v["frame"][j] for j in ("top1","top3")),v["clip"]["top1"])


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["infer","score"])
    parser.add_argument("run")
    args=parser.parse_args()
    (infer if args.action=="infer" else score)(p.run_folder(args.run))

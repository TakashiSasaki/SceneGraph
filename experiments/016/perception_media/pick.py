"""Choose by public interaction labels alone. Keep the supervised data separate."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import urllib.request
import zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
DATA=ROOT/".local"/"data"/"perception016"
BASE="https://storage.googleapis.com/dm-perception-test/zip_data/"
AUTH="https://raw.githubusercontent.com/google-deepmind/perception_test/main/README.md"
SOURCES={
 "train_annotations.zip":"9eaa6aad3fabdf4cde4955f333cfddf3b9e6839c5abcb271afa410870f640d78",
 "README.md":"9f739a07616e3f60af0723800d813ca87953496ba9e288fc62b4bfd7578afa85"}
NAMES={46:"Putting something into something",53:"Taking something out of something",
       38:"Pretending to put something into something"}
AUX=(("book","box"),("bottle","box"),("pen","box"),("bag","bag"))


def digest(b):
    return sha256(b).hexdigest()


def pack(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False)+"\n").encode()


def store(path,raw,save):
    if save and not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as out:
            out.write(raw)
    if path.read_bytes()!=raw:
        raise ValueError("byte mismatch "+str(path))


def access(save):
    for name,h in SOURCES.items():
        p=DATA/name
        if not p.exists() and save:
            with urllib.request.urlopen(AUTH if name=="README.md" else BASE+name,timeout=120) as resp:
                raw=resp.read()
            if digest(raw)!=h:
                raise ValueError("upstream changed "+name)
            store(p,raw,True)
        if digest(p.read_bytes())!=h:
            raise ValueError("wrong archive "+name)
    with zipfile.ZipFile(DATA/"train_annotations.zip") as z:
        return json.loads(z.read("all_train.json"))


def eligible(db):
    for vid,x in db.items():
        if x["metadata"]["is_cup_game"]:
            continue
        tracks={o["id"]:o["label"] for o in x["object_tracking"]}
        for a in x["action_localisation"]:
            k=a["label_id"]
            if k not in NAMES or len(a["parent_objects"])!=2:
                continue
            if a["label"]!=NAMES[k]:
                raise ValueError("action id changed")
            if any(i not in tracks for i in a["parent_objects"]):
                continue
            pair=tuple(tracks[i] for i in a["parent_objects"])
            yield vid,k,pair


def choose(db):
    source=list(eligible(db))
    base={v for v,k,p in source if p==("book","bag") and k in (38,53)}
    chosen={v:"book-bag-changes" for v in sorted(base)}
    audit=[]
    for p in AUX:
        label="-".join(p)
        n=Counter(v for v,k,y in source if y==p and k==46 and v not in chosen)
        ranked=sorted(n,key=lambda v:(-n[v],digest(("perception016-v1:"+v).encode())))
        audit.append(dict(family=label,candidates=[[v,n[v]] for v in ranked],used=ranked[:2]))
        if len(n)<2:
            raise ValueError("missing auxiliary video")
        chosen.update({v:label for v in ranked[:2]})
    return chosen,audit


def build(save):
    db=access(save)
    chosen,audit=choose(db)
    videos="".join(v+"\n" for v in sorted(chosen)).encode()
    truth=b"".join(pack(dict(video=v,family=chosen[v],**{k:db[v][k] for k in (
                 "metadata","action_localisation","object_tracking")})) for v in sorted(chosen))
    summary=dict(source=BASE+"train_annotations.zip",documentation=AUTH,credit="Copyright 2022 DeepMind Technologies Limited",
                 license="https://creativecommons.org/licenses/by/4.0/",archive=SOURCES,split="train",
                 n=len(db),selected=chosen,selection=audit,video_ids=digest(videos),reference=digest(truth))
    store(HERE/"selected_ids.txt",videos,save)
    store(HERE/"sampling.json",pack(summary),save)
    store(HERE/".local"/"reference.jsonl",truth,save)
    print(len(db),len(chosen),digest(truth),Counter(chosen.values()))
    print(Counter((p,k) for v,k,p in eligible(db) if v in chosen and p in (("book","bag"),*AUX)))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--save",action="store_true")
    build(p.parse_args().save)

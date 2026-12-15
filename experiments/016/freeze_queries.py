"""Freeze fixed development probes without opening predictions or reference answers."""
from collections import Counter
from frames import lines
from model_inputs import DATASETS, HERE, freeze

TERMS = ["本","棚","箱","机","椅子","キーボード","モニター","引き出し","カップ","ボトル"]
SCOPES = ["1段左区","収納箱","机","天板","上段","C17","C17","小袋1"]


def probes(name):
    if name=="synthetic":
        for q in lines(DATASETS[name][0].parent/"questions.jsonl"):
            q=dict(q,segment=q["scene_id"])
            if "scope" in q:
                # Give the user-specified scope by name, never by the fixture's reference ID.
                del q["scope"]
                q["scope_name"]=SCOPES[int(q["scene_id"][1:])-1]
                q["text"]=q["scope_name"]+"に紫色の手袋はあるか"
                q["target"]="紫色の手袋"
            yield q
    else:
        last=Counter()
        for f in lines(DATASETS[name][1]):
            last[f["clip_id"]]=max(f["t_ms"],last[f["clip_id"]])
        for cid,t in sorted(last.items()):
            for i,word in enumerate(TERMS):
                yield dict(query_id=f"{cid}-q{i+1:02d}",segment=cid,at_ms=t,
                           text=word+("を最後に見た場所" if name in ("tum","ego") else "はどこ"))


if __name__=="__main__":
    for name in DATASETS:
        if not DATASETS[name][1].is_file():
            continue
        tests=list(probes(name))
        freeze(HERE/f"queries/{name}.jsonl",tests)
        print(name,len(tests))

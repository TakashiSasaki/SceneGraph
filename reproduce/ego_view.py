"""Build a single offline image-and-ranking viewer from the eight registered EgoViz PNGs."""
import argparse
from pathlib import Path
import re

import ego_lookup as e
import tum_view as view


def sources():
    metadata=e.get(e.EX/"ego_sources.json")
    info=e.unique(metadata["clips"],"clip_id")
    frames=e.unique(e.get(e.NEW/"registry.json")["provenance"]["frames"].values(),"clip_id")
    e.check(metadata["license"]=="CC BY 4.0" and frames.keys()==info.keys() and len(frames)==8
            and metadata["attribution_source"]=="https://huggingface.co/datasets/humaidtech/EgoViz-120"
            and all(x["camera_id"]=="head_left" for x in info.values()),"input licenses")
    return metadata,info


def composition():
    e.write_or_verify(e.DEST,e.tables(),False)
    questions=e.questions()
    frames,_,rows=e.rank_set(e.NEW,e.BASE|e.JOIN,questions)
    methods={}
    view.add_suite(e.NEW,e.NEW.name,methods,rows,(frames,questions))
    metadata,info=sources()
    credits={k:dict(url=metadata["attribution_source"])for k in info}
    photos={k[0]:view.image(f,credits,prefix=".local/data/ego016/K2/",size=(1920,1200))
            for k,f in frames.items()}
    for k,frame in photos.items():
        frame["chunk"]=info[k,]["original"]
    qs=[dict(id=q["query_id"],clip=q["segment"],text=q["text"],ms=q["at_ms"])
        for q in sorted(questions.values(),key=lambda t:t["query_id"])]
    targets=[q["text"]for q in qs[:10]]
    e.check(len(set(targets))==10 and all([q["text"] for q in qs if q["clip"]==c]==targets for c in photos),
            "mismatched intents")
    return dict(credit=metadata["credit"]+" ／ head_left から各1フレームをPNG化",photos=photos,
                questions=qs,methods=methods,rankers=e.RANKERS,overlap=[])


def page():
    """Preserve the original TUM snapshot, adapting its captions, controls and image aspect ratio."""
    body=view.TEMPLATE.read_text(encoding="utf-8")
    substitutions=[
        ("机と収納のどこを候補にしたか","室内・手元のどこを候補にしたか"),
        ("TUM RGB-D","EgoViz-120"),("TUM の映像","EgoViz-120 の映像"),("tum-ranking","ego-ranking"),
        ("inventory/tum-stages","inventory/ego-search"),("6収録から","8収録から"),("60問","80問"),("60 問","80 問"),
        ("aspect-ratio:4/3","aspect-ratio:8/5"),
        ("https://cvg.cit.tum.de/data/datasets/rgbd-dataset","https://huggingface.co/datasets/humaidtech/EgoViz-120"),
        ("この画像の元動画","元データの配布先"),('p.id+".png　SHA-256　"+p.sha256','p.id+".png　原動画 "+p.chunk+"　SHA-256　"+p.sha256'),
        ("全景と局所の比較では同じ系列の <code>global</code> と <code>local</code> を選んでください。",""),
        ("staged は処理を分けた方式です。",""),
        ("R5 は画像言語モデルで候補名を列挙し、DINO で探し直し、再び画像言語モデルで確認します。",""),
        ("番号は実験016の範囲で使ってください。","both は両者に共通の候補、union は両者を合わせた候補を使います。"),
        ('const base="R1-"+(side==="A"?"Q":"G");','const base=side==="A"?"R1-G":"R2-geo";'),
        ('"R1-Q-staged-global","R5-Q-D-Q-global"','"R1-Q","R4-Q"'),
        ('"R1-G-staged-global","R5-G-D-G-global"','"R1-G","R4-G"'),
        ('"全景と局所","R5-Q-D-Q-global","R5-Q-D-Q-local"',
         '"共通候補と和集合","R6-withD-both","R6-withD-union"'),
        ('||"fusion");','||"lexical");'),
        ('confirmed:"一致"','confirmed:"規則上の一致"')]
    for src,dest in substitutions:
        e.check(src in body,"viewer template moved "+src)
        body=body.replace(src,dest)
    body,n=re.subn(r"const short=\{freiburg[^\n]+",
         'const short=Object.fromEntries(clips.map((c,i)=>[c,"収録 "+(i+1)]));',body)
    e.check(n==1,"clip labels")
    # One blob per original image avoids copying several MB into every card on a selection.
    body=body.replace('const clips=Object.keys(d.photos);','''const clips=Object.keys(d.photos);
for(const photo of Object.values(d.photos)){
 const bytes=Uint8Array.from(atob(photo.src.split(",")[1]),c=>c.charCodeAt(0));
 photo.src=URL.createObjectURL(new Blob([bytes],{type:"image/png"}));
}''')
    return body


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True,help="create new file or verify identical viewer")
    target=p.parse_args().output
    payload=view.html(composition(),page())
    if not target.exists():
        target.parent.mkdir(exist_ok=True,parents=True)
        with target.open("xb")as f:
            f.write(payload)
    e.check(target.read_bytes()==payload,"existing file differs")
    print(target,len(payload),e.sha(payload))


if __name__=="__main__":
    main()

"""A local static case viewer and pooled table for the already scored thirty bin photos."""
import argparse
import csv

import hashlib
import html
import io
import json
import os
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
RUN="bin-graphs-v1"
DIR=HERE/"reports"/RUN
RAW=HERE/".local/runs"/RUN
CREDIT={"wisdom":"WISDOM-Real","armbench":"ARMBench"}
MAIN=["R2-D","R1-Q","R1-G","R3-Q","R3-G","R4-Q","R4-G","R6-noD-Q","R6-withD-Q","R6-noD-G","R6-withD-G"]


def require(cond,why):
    if not cond:
        raise ValueError(why)


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load():
    manifest=json.loads((DIR/"summary.json").read_bytes())
    for name,v in manifest["hashes"].items():
        require(fingerprint(DIR/name)==v,"score source "+name)
    docs={}
    for tag,sha in manifest["truth"].items():
        p=HERE.parent/"reference"/(tag+".jsonl")
        require(fingerprint(p)==sha,"reference")
        for row in map(json.loads,p.read_bytes().splitlines()):
            require(fingerprint(ROOT/row["path"])==row["sha256"],"input photo")
            docs[row["id"]]=dict(row,tag=tag)
    source={(x["condition"],x["id"]):x for x in map(json.loads,(DIR/"observed.jsonl").read_bytes().splitlines())}
    scores={(x["condition"],x["id"],x["rule"]):x for x in map(json.loads,(DIR/"scores.jsonl").read_bytes().splitlines())}
    require((len(docs),len(source),len(scores))==(30,390,990),"not all images scored")
    for (cond,i,rule),x in scores.items():
        y=source[cond,i]
        require(x["task_id"]==y["task_id"] and x["expected"]==docs[i]["quantity"] and
                y["sha256"]==docs[i]["sha256"] and x["count"]==y["counts"][rule]["count"],"joins")
        if y["source_ref"]:
            path=(RAW/y["source_ref"]).resolve()
            require(path.is_relative_to(RAW.resolve()) and path.is_file(),"local source link")
    return docs,source,scores


def table(scores):
    out=io.StringIO()
    w=csv.writer(out,delimiter="\t",lineterminator="\n")
    w.writerow("condition rule n returned zero exact absolute_error_total mae_returned proposed matched unassigned supported_exact".split())
    for c in ["C-Q","C-G",*MAIN]:
        for mode in ("direct","all","inside","inside_or_on"):
            seq=[r for (cond,_,rule),r in scores.items() if (cond,rule)==(c,mode)]
            if not seq:
                continue
            require(len(seq)==30,"incomplete")
            returned=[r for r in seq if r["returned"]]
            err=sum(x["absolute_error"] for x in returned)
            proposed=sum(x["count"] for x in returned)
            match=sum(len(x["localization"]["0.5"]["pairs"]) for x in returned if x["localization"])
            require(all(x["exact"]==(x["count"]==x["expected"]) for x in seq),"count")
            checked=sum(bool(x["supported_exact"]) for x in seq)
            w.writerow([c,mode,len(seq),len(returned),sum(x["count"]==0 for x in seq),sum(x["exact"] for x in seq),
                       err,round(err/len(returned),6) if returned else "", proposed,
                       *([match,proposed-match,checked] if mode!="direct" else ["NA","NA","NA"])])
    return out.getvalue().encode()


def link(path):
    return html.escape(Path(os.path.relpath(path,HERE)).as_posix(),quote=True)


def box(b,color,dashed=False):
    x,y,w,h=b
    dash='stroke-dasharray="7 5"' if dashed else ""
    return f'<rect x="{x*1000:.3f}" y="{y*1000:.3f}" width="{(w-x)*1000:.3f}" height="{(h-y)*1000:.3f}" fill="none" stroke="{color}" stroke-width="2.5" vector-effect="non-scaling-stroke" {dash}/>'


def panel(doc,selected=None,prediction=None):
    marks=[]
    text=[]
    if prediction is None:
        for ref in doc["objects"]:
            marks.append(box(ref["bbox"],"#ffdc4c"))
        header=f'公開個体枠　{len(marks)}個'
    else:
        loc=selected["localization"]
        n=selected["count"]
        if loc is None:
            header="回答なし"
        else:
            result=loc["0.5"]
            hits={x["candidate"] for x in result["pairs"]}
            nmap={x["id"]:x for x in prediction["nodes"]}
            for name in selected["support"]:
                node=nmap[name]
                c="#36f9bf" if name in hits else "#ff6359"
                text.append(name+" "+html.escape(node["label"]))
                marks.append(box(node["bbox"],c))
            for ref in doc["objects"]:
                if ref["id"] in result["missed"]:
                    marks.append(box(ref["bbox"],"#ffdc4c",True))
            header=f'候補 {n}　位置一致 {len(hits)}　未対応 {n-len(hits)}'
    return (f'<figure><figcaption>{header}</figcaption><div class="photo">'
            f'<img loading="lazy" width="{doc["width"]}" height="{doc["height"]}" src="{link(ROOT/doc["path"])}" alt="箱内写真">'
            f'<svg viewBox="0 0 1000 1000" preserveAspectRatio="none">{"".join(marks)}</svg></div>'
            f'<small>{" ／ ".join(text)}</small></figure>')


def page(docs,source,scores):
    start="""<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>箱の中の個数と位置</title><style>
    body{margin:auto;padding:20px;max-width:1280px;background:#f7f6f0;color:#173239;font:16px/1.7 system-ui}
    a{color:#075e80}article{background:white;padding:20px;margin:24px 0;scroll-margin:10px;border-top:3px solid #357773}
    summary{cursor:pointer;padding:7px;font-weight:bold}details{border-top:1px solid #c6d4d3;padding:3px}
    figure{margin:0;overflow-wrap:anywhere}.comp{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,310px),1fr));gap:14px}
    .photo{position:relative}.photo img{width:100%;height:auto;display:block}.photo svg{position:absolute;inset:0;width:100%;height:100%}
    small{color:#485d68}code{overflow-wrap:anywhere}figure figcaption{font-weight:bold}
    </style><main><h1 id="top">箱の中の個数と位置</h1>
    <p>公開写真30枚。WISDOM-Real は同じ配置の2視点、ARMBench は同型品6枚。
    <a href="../README.md">作者・利用条件</a> ／ <a href="RESULTS.md">集計</a> ／ <a href="pooled.tsv">全33条件</a></p>
    <p>各方式を開くと公開枠、全候補、箱に直接入ると判定した候補の順に表示します。黄は公開枠、緑は位置一致、赤は予測の未対応、黄の破線は見逃しです。
    同じ呼び名かは問いません。箱の中は選んだ親への直接の inside に限定し、有効な辺がない0と回答なしを区別します。</p>
    <p><a href="#b5c1e74f228c15d5d">個数が合い、位置を1つ外した例</a> ／
    <a href="#b922ffe031dc98269">物体2つの位置は合い、収納先を確定できない例</a></p>"""
    parts=[start]
    order=sorted(docs,key=lambda k:(docs[k]["tag"],str(docs[k]["scene"]),docs[k]["view"],k))
    for k in order:
        row=docs[k]
        parts.append(f'<a href="#{k}">{row["scene"]} {row["view"]}</a>　')
    for k in order:
        doc=docs[k]
        parts.append(f'<article id="{k}"><a href="#top">一覧へ</a> <small>{k}</small>'
                     f'<h2>{CREDIT[doc["tag"]]}　{doc["scene"]}・{doc["view"]}　公開個数 {doc["quantity"]}</h2>')
        def output(c):
            x=source[c,k]
            ref=x["source_ref"]
            return (f'<a href="{link(RAW/ref)}">{c} 原応答</a>' if ref else c+" 上流失敗")
        for c in ("C-Q","C-G"):
            parts.append(f'{output(c)}　{scores[c,k,"direct"]["count"]}個　　')
        for c in MAIN:
            x=source[c,k]
            allrow=scores[c,k,"all"]
            if not allrow["returned"]:
                parts.append(f'<details><summary>{c}　回答なし　{x["outcome"]}</summary>{output(c)}</details>')
                continue
            layers=[panel(doc),panel(doc,allrow,x)]
            n=len(allrow["localization"]["0.5"]["pairs"])
            memo=""
            if (c,k,"inside") in scores:
                inside=scores[c,k,"inside"]
                memo='　箱内 '+(str(inside["count"])+"個" if inside["returned"] else "親を選べず")
                if inside["returned"]:
                    layers.append(panel(doc,inside,x))
            opened=" open" if (k,c) in [("b5c1e74f228c15d5d","R3-Q"),("b922ffe031dc98269","R1-G")] else ""
            edges=[html.escape(f'{e["subject_id"]} {e["predicate"]} {e["object_id"]}') for e in x["edges"]]
            parts.append(f'<details{opened}><summary>{c}　全候補 {allrow["count"]}　位置一致 {n}{memo}</summary>'
                         f'<div class="comp">{"".join(layers)}</div><p>{output(c)}　<code>{" ・ ".join(edges)}</code></p></details>')
        parts.append("</article>")
    return ("\n".join(parts)+"</main></html>\n").encode()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--save",action="store_true")
    a=p.parse_args()
    docs,source,scores=load()
    for name,raw in [("pooled.tsv",table(scores)),("inspect.html",page(docs,source,scores))]:
        path=HERE/name
        if a.save and not path.exists():
            with path.open("xb") as f:
                f.write(raw)
        require(path.read_bytes()==raw,"report differs")
        print(name,len(raw),fingerprint(path))

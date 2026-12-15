"""Build bounded inspection prompts. All interpretations require independent review."""
from __future__ import annotations

from collections import Counter
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path

from prepare import HERE, ROOT, LICENSE, digest, data, save
from samples import TARGETS, INPUT_COLUMNS

CAUTION = dict(review_status="AI_needs_review", physical_ground_truth=False)
TITLES = {
    "u01": "黄褐色の一口大の物を入れた青緑の容器",
    "u02": "白い中身とラベルのある丸い容器",
    "u03": "黄緑の細切りと台の下の収納",
    "u04": "並んだ段ボール箱と赤いキャップの白いボトル",
    "u05": "透明な袋を戻した後の小瓶",
}
NOTES = {
    "u01": [
        "コンロ脇の青緑の容器に黄褐色の小片が見える。",
        "青い作業板の上に同様の開いた容器。右に透明なふたがある。",
        "輪状の筋がある透明なふたが容器の上に重なる。",
        "両手がふたの縁に触れている。全周の密閉は確認できない。",
        "青い作業板から容器が離れ、台の端に向く。",
        "金属扉が開き、ふたをかぶせた青緑の容器が収納の前にある。",
        "手にある青緑の縁が網棚の手前に重なる。庫内には似た容器もある。",
        "網棚下の複数の容器の手前に手がある。目当ての容器を見分けにくい。",
    ],
    "u01_left": [
        "手元の青緑の容器が金属枠をまたぐ位置にある。",
        "手と青緑の部分が金属枠の奥に見える。庫内の上方にも容器がある。",
    ],
    "u02": [
        "調理台の左下に開いた丸い容器と白い中身。中央の赤い道具が目印。",
        "円形のラベルがあるふたが丸い容器を覆う。",
        "青い手袋の両手が縁に触れている。",
        "容器のふたが下端に見え、手が金属扉の取っ手にかかる。",
        "別の収納の手前で、ラベルのある丸い容器が手にある。",
        "開いた下側の庫内に網棚がある。手前に白い丸い容器が見える。",
        "網棚の上、横長のトレーの下で、赤い容器の左に白い丸い容器が見える。",
        "手が棚の奥にある。トレーと手で丸い容器の大半が見えない。",
    ],
    "u02_left": ["手袋が棚の奥にあり、棚の下にも複数の容器が見える。"],
    "u03": [
        "青い作業板の左端に開いた青緑の容器と細長い黄緑の物が見える。",
        "容器に黄緑の細片と赤い小片が見える。透明なふたは左側で離れている。",
        "容器の上から筋のある透明なふた越しに中身が見える。",
        "両手が容器の縁にかかる。",
        "ふたをかぶせた容器が持ち上がり、もう一方の手が台下の扉にある。",
        "開いた台下の収納の前で、青緑の容器が手にある。",
        "手が庫内に伸びているが、暗く容器の輪郭は追いにくい。",
        "手が庫内から離れ、扉の近くにある。容器と中身は視野外。",
    ],
    "u03_right": [
        "青緑の容器の内側に黄緑の細片と赤い小片が見える。",
        "網棚の左に丸い容器、右に黄色い包装と腕がある。",
        "腕の先に青緑の細い部分が見える。",
        "黄色い包装の右側に青緑の縁が見える。",
        "黄色い包装の脇に青緑の縁と淡色の面が見える。個体の同一性は要確認。",
    ],
    "u04": [
        "複数の箱が床に並ぶ。白い物が入る箱と色の異なる容器が並ぶ箱がある。",
        "壁際の灰色の板と青い物の間にある箱の上ぶたに手がかかる。",
        "開いた箱の口に透明な持ち手付き容器と手がある。",
        "一方の手に透明容器、もう一方は箱の中の白い細長い物に触れる。",
        "箱の外で透明な持ち手付き容器と細長い容器を持っている。",
        "箱の並びが再び見える。灰色の板の脇の箱では上ぶたが寄っている。",
        "灰色の板と青い物の間の箱から白いボトルが出ている。キャップの色は見えにくい。",
        "開いた箱に赤・黄・青の物が見える。右側の手に白いボトルがある。",
        "白いボトルを持ちながら、別の白い容器に手を伸ばす。",
        "両手に容器があり、画面右のボトルのキャップは赤い。床にも容器がある。",
    ],
    "u04_left": [
        "開いた箱の外で、赤いキャップの曲がった白いボトルが手にある。",
        "同様の赤いキャップの白いボトルを持っている。床に別の容器がある。",
    ],
    "u04_right": [
        "箱の内側に、赤いキャップの白いボトルと白いノズルが見える。",
        "箱の中に赤いキャップの白いボトルがあり、手が上ぶたにかかる。",
        "箱の中に青い物と色の異なる四角い物が見える。",
    ],
    "u05": [
        "低い棚の前の青緑の板状の物に手がかかる。",
        "板状の物をずらし、棚の下段にある青い縁の透明な袋に手を伸ばす。",
        "床の透明な袋に複数の白いキャップらしい部分が見える。",
        "両手が床の袋の口にある。",
        "小瓶が袋から離れ、手元にある。袋にも白いキャップが見える。",
        "片手に小瓶、もう片方の手に青い縁の袋。袋が棚の前にある。",
        "片手には小瓶があり、反対の手が袋を棚側へ押している。",
        "棚の下段に袋の青い縁らしいものが残り、小瓶は手にある。",
        "青緑の板状の物が棚の前に戻り、小瓶は手にある。",
        "棚から離れた位置でも片手に白いキャップの小瓶がある。",
    ],
    "u05_right": [
        "青い縁の透明な袋が床にあり、手が袋に触れている。",
        "棚の下端と床の境目で袋に手が触れている。",
    ],
}

# Questions contain no hints taken from future frames. The two lists index
# TARGETS in acquisition order, one-based for ease of checking the gallery.
# Only entries 1..10 refer to the head camera. Wrist entries are supplementary.
QUESTIONS = {
    "u01": [
        (4350,"visible","黄褐色の小片はどの容器に見える？",
         "青い作業板の上にある、開いた青緑の容器。",[1,2],[]),
        (19500,"inferred","黄褐色の小片を今探すなら、どこを先に見る？",
         "青緑の容器ごと運ばれたとみて、台下の金属扉の内側にある網棚の手前を優先する。似た容器もある。",
         [2,3,4,5,6,7],["left1","left2"]),
        (21850,"unknown","黄褐色の小片がある容器は、網棚のどの位置に置かれたと断定できる？",
         "手で隠れ、似た容器もある。最後に手を離した位置を一つに特定できない。",[6,7,8],["left2"]),
    ],
    "u02": [
        (100,"visible","作業台で白い中身が見えるのはどの容器？",
         "赤い道具の左にある白い丸い容器。品名は判断しない。",[1],[]),
        (16250,"inferred","白い中身を探したい。どの棚のどの容器が候補？",
         "下側の扉の奥の網棚、トレーの下で赤い容器の左にある白い丸い容器が候補。途中の扉と区別する。",
         [1,2,3,4,5,6,7],["left1"]),
        (17930,"unknown","棚に入った容器をもう一度開けて中身を確かめた？",
         "網棚と手の奥が見えない。再開封して確かめたかは分からない。",[6,7,8],["left1"]),
    ],
    "u03": [
        (30950,"visible","黄緑色の細切りはどこに入っている？",
         "青い作業板の上の、ふたが離れた青緑の容器。",[1,2],["right1"]),
        (42250,"inferred","黄緑色の細切りは今どこを探すとよい？",
         "ふたをかぶせた青緑の容器ごと、作業台の下の収納に入った可能性がある。庫内での位置は未確定。",
         [2,3,4,5,6,7],["right2","right3","right4","right5"]),
        (43600,"unknown","黄緑色の細切りは扉の奥で全量そのまま残っている？",
         "奥に移動した後の中身も量も見えない。容器の縁らしい像だけでは確認できない。",[2,6,7,8],["right5"]),
    ],
    "u04": [
        (10400,"visible","透明な持ち手付き容器が見えるのは、並んだ箱のどれ？",
         "壁際で灰色の板と青い物の間にある、細長い箱の口。",[1,2,3],[]),
        (34550,"inferred","いま出した白いボトルは、先ほどの透明容器と同じ箱から出た？",
         "灰色の板、青い物、壁との位置関係が一致し、同じ箱が有力。途中は見えず、箱の同一性は推定。",
         [2,3,4,5,6,7],["right1","right2","left1"]),
        (50900,"unknown","赤いキャップの白いボトルの最終保管場所は？",
         "最後の画像では手にある。床の似た容器を同一個体とみなせず、最終的な置き先は分からない。",
         [7,8,9,10],["left1","left2"]),
    ],
    "u05": [
        (13550,"visible","白いキャップが複数見えるのはどこ？",
         "棚の前の床にある青い縁の透明な袋。",[2,3],["right1"]),
        (24050,"inferred","小瓶を一本取り出した後、残りの小瓶を探すならどこ？",
         "低い棚の下段に戻したとみられる青い縁の袋を確認する。手で持ち去った一本は別に扱う。",
         [2,3,4,5,6,7,8,9,10],["right1","right2"]),
        (24100,"unknown","取り出した一本を最後にどこへ置いた？",
         "棚を離れた時点でも手にある。置いた先は見えていない。",[5,6,7,8,9,10],[]),
    ],
}


def records(filename):
    return [json.loads(x) for x in (HERE/filename).read_bytes().splitlines()]


def inventory():
    checks = data(HERE/"verification.json")
    for filename,expect in {**checks["streams_sha256"],**checks["samples_sha256"]}.items():
        if digest(HERE/filename)!=expect:
            raise ValueError("modified manifest "+filename)
    for filename,allowed in [("inputs.jsonl",set(TITLES)),
                             ("wrist_inputs.jsonl",{"u03_right","u04_right","u04_left"})]:
        projected = [{k:r[k] for k in INPUT_COLUMNS} for r in records("sample_frames.jsonl")
                     if r["clip_id"] in allowed]
        if projected!=records(filename):
            raise ValueError("input split mismatch "+filename)
    index = {}
    for f in records("sample_frames.jsonl"):
        if digest(ROOT/f["path"])!=f["sha256"] or digest(HERE/f["thumb"])!=f["thumb_sha256"]:
            raise ValueError("image drift "+f["id"])
        key = f["clip_id"]
        ordinal = TARGETS[key].index(f["requested_head_ms"])+1
        if (key,ordinal) in index:
            raise ValueError("duplicate evidence")
        index[key,ordinal] = f
    if Counter(key for key,n in index)!={key:len(items) for key,items in NOTES.items()}:
        raise ValueError("missing evidence")
    return index


def build(index):
    observations,questions,cases = [],[],[]
    bounds = {c["clip_id"]:c["last_pts_us"] for c in data(HERE/"sources.json")["clips"]}
    for (key,n),f in index.items():
        entry = {k:f[k] for k in ("frame_id","camera_id","t_ms","head_relative_ns")}
        observations.append(dict(**entry,**CAUTION,segment=key.split("_")[0],
                                 note=NOTES[key][n-1],ordinal=n))
    for key,items in QUESTIONS.items():
        for n,(cutoff,kind,prompt,answer,heads,wrists) in enumerate(items,1):
            q = dict(query_id=f"{key}-q{n:02d}",segment=key,at_ms=cutoff,text=prompt)
            primary = [index[key,k] for k in heads]
            extra = [index[key+"_"+k[:-1],int(k[-1])] for k in wrists]
            if (cutoff*1000>bounds[key] or not primary or
                    any(f["head_relative_ns"]>cutoff*10**6 for f in primary+extra)):
                raise ValueError("evidence outside cutoff "+q["query_id"])
            questions.append(q)
            cases.append(dict(**q,**CAUTION,provisional_status=kind,provisional_answer=answer,
                              head_evidence=[f["frame_id"] for f in primary],
                              optional_wrist_evidence=[f["frame_id"] for f in extra]))
    if Counter(c["provisional_status"] for c in cases)!={"visible":5,"inferred":5,"unknown":5}:
        raise ValueError("unexpected case composition")
    return observations,questions,cases


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets,self.refs = set(),set()

    def handle_starttag(self,tag,attrs):
        p = dict(attrs)
        if "id" in p:
            if p["id"] in self.targets:
                raise ValueError("duplicate anchor")
            self.targets.add(p["id"])
        for key in ("src","href"):
            if key not in p:
                continue
            ref = p[key]
            if ref.startswith("#"):
                self.refs.add(ref[1:])
            elif not ref.startswith("https://") and not (HERE/ref.split("#")[0]).is_file():
                raise ValueError("missing media "+ref)


def gallery(index,cases):
    view = {"head":"頭部","left":"左手首","right":"右手首"}
    status = {"visible":"その時点で見えるもの","inferred":"時系列からの推定","unknown":"判断保留"}
    out = ['''<!doctype html>
<html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>収納の前後を追う実写 5 本｜実験 016</title>
<style>
*{box-sizing:border-box}body{background:#f4f5f3;color:#132c36;max-width:1350px;margin:auto;
padding:1.6em;font:16px/1.65 system-ui,sans-serif}a{color:#164f75;text-underline-offset:.15em}
h1{font-size:clamp(22px,4vw,38px);margin:.6em 0}h2{margin:0 0 .3em}nav{display:flex;gap:1em;flex-wrap:wrap}
section{padding-top:1em;border-top:2px solid #62818b;margin-top:2em}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,310px),1fr));gap:.85em}
figure,article{margin:0;background:white;border-radius:10px;overflow:hidden}article{padding:1em;margin:.8em 0}
figure:target,article:target{outline:4px solid #ba5817}figure{border-bottom:3px solid #21656a}
figure.wrist{border-bottom-color:#bc7634}img{width:100%;height:auto;display:block}
figcaption{padding:.7em}small{color:#45545c}mark{background:#f8e9c9;color:#62421c;padding:.15em}
article p{margin:.45em 0}.refs a{white-space:nowrap;display:inline-block;margin-right:.7em}
summary{cursor:pointer}a:focus-visible{outline:3px solid #ba5817}footer{padding:1.2em 0}
</style><body><header><strong>実験 016　／　収納の時系列</strong><h1>中身を見た後、どこを探すか</h1>
<p><mark>AI による未確認の読み取り</mark>　実物の所在を保証する正解データではありません。</p>
<p>時刻は各クリップの頭部映像の先頭からの秒数です。緑の線は頭部、茶の線は手首の補助映像を示します。
画像で原寸の PNG、時刻で元の視点の動画を開きます。質問時刻より後の画像を手掛かりにしないでください。</p>
<nav>''']
    for k in TITLES:
        out.append(f'<a href="#{k}">{k}</a>')
    out.append('</nav></header>')
    answers = {r["frame_id"]:r for r in index.values()}

    def link(f):
        t = f["head_relative_ns"]/1e9
        return f'<a href="#{f["id"]}">{view[f["camera_id"]]} {t:.3f} 秒</a>'

    for key,title in TITLES.items():
        out.append(f'<section id="{key}"><h2>{key}　{escape(title)}</h2><nav>')
        for cam,name in view.items():
            out.append(f'<a href=".local/media/{key}-{cam}.mp4">{name}の動画</a>')
        out.append('</nav>')
        for q in cases:
            if q["segment"]!=key:
                continue
            out.append(f'<article id="{q["query_id"]}"><b>{q["at_ms"]/1000:.3f} 秒　{escape(q["text"])}</b>')
            out.append('<details><summary>暫定の読み取りと根拠を表示</summary>')
            out.append(f'<p>{status[q["provisional_status"]]}　{escape(q["provisional_answer"])}</p>')
            for field,label in [("head_evidence","頭部"),("optional_wrist_evidence","補助")]:
                if q[field]:
                    links = "".join(link(answers[k]) for k in q[field])
                    out.append(f'<div class="refs"><small>{label}</small>　{links}</div>')
            out.append('</details></article>')
        out.append('<div class="cards">')
        seq = [(f,n) for (cid,n),f in index.items() if cid.split("_")[0]==key]
        for f,n in sorted(seq,key=lambda v:v[0]["head_relative_ns"]):
            cam = f["camera_id"]
            cls = "head" if cam=="head" else "wrist"
            t = f["head_relative_ns"]/1e9
            note = escape(NOTES[f["clip_id"]][n-1])
            src = (ROOT/f["path"]).relative_to(HERE).as_posix()
            out.append(f'''<figure id="{f["id"]}" class="{cls}">
<a href="{src}"><img src="{f["thumb"]}" alt="{note}" loading="lazy" width="480" height="300"></a>
<figcaption><a href=".local/media/{key}-{cam}.mp4#t={f["time_s"]:.6f}">{view[cam]}　{t:.3f} 秒</a>
　<small>コマ {f["number"]}</small><br>{note}<br><small><a href="#{key}">質問へ戻る</a></small></figcaption>
</figure>''')
        out.append('</div></section>')
    out.append(f'''<footer><a href="{LICENSE["source"]}">{LICENSE["credit"]}</a>　
<a href="{LICENSE["license_url"]}">{LICENSE["license"]}</a>　
元の MCAP から RGB 動画を抽出し、時刻を付け直して静止画と縮小画像を作成。
<a href="attribution.jsonl">原本ごとの記録</a></footer></body></html>''')
    doc = "\n".join(out)+"\n"
    check = Links()
    check.feed(doc)
    check.close()
    if check.refs-check.targets or len(check.targets)!=len(cases)+len(TITLES)+len(index):
        raise ValueError("missing anchor")
    return doc


def main():
    index = inventory()
    notes,queries,cases = build(index)
    content = gallery(index,cases)
    for filename,rows in [("observations.jsonl",notes),("queries.jsonl",queries),("cases.jsonl",cases)]:
        save(HERE/filename,rows,True)
    page = HERE/"gallery.html"
    if page.exists():
        if page.read_text(encoding="utf8")!=content:
            raise ValueError("existing review differs")
    else:
        with page.open("x",encoding="utf8",newline="\n") as file:
            file.write(content)
    print("Verified",len(index),"observations;",len(queries),"time-bounded questions; gallery links OK")


if __name__=="__main__":
    main()

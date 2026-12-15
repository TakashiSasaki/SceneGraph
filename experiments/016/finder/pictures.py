"""Read-only Finder records for predicted shelf text and per-camera DINO candidate counts."""
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata

_EXP = Path(__file__).resolve().parent.parent
_ROOT = _EXP.parents[1]
_BOOKS = _EXP/"books_media"
_BINS = _EXP/"bin_counts"/"holdout"
_OCR_LOCK = "f0748092a22806ec57b89aace75f7267210bee471918d78608de89586d007ca6"
_BIN_LOCK = "b9193fa3677f143b190830d05d3b7aab5ab30ef71fcc949ad1a9f37e3d8ecb75"
_PASS = {"native":"原寸","large":"2倍","left":"左90度・2倍","right":"右90度・2倍"}
_VIEWS = {"high-res":"高解像度","low-res":"低解像度"}
_POLICIES = {"original":"抑制前","full":"抑制後"}


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _bytes(file, expected):
    _check(file.resolve()==file and file.is_relative_to(_ROOT), "範囲外の入力")
    data = file.read_bytes()
    _check(sha256(data).hexdigest()==expected, "ハッシュ不一致 "+file.name)
    return data


def _jsonl(file, expected):
    return [json.loads(row) for row in _bytes(file,expected).splitlines()]


def _digest(value):
    data = json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
    return sha256(data.encode()).hexdigest()


def _rel(file):
    return file.relative_to(_ROOT).as_posix()


def _box(b):
    _check(len(b)==4 and all(type(v) in (int,float) for v in b) and
           0<=b[0]<b[2]<=1 and 0<=b[1]<b[3]<=1, "画像内の矩形ではありません")
    return b.copy()


def _overlap(a,b):
    w = max(0,min(a[2],b[2])-max(a[0],b[0]))
    h = max(0,min(a[3],b[3])-max(a[1],b[1]))
    return w*h/(sum((v[2]-v[0])*(v[3]-v[1]) for v in (a,b))-w*h)


def _term(raw):
    # Same alphanumeric query normalization as books_media/common.py. Keep non-Latin readings too.
    value = unicodedata.normalize("NFKC",raw).casefold().strip()
    return (re.sub(r"^[^a-z0-9]+|[^a-z0-9]+$","",value) or
            re.sub(r"^[\W_]+|[\W_]+$","",value))


def _recognized(words):
    seen = defaultdict(list)
    order = list(_PASS)
    for w in sorted(words,key=lambda x:(-x["conf"],x["image"],order.index(x["pass"]),x["index"])):
        term = _term(w["raw"])
        b = _box(w["bbox"])
        if not term or any(_overlap(b,p)>=.50 for p in seen[w["image"],term]):
            continue
        seen[w["image"],term].append(b)
        yield w,term,b


def _books():
    frozen = json.loads(_bytes(_BOOKS/"frozen.json",_OCR_LOCK))
    photos = _jsonl(_BOOKS/"inputs.jsonl",frozen["inputs.jsonl"])
    archive = _BOOKS/"ocr.json.gz"
    result = json.loads(gzip.decompress(_bytes(archive,frozen[archive.name])))
    _check(result["inputs"]==frozen["inputs.jsonl"] and len(photos)==8, "本棚の入力が異なります")
    sources = {}
    for source in photos:
        path = (_BOOKS/source["path"]).resolve()
        ident = source["id"]
        _check(path.parent==_ROOT/".local/data/books016" and ident=="b"+source["sha256"][:10],
               "本棚の画像IDが異なります")
        _bytes(path,source["sha256"])
        sources[ident] = (_rel(path),source["sha256"])
    counts = {(r["image"],r["mode"]):r["count"] for r in result["runs"]}
    expected = {(k,v) for k in sources for v in _PASS}
    _check(len(result["runs"])==len(counts)==32 and set(counts)==expected, "OCRの撮影範囲が異なります")
    actual = Counter()
    for w in result["words"]:
        key = w["image"],w["pass"]
        _check(key in expected and w["index"]==actual[key] and 0<=w["conf"]<=100, "OCRの出力順が異なります")
        actual[key] += 1
    _check(actual==Counter(counts) and sum(actual.values())==2109, "OCRの件数が異なります")
    for w,term,b in _recognized(result["words"]):
        ident = w["image"]
        path,checksum = sources[ident]
        raw = w["raw"].strip()
        words = list(dict.fromkeys([raw,term]))
        if term.isascii() and term.isdigit():
            words.extend([term+"巻","第"+term+"巻","巻号"])
        note = (f'{w["pass"]}[{w["index"]}] {_PASS[w["pass"]]}、信頼度 {w["conf"]:.1f}。'
                + ("数字の読取。巻号かは要確認。" if term.isdigit() else "枠は文字の位置。誤読の可能性あり。"))
        yield dict(family="本棚",model=result["engine"],clip="写真 "+ident,frame=ident,t=None,
                   label=raw,words=words,path=path,sha256=checksum,boxes=[b],route=[],note=note,
                   evidence=_rel(archive))


def _selected(pred,decision):
    nodes = pred["nodes"]
    trace = decision["trace"]
    keep = trace["selected"]
    removed = [z["index"] for z in trace["removed"]]
    _check(decision["task"]==pred["task_id"] and decision["source"]=="wisdom"
           and decision["before"]==_digest(nodes) and
           sorted(keep+removed)==list(range(len(nodes))),"採否の元候補が異なります")
    accepted = [nodes[i] for i in keep]
    _check(decision["after"]==_digest(accepted) and
           (decision["policy"]!="original" or accepted==nodes), "採用した枠が異なります")
    return [_box(n["bbox"]) for n in accepted]


def _bins():
    evidence = _BINS/"decisions-v1/decisions.jsonl"
    lock = json.loads(_bytes(evidence.with_name("manifest.json"),_BIN_LOCK))
    run = _BINS/".local/runs"/lock["run"]
    plan = json.loads((_BINS/"plan-v2.json").read_bytes())
    _check(_digest(plan)==lock["plan"] and plan["run"]==lock["run"]=="bin-wisdom-transfer-v2",
           "箱の計画が異なります")
    cohort = json.loads(_bytes(_BINS/"cohort.json",lock["cohort"]))
    sources = _jsonl(_BINS/"inputs.jsonl",plan["source_digest"])
    mapping = _jsonl(_BINS/"mapping.jsonl",lock["mapping"])
    decisions = _jsonl(evidence,lock["digest"])
    predictions = _jsonl(run/"predictions.jsonl",lock["source"]["export"])
    frames = {r["id"]:r for r in sources}
    scenes = {r["scene"] for r in cohort["ranked"] if r["selected"]}
    _check(sources==plan["sources"] and len(scenes)==20 and len(sources)==len(frames)==len(mapping)==40
           and {x["id"] for x in mapping}==set(frames) and
           {(x["scene"],x["view"]) for x in mapping}=={(i,v) for i in scenes for v in _VIEWS},
           "配置か視点が異なります")
    variants = {(r["id"],r["policy"]):r for r in decisions
                if r["condition"]=="R2-D" and r["policy"] in _POLICIES}
    base = {r["id"]:r for r in predictions if r["condition"]=="R2-D"}
    _check(len(predictions)==120 and len(decisions)==lock["count"]==1080 and set(base)==set(frames)
           and set(variants)=={(i,p) for i in frames for p in _POLICIES}, "検出・選択の件数が異なります")
    for camera in sorted(mapping,key=lambda x:(x["scene"],x["view"])):
        ident = camera["id"]
        f,p = frames[ident],base[ident]
        photo = _ROOT/f["path"]
        _check(photo.parent==_BINS/".local/rgb" and photo.stem==ident and
               all(f[k]==p[k] for k in ("frame_id","clip_id","sha256","t_ms","time_s")) and
               camera["sha256"]==f["sha256"] and p["run_id"]==lock["run"] and p["outcome"]=="ok"
               and p["task_id"]=="R2-D/"+ident,"写真または視点と予測の対応が異なります")
        _bytes(photo,f["sha256"])
        ref = run/p["source_ref"]
        _check(ref.resolve()==ref and ref.is_relative_to(run/"raw") and ref.name=="output.json",
               "不正な出力参照")
        response = json.loads(ref.read_bytes())
        _check(response["outcome"]=="ok" and response["result"]["nodes"]==p["nodes"],"元の応答と枠が異なります")
        scene,view = camera["scene"],_VIEWS[camera["view"]]
        clip = f"配置{scene} {view}"
        for policy,title in _POLICIES.items():
            boxes = _selected(p,variants[ident,policy])
            n = len(boxes)
            yield dict(family="箱の個数",model="Grounding DINO Tiny · R2-D "+title,clip=clip,frame=ident,
                       t=None,label=f"箱内の候補 {n}個（{title}）",count=n,
                       words=["箱","箱の中","箱の個数","個数",f"{n}個",title,policy,"R2-D","WISDOM",
                              f"配置{scene}",view,camera["view"]],path=_rel(photo),sha256=f["sha256"],
                       boxes=boxes,route=[],note=f'{p["task_id"]} / {policy}。この視点の候補数。実物の総数は不明。',
                       evidence=_rel(evidence))


def rows():
    """Return one record per distinct predicted text region, then one per photo and count rule."""
    yield from [*_books(),*_bins()]

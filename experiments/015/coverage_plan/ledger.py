"""Expand obligations by independent execution unit, with explicit references for shared outputs."""
from pathlib import Path
import csv
import io
import json
import sys

HERE=Path(__file__).resolve().parent
EXP=HERE.parent
ROOT=EXP.parents[1]
sys.path.insert(0,str(EXP))
from catalog import FIXED,EXTRAS,catalog
from sg_log import stream_rows,read,digest,sha

DOCS=["../GOAL.md","../ROADMAP.md","PLAN.md","SINGLE_MODEL.md","DINO.md","EVALUATION.md",
      "RECORDS.md","conditions.tsv","CONTROLS.md","BUD3.md","catalog.py"]
CLASS=("person","dog","bicycle","horse","chair","table","bottle","cup","wine glass","hat")
DETECT={
 "D00":{"baseline":"D00"},
 "D01":{"combined":"D01-forward","reversed":"D01-reverse"},
 "D02":{"bare":"D02-no-article","text15":"D02-text015","text25":"D01-forward",
        "text35":"D02-text035","bike":"D02-bike","mug":"D02-mug"},
 "D03":{"020":"D03-020","030":"D00","040":"D03-040","050":"D03-050"},
 "D04":{"030":"D04-030","050":"D00","070":"D04-070","none":"D04-off"},
 "D05":{"suppress":"D05-suppress","flag":"D05-flag"},
 "D06":{"top2":"D06-02","top4":"D06-04","top6":"D06-06","top12":"D00",
        "unlimited":"D06-all","balanced":"D06-balanced"},
 "D07":{"full":"D00","full-tiles":"D07-full-tiles","tiles":"D07-tiles"},
 "D08":{"competition":"D08.leaders","local":"D08.details"},
 "V03":{"forward":"V03.forward","reverse":"V03.reverse","noun":"V03.noun"}}
SOLO={r["condition_id"]:r["models"] for r in FIXED if r["solo_method"]!="-"}
PRIMARY=[f"A-{p}-P{m}" for m in "QG" for p in ("O"+m,"D","O"+m+"D")]
RUNS=dict(smoke="smoke-v1",dev8="dev8-v1",dev40="dev40-v1",test="test-v1",
          legacy="dog-horse-v1",
          blank="blank-v1",gold="gold-dev40-v1",time8="budget-dev8-v1",time_test="budget-test-v1")
LEGACY=EXP.parent/"002/dino-phrase-probe/result.json"


def populations():
    files={"smoke":EXP.parent/"003/images.jsonl","dev8":EXP/"dataset/dev8.jsonl",
           "dev40":EXP/"dataset/dev40.jsonl","test":EXP/"dataset/images.jsonl"}
    ids={}
    for phase,path in files.items():
        rows=list(stream_rows(path))
        if phase=="smoke":
            rows=rows[:1]
        ids[phase]=[r["id"] for r in rows]
        if len(set(ids[phase]))!=dict(smoke=1,dev8=8,dev40=40,test=60)[phase]:
            raise ValueError("Review population change: "+phase)
    if not set(ids["dev8"])<=set(ids["dev40"]) or set(ids["test"])&set(ids["dev40"]):
        raise ValueError("Invalid phase overlap")
    ids.update(blank=["synthetic_11","gray_128","black_000"],white=["synthetic_11"],
               gold=ids["dev40"],time8=ids["dev8"],time_test=ids["test"],
               legacy=[read(LEGACY)["image_id"]])
    return ids


def variants(code):
    if code.startswith("BUD1-"):
        yield "F","full"
    if code.startswith("X07-") and code.endswith("reverse-options"):
        yield "binary8","binary8"
    if code.startswith("H11-") and code.endswith("recheck"):
        yield "own","own_recheck"
    if code.startswith("T03-") and code.endswith("-noD"):
        yield "F-agree","full.intersection"
        yield "P-agree","pairs.intersection"


def comparison(f,m,t):
    s1,s2,s3=f"C-J{m}",f"A-O{m}-F{m}",f"A-O{m}-P{m}"
    if f.startswith("X"):
        variant={"X01":"schema","X02":"single","X03":"pad5","X04":"numeric","X05":"group2",
                 "X06":"list","X08":"names","X09":"pair"}.get(f)
        if variant:
            return [f"{f}-{m}-{variant}"]+([f"X09-{m}-full"] if f=="X09" else [])
        if f=="X07":
            return [f"X06-{m}-"+("direction4" if t=="reverse-options" else "list")]
        if f=="X10":
            return [s2,f"C-V{m}"]
        if f=="X11":
            return [f"X11-{m}-"+("joint" if t.startswith("joint") else "desc")+"4096"]
        return [s1 if t.startswith("S1") else f"X06-{m}-list",f"X12-{m}-{t.split('-')[0]}-fixed1"]
    if f.startswith("H"):
        if f=="H11":
            return [s1 if t.startswith("S1") else s2]+([f"C-V{m}"] if t.startswith("S2") else [])
        refs=[s3,f"A-D-P{m}",f"A-O{m}D-P{m}"]
        if f=="H03":
            refs+=[f"H03-{m}-iou80"]
        if f=="H04":
            refs+=[f"H04-{m}-keepM"]
        if f=="H05":
            refs+=[f"H05-{m}-"+t.replace("recrop","static"),f"H05-{m}-"+t.replace("mean-","D-")]
        if f=="H06":
            refs+=[f"H06-{m}-{k}" for k in ("preferM","preferD","select")]
        if f=="H07":
            refs+=[f"H07-{m}-agreement"]
        if f=="H08":
            refs+=[f"H08-{m}-OM"]
        if f=="H09":
            refs+=[f"H05-{m}-D-recrop",f"H09-{m}-M"]
        if f=="H10":
            refs+=[f"X02-{m}-tiles"]
        if f=="H12":
            refs+=[f"H12-{m}-random"]
        return refs
    if f in ("V00","V01","V02"):
        return [f"V01-shared-{t}"] if f=="V02" else [f"{f}-shared-D"]
    if f=="T02":
        return [f"T02-{m}-{t[:2]}",f"T02-{m}-QG"+t[2:]]
    if f=="T03":
        return [f"T03-{m}-{w}" for w in ("withD","noD","F-agree","P-agree")]
    if f.startswith("BUD"):
        return [f"{f}-{m}-{u}" for u in EXTRAS[f].split()]
    return []


def build():
    rows=[]
    def add(phase,family,code,proto,command,pattern,field="",compare=(),*,scope="",catalog_id=None,
            detail="",kind="task"):
        rows.append(dict(key=phase+"/"+code,phase=phase,population=scope or phase,family=family,
                         condition=code,catalog_id=code if catalog_id is None else catalog_id,
                         source=proto,kind=kind,command=command,task=pattern,field=field,
                         controls="|".join(dict.fromkeys(t for t in compare if t!=code)),detail=detail))
    # Image-wide requests are fixed now. Per-pair and retry counts can be set only after inference.
    for phase in ("smoke","dev8","dev40","test"):
        for m in "QG":
            for stage in ("objects","joint","description"):
                add(phase,"input",m+"-"+stage,"SINGLE_MODEL.md","base",m+"/"+stage+"/{id}",catalog_id="")
        for c in FIXED:
            code=c["condition_id"]
            solo=c["solo_method"]
            m=c["relation_model"]
            pairs=[]
            if c["family"]=="A":
                pairs.extend([code[:-1]+("Q" if m=="G" else "G"),code[:-2]+("P" if c["method"]=="F" else "F")+m])
                if c["nodes"]=="D":
                    pairs.append(f"A-O{m}-{c['method']}{m}")
                if c["nodes"].endswith("+D"):
                    pairs.append(code.replace("D-","-"))
            if c["family"]=="B":
                pairs+=[code[:-1]+("Q" if m=="G" else "G"),code.replace("B-J","A-O")]
            if solo!="-":
                prior={"S1":[],"S2":["S1"],"S3":["S2"],"S4":["S1","S2"],"S5":["S3","S4"],
                       "S6":["S2"],"S7":["S2","S3"]}[solo]
                pairs.extend(x["condition_id"] for x in FIXED if x["models"]==m and x["solo_method"] in prior)
            add(phase,"core",code,"conditions.tsv","links","graph/"+code+"/{id}",
                compare=pairs,detail=" ".join([c["models"],solo,c["nodes"],c["method"]]))
        for f,d in DETECT.items():
            if phase in ("smoke","test") and f!="D00":
                continue
            for variant,view in d.items():
                code=f+"-"+("D" if f.startswith("D") else "shared")+"-"+variant
                key=view[:3]
                field="" if view=="D00" else view.split(".")[-1]
                alias=(key!=f)
                compare=["D01-D-combined"] if f=="D02" and variant.startswith("text") else ["D00-D-baseline"]
                add(phase,f,code,"DINO.md","base",key+"/{id}",field,compare,
                    kind="view" if alias or f=="V03" else "task",
                    detail="D00基準を参照" if alias and key=="D00" else "")
        # H01/H02/T01 are paired views of actual fixed tasks, not three more inference campaigns.
        for m in "QG":
            for op in ("F","P"):
                a=f"A-D-{op}{m}"
                add(phase,"H01",f"H01-{m}-{op}","DINO.md","links","graph/"+a+"/{id}",
                    compare=[f"A-O{m}-{op}{m}"],kind="view")
            for tag,prefix,op in (("F","A-O","F"),("P","A-O","P"),("JP","B-J","P")):
                for judge in "QG":
                    dest=f"{prefix}{m}D-{op}{judge}"
                    no=f"{prefix}{m}-{op}{judge}"
                    add(phase,"H02",f"H02-{m}-{tag}@{judge}","DINO.md","links","graph/"+dest+"/{id}",
                        compare=[no],kind="view",catalog_id=f"H02-{m}-{tag}")
                    if judge!=m:
                        add(phase,"T01",f"T01-{m}-{tag}","DINO.md","links","graph/"+dest+"/{id}",
                            compare=[no,f"{prefix}{m}D-{op}{m}"],kind="view",detail=dest)
    for c in catalog():
        family=c["family"]
        if c["scope"]!="diagnostic" or family in DETECT or family in ("NEG","BUD3"):
            continue
        model,variant=c["model"],c["variant"]
        code=c["condition_id"]
        command="solo" if family.startswith("X") else "mix"
        scope="dev8" if family=="T02" else "dev40"
        desc="OM上位4件で全組" if family=="X05" else ""
        if family in ("X03","X04","X06","X07","X08") or family=="X09" and variant!="full" or (
                family=="X12" and variant.startswith("S3")):
            desc="OM各画像の固定最大6組"
        pattern="graph/"+code+"/{id}"
        ref=comparison(family,model,variant)
        add("dev40",family,code,c["protocol"],command,pattern,compare=ref,scope=scope,detail=desc)
        for suffix,field in variants(code):
            ctrl=ref
            if suffix=="binary8": ctrl=[f"X06-{model}-binary8"]
            if suffix=="F": ctrl=[t+":F" for t in ref]+[code]
            if suffix=="own": ctrl=[code]
            if suffix.endswith("-agree"): ctrl=[code,f"T03-{model}-{suffix}"]
            add("dev40",family,code+":"+suffix,c["protocol"],command,pattern,field,ctrl,
                scope=scope,kind="view",catalog_id=code,detail=desc)
    for m in "QG":
        for method in ("S1","S3"):
            for regime,keys in (("fixed",["fixed1","fixed2","fixed3"]),("sampled",["seed08","seed09","seed10"])):
                code=f"X12-{m}-{method}-{regime}"
                add("dev40","X12",code,"SINGLE_MODEL.md","solo","consensus/"+code+"/{id}","votes",
                    [f"X12-{m}-{method}-{k}" for k in keys],catalog_id="",detail="3回中2回以上の一致")
    for c in ("QG","GQ","QGD","GQD"):
        for suffix in ("intersection","union"):
            add("dev40","T02",f"T02-{c}:{suffix}","DINO.md","mix",f"consensus/T02-{c}/{{id}}",
                suffix,[f"T02-{m}-{c}" for m in "QG"],scope="dev8",catalog_id="",kind="view")
    # Independent extensions are obligations even though the dev-only driver cannot dispatch them.
    # In particular never substitute the 8/40-image source rows for the independent 20/60.
    for r in rows.copy():
        f,c=r["family"],r["condition"]
        if r["phase"]!="dev40" or f not in (
                "V00","V01","V02","V03","BUD1","BUD2","D07","H05","T02","T03"):
            continue
        if (f=="D07" and c!="D07-D-full-tiles") or (f=="H05" and "mean" in c):
            continue
        conditional=f in ("D07","H05","T02","T03")
        detail=("選定時のみ。両順序とDなし対照も同じ20枚" if f=="T02" else
                "審査待ちでの既定の探索追試と対照。独立推論前に採否を確定" if conditional else
                "独立側の必須対照。追加辺の審査のみ共通20枚")
        rows.append(dict(r,phase="test",population="sample20" if f in ("V03","T02") else "test",
                         key="test/"+c,command="test-extra",detail=detail,
                         kind=("candidate" if conditional else r["kind"])))
    for m in "QG":
        for st in ("objects","joint"):
            code=f"BLANK-{m}-{st}"
            add("blank","NEG",code,"CONTROLS.md","blank",code+"/{id}",catalog_id="NEG-shared-blank")
        for op in "FP":
            code=f"GOLD-{m}-{op}"
            add("gold","GOLD",code,"CONTROLS.md","gold",code+"/{id}",catalog_id="",
                compare=[f"GOLD-{judge}-{method}" for judge in "QG" for method in "FP"
                         if m==judge or op==method],
                detail="旧40枚の正解2物体を固定。関係のみ診断")
    for i,label in enumerate(CLASS):
        code=f"BLANK-D00-{i}"
        add("blank","NEG",code,"CONTROLS.md","blank",code+"/{id}",catalog_id="NEG-shared-blank",detail=label)
    for i in range(3):
        code=f"REPLAY-002-{i}"
        add("blank","NEG",code,"CONTROLS.md","blank",code+"/{id}",catalog_id="NEG-shared-blank",scope="white")
        for threshold in ("0.25","0.40","0.50","0.60"):
            add("blank","NEG",code+":"+threshold,"CONTROLS.md","blank",code+"/{id}",threshold,
                [code],catalog_id="NEG-shared-blank",scope="white",kind="report",
                detail="白紙の旧問い合わせ。report.jsonのreplay_002を元出力と照合")
    for threshold in ("0.20","0.30","0.40","0.50"):
        add("blank","NEG","BLANK-D00-"+threshold,"CONTROLS.md","blank","BLANK-D00-*/{id}",threshold,
            ["BLANK-D00-"+str(i) for i in range(10)],catalog_id="NEG-shared-blank",kind="report",
            detail="各10語共通の生出力。report.jsonの画像別集計")
    for n,entry in enumerate(read(LEGACY)["runs"]):
        code=f"REPLAY-DOG-{n}"
        add("legacy","LEGACY",code,"DINO.md","legacy",code+"/{id}",
            compare=["REPLAY-DOG-0","REPLAY-DOG-1","REPLAY-DOG-3"],catalog_id="",
            detail=f"002同一画像を独立の開発診断で再実行。box=text=0.25 {entry['prompt']}")
    for phase in ("time8","time_test"):
        for c in PRIMARY:
            add(phase,"BUD3",c,"BUD3.md","budget","graph/"+c+"/{id}",catalog_id=f"BUD3-{c[-1]}-time",
                compare=[f"A-O{c[-1]}-P{c[-1]}"],
                detail="独立に単独運用費を計測" if phase=="time8" else "開発でS3比±20%の追試対象だけを固定",
                kind="timing" if phase=="time8" else "conditional")
    for phase in ("dev40","test"):
        for k in ("reverse","other-predicate","other-instance","absent-class"):
            code="NEG-shared-"+k
            add(phase,"NEG",code,"EVALUATION.md","human",k,kind="judgment",
                scope=phase if k=="reverse" else ("sample8" if phase=="dev40" else "sample20"))
    for group in ("solo","with-D","three"):
        for option in ("neither","recall","errors","both"):
            add("dev40","followup",group+"-"+option,"../ROADMAP.md","followup","",kind="decision",
                detail="開発結果から見逃し・誤案内を最も減らした変更を各1件選択。追試条件は独立比較前に固定",catalog_id="")
    for code,phase,detail in (
            ("test-freeze","test","独立比較前に評価・採点仕様・審査範囲・追加追試と必要量を固定"),
            ("test-extension","test","run_extra.py は test 未対応。V00〜02・BUD1/2を60枚、V03と選択時T02を共通20枚で実装"),
            ("select-D","dev8","D00より両端回収増・確認済み不在誤検出率非増から最大1つ。審査待ちはD07全景＋タイル"),
            ("select-H","dev8","S3より回収増・誤り非増から最大1方式。両モデルで追試。審査待ちはH05 D置換"),
            ("select-T","dev8","Dなしより回収増・誤り非増から最大1方式。両モデルで追試。審査待ちはT03"),
            ("real-negative","dev40","実写の確認済み不在画像×クラスで誤検出率、枠数、最大値を閾値別に比較"),
            ("review-014","dev8","旧014の3方式、D追加、Gemma単体の審査画面を点検し人手時間を測定"),
            ("sensitivity","dev40","IoU .3/.5/.7、glass除外、riding許容、両方向と誤りを別々に再集計"),
            ("human-edges","test","全方式の辺と追加辺を匿名審査。件数・未審査・所要時間・不明率と判定可能分の適合率"),
            ("closure","test","保存した成否を再集計し、費用、改善と悪化、適用限界、未実施をRESULTS.mdへ記録")):
        add(phase,"gate",code,"../ROADMAP.md","gate","",kind="decision",detail=detail,catalog_id="")
    required={c["condition_id"] for c in catalog()}
    if required-{r["catalog_id"] for r in rows}:
        raise ValueError("Unmapped catalog codes: "+repr(required-{r["catalog_id"] for r in rows}))
    keys={r["key"] for r in rows}
    if len(keys)!=len(rows):
        raise ValueError("Duplicate plan key")
    for r in rows:
        for k in r["controls"].split("|"):
            if k and r["phase"]+"/"+k not in keys:
                raise ValueError(("Missing comparison",r["key"],k))
    return rows


def tsv(rows):
    buf=io.StringIO()
    writer=csv.DictWriter(buf,fieldnames=rows[0].keys(),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def files():
    rows=build()
    ids=populations()
    meta=read(EXP/"dataset/evaluation/summary.json")
    ids.update(sample8=meta["development"]["sample_ids"],sample20=meta["independent"]["sample_ids"])
    payload={"requirements.tsv":tsv([dict(r,expected_images=len(ids[r["population"]])) for r in rows]),
             "populations.tsv":tsv([dict(scope=k,order=i+1,image_id=v)
                                    for k,vs in ids.items() for i,v in enumerate(vs)])}
    return dict(payload,**{"sources.json":(json.dumps(dict(
        protocol={doc:sha(EXP/doc) for doc in DOCS},ledger={k:digest(v) for k,v in payload.items()},
        legacy_sha256=sha(LEGACY),
        sample_files={n:sha(EXP/"dataset"/n) for n in ("images.jsonl","dev8.jsonl","dev40.jsonl",
            "evaluation/annotations.jsonl","evaluation/dev40-annotations.jsonl",
            "evaluation/dev-negative-candidates.jsonl","evaluation/test-negative-candidates.jsonl",
            "evaluation/dev-missing-alternates.jsonl","evaluation/test-missing-alternates.jsonl")},
        catalog_entries=len(list(catalog())),rows=len(rows)),indent=2)+"\n").encode()})


if __name__=="__main__":
    for name,data in files().items():
        path=HERE/name
        if path.exists():
            if path.read_bytes()!=data:
                raise ValueError("Ledger changed: save differences in a new plan version")
        else:
            path.write_bytes(data)
        print(name,digest(data))

"""Reproduce all selected subsets before loading any camera links or reference masks. CPU only."""
import argparse
from collections import Counter
import gzip
from pathlib import Path
from cohort import (HERE,ROOT,COHORT,MAP,MANIFEST,rules,need,digest,sha,lines,packed,read,
                    fixed,stream_rows,inventory,member,wisdom)
import transfer as t
import freeze
import bin_eval as be
import evaluate_counts as scores
import review_counts

DECISIONS = HERE/"decisions-v1"
REPORT = HERE/"reports-v1"
COHORT_HASH = "9f471700016a9669e8bc26435d9cd9c12068d43ef079a2e42ba5f8d62ca8d920"
MAP_HASH = "48cf1e36d9b3b57576ab63dfc4ef6c2bcae2375b4f622018305f7cf30496ce0e"
PLAN_HASH = "7de51f64a6e8bfc04ea726e0a1b4fff1e88b7aa66ceb49ef7d80f862c5695b13"


def preserve(folder,files,save):
    for name,data in files.items():
        fixed(folder/name,data,save)
    need(set(files)=={p.name for p in folder.iterdir()},"unexpected files in "+folder.name)


def apply_rules(raw,cfg):
    expected = {(s["id"],s["sha256"],s["frame_id"],code) for s in cfg["sources"] for code in be.CODES}
    need(len(raw)==len(expected) and
         {(r["id"],r["sha256"],r["frame_id"],r["condition"]) for r in raw}==expected,"wrong coverage")
    entries = [(dict(plan,source="wisdom"),selected) for row in raw for plan,selected in freeze.reduce(row)]
    need(len(entries)==len({(r["id"],r["condition"],r["policy"]) for r,_ in entries})
         == len(cfg["sources"])*27,"missing decisions")
    return entries


def lock_decisions(save=False):
    cfg = t.planning()
    need(digest(cfg)==PLAN_HASH and digest(read(t.DEST/"manifest.json")["config"]["assets"])==t.ASSETS,
         "different plan or assets")
    raw,proof = be.before(t.DEST,cfg)
    entries = apply_rules(raw,cfg)
    data = lines(plan for plan,_ in entries)
    meta = dict(development=True,train_only=True,run=cfg["run"],prior=MANIFEST,plan=PLAN_HASH,
                paired_layouts=20,source=proof,cohort=COHORT_HASH,mapping=MAP_HASH,
                primary=["R2-D",rules.PRIMARY],comparison=["R2-D","original"],options=rules.POLICIES,
                count=len(entries),digest=digest(data),script=sha(Path(__file__)))
    preserve(DECISIONS,{"decisions.jsonl":data,"manifest.json":packed(meta)+b"\n"},save)
    return cfg,raw,entries,meta


def references(cfg):
    need(sha(COHORT)==COHORT_HASH and sha(MAP)==MAP_HASH,"different layout selection")
    sampling,excluded = inventory()
    need(sampling==read(COHORT),"different ranking")
    source = {x["id"]:x for x in cfg["sources"]}
    mapping = list(stream_rows(MAP))
    expected = {(x["scene"],v) for x in sampling["ranked"] if x["selected"] for v in wisdom.VIEWS}
    need(len(mapping)==len(source)==len(expected)==40 and {x["id"] for x in mapping}==set(source)
         and {(x["scene"],x["view"]) for x in mapping}==expected,"different view pairs")
    docs = {}
    for row in mapping:
        i,v = row["scene"],row["view"]
        src = source[row["id"]]
        name = member(i,v)
        mask = member(i,v,True)
        need(name==row["source_image"] and mask==row["source_mask"] and
             digest(wisdom.read_member(name))==row["sha256"]==src["sha256"] not in excluded,"wrong member")
        raw = wisdom.read_member(mask)
        w,h,items = wisdom.instances(raw)
        with wisdom.Image.open(ROOT/src["path"]) as img:
            need(img.size==(w,h),"mask dimensions")
        docs[src["id"]] = dict(src,scene=i,view=v,selection="id_hash",width=w,height=h,objects=items,
                              quantity=len(items),overlap=wisdom.overlap(items),mask=mask,mask_sha256=digest(raw))
    return docs


def by_layout(rows):
    result = []
    for condition,policy in sorted({(r["condition"],r["policy"]) for r in rows}):
        group = [r for r in rows if (r["condition"],r["policy"])==(condition,policy)]
        pairs = []
        for scene in sorted({r["scene"] for r in group}):
            pair = [r for r in group if r["scene"]==scene]
            need(len(pair)==2 and {r["view"] for r in pair}==set(wisdom.VIEWS),"missing or repeated view")
            pairs.append(dict(both_exact=all(r["count_exact"] for r in pair),
                              both_supported=all(r["supported_exact"] for r in pair),
                              change=sum(r["vs_D"]["error_change"] for r in pair),
                              any_loss=any(r["vs_D"]["lost"] for r in pair)))
        causes = Counter("better" if p["change"]<0 else "worse" if p["change"]>0 else "equal" for p in pairs)
        result.append(dict(parent=condition,policy=policy,layouts=len(pairs),
                           both_exact=sum(r["both_exact"] for r in pairs),
                           both_supported=sum(r["both_supported"] for r in pairs),
                           any_position_loss_vs_D=sum(r["any_loss"] for r in pairs),
                           mae_better_vs_D=causes["better"],mae_equal_vs_D=causes["equal"],
                           mae_worse_vs_D=causes["worse"]))
    return result


def assemble(raw,entries,docs):
    original = {(r["id"],r["condition"]):r for r in raw}
    base = {k:be.score(r,docs[r["id"]]) for k,r in original.items()}
    rows = []
    for choice,selected in entries:
        key = (choice["id"],choice["condition"])
        rows.append(scores.report_row(choice,selected,docs[key[0]],original[key],base[key],base[key[0],scores.OLD]))
    groups,diagnostics,paired = scores.comparisons(rows)
    # id_hash is constant across the new cohort, so this would repeat the all-images aggregate.
    groups = [r for r in groups if r["part"]!="id_hash"]
    diagnostics = [r for r in diagnostics if r["part"]!="id_hash"]
    layouts = by_layout(rows)
    need(len(groups)==81 and len(diagnostics)==6 and len(layouts)==27 and len(paired)*2==len(entries)
         and all(r["layouts"]*2==len(docs) for r in layouts),"incomplete comparison")
    html = review_counts.render(ROOT,REPORT,docs,original,rows).decode()
    first = html.index("© Amazon")
    last = html.index("UC Berkeley",first)
    html = (html[:first]+html[last:]).replace("実写30枚の事後探索","別の20配置40枚で固定規則を追試")
    html = html.replace("../../bin_media/","../../../bin_media/").replace("公開矩形・可視","公開可視")
    return {"summary.tsv":scores.tsv(groups),"diagnosis.tsv":scores.tsv(diagnostics),
            "frames.tsv":scores.tsv(map(scores.frame,rows)),"layouts.tsv":scores.tsv(layouts),
            "paired_views.tsv":scores.tsv(paired),"details.jsonl.gz":gzip.compress(lines(rows),mtime=0),
            "compare.html":html.encode(),"references.jsonl.gz":gzip.compress(lines(docs[k] for k in sorted(docs)),mtime=0)}


def main(stage,save=False):
    # Score can only replay a previously saved and byte-identical decision archive.
    cfg,raw,entries,meta = lock_decisions(save and stage=="freeze")
    print("verified",meta["count"],"decisions",meta["digest"],flush=True)
    if stage=="freeze":
        return
    docs = references(cfg)
    files = assemble(raw,entries,docs)
    receipt = dict(run=cfg["run"],decisions=digest(meta),reference=MAP_HASH,
                   archive=wisdom.ORIGIN[wisdom.ARCHIVE.name]["sha256"],images=len(docs),development=True,
                   observed_instances=sum(r["quantity"] for r in docs.values()),script=sha(Path(__file__)),
                   files={name:digest(data) for name,data in files.items()})
    files["receipt.json"] = packed(receipt)+b"\n"
    preserve(REPORT,files,save)
    print("verified",REPORT.name,digest(files["receipt.json"]))


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=("freeze","score"))
    p.add_argument("--save",action="store_true")
    opt = p.parse_args()
    main(opt.stage,opt.save)

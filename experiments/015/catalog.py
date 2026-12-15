"""Frozen protocol inventory; unit expansion happens before each dependent stage."""
import csv
from sg_log import HERE, digest

with (HERE/"conditions.tsv").open(encoding="utf8") as stream:
    FIXED = list(csv.DictReader(stream,delimiter="\t"))

EXTRAS = {
    "X01":"schema plain relation-first", "X02":"single per-class tiles",
    "X03":"full pad0 pad5 pad20 dual", "X04":"numeric marks both",
    "X05":"group2 group3 group4 union", "X06":"list direction4 binary8",
    "X07":"swap-id reverse-input reverse-predicate reverse-options",
    "X08":"names definitions evidence text-only", "X09":"full pair count guided",
    "X10":"revised", "X11":"joint1536 joint4096 joint-short joint-penalty desc1536 desc4096 desc-short desc-penalty",
    "X12":"S1-fixed1 S1-fixed2 S1-fixed3 S1-seed08 S1-seed09 S1-seed10 S3-fixed1 S3-fixed2 S3-fixed3 S3-seed08 S3-seed09 S3-seed10",
    "D00":"baseline","D01":"combined reversed","D02":"bare text15 text25 text35 bike mug",
    "D03":"020 030 040 050","D04":"030 050 070 none","D05":"suppress flag",
    "D06":"top2 top4 top6 top12 unlimited balanced","D07":"full full-tiles tiles","D08":"competition local",
    "V00":"D OQ OG", "V01":"D OQ OG","V02":"D OQ OG","V03":"forward reverse noun",
    "H01":"F P","H02":"F P JP","H03":"plus1 plus2 plus4 iou50 iou80 iou95",
    "H04":"keepM keepD","H05":"D-static mean-static D-recrop mean-recrop",
    "H06":"preferM preferD select select-reverse", "H07":"agreement reclassify",
    "H08":"names OM","H09":"D M","H10":"tiles low","H11":"S1-match S1-recheck S2-match S2-recheck",
    "H12":"nearest random source", "T01":"F P JP","T02":"QG GQ QGD GQD","T03":"withD noD F-agree P-agree",
    "BUD1":"OM D OM-first D-first","BUD2":"OM D union","BUD3":"time",
    "NEG":"reverse other-predicate other-instance absent-class blank",
}


def catalog():
    assert len({r["condition_id"] for r in FIXED})==36
    for m in "QG":
        assert sorted(r["solo_method"] for r in FIXED if r["models"]==m)==[f"S{i}" for i in range(1,8)]
    for row in FIXED:
        yield dict(row,scope="core",replicate=0)
    for family,variants in EXTRAS.items():
        for m in ("QG" if family.startswith(("X","H","BUD","T")) else ["D" if family[0]=="D" else "shared"]):
            for variant in variants.split():
                yield dict(condition_id=f"{family}-{m}-{variant}",family=family,variant=variant,model=m,
                           scope="reference" if family in ("H01","H02","T01") else "diagnostic",
                           protocol="SINGLE_MODEL.md" if family.startswith("X") else
                                    "EVALUATION.md" if family=="NEG" else "DINO.md")


def split_order(rows):
    return sorted(rows,key=lambda r:digest(("015|20261215|validation|"+r["id"]).encode()))

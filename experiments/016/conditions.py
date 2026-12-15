"""Expand planned contrasts without treating an unavailable model as a completed run."""
from itertools import product
from pathlib import Path


def plan():
    for split in ("development","independent"):
        available_k = ("K0","K1","K1_equal","K2","K3","K4") if split=="development" else (
            "K2","K2_window","K3_window")
        for k in available_k:
            yield split,"frames",k,"-","selection","-","-"
        for rec, variants in {
            "R0":("Q","G"),
            "R1":("Q-one","G-one","Q-staged","G-staged"),
            "R2":("D","D-geometry"),
            "R3":("D-Q","D-G"),
            "R4":("Q+D-Q","G+D-G"),
            "R5":("Q-D-Q","G-D-G"),
            "R6":("Q+G","Q+G+D")
        }.items():
            kinds = ("global","local") if rec in ("R1","R3","R4") else ("base",)
            for k,variant in product(available_k,variants):
                if k!="K2" and rec not in ("R1","R2","R4"):
                    continue
                for form in (kinds if "one" not in variant else ("global",)):
                    yield split,"record",k,rec,variant+"-"+form,"-","-"
            for variant in variants:
                methods = ["I0"] if rec=="R0" else ["I1","I2","I3","I4","I5"]
                if variant=="D":
                    methods=["I1"]
                for method in methods:
                    for ranker in (["lexical","text-vector","image-vector","fusion"]
                                   if method in ("I2","I4") else ["lexical"]):
                        yield split,"search","K2",rec,variant,method,ranker
        for variant in ("D-Q","D-G","Q-only","G-only"):
            yield split,"query-time","K3","-",variant,"I6","-"
        for variant in ("ocr",):
            yield split,"search","K2","-",variant,"I0","lexical"
        for stage,variants in {
            "capture":["overview","overview+close","overview+close+open"],
            "frame-recheck":["K2_extra"],
            "scope":["full","tile","local","subdivide1","subdivide2","cap12"],
            "box":["0.30","0.20"],
            "reading":["image-only","rotate90","ocr","ocr+vlm"],
            "pairs":["all-sampled","parent+adjacent+nearest3"],
            "singletons":["keep","agreement"],
            "track":["independent","forward","appearance+text+parent","bidirectional"],
            "time":["retrospective","prefix"],
            "diagnostic":["box","entity","parent","history","parsed-question"]
        }.items():
            for variant in variants:
                yield split,stage,"-","-",variant,"-","-"


def tsv():
    columns="condition_id split stage keyframes recognition variant index ranker".split()
    records=list(plan())
    if len(set(records))!=len(records):
        raise ValueError("Duplicate condition")
    return "\n".join(["\t".join(columns)]+["\t".join(("/".join(r), *r)) for r in records])+"\n"


if __name__=="__main__":
    path=Path(__file__).with_suffix(".tsv")
    if path.exists() and path.read_text(encoding="utf8")!=tsv():
        raise ValueError("Conditions changed, save a new version")
    if not path.exists():
        path.write_text(tsv(),encoding="utf8",newline="\n")
    print("Planned contrasts",len(list(plan())))

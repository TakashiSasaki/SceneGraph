"""Small CPU fixtures for the public box alignment. No stored predictions or model imports."""
from copy import deepcopy
import csv
import gzip
import io
from itertools import permutations
from pathlib import Path
import random
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import matching as m

A,B=m.MAIN
FULL=[0.,0.,1.,1.]
LEFT=[0.,0.,.5,1.]
RIGHT=[.5,0.,1.,1.]


def box(label="book",bbox=FULL,occluded=False):
    return dict(label=label,bbox=list(bbox),occluded=occluded)


def node(key,label="book",bbox=FULL):
    return dict(id=key,label=label,bbox=list(bbox))


def result(*nodes,status="ok"):
    return dict(status=status,nodes=list(nodes))


def reference(key,*boxes,absent=()):
    return dict(id=key,boxes=list(boxes),absent=list(absent))


def data(files,name):
    raw=files[name]
    if name.endswith(".gz"):
        raw=gzip.decompress(raw)
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8")),delimiter="\t"))


def choose(rows,**fields):
    selected=[r for r in rows if all(r[k]==str(v) for k,v in fields.items())]
    if len(selected)!=1:
        raise AssertionError(f"unexpected row count {len(selected)} for {fields}")
    return selected[0]


class Alignment(unittest.TestCase):
    def test_augmenting_match_beats_largest_first(self):
        # Prediction x has a stronger first match, but it is the second object's only option.
        boxes=[box(bbox=[0,0,.6,1]),box(bbox=[.2,0,.8,1])]
        nodes=[node("x",bbox=[.05,0,.65,1]),node("y",bbox=[0,0,.35,1])]
        links,_=m.matches(boxes,nodes)
        self.assertEqual({i:v[0] for i,v in links[.5].items()},{0:1,1:0})
        self.assertEqual(len(links[.7]),1)

    def test_rectangular_assignments_against_exhaustive_search(self):
        rng=random.Random(20261215)
        for x in range(1,5):
            for y in range(1,5):
                for _ in range(8):
                    matrix=[[rng.choice([0.,.3,.45,.50,.6,.7,.9,1.]) for _ in range(y)] for _ in range(x)]
                    for cut in m.THRESHOLDS:
                        out=m.assign(matrix,cut)
                        self.assertEqual(len(out),len(set(out.values())))
                        self.assertTrue(all(matrix[i][j]>=cut for i,j in out.items()))
                        # A full assignment of the smaller side extends every feasible partial one.
                        values=[]
                        for order in permutations(range(max(x,y)),min(x,y)):
                            candidate=[matrix[i][j] if x<=y else matrix[j][i] for i,j in enumerate(order)]
                            valid=[s for s in candidate if s>=cut]
                            values.append((len(valid),sum(valid)))
                        count,total=max(values)
                        self.assertEqual(len(out),count)
                        self.assertAlmostEqual(sum(matrix[i][j] for i,j in out.items()),total)

    def test_iou_boundaries_and_class_isolation(self):
        for t in m.THRESHOLDS:
            pred=[node("other","bookcase"),node("small","shelf",[0,0,t,1])]
            links,best=m.matches([box("shelf")],pred)
            self.assertEqual(best[0],t)
            for cut in m.THRESHOLDS:
                self.assertEqual(links[cut],{0:(1,t)} if cut<=t else {})
        self.assertEqual(m.matches([],[])[0][.5],{})

    def test_area_boundaries(self):
        self.assertEqual(m.factors(box(bbox=[0,0,.099,.1]),1)["area"],"lt1pct")
        self.assertEqual(m.factors(box(bbox=[.2,0,.3,.1]),1)["area"],"1to5pct")
        self.assertEqual(m.factors(box(bbox=[.2,0,.3,.5]),2)["area"],"ge5pct")

    def test_one_prediction_shared_by_strata(self):
        gold={"x":reference("x",box(),box(occluded=True))}
        tables=m.tables({"x":{A:result(node("n1"))}},gold)
        strata=[r for r in data(tables,"strata.tsv") if r["iou"]=="0.50" and r["scope"]=="all"]
        for f in m.FACTORS:
            self.assertEqual(sum(int(r["matched"]) for r in strata if r["factor"]==f),1)
            self.assertEqual(sum(int(r["boxes"]) for r in strata if r["factor"]==f),2)
        self.assertEqual(choose(strata,level="multiple")["boxes"],"2")
        links=[r for r in data(tables,"matches.tsv.gz") if r["iou"]=="0.50"]
        self.assertEqual(sum(int(r["unmatched_despite_overlap"]) for r in links),1)
        self.assertEqual(data(tables,"absent.tsv"),[])


class Tables(unittest.TestCase):
    def fixture(self):
        gold={
            "a":reference("a",box(bbox=LEFT),box(bbox=RIGHT,occluded=True),absent=("chair",)),
            "b":reference("b",box("drawer"),absent=("table",)),
            "c":reference("c",absent=("book","table")),
            "d":reference("d",box("desk"),absent=("box",)),
        }
        pred={
            "a":{A:result(node("c",bbox=LEFT),node("s","chair")),
                 B:result(node("d",bbox=RIGHT),node("z","suitcase"))},
            "b":{A:result(status="invalid"),B:result(node("x","drawer"),node("y","table"))},
            "c":{A:result(node("e","book"),node("f","book")),B:result()},
            "d":{A:result(),B:result(status="upstream_failed")},
        }
        return pred,gold

    def test_denominators_unknown_labels_and_absence(self):
        pred,gold=self.fixture()
        gold["a"].update(present=["book","suitcase"],unknown=["desk"])
        files=m.tables(pred,gold)
        rows=data(files,"summary.tsv")
        a=choose(rows,condition=A,iou="0.50",scope="all")
        self.assertEqual([a[k] for k in ("images","positive_images","ok","nonempty","empty_ok","boxes","matched",
                                         "complete","absent_pairs","absent_emitted","absent_boxes")],
                         ["4","3","3","2","1","4","1","0","5","2","3"])
        self.assertEqual(choose(rows,condition=A,iou="0.50",scope="ok")["absent_pairs"],"4")
        self.assertEqual(choose(rows,condition=A,iou="0.50",scope="nonempty")["images"],"2")
        b=choose(rows,condition=B,iou="0.50",scope="all")
        self.assertEqual((b["matched"],b["complete"],b["absent_emitted"]),("2","1","1"))
        cases=data(files,"images.tsv")
        self.assertEqual(choose(cases,condition=B,iou="0.50",id="c")["complete"],"0")
        label=choose(data(files,"classes.tsv"),condition=B,iou="0.50",scope="all",label="suitcase")
        self.assertEqual((label["predictions"],label["absent_pairs"],label["matched"]),("1","0","0"))
        self.assertEqual(choose(data(files,"absent.tsv"),condition=A,iou="0.50",id="c",label="book")["boxes"],"2")

    def test_same_image_gain_and_loss_and_paired_scope(self):
        files=m.tables(*self.fixture())
        rows=data(files,"pairs.tsv")
        whole=choose(rows,comparison="main",scope="all",iou="0.50")
        self.assertEqual([whole[k] for k in ("images","base_matched","test_matched","kept","gain","loss","delta",
                                             "more","less","new_absent","cleared_absent","complete_gain")],
                         ["4","1","2","0","2","1","1","1","0","1","2","1"])
        both=choose(rows,comparison="main",scope="both_ok",iou="0.50")
        self.assertEqual((both["images"],both["gain"],both["loss"],both["delta"]),("2","1","1","0"))
        emitted=choose(rows,comparison="main",scope="both_nonempty",iou="0.50")
        self.assertEqual(emitted["images"],"1")
        image=choose(data(files,"paired_images.tsv.gz"),comparison="main",id="a",iou="0.50")
        self.assertEqual((image["gain_indices"],image["loss_indices"]),("2","1"))

    def test_full_factorial_and_merged_failures(self):
        arms=[f"{a}-{rule}-{cap}" for a in ("article","bare") for rule in ("original","clip1px")
              for cap in (12,24,"all") if cap!="all" or rule=="clip1px"]
        gold={"a":reference("a",box())}
        pred={"a":{arm:result(node("D")) for arm in arms}}
        only=m.tables(pred,gold)
        self.assertEqual(len(data(only,"summary.tsv")),10*3*3)
        self.assertEqual(len(data(only,"pairs.tsv")),16*3*3)
        for model in ("Q","G"):
            pred["a"][model]=result() if model=="Q" else result(status="truncated")
            for d in (A,B):
                pred["a"][model+"+"+d]=result(node("D.n")) if model=="Q" else result(status="upstream_failed")
        full=m.tables(pred,gold)
        self.assertEqual(len(data(full,"summary.tsv")),16*3*3)
        self.assertEqual(len(data(full,"pairs.tsv")),26*3*3)
        rows=data(full,"pairs.tsv")
        valid=choose(rows,scope="both_ok",iou="0.50",base="Q",test="Q+"+B)
        self.assertEqual((valid["images"],valid["gain"]),("1","1"))
        failed=choose(rows,scope="both_ok",iou="0.50",base=A,test="G+"+A)
        self.assertEqual((failed["images"],failed["gain"]),("0","0"))

    def test_no_boxes_or_no_valid_predictions(self):
        files=m.tables({"a":{A:result(status="invalid")}},{"a":reference("a",absent=["chair"])})
        self.assertEqual(data(files,"matches.tsv.gz"),[])
        totals=choose(data(files,"summary.tsv"),scope="ok",condition=A,iou="0.50")
        self.assertEqual((totals["images"],totals["absent_pairs"]),("0","0"))

    def test_validation_and_no_mutation(self):
        pred,gold=self.fixture()
        copy=deepcopy((pred,gold))
        files=m.tables(pred,gold)
        self.assertEqual(copy,(pred,gold))
        self.assertEqual(files,m.tables(dict(reversed(list(pred.items()))),dict(reversed(list(gold.items())))))
        for mutate in (lambda p,g:g["a"]["absent"].append("book"),
                       lambda p,g:g["a"].update(present=["chair"]),
                       lambda p,g:p["a"].pop(B),
                       lambda p,g:p["a"][A]["nodes"].append(node("c")),
                       lambda p,g:p["a"][A].update(status="invalid"),
                       lambda p,g:p["b"][A].update(status="planned"),
                       lambda p,g:g["a"]["boxes"][0].update(occluded="False"),
                       lambda p,g:p["a"][A]["nodes"][0].update(bbox=[0,0,0,1]),
                       lambda p,g:g["a"]["boxes"][0].update(bbox=[0,0,float("nan"),1])):
            p,g=deepcopy((pred,gold))
            mutate(p,g)
            with self.assertRaises(ValueError):
                m.tables(p,g)


if __name__=="__main__":
    unittest.main()

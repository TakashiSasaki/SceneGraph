"""CPU checks for filtering, reference separation, unweighted assignment and saved overlays."""
from collections import Counter
import gzip
from html.parser import HTMLParser
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import freeze
import evaluate_counts as scores
import rules


def box(x,y,w=.1,h=.1,score=.8):
    return dict(bbox=[x,y,x+w,y+h],score=score)


class Filters(unittest.TestCase):
    def test_reject_side_information(self):
        for k in ("expected","mask","label","id","view","scene","quantity"):
            self.assertRaises(ValueError,rules.choose,[dict(box(.2,.3),**{k:0})],"full")
        for bad in (box(-.01,.25),box(.4,.4,0),box(.2,.3,score=float("nan"))):
            self.assertRaises(ValueError,rules.choose,[bad],"full")

    def test_no_relabeling_or_implicit_count(self):
        items = [dict(box(.2,.3,score=.31),label="plate",id="a"),
                 dict(box(.2,.3,score=.68),label="jar",id="b")]
        row = dict(id="anonymous",condition="R2-D",outcome="ok",nodes=items,count=2,task_id="t")
        choices = {plan["policy"]:out["nodes"] for plan,out in freeze.reduce(row)}
        self.assertEqual(choices["full"],items[1:])
        self.assertEqual(choices["original"],items)
        self.assertRaises(ValueError,list,freeze.reduce(dict(row,outcome="failed")))
        self.assertRaises(ValueError,list,freeze.reduce(dict(row,nodes=[items[0]]*2)))
        self.assertEqual(rules.choose([],"full")["selected"],[])

    def test_aggregate_and_border(self):
        proposals = [box(0,0,1,1),box(.2,.2,.5,.5),box(.24,.26),box(.4,.28),box(.5,.45),box(0,.5)]
        result = rules.choose(proposals,"full")
        self.assertEqual(result["selected"],[2,3,4])
        self.assertEqual([r["reason"] for r in result["removed"]],["large","group","border"])
        self.assertEqual(rules.choose(proposals[1:4],"nms_group")["selected"],[0,1,2])
        self.assertEqual(rules.choose([box(.05,.3)],"full")["selected"],[0])

    def test_estimated_bin_and_single_large_item(self):
        single = [box(.1,.1,.8,.8)]
        self.assertEqual(rules.choose(single,"full")["selected"],[])
        self.assertEqual(rules.choose(single,"estimated_bin")["selected"],[0])
        r = rules.choose(single+[box(.3,.3),box(.01,.01)],"estimated_bin")
        self.assertEqual((r["anchor"],r["selected"]),(0,[1]))

    def test_count_error_can_cancel(self):
        objects = [dict(box(.25,.3),id="a"),dict(box(.6,.6),id="b")]
        proposed = [dict(box(.25,.3),id="n1",label="jar"),dict(box(.25,.3),id="n2",label="plate")]
        doc = dict(id="f",sha256="s",frame_id="t",objects=objects,scene=1,view="v",selection="mock",quantity=2)
        r = dict(id="f",sha256="s",frame_id="t",nodes=proposed,count=2,outcome="ok")
        parsed = scores.be.score(r,doc)
        self.assertTrue(parsed["count_exact"])
        self.assertFalse(parsed["supported_exact"])
        self.assertEqual(len(scores.hits(parsed)),1)
        self.assertRaises(ValueError,scores.movement,parsed,dict(parsed,id="other"))


def independent_cardinality(objects,nodes,threshold):
    """Unweighted bipartite matching with augmenting paths, independent of SciPy assignment."""
    adjacent = [[k for k,n in enumerate(nodes) if rules.iou(o["bbox"],n["bbox"]) >= threshold-1e-12]
                for o in objects]
    owner = {}
    def augment(i,seen):
        for k in adjacent[i]:
            if k in seen:
                continue
            seen.add(k)
            if k not in owner or augment(owner[k],seen):
                owner[k] = i
                return True
        return False
    return sum(augment(i,set()) for i in range(len(objects)))


class Gallery(HTMLParser):
    def __init__(self):
        super().__init__()
        self.pics, self.sections, self.rects = [],[],Counter()

    def handle_starttag(self,tag,attrs):
        a = dict(attrs)
        if tag=="img":
            self.pics.append((a["alt"],a["src"]))
        elif tag=="section":
            self.sections.append(a["id"])
        elif tag=="rect":
            self.rects[a["class"]] += 1


class Archive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        old = Path.open
        def guarded(p,*a,**kwargs):
            if (p.is_relative_to(freeze.MEDIA/"reference") or p.is_relative_to(scores.be.BASE/"annotations")
                or p.is_relative_to(freeze.MEDIA/"reports")):
                raise AssertionError("premature access to annotation or score "+str(p))
            return old(p,*a,**kwargs)
        with patch.object(Path,"open",guarded),patch.object(scores.be,"after",side_effect=AssertionError()):
            cls.entries,cls.raw,cls.plans,cls.meta = freeze.generate()
        cls.docs = {}
        for tag in freeze.DATASETS:
            cls.docs.update(scores.be.after(tag,cls.plans[tag]))
        cls.rows = [json.loads(x) for x in gzip.decompress((scores.REPORT/"details.jsonl.gz").read_bytes()).splitlines()]

    def test_counts_and_raw_binding(self):
        self.assertEqual((len(self.entries),len(self.rows),len(self.docs)),(810,810,30))
        self.assertEqual(sum(r["quantity"] for r in self.docs.values()),205)
        for (decision,out),r in zip(self.entries,self.rows,strict=True):
            self.assertEqual((decision["id"],decision["condition"],decision["policy"]),
                             (r["id"],r["condition"],r["policy"]))
            self.assertEqual([n["id"] for n in out["nodes"]],r["selected_ids"])
            self.assertEqual(r["count"],len(out["nodes"]))
            self.assertEqual(r["count"]-r["expected"],
                             len(r["scores"]["0.5"]["unassigned"])-len(r["scores"]["0.5"]["missed"]))

    def test_all_match_counts(self):
        for (_,out),r in zip(self.entries,self.rows,strict=True):
            for t in scores.THRESHOLDS:
                n = independent_cardinality(self.docs[r["id"]]["objects"],out["nodes"],float(t))
                self.assertEqual(n,len(scores.hits(r,t)))

    def test_saved_receipt(self):
        receipt = scores.read(scores.REPORT/"receipt.json")
        self.assertEqual(receipt["decisions"],scores.digest(self.meta))
        self.assertEqual(receipt["script"],scores.sha(Path(scores.__file__)))
        for k,v in receipt["files"].items():
            self.assertEqual(scores.sha(scores.REPORT/k),v)

    def test_gallery(self):
        html = Gallery()
        html.feed((scores.REPORT/"compare.html").read_text("utf8"))
        self.assertEqual(set(html.sections),set(self.docs))
        self.assertEqual(len(html.pics),60)
        for ident,path in html.pics:
            self.assertEqual((scores.REPORT/path).resolve(),scores.ROOT/self.docs[ident]["path"])
        self.assertEqual(html.rects["truth"]+html.rects["miss"],410)
        self.assertEqual(html.rects["match"],html.rects["truth"])
        self.assertEqual(html.rects["drop"],sum(len(r["removed"]) for r in self.rows if r["policy"]=="full"))


if __name__ == "__main__":
    unittest.main()

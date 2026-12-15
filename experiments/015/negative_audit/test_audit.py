"""CPU-only audit checks. No inference, independent dataset or writes."""
from collections import defaultdict
from copy import deepcopy
import csv
import json
import unittest

from audit import changed,combine,node_analysis
from sources import HERE,CLASSES,state,reindex,packet
from candidate_checker import check_candidates

G = dict(id="example",group="wearing",subject=dict(label="person",bbox=[0,0,.5,1]),
         object=dict(label="hat",bbox=[.1,.1,.2,.2]),predicate="wearing")


def node(n,label,bbox):
    return dict(id="n"+str(n),label=label,bbox=bbox)


def baseline():
    return {("example",k):dict(state="absent" if k=="chair" else
                 "presence_evidence" if k in ("hat","person") else "unknown",negative_lines=[3]) for k in CLASSES}


class LabelTests(unittest.TestCase):
    def test_narrower_not_absence(self):
        woman = dict(confidence=0,description="Woman")
        self.assertEqual(state("person",[woman],[]),("unknown",[],[woman]))
        self.assertEqual(state("person",[woman],["vr"])[0],"presence_evidence")
        self.assertEqual(state("cup",[dict(confidence=0,description="Mug")],[])[0],"unknown")

    def test_conflicts_not_counted(self):
        chair = dict(confidence=0,description="Chair")
        self.assertEqual(state("chair",[chair],[])[0],"absent")
        self.assertEqual(state("chair",[chair],[1])[0],"conflict")
        self.assertEqual(state("chair",[chair,dict(chair,confidence=1)],[])[0],"conflict")

    def test_multiple_boxes_one_verified_negative(self):
        items = [node(1,"chair",[0,0,.5,1]),node(2,"chair",[0,0,.5,1]),node(3,"dog",[0,0,.5,1])]
        result,cases,_ = node_analysis("old40","example","D",packet(reindex(items,"D"),"test"),
                                       G,baseline(),defaultdict(list),{})
        counts = result["stats"]
        self.assertEqual((counts["nodes_absent"],counts["emitted_absent"],cases[0]["count"]),(2,1,2))
        self.assertEqual((counts["nodes_unknown"],counts["same_iou08_pairs"],counts["different_iou08_pairs"]),(1,1,2))
        self.assertEqual(counts["other_endpoint_overlap"],3)
        self.assertEqual(counts["assigned_endpoints"],0)

    def test_retention_not_only_counts(self):
        left = packet(reindex([node(1,"person",G["subject"]["bbox"])],"Q"),"test")
        extra = packet(reindex([node(1,"person",G["subject"]["bbox"]),node(2,"hat",G["object"]["bbox"]),
                        node(3,"chair",[0,0,.5,1])],"D"),"test")
        joint,counts = combine(left,extra,baseline(),G)
        self.assertEqual((counts["D_accepted"],counts["D_suppressed"]),(2,1))
        comparison = changed(left,joint,baseline(),G)
        self.assertEqual((comparison["endpoint_gain"],comparison["both_gain"],comparison["absent_gain"]),(1,1,1))
        self.assertEqual(changed(joint,packet([],"invalid","failed"),baseline(),G),{"unpaired":1})

    def test_invalid_not_empty(self):
        row,absent,_ = node_analysis("dev8","example","D07",packet([],"invalid","failed"),
                                     G,baseline(),defaultdict(list),{})
        self.assertEqual((row["stats"]["empty"],row["stats"]["eligible_absent"],absent[0]["count"]),(0,0,"NA"))


class CandidateTests(unittest.TestCase):
    def test_clash_and_predicate_override(self):
        example = dict(G,candidate_id="control",kind="predicate",image_id="example")
        raw = dict(ImageID="example",RelationshipLabel="wears",LabelName1="a",LabelName2="b",
             XMin1=0,YMin1=0,XMax1=.5,YMax1=1,XMin2=.1,YMin2=.1,XMax2=.2,YMax2=.2)
        description = dict(a="Man",b="Fedora")
        rows = [(2,raw),(3,dict(raw,ImageID="another"))]
        saved = deepcopy(raw)
        hit = check_candidates([example],rows,description)[0]
        self.assertEqual(hit["matched_lines"],[2])
        self.assertEqual(hit["identical_boxes"],1)
        none = check_candidates([example],rows,description,decision=lambda record:False)[0]
        self.assertEqual(none["decision"],"unresolved")
        self.assertEqual(raw,saved)
        reverse = dict(example,subject=example["object"],object=example["subject"])
        self.assertFalse(check_candidates([reverse],rows,description)[0]["matches"])

    def test_frozen_legacy_counts_and_positive_collision(self):
        folder = HERE/"reports/dev-v1"
        def read(name):
            with (folder/name).open(encoding="utf8",newline="") as fp:
                return list(csv.DictReader(fp,delimiter="\t"))
        classes = read("classes.tsv")
        self.assertEqual(len(classes),400)
        negative = [r for r in classes if r["state"]=="absent"]
        self.assertEqual((len(negative),sum(int(r["dev8"]) for r in negative)),(7,1))
        rows = read("candidate_check.tsv")
        self.assertEqual(len(rows),50)
        conflict, = [r for r in rows if r["decision"]=="positive_overlap"]
        self.assertEqual((conflict["image"],int(conflict["selected_line"]),json.loads(conflict["matched_lines"])),
                         ("154bf3c92a7c6d27",10488,[10490]))
        self.assertEqual(json.loads(conflict["matches"])[0]["ious"],[1.,1.])
        self.assertTrue(all(r["review_status"]=="unreviewed" for r in rows))


if __name__=="__main__":
    unittest.main()

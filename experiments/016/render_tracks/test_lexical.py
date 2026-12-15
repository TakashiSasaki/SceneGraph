"""CPU checks of lexical controls and retrospective scoring with synthetic records."""
from pathlib import Path
import tempfile
import unittest

import numpy as np
import lexical_rank as r
import lexical_score as s
import lexical_changes as changes
import top_only as single


def group(score=.40, left=.32, right=.37):
    raw = dict(index=0,score=score,xyxy=[1,1,4,4],decoded={"0.25":"bottle jar","0.35":"jar"})
    output = dict(query="bottle. jar.",width=10,height=10,rows=[raw])
    return dict(output=output,parsed={0:raw},group=0,points=np.asarray([[.1,.1,.4,.4]]),
                spans=[dict(word="bottle",minimum=np.array([left])),
                       dict(word="jar",minimum=np.array([right]))])


class Lexical(unittest.TestCase):
    def test_phrase_vs_native(self):
        fields = {}
        for c in r.CONFIGS:
            nodes = r.replay([group()],r.OPTIONS[c])
            fields[c] = [n["label"] for n in nodes]
        self.assertEqual(fields["R2-D"],[])
        self.assertEqual(fields["R2-low"],[])
        for k in r.CONFIGS[2:]:
            self.assertEqual(fields[k],["jar"])

    def test_tie_order_and_strict_limits(self):
        for name in r.CONFIGS[2:4]:
            nodes = r.replay([group(left=.27,right=.27)],r.OPTIONS[name])
            self.assertEqual(nodes[0]["label"],"bottle")
            self.assertEqual(nodes[0]["kind"],"item")
            self.assertEqual(nodes[0]["raw_index"],[0,0])
            self.assertEqual(r.replay([group(left=.25,right=.25)],r.OPTIONS[name]),[])
        g = group(score=.30)
        self.assertEqual(r.replay([g],r.OPTIONS["box30-phrase25"]),[])
        self.assertEqual(len(r.replay([g],r.OPTIONS["box20-phrase25"])),1)

    def test_correct_local_edge_needs_type_and_time(self):
        ref = {"f":{"inv":{"x":{"parent":"bin","relation":"inside"}}}}
        record = dict(item=True,when=True,issues=None,frame="f",oid="x",path=["bin","x"])
        candidate = {"path":[{},{"relation":"inside"}]}
        self.assertTrue(s.parent_hit(record,candidate,ref))
        for change in (dict(when=False),dict(item=False),dict(path=["other","x"]),dict(issues="cycle")):
            self.assertFalse(s.parent_hit(dict(record,**change),candidate,ref))
        self.assertFalse(s.parent_hit(record,{"path":[{},{"relation":"on"}]},ref))

    def test_pair_by_id(self):
        a = [dict(id=1,ok=True),dict(id=2,ok=False)]
        b = [dict(id=2,ok=True),dict(id=1,ok=False)]
        self.assertEqual(s.paired(a,b,"ok"),dict(n=2,common=0,gained=[2],lost=[1]))
        with self.assertRaises(ValueError):
            s.paired(a,b[:1],"ok")

    def test_no_unsealed_evaluation(self):
        with tempfile.TemporaryDirectory(dir=r.p.HERE) as temp:
            with self.assertRaises(FileNotFoundError):
                s.build(Path(temp))
            r.p.save(Path(temp)/"frozen.json",b'{"files":{}}')
            with self.assertRaisesRegex(ValueError,"incomplete seal"):
                s.build(Path(temp))

    def test_single_head_inclusive_boundary_and_tie(self):
        ref = dict(size=[100,100],boxes={"z":[0,0,100,100],"a":[0,0,100,100]})
        self.assertEqual(single.single(dict(bbox=[0,0,1,.5]),ref),("a",.5))
        self.assertEqual(single.single(dict(bbox=[0,0,1,.499]),ref),(None,None))
        ref["boxes"]["z"] = [0,0,100,50]
        self.assertEqual(single.single(dict(bbox=[0,0,1,.5]),ref),("z",1.))

    def test_identical_head_loses_reference_when_more_boxes_exist(self):
        proposed = dict(bbox=[.01,0,1,1],node="n1",frame="f",path=[dict(label="box")],score=.5)
        other = dict(proposed,bbox=[0,0,1,1],node="n2",score=.25)
        ref = dict(size=[100,100],boxes={"x":[0,0,100,100]})
        scene = dict(nodes={"n1":proposed,"n2":other})
        self.assertEqual(r.search.correspondence(scene,ref),{"n2":"x"})
        self.assertEqual(single.single(proposed,ref)[0],"x")
        self.assertEqual(changes.cause(proposed,[dict(proposed,node="renumbered")]),
                         ("same_head_reassigned",1))
        self.assertEqual(changes.cause(proposed,[other,proposed]),("different_head",2))


if __name__=="__main__":
    unittest.main()

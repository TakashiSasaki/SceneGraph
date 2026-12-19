import unittest
import evaluate as e
from expand import HERE,read,sha,fuse


def fixture():
    m=dict(id="p1",image="hash",outcome="ok",edges=[],nodes=[])
    photo=dict(**m,receipts=list(range(5)),condition="20-best-full-geo")
    origin=dict(**m,receipts=list(range(6)))
    extra=dict(**m,receipts=list(range(8)))
    return photo,extra,origin


class TestJoin(unittest.TestCase):
    def test_same_image(self):
        inputs=fixture()
        g,_=fuse(*inputs,"group","geo")
        self.assertEqual(g["nodes"],[])
        self.assertEqual(g["receipts"],[0,1,2,3,4,6,7])
        inputs[1]["image"]="unrelated"
        with self.assertRaisesRegex(ValueError,"unpaired"):
            fuse(*inputs,"group","geo")

    def test_label_and_id(self):
        p,x,b=fixture()
        p["nodes"]=[dict(id="n1",label="box")]
        x["nodes"]=[dict(id="x1",origin="D-group",label="box")]
        with self.assertRaisesRegex(ValueError,"label collision"):
            fuse(p,x,b,"group","geo")
        x["nodes"]=[dict(id="n1",origin="D-group",label="bead")]
        with self.assertRaisesRegex(ValueError,"ID collision"):
            fuse(p,x,b,"group","geo")

    def test_absent_child(self):
        rows=[dict(id="a",predicate="inside",target="b",typed=None,hit=False,both=False,reverse=False),
              dict(id="b",typed="n1",predicate=None)]
        z,_=e.count_inside(dict(objects=rows))
        self.assertEqual((z["inside"],z["child"],z["parent"],z["inside_hit"]),(1,0,1,0))

    def test_same_inputs_and_graphs_after_scorer_import_fix(self):
        first=read(HERE/"design-initial.json")
        new=read(HERE/"design.json")
        old=read(HERE/"source-initial.json")
        self.assertEqual(first["tasks"],new["tasks"])
        self.assertEqual(set(first["files"]),set(new["files"]))
        self.assertEqual([x for x in new["files"] if first["files"][x]!=new["files"][x]],
                         ["experiments/016/revisit/labels/photos/expanded/evaluate.py"])
        self.assertEqual(old["plan"],sha(HERE/"design-initial.json"))
        self.assertEqual(old["files"],read(HERE/"source.json")["files"])
        for name,h in old["files"].items():
            self.assertEqual(h,sha(HERE/name))


if __name__=="__main__":
    unittest.main()

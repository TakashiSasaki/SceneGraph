"""Inputs are fabricated and carry no reference or truth labels."""
import unittest
import arrange
import register_groups as reg
from evaluate_groups import visibility


def node(key,box,kind="unknown",label="item",score=.5):
    return dict(id=key,bbox=box,kind=kind,label=label,score=score)


def variants(nodes):
    return {(o,h):g for o,h,g in arrange.layouts(nodes,reg.s,reg.parent_context.parent_hint)}


class TestPacking(unittest.TestCase):
    def test_budget_and_stability(self):
        data=[node(f"a{i}",[0,.01*i,.2,.02+.01*i]) for i in range(25)]
        data.append(node("b",[0,0,.65,.90],label="drawer"))
        result=variants(data)
        self.assertEqual(result,variants(data[::-1]))
        self.assertEqual(len(result),10)
        for (order,h),groups in result.items():
            self.assertEqual([len(x) for x,y in groups],[12,12,2])
            self.assertEqual(sorted(n["id"] for n in data),sorted(k for g,a in groups for k in g))
            for g,aux in groups:
                self.assertFalse(set(g)&set(aux))
                self.assertLessEqual(len(aux),0 if h=="same" else 3)
        self.assertEqual(result["registered","vote"][0][1],["b"])
        self.assertIn("b",result["tight","same"][0][0])

    def test_score_can_change_first_choice(self):
        src=[node("c",[.2,.2,.3,.3]),node("t",[.1,.1,.4,.4],label="red box",score=.1),
             node("w",[0.,0.,.6,.6],label="cabinet",score=.9),
             node("miss",[.23,.1,.8,.3],label="chair",score=1.)]
        a,b=arrange.proposals(src,reg.parent_context.parent_hint)
        self.assertEqual(a["c"],["t","w"])
        self.assertEqual(b["c"],["w","t"])

    def test_coverage_and_degenerate_boxes(self):
        src=[node("c",[0,0,.4,.4]),node("n",[.19,0,1,1],label="drawer"),
             node("flat",[0,.2,.5,.2]),node("u",[0,0,.4,.42],label="box")]
        a,b=arrange.proposals(src,reg.parent_context.parent_hint)
        self.assertEqual(a["c"],[])
        self.assertEqual(b["flat"],[])
        self.assertEqual(len(variants([])),10)

    def test_no_repeated_id_or_self(self):
        n=node("x",[0,0,.5,.5])
        with self.assertRaises(ValueError):
            variants([n,n])
        self.assertEqual(visibility({},None,None),0)
        self.assertEqual(visibility({"x":{"x","a"}},"x","a"),1)
        self.assertEqual(visibility({"x":{"x"}},"x","a"),0)

    def test_registration(self):
        self.assertEqual(sum(len(reg.jobs(t)) for t in reg.TRIALS),2160)
        a=reg.s.read(reg.HERE/"design-initial.json")
        b=reg.plan()
        self.assertEqual(a["tasks"],b["tasks"])
        self.assertEqual(set(a["code"]),set(b["code"]))
        self.assertEqual([k for k,v in a["code"].items() if v!=b["code"][k]],
                         ["scope_grid/grouping/evaluate_groups.py"])

    def test_report_does_not_overwrite_threshold(self):
        import summarize_groups
        rows,_=summarize_groups.audit("Q-t0-d0")
        self.assertEqual({r["box"] for r in rows},{"0.20","0.30"})
        for r in rows:
            self.assertLessEqual(int(r["typed_shown"]),int(r["typed_both"]))
            self.assertLessEqual(int(r["box_shown"]),int(r["box_both"]))


if __name__=="__main__":
    unittest.main()

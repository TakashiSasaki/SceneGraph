"""Check proposal diagnostics on tiny fixtures without contacting a model."""
import unittest

import branch_cost as bc
from test_stage_audit import demo


def leaf(task, parent=None, limited=None):
    return dict(image="img", task=task, root="a", parent=parent, limited=limited,
                state=limited or "ok", rect=[0,0,500,400], depth=task.count("."),
                items=0 if limited else 1, seconds=3)


class BranchTests(unittest.TestCase):
    def test_open_string_is_not_a_prediction(self):
        text = '{"nodes":[{"label":"box"},{"label":"blue_box_1_main_'+'blue_box_1_main_'*19
        info = bc.stopped(text)
        self.assertEqual((info["open_key"],info["occurrence"],info["most_common_four"]), ("label",2,20))
        self.assertEqual(bc.stopped('{"color":"a \\"b')["open_key"], "color")
        self.assertIsNone(bc.stopped('{"label":')['open_key'])
        self.assertIsNone(bc.stopped('{"label":"ok"}')['open_key'])

    def test_missing_branch_and_extra_branch(self):
        rows = [leaf("a", limited="truncated")] + [leaf("a."+str(i),"a") for i in range(4)]
        self.assertRaises(ValueError, bc.inspect_tree,rows[:-1])
        self.assertRaises(ValueError, bc.inspect_tree,[leaf("a")]+rows[1:])
        self.assertRaises(ValueError, bc.inspect_tree,rows+rows)
        result, = bc.inspect_tree(rows)
        self.assertEqual((result["child_items"], result["failed_leaves"]), (4,0))

    def test_terminal_failure(self):
        rows = [leaf("a", limited="truncated"),leaf("a.0","a","truncated")]
        rows += [leaf("a."+str(i),"a") for i in range(1,4)]
        rows += [leaf("a.0."+str(i),"a.0","truncated" if i == 2 else None) for i in range(4)]
        result, = bc.inspect_tree(rows)
        self.assertEqual((result["children"],result["child_items"],result["failed_leaves"]), (8,6,1))
        self.assertTrue(rows[-2]["unresolved"])
        self.assertFalse(rows[0]["unresolved"])

    def test_location_name_and_code_separate(self):
        g = dict(id="x", category="box", pixels=3, code="A1", bbox=[0.,0.,.7,.7])
        unit = dict(meta=dict(id="scene"), objects={"x":g,"hidden":dict(g,id="hidden",pixels=0)})
        node = dict(id="n1", origin="obs", bbox=g["bbox"], label="A1", text="a1")
        v = bc.view(unit,"depth2",[node,dict(node,id="n2")])
        self.assertEqual((v["visible"],v["positions"],v["names"],v["codes"]),(1,1,0,1))
        v = bc.view(unit,"depth1",[dict(node,label="box",text="")])
        self.assertEqual((v["names"],v["codes"]),(1,0))

    def test_proposal_stage_on_immutable_mock(self):
        with demo() as (arc,src):
            j = bc.rp.Ledger(arc)
            j.frame = bc.rp.Replay(j,arc.cfg,src,arc.raw(src["id"]))
            j.frame.propose()
            rows = bc.calls(arc,j.events)
            self.assertTrue(bc.inspect_tree(rows))
            unit = dict(objects={},source=src,meta=dict(id=src["id"]),mask_sha256="mask")
            vs = bc.positions(arc,unit,j.events,rows)
            self.assertEqual(len(vs),4)
            self.assertEqual(vs[-1]["proposals"],len(arc.evidence("r1-pool/demo")[1]["nodes"]))
            arc.check_pin()

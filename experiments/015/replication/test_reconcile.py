"""Exercise the signed mapping without inspecting any held-out model predictions."""
from collections import Counter
from types import SimpleNamespace
import unittest

import reconcile as r


class LinkAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frozen,cls.rules,_,cls.tasks,cls.wanted = r.scope()
        base = r.BASE/"checked-v2"
        cls.previous = r.table(base/"status.tsv")
        cls.units = r.table(base/"image_tasks.tsv")

    def test_original_totals(self):
        rows = r.totals(self.rules,self.previous,self.units)
        self.assertEqual(len(rows),717)
        self.assertEqual(r.ledger.tsv(rows),r.ledger.tsv(self.previous))

    def test_several_views_share_one_output(self):
        self.assertEqual(len(self.wanted),2180)
        self.assertEqual(sum(active for _,_,_,active in self.tasks),2940)
        selected = Counter(t for _,_,t,active in self.tasks if active)
        self.assertEqual(Counter(selected.values()),{1:1560,2:480,3:140})
        self.assertTrue(all(t.startswith(("V03/","graph/T03-Q-noD/","graph/T03-G-noD/"))
                            for t,n in selected.items() if n==3))
        self.assertTrue(all(rule["family"]=="T02" for rule,_,_,v in self.tasks if not v))

    def test_failed_outputs_do_not_count_as_success(self):
        local = {tid:dict(unit_id=tid.split("/")[-1],state="upstream_failed",event_seq=i)
                 for i,tid in enumerate(sorted(self.wanted),1)}
        sample = SimpleNamespace(local=local,history={},config={})
        detail = r.details(sample,self.tasks,self.wanted)
        # The historical parent had no test manifest. Simulate an existing
        # parent whose child-only fields are not planned in that parent.
        keys = {x["key"] for x in detail}
        parent = [dict(x,status="not_planned") if x["key"] in keys and x["status"]=="not_started"
                  else x for x in self.units]
        merged = r.overlay(parent,detail)
        status = r.totals(self.rules,self.previous,merged)
        by_status = Counter(x["status"] for x in status if x["command"]=="test-extra")
        self.assertEqual(by_status, {"incomplete":51,"not_selected":16})
        self.assertEqual(sum(int(x["upstream_failed"]) for x in status if x["command"]=="test-extra"),2940)
        self.assertTrue(all(not x["attempt"] for x in detail))

    def test_reading_view_fields(self):
        task = "graph/BUD1-Q-OM/abc"
        t = dict(state="finished",outcome="ok",unit_id="abc",selected_attempt_id="x",event_seq=3)
        s = SimpleNamespace(local={task:t},history={task:[dict(attempt_id="x",outcome="ok")]},
                            config={},load=lambda k:dict(edges=[1],full=dict(edges=[])))
        rule = dict(task="graph/BUD1-Q-OM/{id}",key="test/BUD1-Q-OM",field="",family="BUD1")
        views = [(d,"abc",task,True) for d in [rule,dict(rule,key=rule["key"]+":F",field="full")]]
        values = r.details(s,views,{task})
        self.assertEqual([x["status"] for x in values],["ok","empty"])
        self.assertEqual([x["first_attempt"] for x in values],["x","x"])

    def test_overlay_guard(self):
        row = dict(key="k",image_id="i",task_id="j",status="ok",attempt="x")
        visible = dict(row,status="conditional",attempt="")
        for left,right in [([row],[row]),([visible],[row,row]),([],[row]),
                           ([visible],[dict(row,task_id="wrong")])]:
            with self.assertRaises(ValueError):
                r.overlay(left,right)


if __name__=="__main__":
    unittest.main()

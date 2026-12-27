"""Guard physical cohorts, history splits and precommitted 3D questions."""
from collections import Counter
import json
import unittest
from unittest.mock import patch

import render_refine as m
import render_queries as q


def prior_views():
    return m.added_views([["R2-D","R2-low","R2-cap12","R2-geo"],q.SETS["direct"][1]])


class Rechecks(unittest.TestCase):
    def test_registered_before_completion(self):
        settings=m.register()
        self.assertEqual(q.packed(settings)+b"\n",(m.HERE/"protocol.json").read_bytes())
        self.assertEqual(settings["plan"]["conditions"],m.METHODS)
        self.assertEqual(len(set(m.ALL)),14)
        self.assertTrue(settings["extra"]["disjoint_from_retrieval"])
        self.assertEqual(m.archived("render-pilot-v1").parent.parent,m.BASELINE)
        self.assertEqual(m.archived("render-v1").parent.parent,m.FULL)
        with self.assertRaises(ValueError):
            m.archived("../../runs")

    def test_full_render_path_restrictions(self):
        from restore import ROOT,destination,FINAL_STILLS
        for run in ("render-v1","extra-views-v1"):
            name=FINAL_STILLS+run+"/manifest.json"
            self.assertEqual(destination(ROOT,name),ROOT/name)
        for tail in ("render-pilot-v1/tasks.jsonl","render-v1/data.exe","extra-views-v1/../manifest.json",
                     "render-v1/recipe/other.py","render-v1/raw/xx/model.bin"):
            with self.assertRaises(ValueError):
                destination(ROOT,FINAL_STILLS+tail)

    def test_primary_coverage_and_failures(self):
        data=[]
        for key,(_,methods)in q.SETS.items():
            graphs=json.loads(q.blobs(q.DEST/key/"scenes.json.gz"))
            data.extend(m.cohort(methods,graphs))
        with patch.object(m,"ALL",m.EARLIER):
            out=list(m.outcomes(data))
            self.assertEqual(len(out),54)
            for x in out:
                self.assertEqual(x["frames"],x["upstream"]+x["invalid"]+x["truncated"]+x["valid"])
                self.assertEqual(x["valid"],x["empty"]+x["with_nodes"])
            with self.assertRaises(ValueError):
                list(m.outcomes(data[1:]))

    def test_failed_frame_cannot_have_a_graph(self):
        graphs={"r16":{"A":[dict(id="one",t_ms=0,outcome="upstream_failed",nodes={},links={},problems=[])]}}
        self.assertEqual(list(m.cohort(["A"],graphs))[0]["outcome"],"upstream_failed")
        graphs["r16"]["A"][0]["nodes"]["id"]={}
        with self.assertRaises(ValueError):
            list(m.cohort(["A"],graphs))

    def test_extra_views_are_not_new_objects(self):
        items,totals=prior_views()
        self.assertEqual(Counter(n["scene"]for n in items),{"warehouse":210*6,"nested":42*6})
        self.assertEqual(len(totals),24)
        self.assertEqual(len({m.item_key(r)for r in items}),252)
        for r in items:
            self.assertLessEqual(r["baseline_valid"],r["baseline_visible"])
            for metric in ("position","category"):
                self.assertEqual(r[metric+"_union"],r[metric+"_before"]+r[metric+"_new"])
        pairs=list(m.paired_views(items,m.EARLIER))
        self.assertEqual(len(pairs),360)
        for row in pairs:
            self.assertEqual(row["n"],row["both"]+row["only_a"]+row["only_b"]+row["neither"])

    def test_no_missing_or_repeated_items(self):
        items,_=prior_views()
        for change in (items[:-1],items+items[:1]):
            with self.assertRaises(ValueError):
                list(m.paired_views(change,m.EARLIER))

    def test_pixel_reference_is_common(self):
        original=m.read
        def tamper(path):
            data=original(path)
            if path==m.view_path(q.SETS["direct"][1]):
                next(y for x in data["details"] if x["condition"]=="R1-Q"for y in x["items"]
                     if y["observations"])["observations"][0]["pixels"]+=1
            return data
        with patch.object(m,"read",tamper),self.assertRaises(ValueError):
            prior_views()


if __name__=="__main__":
    unittest.main()

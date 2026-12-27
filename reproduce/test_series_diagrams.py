import csv
from copy import deepcopy
import gzip
import io
import json
import unittest

import series_diagrams as sd
import diagram_series_view as viewer


class Series(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fs,cls.sm,cls.pm,cls.gt,cls.objects,cls.mm=sd.inputs()
        cls.out=sd.score_tables()

    def read(self,name):
        return list(csv.DictReader(io.StringIO(self.out[name].decode("utf8")),delimiter="\t"))

    def test_git_only(self):
        for name,data in self.out.items():
            p=sd.DEST/name
            self.assertEqual(gzip.decompress(p.read_bytes())if name.endswith(".gz")else
                             p.read_bytes().replace(b"\r\n",b"\n"),data)

    def test_coarse_type_and_label(self):
        rows=self.read("labels.tsv")
        a=[r for r in rows if r["condition"]=="R2-low"]
        self.assertEqual(sum(int(r["coarse"])for r in a),785)
        self.assertEqual(sum(int(r["exact"])for r in a),0)
        row,=[r for r in a if r["raw"]=="document"]
        self.assertEqual([row[k]for k in ("frames","units","exclusive")],["768","109","108"])
        self.assertEqual(sum(int(r["frames"])for r in self.read("label-pairs.tsv")
                             if r["condition"]=="R2-low"and r["raw"]=="document"),768)

    def test_script_controls_separate(self):
        rows=sd.unique(self.read("controls.tsv"),"method")
        self.assertEqual(len(rows),26)
        self.assertEqual(rows["R2-low/features",]["ranked"],"0")
        self.assertEqual(rows["R2-low/oracle_id",]["ranked"],"0")
        fixed=rows["R2-low/oracle_name",]
        self.assertEqual([fixed[k]for k in ("basis","ranked","identity","time","path_ids","strict")],
                         ["oracle","19","19","12","0","0"])
        self.assertEqual(rows["script/visible",]["passed"],"32")
        self.assertEqual(rows["script/inventory",]["passed"],"80")
        cases=self.read("locations.tsv")
        self.assertEqual(len(cases),26*48)
        self.assertTrue(all(t["identity"]=="-" for t in cases if t["ranked"]=="0"))

    def test_visibility_and_closure(self):
        rows=self.read("intervals.tsv.gz")
        self.assertEqual(len(rows),606*4)
        base=[x for x in rows if x["condition"]=="R2-D"]
        self.assertEqual(sum(x["group"]=="hidden"for x in base),194)
        self.assertEqual(sum(x["group"]=="tag"for x in base),24)
        self.assertTrue(all(r["found"]=="-" and r["named"]=="-" for r in rows if r["group"]=="hidden"))
        self.assertTrue(all(r["visible_frames"]=="1" and r["found"]=="0"for r in rows if r["group"]=="tag"))
        self.assertEqual(sum(int(x["visible_frames"])for x in base),4680)
        self.assertEqual(sum(x["found"]=="1" for x in base),29)
        self.assertEqual(sum(x["found"]=="1"for x in rows if x["condition"]=="R2-low"),113)

    def test_reject_missing_frame(self):
        unit=next(x for x in self.objects if len(x["boxes"])==12)
        clone=deepcopy(unit)
        clone["boxes"].pop(next(iter(clone["boxes"])))
        with self.assertRaisesRegex(ValueError,"exposure"):
            list(sd.encode_intervals([clone],self.fs,self.mm))

    def test_frame_masks(self):
        rows=self.read("sampling.tsv")
        by=sd.unique(rows,"condition","sample")
        for cond in sd.METHODS:
            self.assertEqual(by[cond,"K4"]["mask_sha256"],by[cond,"K2"]["mask_sha256"])
            self.assertEqual(by[cond,"K1"]["frames"],by[cond,"K1_equal"]["frames"])
            self.assertNotEqual(by[cond,"K1"]["mask_sha256"],by[cond,"K1_equal"]["mask_sha256"])
            all_frames=by[cond,"K3"]
            for t in [r for r in rows if r["condition"]==cond]:
                self.assertEqual(int(t["items_detected"])+int(t["items_lost"]),int(all_frames["items_detected"]))
        self.assertEqual([by["R2-low",k]["items_detected"]for k in ("single900","K0","K1","K1_equal","K2","K3")],
                         ["61","94","113","112","113","113"])

    def test_branches(self):
        rows=self.read("changes.tsv")
        self.assertEqual(len(rows),9)
        for k in ("both","only_low","only_base","neither"):
            self.assertEqual(int(rows[0][k]),sum(int(r[k]) for r in rows[1:]))
        self.assertEqual([rows[0][k]for k in ("both","only_low","only_base","neither")],["29","84","0","275"])

    def test_geometry_diagnostic(self):
        rows=self.read("parent-boxes.tsv")
        self.assertEqual(len(rows),8)
        self.assertEqual(len({(r["frame"].split(":")[0],r["item"])for r in rows}),3)
        self.assertTrue(all(r["parent_kind"]!="container" and r["diagnostic_parent"]=="1" for r in rows))
        self.assertEqual(sum(int(r["diagnostic_edge"])for r in rows),6)
        self.assertEqual(self.read("geometry.tsv")[1]["source"],"posthoc")
        self.assertEqual([r["edges"]for r in self.read("geometry.tsv")],["330","508"])
        n=[dict(id="a",kind="item",bbox=[.2,.2,.4,.4]),dict(id="b",kind="container",bbox=[0,0,1,1]),
           dict(id="c",kind="container",bbox=[.1,.2,.9,.8])]
        self.assertEqual([e["object_id"]for e in sd.parent_nodes(n)],["c","b"])
        n[-1]["bbox"]=[.31,.2,.9,.8]
        self.assertEqual(sd.parent_nodes(n)[0]["object_id"],"b")

    def test_no_correct_claims(self):
        rows=self.read("search.tsv")
        self.assertEqual(sum(r["basis"]=="detector"for r in rows),4)
        self.assertEqual(sum(r["basis"]=="script"for r in rows),2)
        for r in rows:
            if r["basis"]=="detector":
                self.assertEqual((r["questions"],r["unknown"],r["strict"],r["locations"],r["ranked"]),
                                 ("80","80","0","48","0"))
                self.assertEqual([r[k]for k in ("contents_fn","recursive_fn")],["78","101"])
        questions=self.read("questions.tsv")
        self.assertEqual(len(sd.unique(questions,"method","query")),480)
        self.assertEqual(sum(r["expected"]=="unknown"and r["state"]=="unknown"and r["ok"]=="0"
                             for r in questions if r["method"].startswith("R2")),32)

    def test_pictures(self):
        imgs=viewer.embedded()
        self.assertEqual(len(imgs),288)
        for source in self.sm.values():
            viewer.image(source,imgs)
        src=self.sm["s02_t2:00000001",]
        imgs[src["frame_id"]]=imgs["s02_t2:00000000"]
        with self.assertRaisesRegex(ValueError,"PNG"):
            viewer.image(src,imgs)
        self.assertEqual(self.gt["s02_t2:00000001","s02.piece0"]["parent_id"],"s02.tray")


if __name__=="__main__":
    unittest.main()

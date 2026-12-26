"""CPU and file-integrity checks for the TUM pilot crosswalk."""
from pathlib import Path
import tempfile
import unittest

import restore
import tum_cost
import tum_lookup as lu


class TUMPilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prior, cls.domain = lu.load(lu.SUITES["prior"],"prior")
        cls.methods = lu.summarize(cls.prior)

    def test_prior(self):
        self.assertEqual((len(self.prior),len(self.methods)),(11520,192))
        self.assertEqual([len(s) for s in self.domain],[6,60])
        for level in ("I2","I4"):
            for method in lu.RANKERS:
                selected=[x for x in self.methods if x["ranker"]==method and x["level"]==level]
                self.assertEqual(len(selected),24)
                self.assertEqual(sum(x["returned"] for x in selected),171 if method=="lexical" else 880)
                self.assertEqual(sum(x["comparable"] for x in selected),171)
                self.assertEqual(sum(x["ranked_without_lexical"] for x in selected),
                                 0 if method=="lexical" else 709)
                self.assertTrue(all(x["intent"]==("find" if level=="I2" else "last") for x in selected))

    def test_view_orders(self):
        import tum_view
        data={}
        coord=tum_view.suite(lu.SUITES["prior"],"prior",data)
        self.assertEqual(coord,self.domain)
        self.assertEqual(len(data),24)
        for item in self.prior:
            method=data[item["condition"]]
            g=method["clips"][item["clip"]]
            r=method["queries"][item["question"]][item["level"]]
            idx=lu.RANKERS.index(item["ranker"])
            self.assertEqual(len(r["orders"][idx]),item["ranked"])
            self.assertEqual(r["ties"][idx],item["first_tie"])
            self.assertEqual(r["row"],item["source_row"])
            if item["ranked"]:
                first=g["regions"][r["orders"][idx][0]]
                self.assertEqual(item["label"],first["name"])
                self.assertEqual(item["event"],first["event"])
                if item["level"]=="I4":
                    self.assertEqual(item["has_parent"],int(bool(first["parents"])))

    def test_view_route(self):
        import tum_view
        groups=lu.read_rows(lu.SUITES["prior"],"groups")
        regions=[r for g in groups for r in g["regions"]]
        x=next(r for r in regions if len(r["route"]["path"])>1)
        v=tum_view.candidate(x,x["frame_id"])
        self.assertEqual([p["name"] for p in v["parents"]],x["route"]["path"][::-1])
        self.assertEqual([p["box"] for p in v["parents"]],[p["bbox"] for p in x["route"]["links"][1:]])
        bad=dict(x,route=dict(x["route"],path_ids=x["route"]["path_ids"][::-1]))
        with self.assertRaisesRegex(ValueError,"inconsistent path"):
            tum_view.candidate(bad,x["frame_id"])
        with self.assertRaisesRegex(ValueError,"invalid normalized rectangle"):
            tum_view.rect([0,.25,1,.12])
        payload=tum_view.html({"marker":"</script><svg onload=1>"})
        self.assertNotIn(b"</script><svg",payload)

    def test_geometry(self):
        from tum_density import geometry, iou, normalized
        box=[0,0,.4,.3]
        self.assertEqual(iou(box,box),1.)
        self.assertEqual(iou(box,[.4,.3,1,1]),0.)
        self.assertAlmostEqual(iou(box,[0,0,.2,.3]),.5)
        self.assertEqual(normalized("　Ａ  Box "),"a box")
        nodes=[dict(id="n"+str(i),label=n,bbox=r) for i,(n,r) in enumerate(
               [("case",box),("Book",box),("book",[.01,.01,.39,.29]),("shelf",[.7,.7,1,1])])]
        edges=[dict(subject_id="n0",object_id=k)for k in ("n2","n3","n3")]
        stats, detail=geometry({"nodes":nodes,"edges":edges})
        self.assertEqual((stats["overlap85"],stats["different85"],stats["pairs85"]),(3,3,3))
        self.assertEqual((stats["children"],stats["multiple_parents"],stats["labels"]),(1,1,3))
        self.assertEqual(len(detail),3)
        self.assertEqual(detail[0]["neighbor"],"n1")
        self.assertEqual(geometry({"nodes":[],"edges":[]})[0]["overlap50"],0)

    def test_dense_example(self):
        import tum_view
        data=tum_view.overlap_data()
        x,=[r for r in data if r["clip"]=="freiburg2_desk" and r["method"]=="R5-G-D-G-global"]
        self.assertEqual((x["n"],x["close"],x["other"]),(539,491,491))
        a,=[v for v in x["pairs"]if v[0]=="n458"and v[3]=="n525"]
        self.assertEqual((a[1],a[4]),("monitor","notebook"))
        self.assertAlmostEqual(float(a[6]),.97784277,7)

    def test_ordered(self):
        for r in self.prior:
            if r["observation"]!="ok" or r["pool"]==0:
                self.assertEqual(r["returned"],0)
            if r["ranker"]=="lexical" and r["returned"]:
                self.assertEqual(r["lexical_first_rank"],1)
            if r["level"]=="I2":
                self.assertEqual(r["has_parent"],"-")
            self.assertLessEqual(r["seen_ms"],r["query_ms"])

    def test_scope(self):
        with self.assertRaises(ValueError):
            lu.summarize(self.prior[1:])
        with self.assertRaises(ValueError):
            lu.summarize(self.prior+[self.prior[0]])
        damaged=self.prior.copy()
        damaged[0]=dict(self.prior[0],frame="other")
        with self.assertRaises(ValueError):
            lu.summarize(damaged)

    def test_tables(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td)
            groups={"one.tsv":lu.tsv(self.methods),"two.tsv.gz":lu.tsv(self.prior[:15])}
            lu.write_or_verify(d,groups,True)
            lu.write_or_verify(d,groups,False)
            (d/"one.tsv").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                lu.write_or_verify(d,groups,True)
            self.assertEqual((d/"one.tsv").read_bytes(),b"changed")

    def test_duplicate_input_is_not_assumed_equal(self):
        q={"same":("photo","q","aaa",1),"other":("photo","g","bbb",2)}
        g={"same":("photo","g","ccc",1.5)}
        matched,=tum_cost.common(q,g)
        self.assertEqual(matched["same_raw"],0)
        g["same"]=("different","g","aaa",1)
        with self.assertRaises(ValueError):
            list(tum_cost.common(q,g))

    def test_destination(self):
        prefix="experiments/016/stage_lookup/.local/runs/tum-staged-g-v2-search/"
        raw="raw/b4/b4"+"a"*30+"/"
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve()
            for name in ["manifest.json","attempts.jsonl","load.jsonl",raw+"embeddings.npy"]:
                self.assertEqual(restore.destination(root,prefix+name),root/prefix/name)
            for path in (prefix+"other.json",prefix+raw+"script.py",prefix+raw+"file.txt",
                         prefix.replace("-g-","-x-")+"tasks.jsonl",
                         prefix+raw.replace("raw/b4","raw/cc")+"input.json"):
                with self.assertRaises(ValueError):
                    restore.destination(root,path)


if __name__=="__main__":
    unittest.main()

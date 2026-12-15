"""CPU fixtures for predicted-pair diagnostics. No GPU, servers, or persistent trial outputs."""
import copy
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image
from baseline import (HERE, MODES, DIRECT, SRC, REPORT, targets, variants, classify, collect, g, digest, ec,
                      packed, first, load_evidence, read)
import probe as p
from pair_report import summarize, delta


def case():
    raw = io.BytesIO()
    Image.new("RGB",(80,60),"white").save(raw,format="JPEG")
    nodes = [dict(uid="OQ/left",origin="OQ",label="person",bbox=[.05,.1,.35,.9]),
             dict(uid="OQ/right",origin="OQ",label="umbrella",bbox=[.4,.1,.85,.6])]
    req,data,meta = g.scoped_request("Q","fixture",raw.getvalue(),nodes,"P",None)
    return dict(id="fake",gt=dict(id="fixture",group="group",predicate="holding",
                                  subject=nodes[0],object=nodes[1]),
                detection=dict(subject=dict(matches=["OQ/left"]),object=dict(matches=["OQ/right"])),
                orientations=[("OQ/left","OQ/right")],parent="fake-source",spec=req,data=data,meta=meta,
                original=dict(artifact="dummy"),conditions=["A-OQ-PQ"])


class PairTests(unittest.TestCase):
    def test_all_matches_and_ambiguous_candidates(self):
        pairs = targets(dict(subject=dict(matches=["a","b"]),object=dict(matches=["a","b","c"])))
        self.assertEqual(set(pairs),{("a","b"),("a","c"),("b","c")})
        self.assertEqual(pairs["a","b"],[("a","b"),("b","a")])

    def test_variant_mapping(self):
        u = case()
        modes = list(variants(u["spec"],u["meta"]))
        self.assertEqual([x[0] for x in modes],MODES)
        self.assertEqual(modes[0][1:],(u["spec"],u["meta"]))
        self.assertEqual(len({digest(r) for _,r,_ in modes}),4)
        for mode,spec,meta in modes:
            self.assertEqual(meta["display"]["A"],u["meta"]["display"]["B" if "swap" in mode else "A"])
            self.assertEqual("roles" in mode,DIRECT in spec["prompt"])
            self.assertEqual({**spec,"prompt":""},{**u["spec"],"prompt":""})
            self.assertNotIn("OQ/",spec["prompt"])
            self.assertNotIn("fixture",spec["prompt"])

    def test_edge_examples(self):
        u = case()
        orig,swap,*_ = variants(u["spec"],u["meta"])
        source = next(k for k,v in u["meta"]["display"].items() if v=="OQ/left")
        other = "B" if source=="A" else "A"
        edge = dict(subject_id=source,predicate="holding",object_id=other)
        def check(args,edges):
            return classify(u,args[1],args[2],dict(data=dict(edges=edges)))
        self.assertEqual(check(orig,[edge])["outcome"],"forward")
        self.assertEqual(check(swap,[edge])["outcome"],"reverse")
        rev = dict(edge,subject_id=other,object_id=source)
        self.assertEqual(check(orig,[edge,rev])["outcome"],"both")
        self.assertEqual(check(orig,[dict(edge,predicate="on")])["outcome"],"other_predicate")
        other_back = check(orig,[dict(rev,predicate="riding")])
        self.assertEqual(other_back["outcome"],"other_predicate")
        self.assertEqual(other_back["other_reverse"],1)
        self.assertFalse(other_back["normal_empty"])
        self.assertEqual(check(orig,[dict(edge,object_id=source)])["outcome"],"invalid")
        self.assertEqual(check(orig,[])["outcome"],"empty")
        self.assertEqual(classify(u,orig[1],orig[2],None)["outcome"],"failed")
        with self.assertRaises(ValueError):
            list(variants(u["spec"],dict(u["meta"],display={"A":"OQ/left"})))

    def test_failure_and_evidence_guard(self):
        class Reject:
            def call(self,*args):
                return {"_outcome":"invalid","text":"non-JSON fixture"}
        unit = case()
        work = [j for j in p.jobs([unit]) if j["mode"]!="original"]
        self.assertEqual(len(work),3)
        with TemporaryDirectory(dir=HERE) as tmp:
            folder = Path(tmp)
            cfg = dict(fixture_only=True)
            p.write(folder/"manifest.json",dict(run_id=folder.name,experiment="015-dev8-pair-roles",
                                                 config=cfg,config_sha256=digest(cfg)))
            p.write(folder/"plan.json",[])
            j = p.Journal(folder,digest(cfg))
            p.reserve(j,work)
            for item in work:
                p.execute(j,Reject(),item)
            rows = p.replay(folder,cfg,[unit],[])
            self.assertTrue(all(x["first_status"]=="invalid" and x["outcome"]=="failed" for x in rows))
            crop = next(folder.rglob("crop.jpg"))
            crop.write_bytes(b"bad fixture")
            with self.assertRaises(ValueError):
                p.replay(folder,cfg,[unit],[])

    @unittest.skipUnless((SRC/"manifest.json").exists() and REPORT.exists(),"local development run absent")
    def test_initial_run(self):
        s,units,rows = collect()
        cfg,plan = p.protocol(s,units,rows)
        self.assertEqual(len(rows),48)
        self.assertEqual(sum(len(r["pairs"]) for r in rows),33)
        self.assertEqual(len(units),23)
        self.assertEqual(len(plan),92)
        self.assertEqual(sum(j["action"]=="new_request" for j in plan),69)
        self.assertEqual(sum(x["original"]["hit"] for x in units),0)
        self.assertTrue(all(x["original"]["attempts"]==1 for x in units))
        self.assertEqual(len({r["wire_sha256"] for r in plan}),72)
        measured = [dict(u["original"],conditions=u["conditions"],mode="original",case=u["id"])
                    for u in units]
        summary,images,changes = summarize(rows,measured,["original"])
        self.assertEqual(summary["unique"]["Q/original"]["total"]["reverse"],4)
        self.assertEqual(summary["unique"]["G/original"]["total"]["reverse"],8)
        self.assertEqual(sum(x["normal_empty"] for x in measured),2)
        self.assertEqual(sum(x["outcome"]=="other_predicate" for x in measured),9)
        self.assertEqual(sum(x["accept_riding_reverse"] for x in measured),18)
        self.assertEqual(len(images),48)
        self.assertEqual(sum(r["hit"] is None for r in images),15)
        with self.assertRaises(ValueError):
            summarize(rows,measured[:-1],["original"])


if __name__=="__main__":
    unittest.main()

"""Offline fixtures for missing inputs, pairing, review safeguards and the saved dev8 report."""
from collections import Counter
import gzip
import json
from pathlib import Path
import tempfile
import unittest

import evidence as ev
import outcomes as out
import pilot


NODES = [dict(uid="OQ/n1",bbox=[0,0,.4,.9],label="person",origin="OQ"),
         dict(uid="D/n1",bbox=[.6,.2,.8,.7],label="cup",origin="D")]
EDGE = dict(subject_id="OQ/n1",predicate="holding",object_id="D/n1",task_id="first")
REV = dict(EDGE,subject_id="D/n1",object_id="OQ/n1")
REF = dict(id="frame",group="holding",subject=NODES[0],object=NODES[1],predicate="holding")
IMAGE = dict(id="frame",sha256="hash")
LABELS = {("frame",n["label"]):dict(state="unknown",negative_lines="[]") for n in NODES}


def graph(*edges):
    return dict(nodes=NODES,edges=list(edges),issues=[],counts={},failed=[])


def observed(*edges, labels=LABELS, candidates=()):
    rec = ev.result("test","mock",[],graph(*edges))
    row = out.measure(IMAGE,REF,rec,labels,candidates,{})
    out.apply_reviews({"test":[row]}, {})
    return row


class TestAudit(unittest.TestCase):
    def test_saved_pair_can_remap_an_exact_duplicate(self):
        before={"A":"OQ/n1","B":"D/n1"}
        after={"A":"OQ/n4","B":"D/n1"}
        task=dict(task_id="p",meta=dict(display=before,rect=[1,2,30,40]))
        saved=dict(nodes=NODES,requests=[dict(task_id="p",display=before)])
        target=[dict(NODES[0],uid="OQ/n4"),NODES[1]]
        meta=dict(task["meta"],display=after)
        proof=ev.alias_proof(task,meta,target,saved)
        self.assertEqual(proof["remap"],after)
        self.assertEqual(proof["display"],before)
        self.assertEqual(set(proof["identities"]),{"A","B"})
        for patch in (dict(label="hat"),dict(origin="OG"),dict(bbox=[0,0,.400001,.9])):
            with self.assertRaises(ValueError):
                ev.alias_proof(task,meta,[dict(target[0],**patch),target[1]],saved)
        with self.assertRaises(ValueError):
            ev.alias_proof(task,dict(meta,rect=[1,2,31,40]),target,saved)
        with self.assertRaises(ValueError):
            ev.alias_proof(task,meta,target,dict(saved,requests=[]))
        with self.assertRaises(ValueError):
            ev.alias_proof(task,dict(meta,display={"A":"D/n1","B":"OQ/n4"}),target,saved)

    def test_original_design_and_shared_variants(self):
        plans,eligible = pilot.design()
        self.assertEqual((len(plans),len(eligible)),(94,359))
        self.assertEqual(len(ev.candidate_recipes(plans)),80)
        self.assertEqual(Counter(r["action"] for r in plans),
                         {"subset_pairs":72,"registered":20,"derive_verify":2})
        self.assertRaises(ValueError,ev.inputs,"test-v1")

    def test_unreviewed_and_collision(self):
        labels = dict(LABELS)
        labels["frame","cup"] = dict(state="absent",negative_lines="[12]")
        candidate = dict(REF,image_id="frame",candidate_id="id",decision="positive_overlap")
        r = observed(EDGE,labels=labels,candidates=[candidate])
        self.assertEqual((r["hit"],r["absent_edges"],r["positive_overlap_edges"],r["unresolved_edges"]),
                         (1,1,1,0))
        self.assertIsNone(r["errors"])
        self.assertEqual(r["unreviewed"],1)
        rev = dict(candidate,decision="unresolved",subject=NODES[1],object=NODES[0])
        b = observed(REV,candidates=[rev])
        self.assertEqual((b["reverse"],b["unresolved_edges"],b["hit"]),(1,1,0))
        self.assertIsNone(b["errors"])
        self.assertRaises(ValueError,observed,EDGE,EDGE)

    def test_human_denominators(self):
        r = observed(EDGE,REV)
        first,second = r["cases"]
        out.apply_reviews({"row":[r]},{first:"誤り"})
        self.assertEqual(r["unreviewed"],1)
        self.assertIsNone(r["errors"])
        out.apply_reviews({"row":[r]},{first:"誤り",second:"不明"})
        self.assertEqual((r["errors"],r["unknown"],r["unreviewed"]),(1,1,0))
        self.assertEqual(out.totals([r])["errors"],1)

    def test_review_scope_and_revision(self):
        root = ev.HERE/".local"
        root.mkdir(exist_ok=True)
        row = dict(case_id="i",reviewer="r",time="2026-12-15T12:00:00+09:00",protocol=out.human.VERSION,
                   subject="正しい",object="正しい",relation="誤り")
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            f = Path(tmp)/"mock.jsonl"
            f.write_bytes(pilot.jsonl([row,dict(row,time="2026-12-15T12:01:00+09:00",relation="不明")]))
            self.assertEqual(out.reviews_from([f],"r",{"i"}),{"i":"不明"})
            self.assertRaises(ValueError,out.reviews_from,[f],"wrong",{"i"})
            self.assertRaises(ValueError,out.reviews_from,[f],"r",{"absent"})
            f.write_bytes(pilot.jsonl([row,dict(row,relation="不明")]))
            self.assertRaises(ValueError,out.reviews_from,[f],"r",{"i"})
            f.write_bytes(ev.packed(row))
            self.assertRaises(ValueError,out.reviews_from,[f],"r",{"i"})

    def test_unasked_pair(self):
        g = dict(graph(),requests=[])
        r = out.measure(IMAGE,REF,ev.result("test","cpu_pair_subset",[],g),LABELS,[],{})
        self.assertEqual((r["both"],r["pair_excluded"],r["hit"]),(1,1,0))
        g = dict(graph(EDGE),requests=[])
        self.assertRaises(ValueError,out.measure,IMAGE,REF,ev.result("test","cpu_pair_subset",[],g),LABELS,[],{})

    def test_compare_and_pending(self):
        a,b = observed(EDGE),observed()
        delta = out.shifts([a],[b])
        self.assertEqual((delta["hit_gained"],delta["hit_lost"],delta["edges_reduction"]),(0,1,1))
        self.assertIsNone(delta["errors_reduction"])
        matrix = [[a],[b],[b],[a]]
        self.assertEqual(pilot.interaction(matrix,"hit")["interaction"],2)
        self.assertIsNone(pilot.interaction(matrix,"errors")["interaction"])
        pending = out.measure(IMAGE,REF,ev.result("test","mock",[],state="await_pair"),LABELS,[],{})
        self.assertIsNone(pilot.interaction([[a],[a],[b],[pending]],"hit")["interaction"])
        self.assertIsNone(out.shifts([pending],[b])["edges_reduction"])
        self.assertRaises(ValueError,out.shifts,[a],[dict(a,image="foreign")])
        self.assertRaises(ValueError,pilot.interaction,[[a],[a],[a],[dict(b,image="foreign")]],"hit")

    def test_t03_does_not_admit_undisputed_pair(self):
        names = ["A-OQD-"+k for k in ("FQ","FG","PQ","PG")]
        store = {n:ev.result(n,"fixture",[],graph(*edges)) for n,edges in zip(
            names,[[],[],[EDGE],[EDGE]],strict=True)}
        ev.consensus(store,"frame","Q",True)
        self.assertEqual(len(store["T03-Q-P-agree"]["graph"]["edges"]),1)
        self.assertEqual(store["T03-Q-withD"]["graph"]["edges"],[])
        store[names[0]] = ev.result(names[0],"fixture",[],graph(REV))
        ev.consensus(store,"frame","Q",True)
        g = store["T03-Q-withD"]["graph"]
        self.assertEqual((len(g["checked"]),len(g["added"])),(2,1))
        store[names[0]] = ev.result(names[0],"fixture",[],state="failed_first")
        ev.consensus(store,"frame","Q",True)
        self.assertIsNone(store["T03-Q-withD"]["graph"])
        self.assertIsNotNone(store["T03-Q-P-agree"]["graph"])
        store[names[0]] = ev.result(names[0],"fixture",[],dict(graph(),nodes=NODES[:1]))
        self.assertRaises(ValueError,ev.consensus,store,"frame","Q",True)

    def test_split_by_real_ids(self):
        ids = [x["id"] for x in pilot.stream_rows(ev.EXP/"dataset/dev40.jsonl")]
        source = {"condition":[dict(image=k) for k in ids]}
        sections = dict(pilot.split_units(source,"dev40-v1"))
        sets = [{r["image"] for r in sections[p]["condition"]} for p in ("dev8","remaining32")]
        self.assertEqual([len(s) for s in sets],[8,32])
        self.assertEqual(sets[0] & sets[1],set())
        self.assertEqual(sets[0] | sets[1],set(ids))

    def test_archive(self):
        base = ev.HERE/"reports/dev8-01"
        receipt = ev.read(base/"summary.json")
        for name,h in receipt["files"].items():
            self.assertEqual(ev.sha(base/name),h)
        self.assertFalse(receipt["formal_selection"])
        self.assertEqual(receipt["reviewed"],0)
        cells = ev.tab(base/"cells.tsv")
        self.assertEqual(len(cells),12)
        self.assertTrue(all(c["observed"] == "8" and not c["errors"] for c in cells))
        rows = [json.loads(line) for line in gzip.decompress((base/"observations.jsonl.gz").read_bytes()).splitlines()]
        self.assertEqual(len(rows),len({(r["condition"],r["image"]) for r in rows}))
        self.assertEqual(len(rows),134*8)
        self.assertTrue(all(r["errors"] is None for r in rows))
        self.assertEqual({x for r in rows if r["state"] == "ok" for x in r["cases"]},
                         {e["case_id"] for r in rows for e in r["edge_records"]})
        self.assertEqual(sum(r["state"]=="ok" for r in rows),receipt["states"]["ok"])
        self.assertTrue(all(r["state"] == "ok" or r["hit"] is None for r in rows))


if __name__ == "__main__":
    unittest.main()

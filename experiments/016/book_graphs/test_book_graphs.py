"""CPU-only tests. The only writable archive is a temporary synthetic fixture beside this file."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluate as ev
import book_search as s
from book_search import HERE, RUN, Source, base, digest, packed, read, rows
import staged


def example(term="2", typ="volume", image="right", bbox=(.1,.1,.2,.2), ann_id="target"):
    return dict(id="q", text=term, kind=typ, image=image, bbox=list(bbox), ann_id=ann_id)


def node(box, text="2", ident="n1", label="Book"):
    return dict(id=ident, bbox=list(box), text=text, label=label, color="", kind="item")


def query(records, words=(), method="R1-Q"):
    r = {image:dict(status="ok",nodes=nodes) for image,nodes in records.items()}
    return dict(id="q", **s.rank(method,"2",r,words))


class Search(unittest.TestCase):
    def test_terms(self):
        self.assertTrue(s.matches('Volume: 「２」, #2', "2"))
        self.assertTrue(s.matches("『Amorphis』", "amorphis"))
        self.assertFalse(s.matches("12 a2 2b 2nd", "2"))
        self.assertFalse(s.matches("memories", "memory"))
        r = query({"right":[node([0,0,1,1], "", label="Book 2")]})
        self.assertFalse(r["photos"])
        self.assertEqual(r["label_only"][0]["node"],"n1")

    def test_boundary_and_area(self):
        r = ev.compare_box([.1,.1,.16,.2], [.1,.1,.2,.2])
        self.assertTrue(r["hit"])
        self.assertAlmostEqual(r["cover"],.6)
        self.assertAlmostEqual(r["purity"],1)
        self.assertFalse(ev.compare_box([.1,.1,.1599,.2], [.1,.1,.2,.2])["hit"])
        q = ev.grade(query({"right":[node([0,0,1,1])]}), {"q":example()}, {})
        self.assertTrue(q["cover1"] and q["large1"] and q["full1"] and q["broad_hit1"])
        self.assertFalse(q["small_hit1"] or q["exact_iou1"])
        self.assertAlmostEqual(q["region1"]["ratio"],100)
        self.assertAlmostEqual(q["region1"]["reciprocal"],.01)

    def test_ties_are_photos_not_mentions(self):
        photos = {k:dict(text="2 2 2", status="ok") for k in ("a","b","c","right")}
        r = dict(id="q", **s.rank("R0-G","2",photos,[]))
        q = ev.grade(r, {"q":example()}, {})
        self.assertEqual([q[k] for k in ("photo_rank","best","worst")],[4,1,4])
        self.assertTrue(q["tie_cut3"] and q["possible1"])
        self.assertFalse(q["photo3"] or q["certain3"])
        self.assertNotIn("cover1", q)
        self.assertFalse(ev.grade(query({}), {"q":example()}, {})["possible3"])

    def test_another_volume_and_wrong_photo(self):
        b = [.4,.5,.6,.7]
        refs = {"q":example(),"q2":example("3",bbox=b,ann_id="other")}
        labels = {"alt":dict(token="2",ann_id="alt",image="right",bbox=b)}
        labels["other"] = dict(token="3",ann_id="other",image="right",bbox=b)
        q = ev.grade(query({"right":[node(b)]}),refs,labels)
        self.assertTrue(q["alternate_only1"] and q["more_targets1"])
        self.assertTrue(q["other_number1"])
        self.assertFalse(q["cover1"])
        q = ev.grade(query({"other":[node([0,0,1,1])]}),refs,labels)
        self.assertFalse(q["cover1"] or q["photo3"])
        self.assertNotIn("ratio",q["region1"])

    def test_smallest_and_ocr_projection(self):
        boxes = [node([0,0,1,1],""),node([.09,.08,.21,.22],"","n2")]
        w = dict(image="right",conf=42,bbox=[.1,.1,.2,.2])
        records = {"right":boxes, "no_graph":[]}
        self.assertFalse(query(records,[w])["photos"])
        hybrid = query(records,[w],"R4-G+OCR")
        q = ev.grade(hybrid,{"q":example()}, {})
        self.assertTrue(q["ocr_link_only1"] and q["small_hit1"])
        self.assertEqual(q["region1"]["node"],"n2")
        self.assertFalse(q["direct_hit1"])
        w2 = dict(w,image="no_graph",conf=94)
        q = ev.grade(query(records,[w2,w],"R4-G+OCR"),{"q":example()}, {})
        self.assertFalse(q["cover1"] or q["photo1"])
        self.assertTrue(q["photo3"] and q["cover_any"])

    def test_ocr_control_and_real_query_collisions(self):
        p = s.prepare()
        words = s.ocr_predictions(p)
        self.assertEqual(words["q05"], words["q19"])
        refs, labels = ev.references(p)
        scores = [ev.grade(dict(id=q, **s.rank("OCR",term,{},words[q])),refs,labels)
                  for q,term in p["questions"].items()]
        self.assertEqual([x["id"] for x in scores if x["same_word_elsewhere"]],
                         ["q04","q05","q11","q14","q19"])
        self.assertEqual([x["id"] for x in scores if x["exact_iou1"]],["q17","q18","q22"])
        self.assertEqual([sum(x[k] for x in scores) for k in ("returned","photo1","photo3","cover1")],
                         [10,5,7,2])


def response(folder, data=None, description=None, truncated=False):
    text = description if description is not None else packed(data).decode()
    reason = "length" if truncated else "stop"
    raw = packed(dict(choices=[dict(message=dict(content=text), finish_reason=reason)]))
    (folder/"response.bin").write_bytes(raw)
    result = dict(text=text, response_sha256=digest(raw), finish_reason=reason)
    if data is not None:
        result["data"] = data
    if truncated:
        result["_outcome"] = "truncated"
    return result


def fixture(folder, plan):
    cfg = dict(dataset="books",selection=plan["selection"],conditions=base.CONDITIONS,queries=base.VOCAB,
               sources=read(s.PLAN)["photos"],code=plan["code"])
    base.write(folder/"manifest.json",dict(run_id=RUN,config=cfg,config_sha256=digest(cfg),split="development"))
    journal = base.Journal(folder,digest(cfg))
    base.plan(journal,cfg["sources"])
    for idx,photo in enumerate(cfg["sources"]):
        raw = (base.ROOT/photo["path"]).read_bytes()
        ident = photo["id"]
        for i,word in enumerate(base.VOCAB):
            def detect(f):
                (f/"raw.npz").write_bytes(b"synthetic")
                b = dict(decoded={"0.25":"book"},index=1,score=.8,xyxy=[10,20,80,85])
                return dict(query=word, image_sha256=digest(raw), raw_sha256=digest(b"synthetic"),
                            rows=[b] if idx != 3 and i==3 else [], width=100,height=100)
            journal.execute(f"D/{ident}/{i}",dict(index=i, image=ident),detect)
        tid = f"R2-D/{ident}"
        detections = [journal.result(p) for p in journal.tasks[tid]["parent_task_ids"]]
        ns,tr = base.detector_nodes(detections)
        journal.execute(tid, dict(image=ident), lambda f:dict(nodes=ns, trace=tr, edges=[]))
        for condition in s.BASE:
            m = condition[-1]
            tid = f"{condition}/{ident}"
            parents = journal.tasks[tid]["parent_task_ids"]
            if any(journal.result(p) is None for p in parents):
                journal.skip(tid,"synthetic upstream failure")
                continue
            if condition.startswith("R0"):
                spec = base.v.request(m,base.DESCRIBE,raw)
                journal.execute(tid,spec,lambda f:response(f,description="fictional 2",truncated=idx==0))
                continue
            pool = None
            if parents:
                pool,trace = base.merge([(p.split("/")[0],journal.result(p)["nodes"]) for p in parents])
                if not pool:
                    journal.execute(tid,dict(no_candidates=True,parents=parents),
                                    lambda f:dict(nodes=[],edges=[],trace=trace),cacheable=False)
                    continue
            spec = base.graph_request(m,raw,pool)
            if parents:
                spec.update(source_scope=base.upstream(condition),trace=trace)
            def graph(f):
                n = node([100,200,400,500],text="" if idx == 4 else "fictional 2")
                if parents:
                    del n["bbox"]
                data = dict(nodes=[n],edges=[])
                if idx == 2 and condition=="R1-G":
                    return response(f,data,truncated=True)
                return dict(**response(f,data),**base.decode(m,data,pool))
            journal.execute(tid,spec,graph)
    base.export(journal,cfg["sources"])


class ArchiveFixture(unittest.TestCase):
    def test_mock_archive_replay_failures_and_reference_barrier(self):
        with tempfile.TemporaryDirectory(dir=HERE) as temp, \
             patch.object(base.v,"Server",side_effect=AssertionError("no server")), \
             patch.object(base,"Detector",side_effect=AssertionError("no detector")), \
             patch.object(staged,"run_path",return_value=Path(temp)/RUN), \
             patch("sg_log.os.fsync",return_value=None):
            plan = s.prepare()
            root = Path(temp)
            fixture(root/RUN,plan)
            with patch.object(ev,"references",side_effect=AssertionError("early reference access")):
                files = s.retrieve(plan)
            ev.store(root,files,True)
            ev.store(root,s.retrieve(plan),False)
            audit = read(root/"rank-lock.json")["statuses"]
            self.assertEqual(audit["R0-Q"]["truncated"],1)
            self.assertEqual(audit["R3-Q"]["empty"],1)
            self.assertEqual(audit["R1-G"]["no_text"],1)
            self.assertEqual(audit["R6-noD-Q"]["upstream_failed"],1)
            result = ev.score(plan,root)
            self.assertEqual(len(result["queries.jsonl"].splitlines()),600)
            self.assertEqual(len(result["summary.tsv"].splitlines()),26)
            self.assertEqual(len(rows(root/"evidence.jsonl")),96)
            bad = Source(RUN)
            del bad.pred[next(k for k in bad.pred if k.startswith("R1-"))]
            with self.assertRaisesRegex(ValueError,"incomplete export"):
                s.validate_source(bad,plan)
            bad = Source(RUN)
            ident = list(plan["images"].values())[1]
            bad.pred["R0-Q/"+ident]["text"] = "substitution"
            with self.assertRaisesRegex(ValueError,"description"):
                s.inspect(bad,"R0-Q",ident,"photo",bad.raw(ident))
            (root/"rankings.jsonl").write_bytes(b"altered")
            with self.assertRaisesRegex(ValueError,"changed ranked output"):
                ev.score(plan,root)


if __name__ == "__main__":
    unittest.main()

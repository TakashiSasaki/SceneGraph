import csv
import gzip
import hashlib
import io
import json
import re
import shlex
import unittest
from collections import Counter
from contextlib import redirect_stdout
from urllib.parse import unquote

from build import generate, normalized
from capture import HERE, record
from evidence import SUBSETS, crosswalk, git, make, records, source, tree
from query import main as query


class Catalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rev = (HERE / "src/revision.txt").read_text(encoding="ascii").strip()
        cls.d = make(cls.rev)
        cls.out = generate(cls.d)
        cls.paths = set(r["path"] for r in cls.d["files"])

    def test_dispatch_coverage(self):
        plan=self.d["queue"]
        groups=self.d["queue_groups"]
        history=self.d["queue_attempts"]
        raw=git("cat-file","blob",self.rev+":experiments/development-01.txt").decode("utf8").splitlines()
        commands=[(n," ".join(s.split())) for n,s in enumerate(raw,1) if s.strip() and not s.lstrip().startswith("#")]
        self.assertEqual(commands,[(r["line"],r["command"]) for r in plan])
        self.assertEqual([r["number"] for r in plan],list(range(1,len(plan)+1)))
        self.assertEqual(sum(g["planned"] for g in groups),len(plan))
        self.assertEqual(Counter(r["group"] for r in plan),{g["group"]:g["planned"] for g in groups})
        self.assertEqual(len(plan),len({r["dispatch_sha256"] for r in plan}))
        self.assertEqual(len({r["script"] for r in plan}),155)
        revised=[r["command"] for r in plan if r["script"].endswith("/compare_k4.py")]
        self.assertEqual(revised,["016/index_compare/compare_k4.py "+source+opt
                                  for source in ("box","tum-all","ego-all") for opt in (" --save","")])
        self.assertEqual([(r["match"],r["event"],r["command"]) for r in history if r["number"]==463],
                         [("other_command","error","016/index_compare/compare.py box --save"),
                          ("exact","done","016/index_compare/compare_k4.py box --save")])
        ready=[r for r in plan if r["package"]!="-"]
        done=[r for r in history if r["event"]=="done"]
        self.assertEqual([r["dispatch_sha256"] for r in ready],[r["dispatch_sha256"] for r in done])
        self.assertEqual(sum(g["closed"] for g in groups),len(ready))
        self.assertTrue(all(r["state"]=="完了記録なし" and r["elapsed_s"]=="-" and r["log"]=="-"
                            for r in plan[len(ready):]))
        self.assertEqual([r["command"] for r in plan[457:461]],
                         ["016/k2_deadline/supplement.py "+op+" "+src for src in ("tum","ego")
                          for op in ("build","replay")])
        early=[r for r in history if r["number"]<=457 and r["event"]=="error"]
        self.assertEqual(Counter(r["match"] for r in early),dict(exact=3,other_command=4,other_key=2))
        self.assertEqual([r["number"] for r in ready[:457] if r["errors_same_key"]],[177,207,273])
        for r in history:
            self.assertEqual(r["exit"]==0,r["event"]=="done")
            self.assertTrue(0<r["start_line"]<r["end_line"])
            self.assertEqual(r["number"]-1,int(r["log"].split("/")[-1].split("-")[0]))
        self.assertEqual(len([r for r in plan if r["series"]=="015" and r["package"]!="-"]),73)
        self.assertIn("完了記録なし",self.out["queue.md"].decode())

    def test_terminal_dispatch_separate_from_clip_results(self):
        row, = [e for e in self.d["queue"] if e["command"]=="recognize tum-k2-v1 tum all Q G verifyQ verifyG"]
        point = next(q["point"] for q in self.d["questions"] if q["id"]=="tum-q-new")
        doc = self.out["queue.md"].decode()
        label = "工程"+str(row["number"])+"で先に読める結果"
        self.assertEqual(label in doc, row["package"]=="-")
        if row["package"]=="-":
            self.assertIn(point,doc)
            self.assertIn("(questions.md#tum-q-align)",doc)
            self.assertIn(next(q["point"] for q in self.d["questions"] if q["id"]=="tum-both-graphs"),doc)
            self.assertIn("(questions.md#tum-both-end)",doc)
            self.assertIn("(questions.md#tum-both-same)",doc)

    def test_tum_final_and_pause(self):
        import queue_index as qi
        plan=self.d["queue"]
        self.assertEqual([a["event"] for a in self.d["queue_attempts"] if a["number"]==472],
                         ["error","done"])
        self.assertEqual(plan[471]["errors_same_key"],1)
        self.assertEqual(plan[471]["package"],"git-tum-472")
        last = qi.final_tum(self.d["runs"])
        final = gzip.decompress(git("cat-file","blob",self.rev+":"+qi.TUM_SUMMARY))
        self.assertEqual(qi.sha(final), last["evidence_sha256"])
        self.assertIn("[Gitで公開済み]",self.out["versions.md"].decode())
        self.assertEqual(json.loads(final)["attempt_ends"],19388)
        stop=self.d["queue_events"][-1]
        self.assertEqual((stop["event"],stop["line"],stop["dispatch_sha256"]),
                         ("paused",5,plan[472]["dispatch_sha256"]))
        self.assertTrue(all(r["package"]=="-" for r in plan[472:]))
        proof=json.loads(gzip.decompress(git("cat-file","blob",self.rev+":"+qi.TUM_FINAL)))
        with self.assertRaises(ValueError):
            list(qi.final_records(json.dumps(dict(proof,log=proof["log"]+"x")),plan))
        changed=proof["events"].replace("verifyG","verifyX")
        proof.update(events=changed,events_sha256=qi.sha(changed.encode()))
        with self.assertRaises(ValueError):
            list(qi.final_records(json.dumps(proof),plan))

    def test_dispatch_wrong_job(self):
        import queue_index as qi
        r=self.d["queue"][0]
        event=dict(job=r["command"].split(),key=r["dispatch_sha256"],pid=20,log=r["log"].split("/")[-1],utc=r["start_utc"])
        log=(r["log"],"a"*64,20)
        start=("x",1,dict(event,event="start"),log)
        end=("x",2,dict(event,event="done",exit=0,utc=r["end_utc"]),log)
        self.assertEqual(qi.attempts([start,end],[r])[0][0]["match"],"exact")
        alt=dict(r,dispatch_sha256="0"*64)
        self.assertEqual(qi.classify(event,alt),"other_key")
        self.assertEqual(qi.classify(event,dict(alt,command="other")),"other_command")
        with self.assertRaisesRegex(ValueError,"different command"):
            qi.classify(event,dict(r,command="other"))
        with self.assertRaisesRegex(ValueError,"script hash"):
            qi.attempts([start,end],[alt])
        for stream in ([end],[start,start],[start],[start,("x",2,dict(end[2],exit=1),log)]):
            with self.assertRaises(ValueError):
                qi.attempts(stream,[r])

    def source_table(self, path):
        raw = git("cat-file", "blob", self.rev + ":" + path)
        if path.endswith(".gz"):
            raw = gzip.decompress(raw)
        return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), delimiter="\t"))

    def test_condition_definitions(self):
        tags = {x["id"]: x for x in self.d["conditions"]}
        counts = Counter((r["experiment"], r["cohort"]) for r in tags.values())
        self.assertEqual(len(tags), 1218)
        self.assertEqual(len(self.d["goals"]), 32)
        self.assertEqual(counts["016", "independent"], 231)
        self.assertEqual(counts["016", "development"], 270)
        self.assertEqual(sum(r["cohort"] != r["population"] for r in tags.values()), 56)
        self.assertEqual(tags["dev40/T02-Q-QG"]["cohort"], "dev8")
        pilots = [r for r in tags.values() if r["followup"]]
        self.assertEqual(len(pilots), 6)
        self.assertEqual({r["cohort"] for r in pilots}, {"development"})
        full = [r for r in pilots if r["index"] == "I6"]
        self.assertEqual({(r["status"],r["new_frames"]) for r in full}, {("登録のみ","570")})
        self.assertEqual({r["new_method"]:r["new_nonempty"] for r in full},
                         {"I6-Q":"222", "I6-G":"28", "I6-D-Q":"9", "I6-D-G":"3"})
        self.assertTrue(all(r["status"] == "独立実写不足" and not r["followup"]
                            for r in tags.values() if r["cohort"] == "independent"))
        for f in ("conditions.tsv", "goals.tsv", "condition-images.tsv.gz"):
            self.assertIn(f, self.out)

    def test_image_denominators(self):
        data = self.d["trial_links"]
        self.assertEqual(len(data), 21730)
        self.assertEqual(len({(r["key"],r["image_id"]) for r in data}), len(data))
        self.assertEqual(sum(x["usable"] for x in data), 20977)
        self.assertEqual(sum(x["paired"] for x in data), 20960)
        self.assertEqual(Counter(x["source"] for x in data),
                         {"excluded":560, "output":21119, "upstream":39, "report":12})
        self.assertEqual(Counter(x["status"] for x in data),
                         {"ok":14755,"empty":6222,"partial":142,"failure":12,
                          "upstream_failed":39,"not_selected":560})
        ids = {x["attempt"]:x for x in data if x["attempt"]}
        self.assertEqual(len(ids), 16096)
        self.assertEqual(sum(x["references"] > 1 for x in ids.values()), 3517)
        self.assertEqual(sum(x["different_views"] for x in ids.values()), 351)
        self.assertEqual(Counter(x["payload"] for x in ids.values()),
                         {"-":15233, "raw.npz":37, "response.bin":826})
        differences = Counter()
        for r in ids.values():
            if r["different_views"]:
                differences[tuple(sorted({k.rsplit("=",1)[1] for k in r["also_used"].split()}))] += 1
        self.assertEqual(differences, {("empty","ok"):339, ("ok","partial"):12})
        chosen = [x for x in data if x["key"] == "test/A-OG-FG"]
        self.assertEqual((len(chosen), sum(r["usable"] for r in chosen), sum(r["paired"] for r in chosen)),
                         (60,60,59))
        tiles = [x for x in data if x["key"] in ("dev8/D07-D-full-tiles","dev8/D07-D-tiles")
                 and x["image_id"] == "0be6fd5c4b8b2f0c"]
        self.assertEqual({x["status"] for x in tiles}, {"ok", "partial"})
        self.assertEqual(len({x["output_sha256"] for x in tiles}), 1)
        self.assertEqual({x["packages"] for x in tiles}, {"dev8-v1-records"})

    def test_call_overlap(self):
        result = self.d["dependency_summary"]
        calls = result["unique"]
        self.assertEqual((result["steps"], result["references"], result["shared"]), (162725,670553,83495))
        self.assertEqual([calls[k] for k in ("calls","qwen","gemma","dino","non_ok","external","reused")],
                         [127044,59864,56432,10748,135,3907,16473])
        self.assertEqual(sum(r["calls"] for r in self.d["inferences"]), result["references"])
        self.assertEqual(len(self.d["inferences"]), 687)
        pairs = {r["right"]:r["stats"] for r in result["pairs"]}
        self.assertEqual(pairs["test/A-OQD-PQ"]["both"]["calls"],1301)
        self.assertEqual(pairs["test/A-OQD-PQ"]["right_only"]["qwen"],4044)
        self.assertEqual(pairs["test/A-OGD-PG"]["right_only"]["dino"],600)
        self.assertEqual(pairs["test/H02-Q-P@Q"]["right_only"]["calls"],0)
        self.assertEqual(pairs["test/H05-Q-D-static"]["right_only"]["qwen"],0)
        self.assertEqual(pairs["test/H05-Q-D-static"]["both"]["qwen"],1301)
        rows = self.d["trial_links"]
        self.assertEqual(sum(x["target_hit"]!="" for x in rows),3924)
        self.assertEqual(sum(not x["calls"] for x in rows),560)
        self.assertTrue(all(x["source"]=="excluded" or x["roots"] for x in rows))
        self.assertTrue(all(x["calls"]==10 for x in rows if x["source"]=="report"))
        self.assertTrue(all(x["calls"]==len(x["call_steps"].split()) for x in rows))
        self.assertTrue(all(x["calls"]==len(set(x["call_steps"].split())) for x in rows))
        self.assertIn("4,044 / 0 / 600|14 / 0 / 0",self.out["inferences.md"].decode())
        for method, hit in (("test/A-OGD-PG",1),("test/A-OG-PG",0)):
            x, = [t for t in rows if t["key"]==method and t["image_id"]=="e1963f5e5265fab6"]
            self.assertEqual(int(x["target_hit"]),hit)

    def test_dependency_readback(self):
        import lineage
        import trace
        steps, index = lineage.load()
        roots = trace.manifest_roots()
        row, = [r for r in self.d["trial_links"]
                if r["key"]=="test/A-OQD-PQ" and r["image_id"]=="02faf16985aa399a"]
        first = steps[109820]
        self.assertEqual((first.stage, first.kind, first.image_id), ("objects","Q",row["image_id"]))
        self.assertEqual((first.record_zip,first.raw_zip),("test-v1-records","test-v1-raw"))
        self.assertTrue(trace.prefix(first,roots).endswith("/raw/cb/cbf5e214886849d88abf583bed933c46/"))
        graph = lineage.closure(lineage.selected(row,steps,index), steps)
        self.assertIn(first.step,graph)
        self.assertEqual((row["qwen"],row["dino"],row["calls"],row["with_crop"]),(67,10,77,66))
        ids = [s for s in steps.values() if s.kind=="external"]
        self.assertEqual(len(ids),3907)
        self.assertTrue(all(steps[s.alias].run=="test-v1" and s.run=="test-extra-v1" for s in ids))
        self.assertTrue(all(steps[s.alias].kind in ("Q","G") for s in ids))
        with self.assertRaises(ValueError):
            lineage.selected(dict(row,attempt="0"*32),steps,index)
        with self.assertRaises(ValueError):
            lineage.selected(dict(row,image_id="moved"),steps,index)

    def test_direction_breakdown(self):
        g = self.d["graph_results"]
        self.assertEqual((len(g),len(self.d["graph_nodes"]),len(self.d["graph_edges"])),
                         (3924,9762,14297))
        self.assertEqual(Counter(x["direction"] for x in g if x["phase"]=="test"),
                         dict(neither=1315,reverse=591,forward=230,both=14,missing=10))
        self.assertEqual(sum(x["selected_hit"] for x in g), sum(x["forward_only"]+x["both_directions"] for x in g))
        self.assertEqual(sum(x["attempt"]=="" and bool(x["pool_attempt"]) for x in g),5)
        self.assertEqual(len({r["pool_id"] for r in g}),981)
        self.assertEqual(sum(bool(x["zip_length"]) for x in self.d["graph_targets"]),60)
        self.assertEqual(len({x["image_sha256"] for x in self.d["graph_targets"]}),100)
        self.assertEqual({x["license"] for x in self.d["graph_targets"]},
                         {"https://creativecommons.org/licenses/by/2.0/"})
        self.assertIn("graphData",self.out["index.html"].decode())
        self.assertEqual(self.out["index.html"].count(b"<!--LOCAL_PHOTOS-->"),1)
        self.assertNotIn(b"/*GRAPHS.",self.out["index.html"])
        self.assertIn("132505",self.out["graphs.md"].decode())

    def test_both_directions_not_forward_only(self):
        from early_benchmark import compare
        pics = {r["image_id"]:r for r in self.d["scored_images"]}
        def counts(metric):
            a = compare(self.d["scores"],pics,"015","test","A-OG-PG","A-OGD-PG",metric)
            return Counter(r["result"] for r in a)
        self.assertEqual(counts("forward_only"),{"both":6,"neither":54})
        self.assertEqual(counts("both_directions"),{"right_only":1,"neither":59})
        self.assertEqual(counts("hit"),{"both":6,"right_only":1,"neither":53})
        edge = [r for r in self.d["graph_edges"] if r["key"]=="test/A-OGD-PG" and
                r["image_id"]=="e1963f5e5265fab6" and r["role"] in ("forward","reverse")]
        self.assertEqual({(e["role"],e["source_step"]) for e in edge},{("forward",132505),("reverse",115041)})
        self.assertTrue(any(e["subject_id"]=="D/n7" and e["object_id"]=="OG/n1" for e in edge))
        self.assertEqual(next(x for x in self.d["graph_targets"] if x["image_id"]=="e1963f5e5265fab6")["author"],
                         "Adriano Farina")

    def test_candidate_id_required(self):
        import graph_index as gi
        gt = {s:dict(label="person",bbox=[.5,.5,1.,1.]) for s in gi.SIDES}
        single = [["s","woman",[.5,.5,.75,1.],None]]
        ref = {k:dict(label="person",best_id="s",iou=.5,matches=["s"]) for k in gi.SIDES}
        rows, matches, ids = gi.candidates(gt,single,dict(ref,n=1,both=False),
                                           {"woman":"person"},"a","run")
        self.assertEqual(matches,dict(subject={"s"},object={"s"}))
        self.assertEqual(len(ids),1)
        self.assertEqual(rows[0]["object_match"],1)
        with self.assertRaises(ValueError):
            gi.candidates(gt,single,dict(ref,n=1,both=True),{"woman":"person"},"a","run")
        with self.assertRaises(ValueError):
            gi.candidates(gt,single+single,dict(ref,n=2,both=False),{"woman":"person"},"a","run")

    def test_trace_guard(self):
        import lineage
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/"broken.tsv.gz"
            with gzip.open(lineage.FIXTURE,"rt",encoding="utf8") as f:
                header = f.readline()
                first = f.readline().rstrip("\n").split("\t")
            for field, value in (("parents","1"),("alias","1"),("step","2"),("kind","missing")):
                edit = first.copy()
                edit[lineage.FIELDS.index(field)] = value
                path.write_bytes(gzip.compress((header+"\t".join(edit)+"\n").encode()))
                with self.assertRaises(ValueError):
                    lineage.load(path)

    def test_reject_trial_identity_drift(self):
        import condition_proof as proof
        import condition_index as ci
        item = dict(attempt="1"*32, first_attempt="1"*32, key="a", event="4", task_id="t",
                    outcome="ok", first_outcome="ok", reused_from="", image_id="img")
        self.assertEqual(len(proof.by_attempt([item, dict(item,key="b")])), 1)
        for col, value in (("event","5"),("image_id","other"),("task_id","s"),("attempt","2"*32)):
            with self.assertRaises(ValueError):
                proof.by_attempt([item, dict(item, **{col:value})])
        event = dict(state="finished", task_id="t", unit_id="img", event_seq=4,
                     selected_attempt_id="1"*32, outcome="ok")
        proof.ensure_link(item, event)
        for col, value in (("event_seq",5),("outcome","failed"),("state","planned")):
            with self.assertRaises(ValueError):
                proof.ensure_link(item, dict(event, **{col:value}))
        with self.assertRaises(ValueError):
            ci.paired_sample(dict(key="a", phase="test", controls="nonexistent"), {"a":[]})

    def test_diagnostic_discovery(self):
        from capture import summary_candidates
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            dirs = {"alpha/runs/a": ["manifest.json"],
                    "pilot/diagnostics/b": ["manifest.json", "summary.json"],
                    "day/.local/order/c": ["config.json", "summary.json"],
                    "day/.local/new": ["config.json", "tasks.jsonl", "attempts.jsonl"],
                    "day/registration": ["config.json", "tasks.jsonl"],
                    "day/raw/junk": ["manifest.json", "summary.json"],
                    "day/report": ["summary.json"]}
            for name, items in dirs.items():
                path = root/name
                path.mkdir(parents=True)
                for f in items:
                    (path/f).touch()
            self.assertEqual({x.parent.relative_to(root).as_posix() for x in summary_candidates([root])},
                             set(list(dirs)[:4]))
        mask = {"015-diagnostics", "016-limit", "016-objects-inventory", "016-order", "016-ordered"}
        selected = [x for x in source("archive_runs") if x["source"] in mask]
        self.assertEqual(len(selected), 10)
        self.assertEqual([sum(int(x[k]) for x in selected) for k in ("tasks","ok","truncated","invalid")],
                         [1538, 1496, 27, 15])

    def test_snapshot_current(self):
        for name, data in self.out.items():
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256(normalized(name, (HERE / name).read_bytes())).hexdigest(),
                                 hashlib.sha256(normalized(name, data)).hexdigest())

    def test_sparse_tree_ids_and_sizes(self):
        items = tree(self.rev, sparse=True)
        self.assertEqual(len(items), len(self.d["files"]))
        for f in self.d["files"]:
            self.assertEqual((items[f["path"]]["bytes"], items[f["path"]]["git_blob"]),
                             (f["bytes"], f["git_blob"]))

    def test_no_orphan_docs(self):
        docs = [x["path"] for x in self.d["docs"]]
        self.assertCountEqual(docs, [p for p in self.paths if p.endswith(".md")])
        self.assertEqual({s["id"] for s in self.d["studies"]},
                         {k for q in self.d["questions"] for k in q["studies"]})
        self.assertTrue(set(f"{n:03}" for n in range(1, 17)) <= {e["series"] for e in self.d["studies"]})

    def test_fail_closed_for_new_or_lost_documents(self):
        files = {x["path"]: x.copy() for x in self.d["files"]}
        with self.assertRaisesRegex(ValueError, "review"):
            crosswalk(files | {"experiments/016/new-report.md": {}})
        del files["experiments/015/replication/INDEPENDENT.md"]
        with self.assertRaisesRegex(ValueError, "duplicate|unmatched"):
            crosswalk(files)
        with self.assertRaisesRegex(ValueError, "data"):
            crosswalk({p: {} for p in self.paths if not p.endswith("/conditions.tsv")})
        with self.assertRaises(ValueError):
            records([dict(id="dup"), dict(id="dup")])

    def test_markdown_links_and_anchors(self):
        # Generated documents link to the pinned tree or this catalog.
        for file, content in self.out.items():
            if not file.endswith(".md"):
                continue
            for url in re.findall(r"\]\(([^)\n]+)\)", content.decode()):
                if url.startswith("https://"):
                    continue
                path, _, frag = url.partition("#")
                absolute = (HERE / file).parent / unquote(path) if path else HERE / file
                path = absolute.resolve().relative_to(HERE.parent).as_posix()
                if not path.startswith("catalog/"):
                    self.assertIn(path, self.paths, file)
                    continue
                key = path.removeprefix("catalog/")
                self.assertTrue(key in self.out or (HERE / key).is_file(), f"{file} -> {url}")
                if frag and key.endswith(".md"):
                    self.assertIn(f'id="{frag}"', self.out[key].decode(), f"{file} -> {url}")

    def test_targets(self):
        import target_index
        items = self.d["targets"]
        self.assertEqual([r["id"] for r in items], list(target_index.SPECS))
        self.assertEqual(Counter(r["threshold"] for r in items), {"95%以上": 2,"90%以上": 3,"2%以下": 1,"設定なし": 4})
        sample = {e["id"]:e for e in self.d["examples"]}
        for r in items:
            ex = sample[r["sample"]]
            self.assertEqual((ex["unit"],ex["path"],ex["fields"],ex["n"]),
                             (r["unit"],r["sample_source"],r["sample_fields"],r["sample_rows"]))
            self.assertEqual(r["sample"],r["questions"].split()[0])
            self.assertIn(r["command"].encode(),self.out["targets.md"])
            self.assertIn(("](targets.md#"+r["id"]+")").encode(),self.out["questions.md"])
            self.assertIn(self.rev,r["definition_url"])
            self.assertIn(b'name',self.out['targets.tsv'].splitlines()[0])
        self.assertEqual(sum(r["plan_url"]=="-" for r in items),1)
        self.assertEqual(next(t["id"] for t in items if t["plan_url"]=="-"),"last")

    def test_target_sources_and_links(self):
        import target_index as idx
        routes = source("target_routes")
        blobs = {k:git("cat-file","blob",self.rev+":"+k) for k in (idx.PLAN,idx.SEARCH)}
        self.assertEqual(self.d["targets"],idx.collect(self.d,blobs,routes,"https://github.com/TakashiSasaki/SceneGraph"))
        for bad in (routes[:-1], routes + [routes[0]]):
            with self.assertRaises(ValueError):
                idx.collect(self.d,blobs,bad,"test")
        for change in ({"questions":"no-such-question"},{"goals":"E02 E02"},{"studies":"server-cost"},{"start":"  "}):
            with self.assertRaises(ValueError):
                idx.collect(self.d,blobs,[dict(routes[0],**change)]+routes[1:],"test")
        for key,old in ((idx.PLAN,"95%以上"),(idx.SEARCH,"枠IoU 0.5以上")):
            with self.assertRaises(ValueError):
                idx.check_source({**blobs,key:blobs[key].replace(old.encode(),b"???")})

    def test_basis(self):
        import basis
        rows=list(basis.rows(self.d))
        self.assertEqual(len(rows),len(self.d["questions"]))
        self.assertEqual({r["basis"]for r in rows},set(basis.SECTIONS))
        self.assertEqual([r["id"]for r in rows],[t["id"]for t in self.d["examples"]])
        self.assertEqual({r["material"]for r in rows},{"静止画","動画","横断"})
        for r in rows:
            self.assertIn(("](examples.md#"+r["id"]+")").encode(),self.out["basis.md"])
        lookup={r["id"]:r for r in rows}
        self.assertEqual(lookup["add"]["basis"],"指定した関係")
        self.assertEqual(lookup["single-history"]["basis"],"出力の挙動")
        self.assertEqual(lookup["rank-photo"]["basis"],"物品の枠と不在")
        self.assertEqual(lookup["grid"]["basis"],"計画と来歴")
        q=next(t for t in self.d["questions"]if t["id"]=="add")
        e=next(t for t in self.d["examples"]if t["id"]=="add")
        row=next(t for t in source("basis")if t["id"]=="add")
        for changes in ({"ref":"other"},{"material":"-"},{"comparison_unit":" "},{"basis":"-"}):
            with self.assertRaises(ValueError):
                basis.attach([q],[e],[dict(row,**changes)])
        for bad in ([],[row,row]):
            with self.assertRaises(ValueError):
                basis.attach([q],[e],bad)

    def test_report_tables(self):
        from report_tables import by_table, cells, collect, numbered_names
        reports = self.d["reports"]
        data = by_table(self.d["report_rows"])
        self.assertCountEqual(data.keys(), (r["id"] for r in reports))
        self.assertEqual(sum(len(v) for v in data.values()), len(self.d["report_rows"]))
        self.assertEqual(data["test-L13"][1][1:3], ["6→9", "14→14"])
        self.assertEqual(len(numbered_names(["Q", "両端", "G", "両端"])), 4)
        self.assertEqual(len(set(numbered_names(["Q", "両端", "G", "両端"]))), 4)
        self.assertEqual(cells("|a||b|"), ["a", "", "b"])
        for r in reports:
            self.assertEqual(len(data[r["id"]]), r["rows"])
            self.assertEqual(len(json.loads(r["fields"])), r["columns"])
            self.assertTrue(all(len(x) == r["columns"] for x in data[r["id"]]))
        doc = dict(study="x", path="a.md", role="主資料", title="report")
        with self.assertRaisesRegex(ValueError, "fields"):
            collect({"a.md": b"|x|y|\n|--|--|\n|1|\n"}, [doc], "v", "local")
        self.assertEqual(collect({"a.md": b"~~~\n|x|y|\n|--|--|\n|1|2|\n~~~"},
                                 [doc], "v", "local"), ([], []))

    def test_study_notes(self):
        notes = self.d["observations"]
        self.assertCountEqual((x["study"] for x in notes), (x["id"] for x in self.d["studies"]))
        for item in notes:
            key = item["study"]
            quote = self.d["excerpts"][key]
            self.assertIn(f'/{self.rev}/', item["url"])
            self.assertTrue(item["url"].endswith(f'#L{item["first"]}-L{item["last"]}'))
            self.assertEqual(hashlib.sha256(quote.encode("utf8")).hexdigest(), item["excerpt_sha256"])
            self.assertEqual(len(quote.split("\n")), item["last"] - item["first"] + 1)
        from evidence import observations
        item = notes[0]
        key = item["study"]
        lookup = {key: {"docs": [item["path"]], "series": "test", "name": "test", "kind": "test",
                        "questions": ["test"]}}
        blob = {item["path"]: ("\n" * (item["first"] - 1) + self.d["excerpts"][key]).encode()}
        with self.assertRaisesRegex(ValueError, "unmatched numbers"):
            observations(lookup, blob, self.rev, [dict(item, finding="invented 987654321")])
        with self.assertRaisesRegex(ValueError, "review observation"):
            observations(lookup, blob, self.rev, [dict(item, excerpt_sha256="0" * 64)])

    def test_image_reuse(self):
        groups = {r["cohort"]: r for r in self.d["cohorts"]}
        pairs = {(r["left"], r["right"]): r for r in self.d["overlap"]}
        self.assertEqual(len(pairs), len(groups) * (len(groups) - 1) // 2)
        self.assertEqual(sum(r["records"] for r in groups.values()), len(self.d["members"]))
        self.assertEqual(len({(x["cohort"], x["source"], x["row"]) for x in self.d["members"]}),
                         len(self.d["members"]))
        for x in self.d["members"]:
            self.assertTrue(x["source"] in self.paths or x["source"] in {
                "catalog/src/extra_views.tsv", "catalog/src/retakes.tsv", "catalog/src/video_frames.tsv"})
        for key in ("011", "012"):
            self.assertEqual(groups[key]["crops"], 225)
        self.assertEqual(pairs["011", "012"]["crops"], 225)
        self.assertEqual(pairs["011", "014"]["crops"], 162)
        self.assertEqual(pairs["003", "dev40"]["files"], 40)
        self.assertEqual(pairs["dev40", "test60"]["files"], 0)
        self.assertEqual(pairs["dev40", "test60"]["rgbs"], "-")
        self.assertEqual(pairs["tum", "tum-q03"]["files"], 0)
        self.assertEqual(pairs["tum", "tum-q03"]["rgbs"], 30)
        self.assertEqual(pairs["ego", "ego-q03"]["rgbs"], 60)
        self.assertEqual(pairs["render", "r22"]["files"], 6)
        self.assertEqual(pairs["render", "revisit"]["files"], 48)
        self.assertEqual(pairs["scene", "video"]["rgbs"], 11)
        self.assertEqual(pairs["scene", "video"]["files"], "-")
        self.assertEqual(pairs["nested", "unbox"]["rgbs"], 10)
        self.assertEqual(pairs["tum-all", "bridge"]["rgbs"], 1086)
        self.assertEqual(pairs["ego-all", "deadline"]["files"], 126)
        self.assertEqual(pairs["tum-all", "deadline"]["files"], 63)
        full = {(r["left"], r["right"]): r for r in self.d["sampling"] if r["dataset"] == "all"}
        self.assertEqual(len(full), 15)
        self.assertEqual(full["K1", "K1_equal"]["shared"], 200)
        self.assertEqual(full["K2", "K4"]["shared"], 2100)
        self.assertEqual(full["K0", "K1"]["union"], 2100)
        self.assertEqual(full["K2", "K3"]["n_right"], 16862)
        sources = ["public", "arm", "wisdom", "books", "rack", "render"]
        inputs = {key: {x["sha256"] for x in self.d["members"] if x["cohort"] == key}
                  for key in sources + ["panel"]}
        self.assertEqual(len(inputs["panel"].intersection(set.union(*(inputs[key] for key in sources)))), 24)

    def test_gallery_lineage(self):
        src = {p: git("cat-file", "blob", self.rev + ":" + p) for p in
               set(row[k] for row in self.d["answers"] for k in ("path", "graph_path"))}
        docs = {p: [json.loads(row) for row in gzip.decompress(data).splitlines()] for p, data in src.items()}
        self.assertEqual(Counter(row["family"] for row in self.d["answers"]),
                         dict(all=504, detector=144, transfer=432))
        selected = [a for a in self.d["answers"] if a["duplicate_of"] == "-"]
        self.assertEqual(len(selected), 936)
        self.assertEqual(len(set((a["condition"], a["question"]) for a in selected)), 936)
        for row in self.d["answers"]:
            raw = docs[row["path"]][row["line"] - 1]
            graph = docs[row["graph_path"]][row["graph_line"] - 1]
            self.assertEqual((raw["condition"], raw["status"], raw["id"]),
                             (graph["condition"], graph["outcome"], graph["id"]))
            self.assertIn(json.loads(row["answer"]), raw["answers"])
        for i, case in enumerate(self.d["cases"]):
            group = self.d["answers"][i*30:(i+1)*30]
            self.assertEqual({r["question"] for r in group}, {case["question"]})
            self.assertEqual({r["family"] for r in group}, set(SUBSETS))
            self.assertEqual(len(self.d["panel"]["graphs"][case["image"]]), 26)

    def test_quoted_still_effect(self):
        rows = self.source_table("experiments/015/replication/reports/test/conditions.tsv")
        vals = {r["condition"]: (int(r["count"]), int(r["both"]), int(r["hit"])) for r in rows
                if r["phase"] == "test" and r["view"] == "first" and r["scope"] == "all"}
        self.assertEqual(len(vals), 36)
        self.assertEqual([vals[k] for k in ("A-OQ-PQ", "A-OQD-PQ", "A-OG-PG", "A-OGD-PG")],
                         [(60, 52, 14), (60, 57, 14), (60, 48, 6), (60, 58, 7)])

    def test_quoted_grid_denominators(self):
        cells = self.source_table("experiments/016/scope_grid/registration/design.tsv")
        direct = self.source_table("reproduce/results/direct-edges.tsv")
        self.assertEqual(len(cells), 72)
        self.assertEqual(sum(int(x["frames"]) for x in cells), 432)
        self.assertEqual(sum(int(x["n"]) for x in direct), 4752)
        self.assertEqual(sum(int(x["hits"]) for x in direct), 0)
        self.assertEqual(sum(int(x["n"]) for x in direct if x["group"] == "item_inside"), 1440)

    def test_zip_and_local_records(self):
        packages = {p["package"] for p in self.d["packages"]}
        self.assertEqual(len(packages), len(source("archive_indices")))
        self.assertEqual({(x["source"],x["sha256"]) for x in source("archive_runs")},
                         {(p,r["sha256"]) for r in self.d["runs"] for p in r["summary_packages"].split() if p!="-"})
        self.assertEqual(sum(int(x["summaries"]) for x in source("archive_indices")), len(source("archive_runs")))
        self.assertFalse({r["source"] for r in self.d["runs"]} - packages - {"local", "no-summary"})
        with self.assertRaises(ValueError):
            record("experiments/016/runs/test/summary.json",
                   b'{"logical_tasks":2,"states":{"planned":2},"outcomes":{"ok":1},"utc":"0"}', "local")

    def test_identical_public_snapshots(self):
        from ledgers import merge_copies
        entries = list(filter(lambda r:r["path"].endswith("/household-repeat-v1/summary.json"),
                              self.d["runs"]))
        row, = entries
        self.assertEqual(row["versions"],1)
        self.assertEqual(row["summary_packages"].split(),
                         ["016-snapshot-household-repeat-v1","016-observations"])
        self.assertEqual(row["archive"],"016-snapshot-household-repeat-v1")
        assets = {"za":{"bytes":70},"zb":{"bytes":100}}
        a = dict(path="a/test/summary.json",study="original",source="za",sha256="a"*64,open="0")
        b = dict(a,path="b/test/summary.json",study="other",source="zb")
        cfg = [dict(root=p+"/test",sha256="b"*64) for p in ("a","b")]
        merged, = merge_copies([b,a],cfg,[],assets)
        self.assertEqual(merged["linked_studies"],"original other")
        with self.assertRaisesRegex(ValueError,"conflicting duplicate"):
            list(merge_copies([a,dict(b,open="1")],cfg,[],assets))
        self.assertEqual(len(list(merge_copies([a,dict(b,sha256="c"*64)],cfg,[],assets))),2)
        cfg[1]["sha256"]="d"*64
        self.assertEqual(len(list(merge_copies([a,b],cfg,[],assets))),2)

    def test_pilot_questions(self):
        from query import example_data
        def data(key,n):
            rows,fields=example_data(key)
            self.assertEqual(len(rows),n)
            self.assertEqual(len(set(fields)),len(fields))
            return rows
        diagrams=data("diagram-items",16)
        self.assertEqual(sum(int(r["raw_pair"]) for r in diagrams if r["raw_pair"]!="-"),63)
        self.assertEqual(sum(int(r["raw_reverse"]) for r in diagrams if r["raw_reverse"]!="-"),35)
        arrows=data("diagram-arrow",3)
        self.assertTrue(all(r["raw_reverse"]=="1"for r in arrows))
        self.assertIn("白いアダプター",{r["name"]for r in arrows})
        routes=data("ego-route",12)
        self.assertEqual(max(int(r["depth"]) for r in routes),11)
        ranks=data("ego-rank",16)
        self.assertEqual(sum(int(r["lexical_return"]) for r in ranks),103)
        self.assertEqual(sum(int(r["returned"]) for r in ranks),620)
        count=data("anchor-count",16)
        baseline,=[r for r in count if r["condition"]=="R2-D"]
        self.assertEqual((baseline["left"],baseline["right"],int(baseline["right_only"])),("only8","first8",5))
        self.assertIn("reproduce/inventory/diagrams/view.html",self.paths)

    def test_positive_query_ties(self):
        from query import example_data
        for key,count in (("direct-photo",16),("fixed-words",13),("rank-photo",11),("tie-order",6)):
            rows,fields=example_data(key)
            self.assertEqual(len(rows),count)
            self.assertEqual(len(set(fields)),len(fields))
        changes=example_data("tie-order")[0]
        self.assertTrue(all(int(r["left_top_in_right"])<=int(r["right_first_tie"]) for r in changes))
        book,=[r for r in changes if r["photo"]=="caa59ce4f210e906"]
        self.assertEqual((book["right_hit"],book["right_numeric_hit"],book["right_confidence_hit"]),
                         ("26","1","9"))
        direct=example_data("direct-photo")[0]
        for field,n in (("existing",252),("additional",132),("exported",384)):
            self.assertEqual(sum(int(x[field])for x in direct),n)
        self.assertIn("reproduce/inventory/public-stills/view.html",self.paths)

    def test_tum_search(self):
        d=self.d
        q={x["id"]:x for x in d["questions"]}
        for key,count in (("tum",8),("alias-box",6)):
            self.assertIn("tum-search",q[key]["studies"])
            example,=[r for r in d["examples"] if r["id"]==key]
            self.assertEqual(int(example["n"]),count)
        rows={r["name"]:r for r in d["journals"] if r["selected"]}
        self.assertEqual(rows["tum-staged-Q-v2"]["finished"],829)
        self.assertEqual(rows["tum-staged-G-v2"]["finished"],1259)
        search=rows["tum-staged-g-v2-search"]
        self.assertEqual((search["summary_open"],search["open"],search["ends"]),(9,0,166))
        events,=[r for r in d["runs"] if r["path"].endswith("/tum-staged-q-v2-search/summary.json")]
        self.assertEqual((events["record_type"],int(events["extra_n"])),("events",11))
        self.assertIn("reproduce/inventory/tum-stages/view.html",self.paths)

    def test_journal_tail_and_time(self):
        rows = self.d["journals"]
        self.assertEqual(len(rows),len(source("archive_runs")))
        self.assertEqual(sum(t["primary"] for t in rows),sum(r["record_type"]=="summary" and
                         r["archive"]!="-" for r in self.d["runs"]))
        latest = [a for a in rows if a["selected"]]
        self.assertEqual(len(latest),len({t["registration_sha256"] for t in rows}))
        tum = next(r for r in rows if r["path"].endswith("/k2_rank/.local/runs/tum-v1/summary.json"))
        self.assertEqual((tum["summary_open"],tum["open"],tum["later_events"],tum["extra_ends"]),(12,0,24,12))
        self.assertEqual((tum["summary_finished"],tum["finished"]),(40,52))
        old = next(r for r in rows if r["source"]=="016-replications" and r["name"]=="bin-wisdom-transfer-v1")
        self.assertEqual((old["extra_attempts"],old["extra_ends"],old["unclosed"]),(2,1,1))
        times = [a for a in self.d["timings"] if a["selected"]]
        for k in ("tasks","starts","ends","open","ok","unclosed"):
            self.assertEqual(sum(r[k] for r in latest),sum(a[k] for a in times))
        self.assertTrue(any(r["measured"]<r["ends"] for r in self.d["timings"]))
        self.assertIn("未計測",self.out["journals.md"].decode())

    def test_contents_units(self):
        from inventory_index import rollup
        inspections=self.d["inventory_answers"]
        rows=self.d["inventory_items"]
        self.assertEqual((len(inspections),len(rows)),(260,2704))
        self.assertEqual(len({(x["question"],x["member"])for x in rows}),104)
        self.assertEqual(len({(x["question"],x["member"],x["condition"])for x in rows}),2704)
        total,=rollup(inspections,())
        self.assertEqual([total[k]for k in ("graph_fail","anchor_miss","answered","empty")],[131,46,83,49])
        self.assertEqual([total[k]for k in ("expected","both","linked","reverse_only","other_parent","unlinked")],
                         [2704,354,8,134,42,170])
        self.assertEqual(total["correct_set"],0)
        for v in inspections:
            if v["pred_anchor"]=="-":
                self.assertEqual((v["reported"],v["f1"],v["absolute_error"]),("-","-","-"))
            else:
                self.assertAlmostEqual(float(v["f1"]),2*v["linked"]/(v["expected"]+v["reported"]),places=5)
        self.assertEqual(sum(v["reason"]=="no_claim" for v in self.d["opaque"]),2)
        self.assertEqual(len(self.d["opaque"]),52)

    def test_inventory_examples(self):
        examples=self.d["panel"]["inventory"]
        anchor=examples["p05-list"]["by"]["R3-Q"]
        self.assertEqual(len(examples["p05-list"]["ref"]),12)
        self.assertEqual(Counter(r["reason"]for r in anchor["items"]),{"reverse_only":10,"other_parent":2})
        self.assertEqual((anchor["row"]["both"],anchor["row"]["reported"],anchor["row"]["linked"]),(12,1,0))
        self.assertEqual(examples["p18-list"]["by"]["R2-geo"]["row"]["linked"],3)
        self.assertEqual(examples["p16-opaque"]["by"]["R2-geo-low"]["row"]["reason"],"no_claim")
        self.assertEqual(sum(int(r["inside"])for r in self.d["opaque"] if r["inside"]!="-"),0)
        self.assertEqual(set(r["family"]for r in self.d["inventory_answers"]),{"all","transfer"})

    def test_inventory_missing_and_reversed(self):
        from inventory_index import cause, correspondence, iou
        self.assertEqual(cause(False,None,None,[],[],[]),"no_graph")
        self.assertEqual(cause(True,"a","b",[],["inside"],["x"]),"reverse_only")
        self.assertEqual(cause(True,"a","b",["inside"],["inside"],[]),"linked")
        self.assertEqual(cause(True,"a",None,[],[],[]),"member_missing")
        self.assertEqual(cause(True,None,"m",[],[],[]),"anchor_missing")
        self.assertEqual(iou([0,0,1,1],[0,0,1,.5]),.5)
        row=dict(id="obj",bbox=[0,0,1,1],iou=1,matched="n1")
        ref={"nodes":{"obj":row}}
        with self.assertRaises(ValueError):
            correspondence(dict(objects=[row],status="ok",threshold=.5),
                           dict(nodes={"n1":["name",[0,0,.5,.5]]},edges=[]),ref)

    def test_server_windows_and_overlap(self):
        import server_index as s
        rows = self.d["servers"]
        snap = s.baseline(self.d)
        self.assertEqual(len({r["server"]for r in rows}),len(rows))
        self.assertEqual(sum(r["copies"]for r in rows),len(source("server_windows")))
        self.assertEqual(sum(r["sessions"]for r in snap["duration.tsv"]),268)
        self.assertEqual(sum(r["sampled"]for r in snap["duration.tsv"]),207)
        self.assertEqual(snap["total.tsv"][0]["samples"],176962)
        self.assertEqual(snap["total.tsv"][0]["mean_gpu"],"87.174")
        self.assertEqual(snap["total.tsv"][0]["startup_pct"],"0.1552")
        self.assertEqual(sum(r["samples"]for r in self.d["server_parts"]),
                         sum(int(r["kept"])for r in source("server_monitors")))
        self.assertEqual(sum(r["samples"]for r in rows if r["device"]=="GPU"),
                         next(x["samples"] for x in self.d["server_parts"] if x["part"]=="serving"))
        self.assertTrue(all(r["mean_gpu"]=="-" and r["zero_gpu"]=="-"for r in rows if not r["samples"]))
        self.assertIn("未測定",self.out["servers.md"].decode())

    def test_server_gaps_and_cutoffs(self):
        import server_index as s
        live = [r for r in self.d["servers"] if r["device"]=="GPU"]
        gaps = self.d["server_gaps"]
        self.assertEqual([(a["server"],b["server"])for a,b in zip(live,live[1:])],
                         [(r["before"],r["after"])for r in gaps])
        self.assertTrue(all(r["gap_us"]>=0 for r in gaps))
        self.assertEqual(sum(r["samples"]for r in gaps),
                         next(x["samples"] for x in self.d["server_parts"] if x["part"]=="between"))
        self.assertEqual(len(gaps),sum(r["pairs"]for r in self.d["server_transitions"]))
        for v,key in [(59999999,0),(60000000,1),(600000000,2),(3600000000,3)]:
            self.assertEqual(s.band(dict(ready_us=10,service_us=v-10)),s.BANDS[key])
        self.assertEqual(s.ratio(0,0),"-")

    def test_gpu_capture_boundaries(self):
        from server_capture import stamp, sample_rows, samples
        at = lambda n:f"2026-12-27T00:00:{n:02d}+00:00"
        def line(n,gpu):
            return (json.dumps(dict(run_id="cam",utc=at(n),fields=["MiB","percent","C"],
                                    values=f"321, {gpu}, 48",stage="verifyQ"))+"\n").encode()
        seq=sample_rows(line(1,66)+line(2,0)+line(7,92)+line(10,88),"cam")
        part=samples(seq,stamp(at(2)),stamp(at(7)))
        self.assertEqual((part["samples"],part["zero_gpu"],part["high_gpu"]),(2,1,1))
        self.assertEqual(part["max_gap_us"],5000000)
        self.assertEqual(samples(seq,stamp(at(3)),stamp(at(5)))["zero_gpu"],"-")
        for value in (line(1,101),line(3,9)[:-1],line(2,0)+line(1,4)):
            with self.assertRaises(ValueError):
                sample_rows(value,"cam")

    def test_server_drift_rejected(self):
        import server_index as s
        cases = (("server_segments","samples","1111111"),("server_windows","ready_us","0"),
                 ("server_monitors","kept","1111111"))
        for table,key,wrong in cases:
            def corrupted(name):
                raw=source(name)
                if name==table:
                    raw[0][key]=wrong
                return raw
            with self.subTest(table=table),self.assertRaises(ValueError):
                s.collect(corrupted,{r["package"]for r in source("archive_indices")},self.d["journals"])

    def test_journal_checks(self):
        from journal_check import analyze, timing
        s = dict(run_id="test",events=1,logical_tasks=1,states={"pending":1},
                 outcomes={"pending":1},attempts=0,attempt_ends=0)
        task = dict(task_id="k",stage="abc",event_seq=1,state="pending",utc="a")
        done = dict(task,event_seq=2,state="finished",outcome="ok",selected_attempt_id="p")
        events = [dict(task_id="k",attempt_id="p",event="start"),
                  dict(task_id="k",attempt_id="p",event="end",duration_s=1.5,outcome="ok")]
        tail, parts = analyze(s,[task,done],events)
        self.assertEqual((tail["later_tasks"],tail["extra_attempts"],tail["open"]),(1,1,0))
        self.assertEqual(parts[0]["total_us"],1500000)
        self.assertEqual(timing([("ok",None)])["total_us"],"-")
        self.assertEqual(timing([("ok",v) for v in range(1,21)])["p95_us"],19)
        with self.assertRaisesRegex(ValueError,"orphan"):
            analyze(s,[task,done],events[1:])
        with self.assertRaisesRegex(ValueError,"event gap"):
            analyze(s,[task,dict(done,event_seq=3)],events)
        with self.assertRaisesRegex(ValueError,"wrong selected"):
            analyze(s,[task,dict(done,selected_attempt_id="x")],events)
        with self.assertRaisesRegex(ValueError,"state mismatch"):
            analyze(dict(s, states={"changed":1}),[task,done],events)

    def test_snapshot_versions(self):
        from ledgers import journal
        runs = self.d["runs"]
        latest = [r for r in runs if r["latest"]]
        self.assertEqual(len(latest),len({r["registration_sha256"] for r in runs}))
        self.assertEqual(len(latest),len(list(csv.DictReader(
            io.StringIO(self.out["latest-runs.tsv"].decode("utf8")), delimiter="\t"))))
        for r in latest:
            group = [x for x in runs if x["registration_sha256"] == r["registration_sha256"]]
            self.assertEqual(r["version"],len(group))
            self.assertEqual(r["utc"],max(x["utc"] for x in group))
            self.assertEqual(sorted(x["version"] for x in group),list(range(1,len(group)+1)))
        same_name = [x for x in runs if x["path"].endswith("/inference/summary.json")]
        self.assertGreater(len({x["registration_sha256"] for x in same_name}),1)
        current, = [x for x in latest if x["path"].endswith("/household-common-v1/summary.json")]
        self.assertEqual((current["archive"],current["open"]),("016-snapshot-household-common-v1","0"))
        alt, = [x for x in latest if x["path"].endswith("/public-rank-v1/summary.json")]
        self.assertEqual((alt["source"],alt["archive"],alt["record_type"]),
                         ("no-summary","016-observations","events"))
        extra, = [x for x in self.d["extra_records"] if x["path"]==alt["evidence_path"]]
        self.assertEqual([extra[k] for k in ("tasks","ok","failed","open")],["82","7","1","74"])
        self.assertEqual(alt["evidence_sha256"],extra["sha256"])
        with self.assertRaisesRegex(ValueError,"event gap"):
            journal(b'{"event_seq":2}',b"")
        with self.assertRaisesRegex(ValueError,"inconsistent attempts"):
            journal(b'{"event_seq":1,"task_id":"a","state":"planned"}',
                    b'{"event":"end","attempt_id":"x"}')

    def test_first_comparisons(self):
        import examples
        from query import example_data, report_data
        rules = source("examples")
        self.assertEqual([x["id"] for x in self.d["questions"]], [x["id"] for x in rules])
        with self.assertRaises(ValueError):
            examples.collect(self.d, {}, rules[:-1])
        with self.assertRaisesRegex(ValueError, "Unknown question"):
            example_data("missing")
        for item in self.d["examples"]:
            key = item["id"]
            with self.subTest(key):
                rows, fields = example_data(key)
                self.assertEqual(len(rows), int(item["n"]))
                self.assertEqual(fields, json.loads(item["fields"]))
                if item["type"] == "report":
                    self.assertEqual((rows,fields), report_data(item["ref"]))
                if item["type"] == "table":
                    ref = self.source_table(item["ref"])
                    raw = Counter(tuple(r[k] for k in fields) for r in ref)
                    self.assertFalse(Counter(tuple(r[k] for k in fields) for r in rows) - raw)
                if item["type"] == "panel":
                    self.assertEqual(len(rows), 78)
                    self.assertEqual(set(Counter(r["question"] for r in rows).values()), {26})
                    answers = {(r["question"],r["condition"]):r for r in self.d["answers"]
                               if r["duplicate_of"]=="-"}
                    for r in rows:
                        a = answers[r["question"],r["condition"]]
                        self.assertEqual((r["source"],r["line"]),(a["path"],str(a["line"])))
                        self.assertEqual(r["status"],a["answer_status"])
                        self.assertNotEqual(r["family"],"detector")
                        for field in ("found","found3","first","guide","full","wrong_chain","misdirected"):
                            self.assertIs(json.loads(r[field]), json.loads(a["answer"])[field])

    def test_example_denominators(self):
        from query import example_data
        for key, name in [("qwen","Q"), ("gemma","G")]:
            rows, _ = example_data(key)
            self.assertEqual({(r["models"],r["count"]) for r in rows}, {(name,"60")})
            self.assertEqual([r["method"] for r in rows],[f"S{i}" for i in range(1,8)])
        variants = example_data("add")[0]
        self.assertEqual(Counter(r["labels"] for r in variants),{"primary_replace":2,"primary_add|add_D":2})
        for row in variants:
            self.assertEqual(int(row["after"])-int(row["before"]),int(row["gain"])-int(row["loss"]))
        self.assertEqual(sum(int(x["frames"]) for x in example_data("grid")[0]),432)
        reuse = {(x["left"],x["right"]): x for x in example_data("reuse")[0]}
        self.assertEqual(reuse["011","012"]["crops"],"225")
        self.assertEqual(reuse["tum-q03","tum-all"]["rgbs"],"181")
        self.assertEqual([r["series"] for r in example_data("history")[0]],[f"{n:03}" for n in range(1,17)])

    def test_initial_outputs(self):
        import early_capture as capture
        data = self.d["early"]
        self.assertEqual((len(data), len({r["image_sha256"] for r in data})), (14281, 74))
        self.assertEqual(len(list(capture.text_rows(gzip.decompress(capture.ORIGINAL.read_bytes())))), 23655)
        self.assertEqual(Counter(r["batch_id"] for r in data),
                         {r["id"]:r["records"] for r in self.d["series_batches"]})
        self.assertEqual(len(self.d["series_batches"]), 142)
        primary = {r["image_id"]:r["image_sha256"] for r in data if r["series"]=="001"}
        self.assertEqual((len(primary), len(set(primary.values()))), (36,34))
        self.assertEqual(len({primary["synthetic_"+k] for k in ("01","03","07")}), 1)
        self.assertEqual(Counter((r["purpose"],r["line_endings"]) for r in data if r["parent_record"]!="-"),
                         {("main","crlf"):4530,("smoke","crlf"):16})
        self.assertEqual(len(self.d["descriptions"]), 684)
        parents = [r["parent_record"] for r in self.d["missing_sources"]]
        self.assertEqual((len(parents), len(set(parents))), (38,19))
        self.assertTrue(all(n == 2 for n in Counter(parents).values()))
        self.assertEqual({r["status"] for r in data if r["path"] in set(parents)}, {"incomplete"})
        self.assertEqual(capture.sha_mode(b"a\nb",capture.sha(b"a\r\nb")), "crlf")
        self.assertEqual(capture.sha_mode(b"a\r\nb",capture.sha(b"a\nb")), "lf")
        with self.assertRaises(ValueError):
            capture.sha_mode(b"a\nb",capture.sha(b"a\r\nc"))

    def test_same_image_comparisons(self):
        from early_benchmark import compare
        z = self.d
        images = {r["image_id"]:r for r in z["scored_images"]}
        self.assertEqual(Counter(r["cohort"] for r in images.values()), {"dev40":40,"test":60})
        self.assertTrue(all(r["target_source"] in self.paths for r in images.values()))
        self.assertEqual((len(z["scores"]),len(z["score_methods"]),len(z["pair_counts"])),(5684,188,2656))
        self.assertEqual(len(z["comparisons"]),13)
        for a in z["comparisons"]:
            result = list(compare(z["scores"],images,a["series"],a["phase"],a["left"],a["right"]))
            self.assertEqual(len(result), a["images"])
            self.assertIn(a["source"],self.paths)
        ix = {(r["series"], r["phase"], r["method"]):r for r in z["score_methods"]}
        for r in z["pair_counts"]:
            for side in ("left","right"):
                method = ix[(r["series"],r["phase"],r[side])]
                self.assertEqual(r["both"]+r[side+"_only"], method[r["metric"]])
            self.assertEqual(r["images"], sum(r[k] for k in ("left_only","right_only","both","neither")))
        def paired(*args):
            return Counter(r["result"] for r in compare(z["scores"],images,*args))
        self.assertEqual(paired("014","dev40","choice_gemma","choice_qwen"), dict(both=19,left_only=4,neither=17))
        self.assertEqual(paired("014","dev40","direct_gemma","direct_qwen"), dict(both=9,right_only=10,neither=21))
        self.assertEqual(paired("013","dev40","gemma","qwen"), dict(both=19,left_only=1,right_only=15,neither=5))
        self.assertEqual(paired("015","test","A-OQ-PQ","A-OQD-PQ"), dict(both=14,neither=46))
        self.assertEqual(paired("015","dev40","A-OQ-PQ","A-OQD-PQ"), dict(both=6,right_only=3,neither=31))
        self.assertEqual(sum(paired("015","test","A-OQ-PQ","A-OQD-PQ","reverse").values()), 60)
        for bad in (("014","dev40","choice_qwen","choice_qwen"),
                    ("014","dev40","choice_qwen","unknown"), ("013","dev40","gemma","qwen","hit"),
                    ("014","dev40","choice_qwen","choice_gemma","reverse"),
                    ("015","any","A-OQ-PQ","A-OQD-PQ")):
            with self.assertRaises(ValueError):
                paired(*bad)

    def test_public_record_sets(self):
        import record_index as ix
        from record_proof import PAYLOAD
        z = self.d
        self.assertEqual(len(z["output_sets"]),len({r["id"] for r in z["output_sets"]}))
        self.assertTrue(all(r["study"] in {s["id"] for s in z["studies"]} for r in z["output_sets"]))
        zip_versions = json.loads(gzip.decompress(PAYLOAD.read_bytes()))
        files = z["record_files"]
        self.assertEqual(len(files),sum(len(x["inputs"]) for x in zip_versions))
        self.assertEqual(len(z["output_sets"]),sum(x["last_public"] for x in z["record_versions"]))
        images = z["record_images"]
        unique = {(r["run"],r["method"],r["image_id"]) for r in images}
        self.assertEqual(len(unique),len(images))
        self.assertEqual(len({x["attempt"] for x in images if x["attempt"]!="-"}),
                         sum(x["attempt"]!="-" for x in images))
        totals = ix.population(images)
        for k,n in totals.items():
            self.assertEqual(n,sum(r[k] for r in z["record_methods"]))
            self.assertEqual(n,sum(r[k] for r in z["output_sets"] if r["kind"]=="image"))
        self.assertEqual(totals["ok"],sum(totals[k] for k in ix.FORMS))
        self.assertEqual(totals["planned"],totals["exported"]+totals["pending"])
        self.assertEqual({r["status"] for r in images if r["attempt"]=="-"},{"pending","upstream_failed"})
        for r in z["record_queries"]:
            self.assertEqual(r["status"]=="pending",r["line"]=="-")
        self.assertEqual([r["event"] for r in z["record_tails"] if r["run"]=="bin-wisdom-transfer-v1"],
                         [399,400,401])

    def test_matching_public_images(self):
        from record_index import paired
        rows = self.d["record_images"]
        def counts(*args):
            return Counter(r["result"] for r in paired(rows,*args))
        self.assertEqual(counts("storage-v1","R1-Q","R3-Q"),
                         dict(left_only=1,right_only=43,both=2,neither=8))
        self.assertEqual(counts("storage-v1","R1-G","R3-G","edges"),
                         dict(right_only=40,both=8,neither=6))
        self.assertEqual(counts("book-common-v1","R1-Q","R1-G"),dict(right_only=8))
        self.assertEqual(counts("book-common-v1","R1-Q","R1-G","ok"),dict(both=8))
        self.assertEqual(counts("synthetic-all-v1","R2-D","R2-low"),dict(both=244,right_only=44))
        self.assertEqual(counts("render-stage-G-v1","R1-G-staged-global","R1-G-staged-local"),
                         dict(pending=6))
        self.assertEqual(counts("render-stage-G-v1","R1-G-staged-global","R1-G-staged-local","exported"),
                         dict(neither=6))
        for args in (("synthetic-all-v1","R2-D","R2-D"), ("not-a-run","R0-Q","R0-G"),
                     ("book-common-v1","R1-Q","absent"), ("book-common-v1","R1-Q","R1-G","unknown")):
            with self.assertRaises(ValueError):
                counts(*args)
        example = [dict(r) for r in rows if r["run"]=="book-common-v1" and r["method"] in ("R1-Q","R1-G")]
        example[0].update(image_sha256="different")
        with self.assertRaisesRegex(ValueError,"changed input"):
            list(paired(example,"book-common-v1","R1-Q","R1-G"))

    def test_record_joins_reject_drift(self):
        from record_proof import raw_link, compact, sha
        from record_index import form
        aid = "a"*32
        path = "raw/aa/"+aid+"/output.json"
        event = dict(selected_attempt_id=aid,response_artifact_id=sha(compact([aid,path])),
                     outcome="ok",state="finished")
        row = dict(outcome="ok",source_ref=path)
        self.assertEqual(raw_link(event,row),path)
        with self.assertRaises(ValueError):
            raw_link(event,dict(row,source_ref="wrong"))
        with self.assertRaises(ValueError):
            raw_link(event,dict(row,outcome="invalid"))
        with self.assertRaises(ValueError):
            raw_link(dict(state="upstream_failed"),dict(row,outcome="upstream_failed"))
        with self.assertRaises(ValueError):
            form("invalid",1,0,0,"-")
        with self.assertRaises(ValueError):
            form("ok",0,1,0,"-")
        self.assertEqual(form("ok",0,0,0,0),"count_only")

    def test_cli(self):
        def cli(*args):
            stream = io.StringIO()
            with redirect_stdout(stream):
                query(args)
            return stream.getvalue()
        for command in ((HERE / "METHOD.md").read_text(encoding="utf8").splitlines() +
                            self.out["conditions.md"].decode().splitlines() +
                            self.out["images.md"].decode().splitlines() +
                            self.out["journals.md"].decode().splitlines() +
                            self.out["queue.md"].decode().splitlines() +
                            self.out["records.md"].decode().splitlines()):
            if command.startswith("python -X utf8 catalog/query.py "):
                with self.subTest(command=command):
                    self.assertGreater(len(cli(*shlex.split(command)[4:]).splitlines()), 1)
        self.assertIn("A-OGD-PG", cli("--table", "experiments/015/replication/reports/test/conditions.tsv",
                                      "--where", "view=first", "--where", "scope=all"))
        self.assertIn("INDEPENDENT.md", cli("--guide", "add"))
        self.assertIn("14→14", cli("--report", "test-L13", "--where", "比較=QにDを追加"))
        self.assertIn("正方向／逆方向 [2]", cli("--report", "transfer-L9"))
        with self.assertRaisesRegex(ValueError, "Unknown report"):
            cli("--report", "not-a-report")
        self.assertIn("実験", cli("questions", "--search", "実験"))
        rows = cli("answers", "--where", "question=p24-where", "--columns", "condition,answer")
        self.assertEqual(len(list(csv.DictReader(io.StringIO(rows), delimiter="\t"))), 26)
        with self.assertRaises(ValueError):
            cli("studies", "--where", "typo=1")
        with self.assertRaises(ValueError):
            cli("--table", "../README.md")


if __name__ == "__main__":
    unittest.main()

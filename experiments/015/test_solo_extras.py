"""CPU-only checks for all X01-X12 branches. No server is started."""
import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from catalog import EXTRAS
import sg_log as log
import solo_extras as x
import vision


def example():
    path = Path("experiments/001/images/synthetic/synthetic_11.png")
    return dict(id="cpu", sha256=log.sha(log.ROOT / path), path=path.as_posix())


def nodes():
    return [dict(id="n1", label="person", bbox=[.1,.1,.45,.8]),
            dict(id="n2", label="hat", bbox=[.2,.2,.4,.3])]


def seed(j):
    def add(tid, answer, parents=()):
        j.plan(tid, "fake", "seed", "cpu", parents=parents)
        j.execute(tid, {"key":tid}, lambda folder: answer)
    for m in "QG":
        parent = f"{m}/objects/cpu"
        desc = f"{m}/description/cpu"
        add(parent, dict(nodes=nodes()))
        add(desc, dict(text="Person wearing a hat."))
        add(f"{m}/joint/cpu", dict(nodes=nodes(), text="test", data={"edges":[]}))
        graph = x._graph(x._tag(nodes(), "O"+m))
        add(f"graph/A-O{m}-F{m}/cpu", graph, [parent])
        add(f"graph/C-T{m}/cpu", graph, [desc,parent])


class Simulated:
    calls = []

    def __init__(self, m, folder):
        self.m = m

    def running(self):
        return contextlib.nullcontext(self)

    def call(self, folder, spec, raw, stage):
        self.calls.append((self.m,stage,spec))
        if self.m != spec["model"] or spec["image_sha256"] != (log.digest(raw) if raw else None):
            raise ValueError("Bad input / provenance")
        if stage == "description":
            return {"text":"A person wearing a hat."}
        if stage == "objects":
            return {"nodes":nodes()}
        if stage == "joint":
            return {"nodes":nodes(),"data":{"edges":[x._list_to_edge("n1","wearing","n2")]},
                    "text":"test"}
        if stage == "plain":
            return {"text":"not valid JSON"}
        if stage == "triples":
            return {"data":{"triples":[]}}
        if stage == "choice":
            options = spec["schema"]["properties"]["answer"]["enum"]
            return {"data":{"answer": "forward" if "forward" in options else "no"}}
        if stage == "text":
            return {"data":{"edges":[dict(subject_id="A",predicate="wearing",object_id="B",
                                          quote="wearing a hat")]}}
        if stage in ("P","F","pair"):
            return {"data":{"edges":[]}}
        raise ValueError(stage)


def mock_dual(server, folder, spec, raw, other):
    if spec["second_sha256"] != log.digest(other):
        raise ValueError("Wrong second image")
    return server.call(folder, spec, raw, "pair")


class TestSolo(unittest.TestCase):
    def test_counterfactual_stays_aligned(self):
        raw=(log.ROOT / example()["path"]).read_bytes()
        pair=x._tag(nodes(),"OQ")
        cases = {variant:(spec,image,meta) for _,variant,_,spec,image,meta
                 in x._pair_cases("Q","cpu",raw,pair)}
        ref, data, mapping = cases["list"]
        self.assertEqual(ref,cases["pad5"][0])
        self.assertEqual(data,cases["numeric"][1])
        self.assertNotEqual(data,cases["marks"][1])
        self.assertEqual(cases["marks"][1],cases["both"][1])
        self.assertEqual(ref["schema"],cases["swap-id"][0]["schema"])
        self.assertEqual(ref["schema"],cases["reverse-input"][0]["schema"])
        self.assertEqual(mapping["display"]["B"],cases["swap-id"][2]["display"]["A"])
        self.assertEqual(mapping,cases["reverse-input"][2])
        self.assertEqual(cases["text-only"][1],None)
        self.assertEqual(ref["prompt"],cases["text-only"][0]["prompt"])
        self.assertIn("evidence",cases["evidence"][0]["schema"]["properties"]["edges"]["items"]["required"])
        self.assertNotIn("evidence",ref["schema"]["properties"]["edges"]["items"]["required"])

    def test_foreign_cache_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            j = log.Journal(Path(tmp), "test")
            for tid in ("G/objects/cpu", "Q/objects/cpu"):
                j.plan(tid, "objects", "objects", "cpu")
                j.execute(tid, {"same":"request"}, lambda folder: {"nodes":[]})
            self.assertEqual(j.tasks["Q/objects/cpu"]["state"], "reused")
            with self.assertRaises(ValueError):
                x.Trial(j, example(), "Q", None)

    def test_repeat_alignment_and_distinct_votes(self):
        first = x._tag(nodes(), "JQ")
        second = [dict(first[0],uid="JQ/n2"),dict(first[1],uid="JQ/n1")]
        edge = x._list_to_edge(first[0]["uid"], "wearing", first[1]["uid"])
        reverse = x._list_to_edge(second[0]["uid"], "wearing", second[1]["uid"])
        result = x.majority([x._graph([],failed=["t0"]), x._graph(first,[edge]),
                             x._graph(second,[reverse])])
        self.assertEqual(result["counts"]["e"], 1)
        self.assertEqual(result["votes"][0]["count"],2)
        self.assertEqual(result["failed"], ["t0"])

    def test_model_only_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(vision, "Server", Simulated), \
                patch.object(x, "_dual", mock_dual), contextlib.redirect_stdout(io.StringIO()):
            path=Path(tmp)/"trial"
            j = log.Journal(path,"test")
            seed(j)
            def perform(journal):
                for m in "QG":
                    x.infer(journal, [example()], m)
                x.assemble(journal,[example()])
            perform(j)
            self.assertEqual(j.snapshot()["outcomes"].get("invalid"), 2)
            self.assertIsNone(j.snapshot()["outcomes"].get("failed"))
            self.assertIsNone(j.snapshot()["first_open"])
            for m in "QG":
                for group,tags in EXTRAS.items():
                    if not group.startswith("X"):
                        continue
                    for tag in tags.split():
                        tid = f"graph/{group}-{m}-{tag}/cpu"
                        result = j.result(tid)
                        self.assertEqual(result["source_model"], m)
                        self.assertTrue(all(n["origin"] in ("O"+m, "J"+m, f"{group}-{m}-{tag}")
                                            for n in result["nodes"]))
                self.assertEqual(j.result(f"graph/X06-{m}-direction4/cpu")["counts"]["e"],4)
                self.assertEqual(j.result(f"graph/X07-{m}-reverse-options/cpu")["binary8"]["counts"]["e"],0)
                self.assertEqual(j.result(f"graph/X09-{m}-pair/cpu")["edges"][0]["quote"],"wearing a hat")
                self.assertEqual(j.result(f"graph/X01-{m}-plain/cpu")["counts"]["missing"],1)
                self.assertEqual(j.result(f"consensus/X12-{m}-S1-fixed/cpu")["counts"]["e"],1)
                repeated = [t for k,t in j.tasks.items() if k.startswith(f"solo/{m}/cpu/X12/")]
                self.assertEqual(len(repeated), 12)
                self.assertTrue(all(t["state"]=="finished" and not t["cacheable"] for t in repeated))
            state = j.seq, len(Simulated.calls)
            j = log.Journal(path,"test")
            perform(j)
            self.assertEqual((j.seq,len(Simulated.calls)),state)


if __name__ == "__main__":
    unittest.main()

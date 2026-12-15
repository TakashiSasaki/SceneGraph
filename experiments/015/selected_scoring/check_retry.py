"""Fault injection into a temporary mock parent. No real server or independent input."""
from test_scope import fixtures as f, score, HERE
from unittest.mock import patch
import json
import shutil
import unittest


def development_copy(case):
    """Exercise the unchanged development scorer on a separate copy of the CPU fixture."""
    src = case.source.folder
    root = case.root / "dev" / src.name
    shutil.copytree(src, root)
    j = f.log.Journal(root, case.source.fp)
    ps = f.graphs.pools(j, "cpu")
    specs = f.x.make_sets(j, "cpu", "Q", ps, {}, (960,640), ["H05-Q-D-static"])
    f.c._infer_sets(j, None, "Q", "cpu", b"", specs, ps)
    f.c._t03(j, "cpu", "Q")
    f.c._h11(j, "cpu", "Q")
    s = score.ee.Snapshot(root)
    out = {}
    for first in (True, False):
        pools, det = score.ec.pools(s, f.GT, first)
        c = s.core["A-OQ-PQ"]
        core = score.ec.score(s, f.GT, c, first, pools["OQ"], det["OQ"])
        row = {"A-OQ-PQ": core["hit"]}
        for code, suffix in (("H05-Q-D-static",""), ("T03-Q-noD",""), ("H11-Q-S2-recheck","own")):
            k = "graph/" + code + "/cpu"
            r = score.ee.score(s, f.GT, k, suffix, s.closure([k]), first)
            row[code + (":" + suffix if suffix else "")] = r["hit"]
        out["first" if first else "selected"] = row
    return out


def probe(development=False):
    original = f.mock_raw
    tries = []
    nodes = [dict(n, uid="OQ/" + n["id"]) for n in f.ORIGINAL]
    labels = {n["label"]: k for k, n in zip("AB", sorted(nodes, key=lambda n:f.graphs.order("cpu", n)))}

    def once(folder, obj):
        spec = f.log.read(folder / "input.json")
        oq = spec.get("source_scope") == ["OQ"]
        if oq and spec["prompt"].startswith("Consider only the two supplied"):
            if spec.get("model") == "Q":
                tries.append(1)
                if len(tries) == 1:
                    raise OSError("synthetic transient failure")
            obj = dict(data=dict(edges=[dict(subject_id=labels["person"], predicate="wearing",
                                              object_id=labels["hat"])]))
        if oq and spec["model"] == "Q" and spec["prompt"].startswith("Identify all visible"):
            full = {"A": "n1", "B": "n2"}
            obj = dict(data=dict(edges=[dict(subject_id=full[labels["person"]], predicate="wearing",
                                              object_id=full[labels["hat"]])]))
        return original(folder, obj)

    case = f.Execution()
    try:
        with patch.object(f, "HERE", HERE), patch.object(f, "mock_raw", once):
            case.setUp()
        if len(tries) != 2:
            raise RuntimeError("retry not exercised")
        j = case.open(f.selected(h="H05-D-recrop", t="T03"))
        f.run.execute(j, case.cfg, ["D"])
        f.run.execute(j, case.cfg, ["Q", "G", "assemble"])
        data = score.evaluate(score.Snapshot(case.folder, case.source), [f.GT])
        def view(name):
            core = data[name]["core_controls"]["A-OQ-PQ"][0]
            static = data[name]["rows"]["H05-Q-D-static"][0]
            triple = data[name]["rows"]["T03-Q-noD"][0]
            agreements = [data[name]["rows"]["T03-Q-noD:" + arm + "-agree"][0]["state"]
                          for arm in ("F", "P")]
            return dict(parent_hit=core["hit"], static_hit=static["hit"], static_state=static["state"],
                        dependency_failures=static["dependency_failures"],
                        triple_hit=triple["hit"], triple_state=triple["state"],
                        f_agree=agreements[0], p_agree=agreements[1],
                        unaffected_state=data[name]["rows"]["H05-G-D-static"][0]["state"])
        report = dict(attempts=len(tries), first=view("first"), selected=view("selected"))
        if development:
            report["development"] = development_copy(case)
        return report
    finally:
        case.doCleanups()


class Retry(unittest.TestCase):
    def test_derived_graph_cannot_reuse_retry_on_first_attempt(self):
        report = probe(development=True)
        self.assertEqual(report["attempts"], 2)
        for name, expected in (("first", False), ("selected", True)):
            view = report[name]
            self.assertEqual(view["unaffected_state"], "ok")
            self.assertEqual(view["parent_hit"], expected)
            self.assertEqual(view["f_agree"], "ok")
            self.assertEqual(view["p_agree"], "ok" if expected else "upstream_failed")
            self.assertEqual(set(report["development"][name].values()), {expected})
            for k in ("static", "triple"):
                self.assertEqual(view[k + "_hit"], expected)
                self.assertEqual(view[k + "_state"], "ok" if expected else "upstream_failed")


if __name__ == "__main__":
    import sys
    if "--diagnose" in sys.argv:
        print(json.dumps(probe(development=True), indent=2))
    else:
        unittest.main()

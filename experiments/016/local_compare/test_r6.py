"""R6 unit checks and archive integration. All outputs stay in memory."""
from html.parser import HTMLParser
import io
import json
from pathlib import Path
from urllib.parse import unquote
import unittest

from records import HERE, Source
from paired import indicators, changes
from r6 import generate


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.files = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in ("href", "src") and not value.startswith("#"):
                self.files.append(unquote(value.split("#")[0]))


class R6(unittest.TestCase):
    def test_agree_with_conflict(self):
        a, b, c = nodes = [dict(id=f"n{i}", origin="R1-Q", label="box", bbox=[0, 0, 1, 1]) for i in range(3)]
        edges = [dict(subject_id="n0", predicate="on", object_id=f"n{i}") for i in (1, 2)]
        q = dict(nodes=nodes, edges=edges + [dict(subject_id="n1", predicate="inside", object_id="n0")])
        g = dict(nodes=[a, dict(b, label="BOX"), dict(c, label="tray")], edges=edges)
        result = indicators(nodes, q, g)
        counts = result["counts"]
        self.assertEqual(counts["label_different"], 1)
        self.assertEqual(counts["edges_Q_only"], 1)
        self.assertEqual(counts["both_multiple_parents"], 1)
        self.assertEqual(counts["union_cycle_members"], 2)
        self.assertEqual(counts["both_cycle_members"], 0)
        self.assertEqual(len(result["graphs"]["both"]["edges"]), 2)
        self.assertEqual(result["graphs"]["both"]["nodes"][-1]["readings"]["G"]["label"], "tray")

    def test_one_sided_and_disjoint(self):
        a, b, c, d = nodes = [dict(id=k, origin="R1-Q", label="box", bbox=[0, 0, 1, 1]) for k in "abcd"]
        q = dict(nodes=[a, b], edges=[dict(subject_id="a", predicate="on", object_id="b")])
        g = dict(nodes=[a, c], edges=[dict(subject_id="a", predicate="on", object_id="c")])
        result = indicators(nodes, q, g)
        self.assertEqual(result["counts"]["nodes_neither"], 1)
        self.assertEqual(result["counts"]["nodes_Q_only"], 1)
        self.assertEqual(result["counts"]["nodes_G_only"], 1)
        self.assertEqual(result["counts"]["parent_sets_disjoint"], 1)
        self.assertEqual(result["graphs"]["both"]["edges"], [])
        with self.assertRaises(ValueError):
            indicators(nodes, q, dict(nodes=[dict(a, bbox=[0, 0, .5, 1])], edges=[]))
        with self.assertRaises(ValueError):
            changes({"pool": dict(nodes=nodes, trace=[])}, {"pool": dict(nodes=[b, a, c, d], trace=[])})

    def test_tum_and_links(self):
        folder = HERE / "reports" / "tum-r6-v1"
        stats, files = generate(Source("tum-pilot-v1"), folder)
        self.assertEqual(stats["all_four_judgments"], 2)
        self.assertEqual(stats["delta"]["both"]["edges_lost"], 6)
        self.assertEqual(stats["delta"]["both"]["edges_added_D"], 11)
        self.assertEqual(stats["paired_totals"]["withD"]["edges_Q_only"], 13)
        self.assertEqual(stats["paired_totals"]["withD"]["nodes_both"], 33)
        graphs = [json.loads(line) for line in files["graphs.jsonl"].splitlines()]
        self.assertEqual(len(graphs), 24)
        self.assertEqual(sum(g["graph"] is None for g in graphs), 16)
        parser = Links()
        parser.feed(files["index.html"].decode())
        self.assertEqual(len([u for u in parser.files if u.endswith(".avi")]), 6)
        self.assertEqual(len([u for u in parser.files if u.endswith("input.json")]), 8)
        self.assertTrue(all(u in files or (folder / u).resolve().is_file() for u in parser.files))


if __name__ == "__main__":
    unittest.main()

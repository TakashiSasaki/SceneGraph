import csv
import gzip
import json
import unittest

import context as c
from assess import evaluation
from suppression import groups, medoid, read_id, restrict
from support_check import nearest


def word(uid, x, raw="2", image="a", confidence=80):
    return dict(uid=uid, bbox=[x, .1, x+.1, .2], **{"pass": "en3"}, image=image,
                index=0, conf=confidence, raw=raw)


class Computing(unittest.TestCase):
    def test_split_on_both_sides(self):
        q = c.questions("id\tquestion\nq\tA「DANCE」WITH DRAGONS\n".encode())["q"]
        self.assertEqual(["a", "with", "dragons"], q["context"])
        self.assertEqual("dance", q["term"])
        with self.assertRaises(ValueError):
            c.questions("id\tquestion\nq\tA「1」B「2」\n".encode())

    def test_text_and_context_edits(self):
        self.assertEqual(c.normalize("（２）"), "2")
        self.assertFalse(c.edit_allowed("2", "z"))
        self.assertTrue(c.edit_allowed("volume", "velume"))
        self.assertTrue(c.edit_allowed("terminator", "termenatcr"))
        self.assertFalse(c.edit_allowed("volume", "voxxme"))

    def test_geometric_distance_and_rotation(self):
        self.assertAlmostEqual(c.gap([0, 0, .1, .2], [.2, 0, .4, .2], (100, 200)), 1)
        self.assertAlmostEqual(c.gap([0, 0, .2, .1], [0, .2, .2, .4], (200, 100)), 1)

    def test_photo_support_may_not_be_near_or_shared(self):
        w, z = word("a", .1), word("b", .75, "VOLUME")
        index = {"volume": {"a": [z], "b": [word("c", .2, "VOLUME", "b")]}}
        frames = {"a": {"nodes": [dict(label="book", id="too_large", bbox=[0, 0, 1, 1])]}}
        h = c.evidence(w, ["volume"], index, frames, {"a": (200, 200)}, {})
        self.assertEqual(1, c.score("photo", h, ["volume"]))
        self.assertEqual(0, c.score("shared", h, ["volume"]))
        self.assertEqual(0, c.score("near", h, ["volume"]))

    def test_shared_and_near_ignore_a_second_reading_at_same_location(self):
        w = word("a", .1)
        idx = {"x": {"a": [word("b", .1, "X"), word("c", .22, "X")]}}
        frames = {"a": {"nodes": [dict(label="cd case", id="case", bbox=[0, 0, .4, .3])]}}
        h = c.evidence(w, ["x"], idx, frames, {"a": (100, 100)}, {})
        self.assertEqual("c", h["x"]["shared"]["uid"])
        self.assertGreater(c.score("shared_near", h, ["x"]), 0)
        self.assertEqual(0, c.score("near3", h, ["x"]))

    def test_ties_and_literal_do_not_change_candidate_set(self):
        words = [word("z", 0, "2)"), word("x", 0, "2", "b"), word("a", .5, "2", "a", 50)]
        orders, _ = c.permutations(words, dict(raw="2", context=[]), [], {k["uid"]: {} for k in words})
        self.assertEqual(orders["base"], orders["near"])
        self.assertEqual(orders["literal"], ["x", "a", "z"])
        self.assertEqual(orders["tie_uid"], ["x", "z", "a"])
        self.assertEqual(orders["tie_photo_rev"], ["x", "z", "a"])

    def test_early_changes_suppression_without_changing_coordinates(self):
        words = {w["uid"]: w for w in (word("a", .1), word("b", .12), word("c", .12))}
        self.assertEqual([["a", "b", "c"]], groups(["a", "b", "c"], words))
        self.assertEqual("b", medoid(["a", "b", "c"], words))
        self.assertEqual("b", groups(["b", "a", "c"], words)[0][0])
        self.assertNotEqual(read_id(words["a"]), read_id(dict(words["a"], angle=90)))

    def test_abstention(self):
        self.assertEqual([], restrict(["a", "b"], {}, ["volume"]))
        self.assertEqual(["a"], restrict(["a"], {}, ["volume"]))
        self.assertEqual(["a", "b"], restrict(["a", "b"], {}, []))

    def test_word_not_whole_photo(self):
        words = {"a": word("a", .1), "b": word("b", .75)}
        ref = dict(words["b"], id="q", ann_id="g", text="2", kind="volume")
        t = dict(query=dict(term="2", raw="2", context=[]), orders={"base": ["a", "b"]}, score={})
        r = evaluation(words, ref, {"g": dict(words["a"], token="2")}, t, "base")
        self.assertEqual((r["image1"], r["word1"], r["word3"], r["position"]), (1, 0, 1, 2))
        self.assertEqual("g", r["other_word"])

    def test_nearest_is_on_same_photo(self):
        labels = {k: dict(w, token="v") for k, w in {
            "1": word("1", .1), "2": word("2", .65), "3": word("3", .4, "V", "b")}.items()}
        self.assertEqual("2", nearest(word("a", .45), labels, "v", (100, 100)))

    def test_tamper_rejected(self):
        with self.assertRaises(ValueError):
            c.checked(c.REPORT / "frozen.json", "not-the-real-sha")


class Records(unittest.TestCase):
    def test_twos_have_identical_candidates(self):
        for line in gzip.decompress((c.REPORT / "rankings.jsonl.gz").read_bytes()).splitlines():
            b = json.loads(line)
            a, z = b["targets"][4], b["targets"][18]
            self.assertEqual(a["orders"]["base"], z["orders"]["base"])
            self.assertEqual(a["orders"]["near"], z["orders"]["near_swap"])
            self.assertEqual(z["orders"]["near"], a["orders"]["near_swap"])
            self.assertEqual(18, sum(bool(t["query"]["context"]) for t in b["targets"]))

    def test_clean_replay_and_observed_changes(self):
        for name in ("summary.tsv", "suppression.tsv"):
            with (c.REPORT / name).open(encoding="utf8") as f:
                rows = list(csv.DictReader(f, delimiter="\t"))
            half = len(rows)//2
            for a, b in zip(rows[:half], rows[half:], strict=True):
                self.assertEqual(a, dict(b, run="raw"))
        pooled = {r["policy"]: r for r in rows if r["mode"] == "pool/union/all" and r["run"] == "raw"}
        self.assertEqual("q04 q05", pooled["early"]["gained"])
        self.assertEqual("q04", pooled["near"]["gained"])
        self.assertEqual("q05", pooled["medoid"]["gained"])
        self.assertEqual("1", pooled["abstain"]["withheld_wrong"])

    def test_reference_link_may_belong_to_neighbor(self):
        with (c.REPORT / "links.tsv").open(encoding="utf8") as f:
            rows = list(csv.DictReader(f, delimiter="\t"))
        links = {r["id"]: r for r in rows if r["mode"] == "pool/union/all"
                 and r["run"] == "raw" and r["context"] == "volume"}
        self.assertEqual(links["q04"]["match_ref"], links["q05"]["match_ref"])
        self.assertNotEqual(links["q05"]["match_ref"], links["q05"]["closest_ref"])


if __name__ == "__main__":
    unittest.main()

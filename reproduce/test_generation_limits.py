"""Checks for the generation-boundary diagnostic. Run without a server or model weights."""
import json
import unittest

import generation_limits as limits


def edge(a, b):
    return dict(subject_id=a, object_id=b, predicate="on")


class Boundary(unittest.TestCase):
    def test_separate_token_budgets(self):
        check = limits.timing.finish_limit
        self.assertEqual(check("length", "truncated", 4096, 4096, 438, 8192), "output")
        self.assertEqual(check("length", "truncated", 3804, 4096, 4388, 8192), "context")
        self.assertEqual(check("length", "truncated", 4096, 4096, 4096, 8192), "both")
        self.assertEqual(check("stop", "ok", 1025, 4096, 438, 8192), "stop")

    def test_length_without_a_limit_is_not_assigned_a_cause(self):
        for tokens in [2000, 4097]:
            with self.assertRaises(ValueError):
                limits.timing.finish_limit("length", "truncated", tokens, 4096, 438, 8192)
        with self.assertRaises(ValueError):
            limits.timing.finish_limit("length", "truncated", 4096, 4096, 4388, 8192)

    def test_partial_edge_not_counted(self):
        own = edge("n96", "n96")
        text = json.dumps(dict(edges=[edge("n1", "n2")]+[own]*37))[:-2]+', {"subject_id":"n96'
        r = limits.graph_details(text)
        self.assertEqual((r["self_edges"], r["complete_edges"], r["distinct_edges"]), (37, 38, 2))
        self.assertEqual((r["edge_run"], r["last_edge"]), (37, "n96 on n96"))

    def test_nonconsecutive_duplicates_not_a_trailing_run(self):
        ab, ba = edge("a", "b"), edge("b", "a")
        r = limits.graph_details(json.dumps(dict(edges=[ab, ba, ab, ba])))
        self.assertEqual((r["top_edge"], r["edge_run"], r["self_edges"]), (2, 1, 0))

    def test_partial_node_and_embedded_braces(self):
        start = dict(edges=[], nodes=[dict(id="n1", text='{"id":"n3"}'), dict(id="n1", text="}]")])
        r = limits.graph_details(json.dumps(start)[:-2]+',{"id":"n2","text":"missing')
        self.assertEqual((r["complete_nodes"], r["distinct_ids"], r["edge_run"]), (2, 1, 0))

    def test_character_repetition_can_occur_without_repeated_edges(self):
        s = json.dumps(dict(edges=[edge("a", "b")], nodes=[]))[:-2]+'{"id":"n1","text":"'+"13_"*1313
        self.assertEqual(limits.graph_details(s)["top_edge"], 1)
        self.assertEqual(limits.periodic_end(s), (3939, 1313, 3))
        self.assertEqual(limits.periodic_end("abcd"*16), (64, 16, 4))
        for tail in ["abcd"*15, "abcdefghij"*7, " "*100, "abc"*100+"X"]:
            self.assertEqual(limits.periodic_end(tail), (0, 0, 0))

    def test_diagnostic_has_exactly_the_planned_input_prefix(self):
        src = [dict(id=str(j), clip_id=c) for j, c in enumerate(
               [c for c in limits.td.ORDER for _ in range(limits.td.CLIPS[c])])]
        self.assertEqual(list(limits.selected(src)), [str(i) for i in range(329)])
        src[0], src[-1] = src[-1], src[0]
        with self.assertRaises(ValueError):
            limits.selected(src)


if __name__ == "__main__":
    unittest.main()

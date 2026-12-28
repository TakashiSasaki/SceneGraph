"""Regressions for the protocol frozen during the third desk recording."""
import json
import unittest

import tum_stops as follow


def array(count):
    return '{"edges": [' + ", ".join(json.dumps(dict(subject_id="n"+str(i), predicate="on",
                                                  object_id="n"+str(i))) for i in range(1, count+1))


class Follow(unittest.TestCase):
    def test_exact_positions_and_unfinished_final_edge(self):
        text = array(64)
        self.assertEqual(follow.steps(text), {k:len(array(k)) for k in (8, 16, 32, 64)})
        for i in (8, 16, 32, 64):
            with self.subTest(i=i):
                self.assertEqual(follow.observe(array(i)[:-1])["self"+str(i)], "-")

    def test_not_a_sequence_of_self_edges(self):
        base = array(16)
        for x in [base.replace("n2", "n1"), base.replace("n3", "n12", 1),
                  base.replace("on", "inside", 1), "other"+base,
                  base.replace('[{', '[{"subject_id":"n1",', 1)]:
            self.assertEqual(follow.steps(x), {})
        self.assertEqual(list(follow.steps(base.replace("n10", "n22"))), [8])

    def test_frame_numbers_are_one_based(self):
        for i, group in [(1, "initial"), (329, "initial"), (330, "gap"), (350, "gap"),
                         (351, "later"), (531, "later"), (532, follow.td.ORDER[3])]:
            self.assertEqual(follow.cohort(i, follow.td.ORDER[3]), group)
        for i in [0, 1186]:
            with self.assertRaises(ValueError):
                follow.cohort(i, follow.td.ORDER[3])

    def test_missing_response_is_not_an_empty_graph(self):
        data = [dict(graph="truncated", caption="ok", boundary="context", complete=0, self_edges=0,
                     last="-", run_length=0, same_first=0, pilot=0, kept_nodes="-", kept_edges="-"),
                dict(graph="ok", caption="truncated", boundary="stop", complete=0, self_edges=0,
                     last="-", run_length=0, same_first=0, pilot=1, kept_nodes=0, kept_edges=0)]
        row = follow.totals(data)
        self.assertEqual((row["caption_only_cut"], row["graph_only_cut"], row["both_cut"]), (1,1,0))
        self.assertEqual((row["empty"], row["nodes"], row["at_context"], row["self_only"]), (1,0,1,0))

    def test_loss_and_cut_median_have_different_denominators(self):
        data = [dict(graph="truncated", self16=40, chars=200),
                dict(graph="truncated", self16="-", chars=300),
                dict(graph="invalid", self16=120, chars=160),
                dict(graph="ok", self16=30, chars=310, kept_nodes=5, kept_edges=2)]
        r = follow.warning(data, "self16")
        self.assertEqual((r["detected"], r["missed"], r["median_chars_after_pct"]), (1,1,80.0))
        self.assertEqual((r["invalid_flagged"], r["nodes_lost"], r["edges_lost"]), (1,1,1))
        self.assertEqual(follow.warning(data[1:], "self16")["median_chars_after_pct"], "-")


if __name__ == "__main__":
    unittest.main()

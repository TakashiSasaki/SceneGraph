"""Regression cases for terminal states, empty labels and discarded relations."""
import json
import unittest

from tum_graph_audit import aggregate, classify


def node(i, label="item"):
    return dict(id="n"+str(i), label=label, kind="item", bbox=[15, 10, 85, 90])


def edge(i,j):
    return dict(subject_id="n"+str(i), predicate="on", object_id="n"+str(j))


def check_rows(ns, es, ok=False, accepted=0):
    t = dict(condition="R1-G", outcome="ok" if ok else "invalid", finish="stop",
             labels=len(ns), blank=sum(not n["label"].strip() for n in ns),
             duplicate_ids=len(ns)-len({n["id"] for n in ns}),
             nodes=len(ns), edges=accepted, issues=len(es)-accepted)
    return dict(outcome=t["outcome"], **classify(t, json.dumps(dict(nodes=ns,edges=es))))


class Status(unittest.TestCase):
    def test_cut_cannot_turn_into_an_empty_or_recovered_graph(self):
        t = dict(outcome="truncated", finish="length")
        r = classify(t, '{"nodes": [')
        self.assertEqual(r["category"], "cut")
        with self.assertRaises(ValueError):
            classify(dict(t, finish="stop"), "{}")

    def test_extra_flags_may_overlap_blank_labels(self):
        first = check_rows([node(1," "),node(1,"")], [])
        second = check_rows([node(1,"item"),node(2,"")], [])
        third = check_rows([node(1),node(1)], [])
        group = aggregate([first,second,third])
        self.assertEqual((group["invalid"],group["invalid_all_blank"],group["invalid_some_blank"],
                          group["invalid_rest"],group["duplicate_ids"]), (3,1,1,1,2))
        self.assertEqual((group["ok"],group["relations"]), (0,0))

    def test_issues_use_decoder_and_have_disjoint_counts(self):
        r = check_rows([node(1),node(2)], [edge(1,1),edge(1,3),edge(1,2),edge(1,2)], True, 1)
        self.assertEqual([r[k] for k in ("category","relations","self_edges","dangling","other","adopted")],
                         ["edges",4,1,1,1,1])
        self.assertEqual(check_rows([],[],True)["category"], "empty")
        self.assertEqual(check_rows([node(1)],[],True)["category"], "nodes")

    def test_bad_location_and_kind_are_not_empty_labels(self):
        bad = dict(node(1), bbox=[0,3,0,4])
        self.assertEqual(check_rows([bad], [])["category"], "invalid_box")
        self.assertEqual(check_rows([dict(node(2),kind="nonsense")], [])["category"], "invalid_kind")
        with self.assertRaises(ValueError):
            check_rows([bad], [], True)


if __name__ == "__main__":
    unittest.main()

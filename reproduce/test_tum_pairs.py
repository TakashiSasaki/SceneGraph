"""Same-frame comparisons, independent of the archived outcomes."""
import unittest

import tum_pairs as p
import tum_names as names


def at(key, label, x0=0, x1=1):
    return dict(id=key, label=label, bbox=[x0, 0, x1, 1])


def edge(a, b, kind="on"):
    return dict(subject_id=a, predicate=kind, object_id=b)


class Paired(unittest.TestCase):
    def test_names_at_exact_threshold_and_multiple_labels(self):
        item = at("q", " Pen ")
        detections = [at("d1", "PEN", 0, .9), at("d2", "pen"),
                      at("d3", "box", 0, .9), at("d4", "table", 0, .899)]
        self.assertEqual(names.candidates(item, detections, .9),
                         dict(options=3, names=2, any_same=1, listed='["box","pen"]'))
        self.assertEqual(names.candidates(item, detections[2:], .9)["any_same"], 0)
        self.assertEqual(names.candidates(item, [], .5),
                         dict(options=0, names=0, any_same=0, listed='[]'))

    def test_frames_with_no_assigned_position_still_in_denominator(self):
        row = dict(frame="a", clip="c", pilot=1, threshold=.5, in_vocab=1, iou="-",
                   assigned_same=0, names=0, any_same=0)
        all_rows = list(names.summary([row], ["c"]))
        self.assertEqual(len(all_rows), 8)
        self.assertEqual((all_rows[0]["nodes"], all_rows[0]["assigned_at_50"],
                          all_rows[0]["median_assigned_iou"]), (1, 0, "-"))
        self.assertEqual(all_rows[2]["sample"], "new")
        self.assertEqual(all_rows[2]["nodes"], 0)

    def test_matching_uses_boxes_not_words_or_order(self):
        a = [at("n1","Box",0,.4), at("n2","pen",.6,1)]
        b = [at("n8","box",.6,1), at("n9"," box ",0,.4)]
        matched = p.pairs(a,b)
        self.assertEqual([(x["left"], x["right"], x["same"]) for x in matched],
                         [("n1","n9",1), ("n2","n8",0)])
        self.assertEqual(p.pairs(a,[]), [])

    def test_iou_threshold_and_one_to_one(self):
        a = [at("a1","pen"), at("a2","pen")]
        self.assertEqual(len(p.pairs(a, [at("b1","desk",0,.5)])), 1)
        self.assertEqual(len(p.pairs(a, [at("b1","pen",0,.499)])), 0)

    def test_common_relation_needs_direction_predicate_and_both_ends(self):
        links = [dict(left="q",right="g"),dict(left="p",right="b")]
        a = [edge("q","p")]
        self.assertEqual(p.edge_pairs(a,[edge("g","b")],links),1)
        self.assertEqual(p.edge_pairs(a,[edge("g","b")],links[:1]),0)
        self.assertEqual(p.edge_pairs(a,[edge("b","g"),edge("g","b","inside")],links),0)

    def test_empty_frames_count_in_both_denominators(self):
        g = []
        for q, v in [(2,2),(1,0),(0,1),(0,0)]:
            row = dict(pilot=0, D_nodes=2, Q_nodes=q, G_nodes=v, Q_edges=0,
                       G_edges=int(v>1), QG_edges=0)
            for k in p.PAIRS:
                row[k+"_matches"] = row[k+"_names"] = 0
            g.append(row)
        result = p.counts(g)
        self.assertEqual([result["nodes_"+k] for k in ["both","Q","G","neither"]],[1,1,1,1])
        self.assertEqual([result["edges_"+k] for k in ["both","Q","G","neither"]],[0,0,1,3])

    def test_repeated_signals_overlap_and_never_count_invalid_as_success(self):
        r = dict(output="graph",outcome="truncated",status="truncated",boundary="output",
                 call_us=1000000, top_edge=8, node_run=8, periodic_chars=65, signal=1)
        invalid = dict(r, outcome="invalid", status="invalid", boundary="stop")
        ok = dict(r, outcome="ok", status="nodes", boundary="stop", kept=8, kept_distinct=1, kept_edges=0)
        a = p.detail([r,invalid,ok])
        self.assertEqual([a[k] for k in ["cut","signal","triple8","node8","periodic","unmarked"]],[1,1,1,1,1,0])
        self.assertEqual([a[k] for k in ["invalid","nodes","ok","ok_marked","accepted","distinct"]],[1,1,1,1,8,1])


if __name__ == "__main__":
    unittest.main()

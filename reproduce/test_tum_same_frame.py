"""Frame joins and overlapping diagnostics have different denominators."""
import unittest

import tum_same_frame as s


def row(cut, signal="0", edge_run=0, period=0, top=0):
    return dict(boundary="output" if cut else "stop", outcome="truncated" if cut else "invalid",
                signal=signal, edge_run=str(edge_run), periodic_chars=str(period), top_edge=str(top))


class Same(unittest.TestCase):
    def test_four_disjoint_outcomes_keep_invalid_replies(self):
        q, g, stop = row(True,"1",8), row(True,"1",0,80), row(False)
        r = s.aggregate([(q,g),(q,stop),(stop,g),(stop,stop)])
        self.assertEqual([r[k] for k in ("frames","both","q_only","g_only","neither")], [4,1,1,1,1])
        self.assertEqual((r["two_signals"],r["q_edges_g_text_no_edge_repeat"]), (1,1))

    def test_periodic_text_can_coincide_with_edge_repetition(self):
        r = s.aggregate([(row(True,"1",8), row(True,"1",0,64,8))])
        self.assertEqual((r["q_edges_g_text"],r["q_edges_g_text_no_edge_repeat"]), (1,0))
        with self.assertRaises(ValueError):
            s.aggregate([(dict(row(False), boundary="context"), row(False))])

    def test_same_frame_name_does_not_establish_image_identity(self):
        f = dict(frame="test",clip="c", image="same", Q_attempt="q", G_attempt="g",
                 Q_boundary="output", G_boundary="stop",pilot="0")
        calls = {("q",):dict(row(True),source="same",frame="test",condition="R1-Q"),
                 ("g",):dict(row(False),source="other",frame="test",condition="R1-G")}
        with self.assertRaises(ValueError):
            s.table([f],calls)
        calls["g",]["source"] = "same"
        self.assertEqual(s.table([f],calls)[0]["q_only"], 1)


if __name__ == "__main__":
    unittest.main()

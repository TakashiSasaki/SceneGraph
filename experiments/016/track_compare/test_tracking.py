"""Small deterministic tests. No model, image archive or GPU needed."""
import copy
import unittest
from inputs import iou
from tracking import MODES, DIRECTIONS, associate, compare, mutual, features, cut_hypotheses
from score import identity, cut_metrics


def frame(i, xs, names=None, clip="c", time=None):
    fid = clip + str(i)
    now = 333 * i if time is None else time
    nodes = [dict(key=f"n{k}", uid=f"{fid}.n{k}", kind="item", frame=fid, clip=clip,
                 label="box", text=names[k] if names else "", t=now,
                 bbox=[x, 0, x+.5, .5], rgb=[128] * 48, parent=None) for k, x in enumerate(xs)]
    return dict(clip_id=clip, frame_id=fid, t_ms=now, nodes=nodes)


class Tracking(unittest.TestCase):
    def test_asymmetric_history(self):
        rows = [frame(j, [x]) for j, x in enumerate([.01, .24, .12])]
        original = copy.deepcopy(rows)
        a, b = [associate(rows, "position", d) for d in DIRECTIONS]
        self.assertEqual(a["links"], {("c0.n0", "c2.n0")})
        self.assertEqual(b["links"], {("c1.n0", "c2.n0")})
        z, details = compare(a, b)
        self.assertEqual(z["mutual"], 0)
        self.assertEqual(details["competing_previous"], ["c2.n0"])
        self.assertEqual(len(set(mutual(rows, a, b)["tracks"].values())), 3)
        self.assertEqual(original, rows)

    def test_conflicting_text(self):
        rows = [frame(0, [0], ["a"]), frame(1, [0], ["b"])]
        self.assertEqual(len(associate(rows, "position", "forward")["links"]), 1)
        for m in MODES[2:]:
            self.assertFalse(associate(rows, m, "reverse")["links"])
        self.assertFalse(associate(rows, "independent", "forward")["links"])

    def test_parent_and_rgb(self):
        a, b = frame(0, [0])["nodes"][0], frame(1, [.1])["nodes"][0]
        a["parent"] = dict(relation="inside", label="shelf", text="p1", bbox=a["bbox"])
        b["parent"] = dict(a["parent"], text="p2")
        self.assertEqual(features(a, b, "combined")[1]["parent"], -1)
        self.assertEqual(features(a, b, "appearance")[1]["parent"], 0)
        b["parent"]["text"] = "p1"
        self.assertEqual(features(a, b, "combined")[1]["parent"], 1)
        b["bbox"] = [.22, 0, .72, .5]
        self.assertLess(iou(a["bbox"], b["bbox"]), .50)
        self.assertIsNotNone(features(a, b, "combined")[1])
        b["rgb"] = [0] * 48
        self.assertIsNone(features(a, b, "combined")[1])

    def test_one_to_one_and_gap(self):
        rows = [frame(0, [0]), frame(1, [0, .02])]
        z = associate(rows, "position", "forward")
        self.assertEqual(z["rejected"]["one_to_one"], 1)
        self.assertEqual(len(set(z["tracks"].values())), 2)
        for dt in (1500, 1501):
            pair = [rows[0], frame(1, [0], time=dt)]
            self.assertEqual(len(associate(pair, "position", "reverse")["links"]), int(dt == 1500))

    def test_guard(self):
        with self.assertRaises(ValueError):
            associate([frame(1, [0]), frame(0, [0])], "position", "forward")
        with self.assertRaises(ValueError):
            associate([frame(0, [0]), frame(1, [0], clip="x")], "position", "forward")

    def test_consensus_can_be_wrong(self):
        rows = [frame(0, [0, .5], ["a", "b"]), frame(1, [0, .5], ["b", "a"])]
        truth = {n["uid"]: n["text"] for f in rows for n in f["nodes"]}
        a, b = [associate(rows, "position", d) for d in DIRECTIONS]
        self.assertEqual(a["links"], b["links"])
        z = identity(rows, mutual(rows, a, b), truth)
        self.assertEqual([z[k] for k in ("wrong_links", "switches", "mixed_tracks", "fragmented")], [2] * 4)
        self.assertFalse(associate(rows, "text", "forward")["links"])

    def test_cut_repeated_and_masked(self):
        a, b = frame(0, [0, .5], ["b", "b"]), frame(1, [0, .5], ["b", "b"], clip="x")
        choices = list(cut_hypotheses(a, b, "text"))
        self.assertTrue(all(len(r["candidates"]) == 2 and not r["tentative"] for r in choices))
        a["nodes"][1]["text"], b["nodes"][0]["text"] = "a", "a"
        choices = list(cut_hypotheses(a, b, "combined"))
        truth = {n["uid"]: n["text"] for f in (a,b) for n in f["nodes"]}
        self.assertEqual(cut_metrics(choices, truth)["correct_proposal"], 2)
        masked = list(cut_hypotheses(a, b, "combined", masked=True))
        self.assertEqual(cut_metrics(masked, truth)["unknown"], 2)
        self.assertTrue(all(not e["text"] for r in masked for e in r["candidates"]))

    def test_forward_never_uses_future(self):
        rows = [frame(j, [x]) for j,x in enumerate((0, .1, .15, .2))]
        for m in (*MODES, "motion"):
            end = associate(rows, m, "forward")
            prefix = associate(rows[:3], m, "forward")
            self.assertEqual(prefix["tracks"], {k: end["tracks"][k] for k in prefix["tracks"]})


if __name__ == "__main__":
    unittest.main()

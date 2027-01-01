"""Verify wall-time arithmetic separately from the inference benchmarks."""
import unittest

import overlap as o


class Overlap(unittest.TestCase):
    def test_clip_and_merge(self):
        self.assertEqual(o.merged([(12,15),(9,10),(-1,2),(1,5),(5,7),(2,3)],(0,10)),
                         [(0,7),(9,10)])
        self.assertEqual(o.merged([(2,3)],(3,4)),[])
        self.assertEqual(o.tick("2027-01-01T00:00:00+09:00"),o.tick("2026-12-31T15:00:00+00:00"))

    def test_intersection_does_not_double_count(self):
        left=[(0,9),(6,11),(13,15)]
        right=[(2,4),(5,11),(14,16)]
        a,b=[o.merged(x,(0,16)) for x in [left,right]]
        self.assertEqual(o.overlap(a,b),9/1e6)
        self.assertEqual(o.overlap(b,a),o.overlap(a,b))
        self.assertEqual(o.overlap([],b),0)

    def test_published_window(self):
        data,models,categories=o.compute()
        self.assertEqual((data["calls"],data["added_frames"],data["added_both_ok"]),(2595,108,55))
        self.assertAlmostEqual(sum(data[k] for k in ("pc_only_s","colab_only_s","both_s","neither_s")),
                               data["wall_s"],places=5)
        self.assertTrue(0<data["both_s"]<min(data["pc_s"],data["colab_s"]))
        self.assertAlmostEqual(data["both_of_colab_pct"],95.927,places=3)
        self.assertAlmostEqual(data["pc_decode_est_s"]/3600,12.102,places=3)
        for row in models:
            part=[r for r in categories if r["model"]==row["model"]]
            self.assertEqual(sum(r["count"] for r in part),row["calls"])
            self.assertAlmostEqual(sum(r["attempt_s"] for r in part),row["attempt_s"])
            self.assertAlmostEqual(sum(r["pct_of_model_time"] for r in part),100)


if __name__=="__main__":unittest.main()

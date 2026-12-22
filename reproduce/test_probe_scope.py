"""Checks for sampling by recording, missing ranks and the diagnostic using a known recording."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from probe_scope import ahead, choose, nearest_rank, table, validate_order


class ScopeTest(unittest.TestCase):
    def setUp(self):
        self.frames = [dict(clip_id=c, t_ms=t, key=f"{i:02}") for i,(c,t) in enumerate(
            [("A",0),("A",3000),("B",0),("B",3500),("C",3500),("A",3001),("B",4500)])]
        self.order = list(range(len(self.frames)))

    def test_rank_and_clock_are_local_to_video(self):
        ref = dict(clip_id="B", t_ms=2500)
        self.assertEqual(ahead(self.frames,self.order,ref), (4,1,2))
        self.assertEqual(nearest_rank(self.frames,[0,1,2,3],ref,1000),4)
        self.assertIsNone(nearest_rank(self.frames,[0,1,2,3],ref,999))
        self.assertEqual(nearest_rank(self.frames,[0,1,2,3],ref,3000),3)

    def test_boundary_and_modes(self):
        self.assertEqual(choose(self.frames,self.order,"all"),self.order)
        self.assertEqual(choose(self.frames,self.order,"gap"),[0,2,3,4,5])
        self.assertEqual(choose(self.frames,self.order,"first"),[0,1,5])
        self.assertEqual(choose(self.frames,self.order,"distinct"),[0,2,4])
        self.assertEqual(choose(self.frames,self.order,"given","B"),[2,3,6])

    def test_given_is_separate(self):
        for mode in ("all","gap","first","distinct"):
            with self.assertRaises(ValueError):
                choose(self.frames,self.order,mode,"B")
        with self.assertRaises(ValueError):
            choose(self.frames,self.order,"given")

    def test_empty_and_top_limit(self):
        self.assertEqual(ahead(self.frames,[],{}),(None,None,None))
        self.assertEqual(choose(self.frames,[],"first"),[])
        frames=[dict(clip_id="D",t_ms=i*4000) for i in range(13)]
        self.assertEqual(choose(frames,list(range(13)),"gap"),list(range(10)))

    def test_ties_and_incomplete_lists(self):
        f=self.frames[:2]
        validate_order([],[],f)
        validate_order([0,1],[1,1],f)
        for order,scores in (([1,0],[1,1]), ([0,0],[1,0]), ([0],[1]),
                             ([0,1],[1,float("nan")]),([0,1],[1]), ([0,1],[0,1])):
            with self.assertRaises(ValueError):
                validate_order(order,scores,f)

    def test_no_replacement(self):
        with TemporaryDirectory() as d:
            f=Path(d)/"tmp"
            f.write_bytes(b"locked")
            with self.assertRaises(ValueError):
                table(f,[dict(value=1)],True)
            self.assertEqual(f.read_bytes(), b"locked")


if __name__ == "__main__":
    unittest.main()

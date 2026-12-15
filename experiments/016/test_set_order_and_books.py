"""Small independent tests for the query display order and word-to-region mapping."""
import unittest
from copy import deepcopy
import render_set_order as sets
import book_crops as crops
import book_regions as books


class DisplayOrder(unittest.TestCase):
    def sample(self):
        both=dict(id="test",form="queries",condition="R2-D",level=4,clip="c")
        row=dict(both,counts={"early":1,"late":1},ranked=[dict(frame="late"),dict(frame="early")])
        old=dict(both,proposed=2,per_frame=[dict(frame="early",exact=True),dict(frame="late",exact=False)],
                 set_top1=True,set_any=True)
        return row,old

    def test_later_first(self):
        r,o=self.sample()
        a=sets.ranked_set(r,o)
        self.assertEqual(a,dict(first_frame="late",legacy_frame="early",first_exact=False,
                                legacy_exact=True,any_exact=True))

    def test_stays_correct(self):
        r,o=self.sample()
        r["ranked"].reverse()
        self.assertTrue(sets.ranked_set(r,o)["first_exact"])

    def test_empty(self):
        r,o=self.sample()
        r.update(ranked=[],counts={})
        o.update(proposed=0,per_frame=[],set_top1=False,set_any=False)
        self.assertFalse(sets.ranked_set(r,o)["first_exact"])

    def test_foreign_frame(self):
        r,o=self.sample()
        r["ranked"][0]["frame"]="other"
        with self.assertRaises(ValueError):
            sets.ranked_set(r,o)


class WordBoxes(unittest.TestCase):
    def test_full_image(self):
        a=[.1,.5,.2,.8]
        self.assertEqual(crops.normalize(a,[0,0,600,800],[600,800]),a)

    def test_rotation_back(self):
        # A patch 120x60 is rotated 90 degrees counterclockwise. Its top-left strip
        # is transformed back before adding the offset in the full photograph.
        line="5\t1\t1\t1\t1\t1\t0\t0\t30\t24\t90\tText"
        meta=dict(processed=[60,120],angle=90,size=[200,100],rect=[80,40,200,100],
                  image="x",ordinal=5,family="tile",name="x5")
        w=crops.restore(line,meta)[0]
        self.assertEqual(w["raw"],"Text")
        for a,b in zip(w["bbox"],[.88,.40,1.,.70]):
            self.assertAlmostEqual(a,b)

    def test_photo_size_rejection_and_stable_order(self):
        def region(k,box,label):
            return dict(id=k,label=label,bbox=box,score=.7)
        records={"x":{"nodes":[region("a",[0,0,1,1],"book"),region("b",[.4,.4,.6,.6],"text"),
                               region("c",[.7,.7,.9,.9],"book")]}}
        hits=[dict(image="x",bbox=[p,p,p+.08,p+.08],raw="4") for p in [.15,.45,.72]]
        archive=deepcopy(hits)
        result=books.rerank(hits,records,"item","prefer")
        self.assertEqual([x["bbox"][0] for x in result],[.72,.15,.45])
        self.assertEqual(hits,archive)
        self.assertEqual(len(books.rerank(hits,records,"all","require")),2)
        self.assertEqual(len(books.rerank(hits,records,"item","require")),1)

    def test_inclusive_half(self):
        self.assertTrue(books.score.at_least_half([0,0,.2,1],[.1,0,.2,1]))


if __name__=="__main__":
    unittest.main()

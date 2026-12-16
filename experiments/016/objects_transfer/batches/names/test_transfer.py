import unittest

import numpy as np
import transfer as t


class TestNames(unittest.TestCase):
    def test_article_and_token_fragments(self):
        query="a bookcase. a book."
        offsets=[(0,0),(0,1),(2,6),(6,10),(10,11),(12,13),(14,18),(18,19)]
        logits=np.array([[0,10,1,.25,0,0,.6,0],[0,10,1,1,0,0,1,0]])
        scores=t.ranks(query,offsets,logits)
        self.assertEqual(scores[0][0][0],"book")
        self.assertEqual(scores[1][0][0],"bookcase")
        with self.assertRaises(ValueError):
            t.ranks(query,offsets[:3],logits)

    def test_extra_labels_do_not_duplicate_instances(self):
        n=dict(id="n1",names=["book","box","shelf"],bbox=[0,0,1,1])
        ref=dict(boxes=[dict(label=k,bbox=n["bbox"]) for k in ("box","book")],absent=["shelf"])
        x=t.evaluate(dict(items=[n],limit=1),ref,.5)
        self.assertEqual(x["counts"]["matched"],1)
        self.assertEqual(x["counts"]["absent_emitted"],1)
        self.assertEqual(x["counts"]["names"],3)
        y=t.evaluate(dict(items=[n,dict(n,id="n2")],limit=2),ref,.5)
        self.assertEqual(y["counts"]["matched"],2)
        self.assertEqual(y["counts"]["absent_emitted"],1)
        self.assertEqual(y["counts"]["absent_boxes"],2)

    def test_empty_and_unknown(self):
        ref=dict(boxes=[],absent=["shelf"])
        x=t.evaluate(dict(items=[],limit=0),ref,.5)
        y=t.evaluate(dict(items=[dict(id="n",names=["box"],bbox=[0,0,1,1])],limit=1),ref,.5)
        for row in (x,y):
            self.assertEqual(row["counts"]["complete"],0)
            self.assertEqual(row["counts"]["absent_emitted"],0)


if __name__=="__main__":
    unittest.main()

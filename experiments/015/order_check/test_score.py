import unittest

import score


class ScoreTests(unittest.TestCase):
    def setUp(self):
        a=dict(label="person",bbox=[0,0,1,1])
        b=dict(label="hat",bbox=[0,0,0.4,0.4])
        self.facts=[dict(id="pic",line=1,subject=a,predicate="wearing",object=b,group="wearing",primary=True)]
        self.nodes=[dict(a,uid="s"),dict(b,uid="o")]
        self.edge=dict(subject_id="s",predicate="wearing",object_id="o")
        self.rev=dict(self.edge,subject_id="o",object_id="s")

    def test_reverse_and_absence(self):
        r=score.metrics(self.facts,self.nodes,[self.edge,self.rev],{"hat"},
                        dict(hit=1,reverse=1,both=1,edges=2))[90]
        self.assertEqual(r["values"]["matched"],1)
        self.assertEqual(r["values"]["unidirectional"],0)
        self.assertEqual(r["values"]["absent"],2)
        self.assertEqual(len(r["conflicts"]),2)

    def test_duplicate_and_partial(self):
        items=self.facts+[dict(self.facts[0],line=2,primary=False)]
        r=score.metrics(items,self.nodes,[],set(),dict(hit=0,reverse=0,both=1,edges=0))[90]["values"]
        self.assertEqual((r["annotated"],r["covered"],r["matched"]),(1,1,0))
        b=score.metrics(items,[],[],set(),dict(hit=0,reverse=0,both=0,edges=0))[90]["values"]
        self.assertEqual(b["covered"],0)
        self.assertEqual(score.compare(r,b)["matched_less"],0)

    def test_image_differences(self):
        a=dict(annotated=3,matched=1,unidirectional=1)
        b=dict(annotated=3,matched=3,unidirectional=0)
        c=score.compare(a,b)
        self.assertEqual((c["matched_more"],c["matched_better_images"]),(2,1))
        self.assertEqual((c["unidirectional_less"],c["unidirectional_worse_images"]),(1,1))

    def test_drift_and_repeated_keys(self):
        with self.assertRaises(ValueError):
            score.index(self.facts*2,["line"])
        with self.assertRaises(ValueError):
            score.metrics(self.facts,self.nodes,[],set(),dict(hit=1,reverse=0,both=1,edges=0))


if __name__=="__main__":
    unittest.main()

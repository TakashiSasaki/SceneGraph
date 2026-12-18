import unittest
from word_audit import describe, eligible_rows


class WordAuditTests(unittest.TestCase):
    def setUp(self):
        self.g = dict(category="bottle",bbox=[.1,.2,.6,.8],pos=True,typed=False)
        self.pred = dict(id="n1",label="bottle",bbox=self.g["bbox"])

    def rows(self,name,score=.4):
        u=dict(index=0,score=score,xyxy=[10,20,60,80],decoded={"0.25":name})
        return list(eligible_rows([dict(rows=[u],width=100,height=100,query="bottle. jar.")],.30))

    def test_filter(self):
        for name,expected in (("bottle jar","combined_label"),("jar","no_matching_word"),
                              ("bottle","suppressed"),("","no_matching_word")):
            self.assertEqual(describe(self.g,self.rows(name),[])["stage"],expected)
        self.assertEqual(describe(self.g,self.rows("bottle",.30),[])["stage"],"no_overlap")

    def test_distinct_outcomes(self):
        self.assertEqual(describe(self.g,self.rows("bottle"),[self.pred])["stage"],"one_to_one")
        self.assertEqual(describe(dict(self.g,typed=True),self.rows("bottle"),[self.pred])["stage"],"matched")
        with self.assertRaises(ValueError):
            describe(dict(self.g,typed=True),self.rows("jar"),[self.pred])
        with self.assertRaises(ValueError):
            describe(dict(self.g,typed=True),self.rows("bottle"),[])


if __name__=="__main__":
    unittest.main()

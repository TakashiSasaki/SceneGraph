import unittest
import evaluate as v


class Query(unittest.TestCase):
    def test_long_list_is_not_top_three(self):
        q = v.upper(["a","b","c","d"],["d","x"],{("d","inside","x")},["inside"],True)
        self.assertEqual((q["rank"],q["full"]),(4, True))

    def test_competing_and_missing(self):
        q = v.upper(["a"],["a","b"],{("a","inside","b"),("a","on","c")},["inside"],False)
        self.assertEqual((q["full"],q["status"]),(False,"ambiguous"))
        self.assertFalse(v.upper(["a"],[None,"b"],set(),["inside"],False)["full"])

    def test_complete_and_segment(self):
        args = (["a"],["a","b"],{("a","inside","b"),("b","on","c")},["inside"])
        self.assertFalse(v.upper(*args,True)["full"])
        self.assertTrue(v.upper(*args,False)["full"])

    def test_raw_controls(self):
        refs,queries = v.c.refs()
        graphs, archive, _ = v.search.load("transfer")
        self.assertEqual(len(graphs),288)
        for g in graphs:
            i = g["id"]
            old = archive[i,g["condition"]]
            metadata, evidence = v.assess(g,old,refs[i],[q for q in queries if q["image"]==i],[],"raw")
            self.assertEqual(evidence["output"],old["source"])
            self.assertLessEqual(metadata["full"],metadata["pointed"])

    def test_missing_cells(self):
        with self.assertRaisesRegex(ValueError,"unpaired"):
            v.paired([])


if __name__ == "__main__":
    unittest.main()

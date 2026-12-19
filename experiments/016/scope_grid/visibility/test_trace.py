import unittest
from unittest.mock import patch

import query_trace as q


class TraceTests(unittest.TestCase):
    def test_where_lost(self):
        for i, decision in enumerate(("not_asked","failed","no_candidate","not_matched","matched")):
            self.assertEqual(q.explain(*(j<i for j in range(4))), decision)
        for x in [(0,1,0,0),(1,0,1,0),(1,1,0,1)]:
            with self.assertRaises(ValueError):
                q.explain(*x)

    def test_phrase_is_diagnostic(self):
        self.assertTrue(q.includes("silver tin can","can"))
        self.assertIsNone(q.word_kind("silver tin can"))
        self.assertFalse(q.includes("candy","can"))
        self.assertEqual(q.word_kind("tin can"),"can")

    def test_empty_text_vs_original_term(self):
        node = dict(id="n1",origin="example",label="tile",raw_index=4,score=.23,decoded={"0.25":""})
        event = dict(query="tile.",outcome="ok",source_ref="response")
        raw = dict(query="tile.", rows=[dict(index=4, score=.23, decoded={"0.25":""})])
        with patch.object(q.opportunity, "response", return_value=raw):
            result = q.verify_choice(None,node,{"example":event})
            self.assertEqual((result["query"], result["decoded"]["0.25"]),("tile.",""))
            raw["rows"][0]["score"] = .9
            with self.assertRaises(ValueError):
                q.verify_choice(None,node,{"example":event})


if __name__=="__main__":
    unittest.main()

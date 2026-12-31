"""Check both unfinished and well-formed relation lists. No model or network."""
import json
import unittest

from edge_repetition import cycles, triples, repeat


class Test(unittest.TestCase):
    def test_incomplete_rotation(self):
        items=[dict(subject_id=f"n{i}",predicate="on",object_id="n4") for i in (8,5,6,7)]
        text=json.dumps({"edges":items*35,"nodes":[]},indent=2)
        text=text[:text.rfind("]")].split("],")[0]+',\n    {\n      "object_id": "n4"'
        edges,state=triples(text)
        self.assertEqual((state,len(edges),repeat(text)),("open",140,0))
        self.assertEqual(cycles(edges),(140,4,35))

    def test_not_a_relation_list(self):
        self.assertEqual(triples('{"nodes":[{"text":"edges","edges":[]}]}'),([],"unread"))
        self.assertEqual(triples('{"edges":[{"predicate":"on"'),([],"open"))
        self.assertEqual(triples('{"edges":[{"predicate":"on"}]}'),([],"invalid"))
        self.assertEqual(triples('{"nodes":[], "edges":[]'),([],"closed"))

    def test_order_and_direction(self):
        a,b=("n1","on","n2"),("n2","on","n1")
        self.assertEqual(cycles([a,b]*3),(0,0,0))
        self.assertEqual(cycles([a]*40+[b]),(0,0,0))
        self.assertEqual(cycles([b]+[a]*17),(17,1,17))
        self.assertEqual(cycles([a,b]*8),(16,2,8))


if __name__=="__main__":
    unittest.main()

import json
import unittest

from analyze import extract, comparisons

FIRST = dict(id="n1",label="book",kind="item",text="",color="red",bbox=[100,200,300,400])


class TestElements(unittest.TestCase):
    def test_incomplete_node_never_completed(self):
        text = '{"nodes":['+json.dumps(FIRST)+', {"id":"n2","bbox":[100,'
        details, variants = extract("Q","truncated",text,dict(nodes=[]))
        self.assertEqual(details["complete_nodes"],1)
        self.assertEqual(variants["prefix"]["nodes"][0]["bbox"], [.1,.2,.3,.4])
        for key in ("unique","valid"):
            self.assertEqual(variants[key],dict(status="truncated",nodes=[]))

    def test_all_duplicate_ids_rejected(self):
        text = json.dumps(dict(nodes=[FIRST,dict(FIRST,color="other"),dict(FIRST,id="n3")]))
        info, rows = extract("G","invalid",text,dict(nodes=[]))
        self.assertEqual(info["duplicate_id"],2)
        self.assertEqual(len(rows["valid"]["nodes"]),1)
        self.assertEqual(rows["valid"]["nodes"][0]["bbox"], [.2,.1,.4,.3])
        self.assertEqual(rows["valid"],rows["prefix"])

    def test_only_exact_spatial_duplicates(self):
        text = '{"nodes":['+','.join(map(json.dumps,[FIRST,dict(FIRST,id="n2"),
               dict(FIRST,id="n3",label="bottle"),dict(FIRST,id="n4",bbox=[100,201,300,400])]))
        info, rows = extract("G","truncated",text,dict(nodes=[]))
        self.assertEqual((info["typed"],info["repeated"],info["unique"]),(4,1,3))
        self.assertEqual([x["id"] for x in rows["prefix"]["nodes"]],["n1","n3","n4"])

    def test_empty_and_invalid(self):
        text = json.dumps(dict(nodes=[dict(FIRST,label=""),dict(FIRST,id="n2",bbox=[0,1,0,2])]))
        info, rows = extract("Q","invalid",text,dict(nodes=[]))
        self.assertEqual((info["blank"],info["invalid"]),(1,1))
        self.assertTrue(all(not v["nodes"] and v["status"]=="invalid" for v in rows.values()))
        _, rows = extract("Q","ok",'{"nodes":[],"edges":[]}',dict(nodes=[]))
        self.assertTrue(all(v==dict(status="ok",nodes=[]) for v in rows.values()))

    def test_no_repair_or_control_change(self):
        with self.assertRaises(ValueError):
            extract("Q","ok",json.dumps(dict(nodes=[FIRST])),dict(nodes=[]))
        with self.assertRaises(ValueError):
            extract("Q","ok",'{"nodes":[],"nodes":[]}',dict(nodes=[]))
        with self.assertRaises(ValueError):
            list(comparisons([]))


if __name__=="__main__":
    unittest.main()

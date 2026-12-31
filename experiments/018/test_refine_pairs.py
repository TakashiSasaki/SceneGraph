"""Keep failure denominators and directed R6 changes separate from graph accuracy."""
import unittest

from refine_pairs import compare, invalid_reasons


def graph(nodes, edges, d=(), status="ok"):
    pool = {n:("R1-Q",n) for n in "1234"}
    pool.update({n:("R2-D",n) for n in d})
    return dict(status=status, pool=pool, nodes=set(nodes), edges=set(edges), d=set(d), content="foo")


class Test(unittest.TestCase):
    def test_invalid_overlap(self):
        nodes = [dict(id="n5",kind="item",label=x) for x in ("box"," ")]
        result = dict(error="duplicate id or malformed label",data=dict(nodes=nodes))
        self.assertEqual(invalid_reasons(result),
                         dict(blank_label=1,duplicate_id=1,unknown_kind=0,unclassified_invalid=0))
        self.assertEqual(invalid_reasons({"error":"bad data"})["unclassified_invalid"],1)

    def test_edges(self):
        a = graph("1234", [("1","on","2"),("4","inside","3"),("3","on","2")])
        b = graph("1235", [("1","on","5"),("2","on","1"),("3","on","2"),("5","on","2")], "5")
        c = compare(a,b,True)
        self.assertEqual([c[k] for k in ["D_in","D_edges","lost_nodes","lost_edges","lost_endpoint",
                                        "lost_kept_endpoints","lost_kept_to_D","gained_edges"]], [1,2,1,2,1,1,1,1])

    def test_shared_ids(self):
        a,b = graph("1",[]), graph("1",[])
        b["pool"]["1"] = ("R1-G","1")
        with self.assertRaisesRegex(ValueError,"identity"):
            compare(a,b,True)
        self.assertNotIn("lost_edges",compare(a,b,False))

    def test_failed_vs_empty(self):
        a = graph("",[],status="truncated")
        b = graph("",[],"5")
        c = compare(a,b,True)
        self.assertEqual((c["pairs"],c["only_right_ok"],c["both_ok"]),(1,1,0))
        self.assertNotIn("D_in",c)
        a["status"]="ok"
        self.assertEqual(compare(a,b,True)["D_in"],1)


if __name__=="__main__":
    unittest.main()

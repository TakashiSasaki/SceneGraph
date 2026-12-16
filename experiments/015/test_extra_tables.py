import unittest

from extra_tables import pair


def example():
    def row(i,hit,both=True,rev=False):
        return dict(id=i,group="holding",hit=hit,both=both,reverse=rev,e=int(hit)+int(rev))
    a=[row("a",False,False),row("b",False),row("c",True),row("d",True,True,True)]
    b=[row("a",True,True,True),row("b",True),row("c",False,False),row("d",True)]
    c=dict(base="orig",other="alt",labels=["check"],metric="relation",images=4,
           gains=["a","b"],losses=["c"],common_both=2,gains_new_coverage=["a"],gains_already_covered=["b"],
           delta=.25,paired=dict(both=1,other_only=2,base_only=1),edge_delta=1,delta_ci95=[-.25,.75])
    return a,b,c


class TableTest(unittest.TestCase):
    def test_endpoints_and_direction(self):
        a,b,c=example()
        r=pair(a,list(reversed(b)),c)
        self.assertEqual([r[k] for k in ("gained_new_endpoints","gained_existing_endpoints","lost_endpoints")],
                         [1,1,1])
        self.assertEqual((r["unidirectional_gained"],r["unidirectional_lost"]),(2,1))
        self.assertEqual((r["before_common"],r["after_common"]),(1,2))

    def test_unscored_relation(self):
        a,b,c=example()
        c.update(metric="both_endpoints",gains=["a"],gains_already_covered=[],delta=0,
                 paired=dict(both=2,other_only=1,base_only=1),edge_delta=None)
        for r in a:
            r.update(hit=None,reverse=None)
        result=pair(a,b,c)
        self.assertEqual(result["score_after"],3)
        self.assertEqual(result["unidirectional_gained"],"-")
        self.assertEqual(result["edge_delta"],"-")

    def test_drift(self):
        a,b,c=example()
        for k,v in (("common_both",1),("gains",["d","b"]),("delta",0),("edge_delta",2)):
            with self.assertRaises(ValueError):
                pair(a,b,dict(c,**{k:v}))
        with self.assertRaises(ValueError):
            pair(a,b[:-1]+[b[1]],c)


if __name__=="__main__":
    unittest.main()

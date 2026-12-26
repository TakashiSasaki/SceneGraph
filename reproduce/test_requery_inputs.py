"""Reject mis-paired requests even if the data file and the local checksum change together."""
from copy import deepcopy
import unittest

import requery_inputs as x


class Inputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan,cls.data = x.inputs("box")

    def test_count(self):
        self.assertEqual(x.verify("box",self.plan,self.data),(3150,2580,2280))
        self.assertEqual(x.verify("desk",*x.inputs("desk")),(362,362,362))

    def test_foreign_or_missing(self):
        for wrong in [self.data[:-1],self.data[:-1]+self.data[:1]]:
            with self.assertRaises(ValueError):
                x.verify("box",dict(self.plan,ledger=x.digest(wrong)),wrong)

    def test_corruption(self):
        for field,value in (("milliseconds",20000),("wire","0"*64),("png","0"*64),("proposals",2)):
            changed = deepcopy(self.data)
            record = next(t for t in changed if t["task"].startswith("I5-G/"))
            record[field] = value
            with self.assertRaises(ValueError):
                x.verify("box",dict(self.plan,ledger=x.digest(changed)),changed)

    def test_shared_interval(self):
        from requery_contrasts import windows
        data = {m:{} for m in ("I5-Q","I5-G","I6-Q","I6-G","I6-D-Q","I6-D-G")}
        for m,records in data.items():
            for i in range(420 if m.startswith("I5") else 0,570):
                ok = i>=420 and not (i==569 and m=="I5-Q")
                records[i] = dict(time=round(100*i/3),status="ok" if ok else "invalid",observations=int(ok),
                                  parents=0,unknown_with_parent=0,seconds=.5,attempt=m+str(i),
                                  wire=m[-1]+str(i),text="x" if ok else "y",normalized="[]" if ok else "NA")
        parts, checks = windows(data)
        self.assertEqual(len(parts),10)
        self.assertEqual(sum(r["frames"] for r in parts),2580)
        self.assertEqual(checks[0],dict(model="Q",total=150,text_equal=149,state_equal=149,both_ok=149,
                                        same_list=149,only_i5=0,only_i6=1))
        data["I5-Q"][569]["attempt"] = data["I6-Q"][569]["attempt"]
        with self.assertRaises(ValueError):
            windows(data)
        del data["I5-Q"][569]
        with self.assertRaises(ValueError):
            windows(data)

    def test_literal_parent_is_only_a_diagnostic(self):
        from requery_contrasts import parent_fields
        empty = dict(parent="",parent_bbox=[0]*4,predicate="unknown")
        item = dict(empty,parent=" UnKnown ")
        self.assertEqual(parent_fields([empty]),"unnamed")
        self.assertEqual(parent_fields([item,empty]),"literal_zero_unknown")
        self.assertEqual(parent_fields([dict(item,parent_bbox=[1,2,3,4])]),"literal_with_box")
        self.assertEqual(parent_fields([dict(item,predicate="inside")]),"literal_with_relation")
        self.assertEqual(parent_fields([dict(item,parent="shelf"),item]),"other_text")
        self.assertEqual(item["parent"]," UnKnown ")

    def test_window(self):
        old = deepcopy(self.plan)
        old["anchors"][0]["stop"] += 1
        with self.assertRaises(ValueError):
            x.verify("box",old,self.data)


if __name__=="__main__":
    unittest.main()

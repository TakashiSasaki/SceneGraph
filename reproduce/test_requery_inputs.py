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

    def test_window(self):
        old = deepcopy(self.plan)
        old["anchors"][0]["stop"] += 1
        with self.assertRaises(ValueError):
            x.verify("box",old,self.data)


if __name__=="__main__":
    unittest.main()

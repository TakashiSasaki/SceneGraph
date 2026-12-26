"""The number of rows in a grid differs from the number of model invocations."""
import unittest
from verification_load import forecast, observed


def parent_case(*states):
    return [dict(id="i",condition=k,outcome=x,nodes=n) for k,(x,n) in
            zip(("R1-Q","R1-G","R2-D"),states,strict=True)]


class TestCalls(unittest.TestCase):
    def predict(self,rows):
        return forecast(rows,1,dict(Q=2.,G=3.))

    def test_missing_beats_empty(self):
        data = self.predict(parent_case(("invalid",0),("ok",0),("ok",0)))
        valid = [x["task"] for x in data if x["branch"]=="no_candidates"]
        self.assertEqual(valid,["R3-Q/i","R3-G/i","R4-G/i"])
        self.assertEqual(sum(x["branch"]=="upstream_failed" for x in data),5)
        self.assertFalse(sum(x["seconds"] for x in data))

    def test_dino_augments_without_replacing_parents(self):
        data = self.predict(parent_case(("ok",0),("ok",0),("ok",1)))
        self.assertEqual([x["task"] for x in data if x["branch"]!="call"],["R6-noD-Q/i","R6-noD-G/i"])
        self.assertEqual(sum(x["seconds"] for x in data),15.)
        result = [dict(task=x["task"],kind="reply" if x["branch"]=="call" else x["branch"],seconds=2.)
                  for x in data]
        self.assertEqual(observed(data,result)[1],12.)
        result[1]["kind"]="reused"
        self.assertEqual(observed(data,result)[1],10.)
        result[1]["kind"]="upstream_failed"
        with self.assertRaises(ValueError):
            observed(data,result)

    def test_coverage(self):
        data = parent_case(("ok",1),("ok",1),("ok",1))
        for rows in (data[1:],data+data[:1],data[:2]+data[:1]):
            with self.assertRaises(ValueError):
                self.predict(rows)
        expected = self.predict(data)
        with self.assertRaises(ValueError):
            observed(expected,[])


if __name__=="__main__":
    unittest.main()

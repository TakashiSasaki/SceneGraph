from copy import deepcopy
import unittest
import trace_pairs as audit
import sample_pairs as plan


class StoragePairs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, cls.traces, cls.inputs = plan.plan()
        cls.values, cls.clock = audit.records()

    def test_registration(self):
        self.assertEqual(len(self.cases),3072)
        self.assertEqual(sum(len(r["dependencies"]) for (c,i,v),r in self.inputs.items() if v=="original"),9402)
        self.assertEqual(len(self.clock),9556)
        self.assertEqual(len(self.values),4778)

    def test_no_candidate_leakage(self):
        g = self.inputs["Q+D/plain","p05","original"]["graph"]
        before = plan.choose(g["nodes"],[1024,768])
        anonymous = [dict(id=n["id"],bbox=n["bbox"]) for n in g["nodes"]]
        self.assertEqual(before,plan.choose(anonymous,[1024,768]))
        self.assertLess(len(before[0]["priority"]),len(before[0]["all"]))

    def test_empty_and_singleton(self):
        for ns in ([],[dict(id="n1",bbox=[0,0,1,1])]):
            sets,_,_ = plan.choose(ns,[400,300])
            self.assertEqual(set(plan.METHODS),set(sets))
            self.assertFalse(any(sets.values()))

    def test_missing_and_foreign_pairs(self):
        x = next(r for r in self.cases if r["condition"]=="Q+D/plain" and r["image"]=="p05")
        entry = deepcopy(self.inputs[x["condition"],x["image"],x["variant"]])
        a = self.traces[x["source"]]
        audit.selection(x,entry,a,self.values)
        k = entry["dependencies"].pop()
        with self.assertRaisesRegex(ValueError,"missing pair"):
            audit.selection(x,entry,a,self.values)
        entry["dependencies"].append(k)
        other = dict(self.values)
        other[k] = dict(other[k],image="p06")
        with self.assertRaisesRegex(ValueError,"foreign call"):
            audit.selection(x,entry,a,other)

    def test_pair_mapping_reversal(self):
        for v in plan.VARIANTS:
            x = next(r for r in self.cases if r["variant"]==v and r["condition"]=="Q+D/plain" and r["image"]=="p05")
            record = deepcopy(self.inputs[x["condition"],x["image"],v])
            e = record["graph"]["edges"][0]
            e["predicate"]="invalid"
            with self.assertRaisesRegex(ValueError,"unsupported edge"):
                audit.selection(x,record,self.traces[x["source"]],self.values)


if __name__=="__main__":
    unittest.main()

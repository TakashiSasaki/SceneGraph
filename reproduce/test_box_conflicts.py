"""Guard the K4 control, including the first real ambiguous parent graph."""
from copy import deepcopy
import unittest

import box_conflicts as b
from tum_lookup import write_or_verify


class IndependentControl(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parts=b.unique(b.read_rows(b.box.LEX,"indexes"),"sample","condition")
        cls.frames=b.box.inputs()[1]
        data=b.read_rows(b.box.DEST,"predictions")
        cls.look=b.defaultdict(dict)
        for row in data:
            cls.look[row["frame_id"]][row["condition"]]=row

    def check(self,part):
        idx=part["index"]
        data=[e for group in idx["entities"].values()for e in group]
        b.compare_k4.verify_independent(data,part["associations"],part["problems"],idx)

    def test_baseline_and_all_conflicts(self):
        write_or_verify(b.box.DEST,b.records(),False)
        for c in b.compare.ALL:
            self.check(self.parts["K4",c])

    def test_old_check_fails_for_conflict_only(self):
        args=b.box.CLIP,self.frames,self.look,"R1-G","K4"
        with self.assertRaisesRegex(ValueError,"K4 tracking"):
            b.compare.partition(*args)
        part=b.compare_k4.partition(*args)
        self.assertEqual(part["problems"]["multiple_parents"],1)
        self.assertEqual(len(part["index"]["entities"]),67)
        self.assertEqual(len(part["associations"][0]["conflicts"]),4)

    def test_reject_even_unaccepted_tracking(self):
        part=deepcopy(self.parts["K4","R1-G"])
        part["associations"].append(dict(accepted=False))
        with self.assertRaisesRegex(ValueError,"tracking"):
            self.check(part)

    def test_reject_merged_history(self):
        part=deepcopy(self.parts["K4","R1-G"])
        entries=part["index"]["entities"]
        first,second=list(entries)[:2]
        entries[first].extend(entries.pop(second))
        with self.assertRaisesRegex(ValueError,"reused"):
            self.check(part)

    def test_reject_missing_or_reassigned_conflict(self):
        part=deepcopy(self.parts["K4","R1-G"])
        row=part["associations"].pop()
        with self.assertRaisesRegex(ValueError,"accounting"):
            self.check(part)
        part["associations"].append(row)
        key="track."+row["frame_id"]+"."+row["local_id"]
        part["index"]["entities"][key][0]["parent_id"]=row["conflicts"][0][1]
        with self.assertRaisesRegex(ValueError,"assigned"):
            self.check(part)

    def test_no_cross_frame_parents(self):
        part=deepcopy(self.parts["K4","R1-G"])
        row=part["associations"][0]
        row["conflicts"][0][1]=next(k for k in part["index"]["entities"]if row["frame_id"]not in k)
        with self.assertRaisesRegex(ValueError,"cross-frame"):
            self.check(part)

    def test_no_old_record_changed(self):
        for k,c in (("K0","R1-G"),("K1","R1-G"),("K2","R1-G"),("K4","R2-D")):
            args=b.box.CLIP,self.frames,self.look,c,k
            self.assertEqual(b.compare.partition(*args),b.compare_k4.partition(*args))


if __name__=="__main__":
    unittest.main()

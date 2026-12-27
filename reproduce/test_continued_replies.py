import unittest
from copy import deepcopy
import csv
import io

import continued_replies as c
from reply_evidence import COST
from tum_lookup import read_rows


class Comparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.name="box-anchor-v1"
        t,r,_=c.time.get_data()
        cls.tasks=[x for x in t if x["run"]==cls.name]
        cls.raw={k:v for k,v in r.items() if k[0]==cls.name}
        cls.data=[x for x in read_rows(COST.parent/"box-anchors","predictions")if x["run_id"]==cls.name]
        cls.counts=(8,8,96)

    def test_repeated_input_and_continued_task(self):
        output=c.profiles(self.name,self.tasks,self.raw,self.data,self.counts)
        sub=list(csv.DictReader(io.StringIO(output["cohorts.tsv"].decode()),delimiter="\t"))
        self.assertEqual(len(sub),24)
        old=[r for r in sub if r["sample"]=="continued"]
        self.assertEqual(len(old),12)
        self.assertEqual(sum(int(r["calls"])for r in old),63)
        err=list(csv.DictReader(io.StringIO(output["errors.tsv"].decode()),delimiter="\t"))
        self.assertEqual(sum(int(r["upstream"])for r in err),33)
        self.assertEqual(sum(int(r["truncated"])for r in err),9)

    def test_lost_frame(self):
        with self.assertRaisesRegex(ValueError,"output count|incomplete registration"):
            c.profiles(self.name,self.tasks,self.raw,self.data[:-1],self.counts)

    def test_truncated_caption_is_not_an_observation(self):
        rows=deepcopy(self.data)
        row=next(t for t in rows if t["condition"]=="R0-Q" and t["outcome"]=="truncated")
        self.assertEqual(row["text"],"")
        row["text"]="unverified contents"
        with self.assertRaisesRegex(ValueError,"caption changed"):
            c.profiles(self.name,self.tasks,self.raw,rows,self.counts)

    def test_failed_upstream_is_not_a_call(self):
        copied=deepcopy(self.tasks)
        next(t for t in copied if t["kind"]=="upstream_failed")["kind"]="no_candidates"
        with self.assertRaisesRegex(ValueError,"earlier task"):
            c.profiles(self.name,copied,self.raw,self.data,self.counts)


if __name__=="__main__":
    unittest.main()

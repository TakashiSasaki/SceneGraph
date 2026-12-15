import unittest
from copy import deepcopy
from local_compare.records import Archive
import household_repeat_review as t


class Repeat(unittest.TestCase):
    def setUp(self):
        self.trial=Archive(t.HERE/"runs"/t.NAME)
        self.scope=t.plan()

    def test_whole_run(self):
        rows=list(t.inspect_rows(self.trial,self.scope,"repeat"))
        self.assertEqual(len(rows),24)
        self.assertEqual(sum(r["variant"]=="penalty" for r in rows),12)

    def test_mismatched(self):
        original=self.trial.evidence
        for key in ("repeat_last_n","repeat_penalty","seed","max_tokens"):
            def broken(tid):
                result=deepcopy(original(tid))
                if "-penalty/" in tid:
                    del result[0]["settings"][key]
                return result
            self.trial.evidence=broken
            with self.assertRaisesRegex(ValueError,"not comparable"):
                list(t.inspect_rows(self.trial,self.scope,"repeat"))

    def test_payload(self):
        original=self.trial.evidence
        def corrupt(tid):
            result=deepcopy(original(tid))
            result[1]["payload_sha256"]="a"*64
            return result
        self.trial.evidence=corrupt
        with self.assertRaisesRegex(ValueError,"wrong wire data"):
            list(t.inspect_rows(self.trial,self.scope,"repeat"))


if __name__=="__main__":
    unittest.main()

import copy
from pathlib import Path
import tempfile
import unittest
import launch_plan as p


class TestRegistration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ev,cls.rows,cls.scopes = p.b.bindings(False)

    def test_selected(self):
        a = p.protocol(self.ev,self.rows,self.scopes)
        self.assertEqual(p.packed(a)+b"\n",p.PREVIEW.read_bytes())
        self.assertEqual(a["test_extensions"]["sample_ids"],self.scopes["sample20"])
        self.assertEqual(a["test_extensions"]["mode"],"pending_review")
        self.assertEqual(a["review_scope"],"all")
        self.assertEqual(len(a["test_extensions"]["sample_ids"]),20)

    def test_drift(self):
        altered = copy.deepcopy(self.ev)
        altered["bundle"]["parent"]["images"] = 59
        with self.assertRaises(ValueError):
            p.protocol(altered,self.rows,self.scopes)
        scopes = copy.deepcopy(self.scopes)
        scopes["sample20"].reverse()
        with self.assertRaises(ValueError):
            p.protocol(self.ev,self.rows,scopes)

    def test_commands(self):
        for band in ([],["A-OQ-PQ","B-JQ-PQ"]):
            text = p.plan(band).decode()
            self.assertEqual(bool(band),"budget test-v1" in text)
            self.assertEqual(text.count("core test-v1 test"),2)
            self.assertEqual(len(set(text.splitlines())),len(text.splitlines()))
            with tempfile.TemporaryDirectory() as tmp:
                src = Path(tmp)/"jobs.txt"
                p.verify_file(src,text.encode(),True)
                p.verify_file(src,text.encode(),False)
                with self.assertRaises(ValueError):
                    p.verify_file(src,b"wrong",True)

if __name__=="__main__":
    unittest.main()

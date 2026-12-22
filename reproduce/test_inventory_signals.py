"""Offline test of prefix timing and incomplete-label detection."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import inventory_signals as aud


class PrefixTests(unittest.TestCase):
    def test_truncated(self):
        p='{"label":"'
        f=aud.features(p+"desk "*120)
        self.assertEqual((f["early"],f["main"],f["strict"]),tuple(len(p)+n for n in (128,256,512)))
        self.assertEqual((f["field"],f["label_number"],f["remaining"]),("label",1,600-256))
        self.assertEqual(aud.features('[{"label":"box"},{"label":"open')["label_number"], 2)

    def test_not_a_verdict(self):
        self.assertIsNone(aud.features('{"label":"small box"}')["main"])
        x=aud.features(json.dumps(dict(label="word "*100)))
        self.assertIsNotNone(x["main"])
        self.assertEqual(x["field"], "-")
        self.assertEqual(aud.features('{"color":"black')["field"], "color")
        self.assertEqual(aud.features('{"label":"box",')["field"], "other")

    def test_missing_and_wrong_body(self):
        with TemporaryDirectory() as temp:
            folder=Path(temp).resolve()
            t=dict(task="G/24/x",attempt="c"*32,tokens=None,text=None,response=None,outcome="failed")
            result=aud.measure(folder,[t])
            self.assertIsNone(result[0]["main"])
            self.assertIsNone(result[0]["length"])
            self.assertEqual(len(aud.table(result).splitlines()),2)
            path=folder/"raw"/"cc"/t["attempt"]/"response.bin"
            path.parent.mkdir(parents=True)
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"changed raw"):
                aud.measure(folder,[dict(t,text="bad",response="x")])


if __name__=="__main__":
    unittest.main()

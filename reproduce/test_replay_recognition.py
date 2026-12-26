"""Check frozen recognition messages, including failure handling."""
from copy import deepcopy
from pathlib import Path
import gzip
import json
import unittest

import replay_recognition as replay
import diagnose_recognition as d

SAMPLE = Path(__file__).resolve().parent/"inventory/recognition/box-scene"


class Messages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = d.from_table(SAMPLE/"tasks.tsv")
        with gzip.open(SAMPLE/"responses.jsonl.gz","rb") as f:
            cls.messages = list(map(json.loads,f))

    def test_replay(self):
        self.assertEqual(replay.validate(self.messages,self.table),(176,44))
        replay.replay(SAMPLE)

    def test_reject_mismatch(self):
        with self.assertRaises(ValueError):
            replay.validate(self.messages[:-1],self.table)
        with self.assertRaises(ValueError):
            replay.validate(self.messages[::-1],self.table)
        for field in ("raw","prompt","image_sha256"):
            messages = self.messages.copy()
            msg = messages[0] = deepcopy(messages[0])
            if field=="raw":
                msg["raw"]+=" "
            elif field=="prompt":
                msg["request"][field]+=" altered"
            else:
                msg["request"][field]="b"*64
            with self.subTest(field=field), self.assertRaises(ValueError):
                replay.validate(messages,self.table)

    def test_empty_and_failed_graphs(self):
        idx = {(x["run"],x["condition"]):x for x in d.summarize(self.table)}
        q = idx["scene-v1","R1-Q"]
        g = idx["scene-v1","R1-G"]
        self.assertEqual((q["graph_replies"],q["empty"],q["nodes"],q["edges"]),(36,32,12,7))
        self.assertEqual((g["graph_replies"],g["empty"],g["nodes"],g["edges"]),(17,1,69,54))
        self.assertEqual((g["invalid"],g["invalid_all_blank"],g["truncated"]),(15,11,4))
        self.assertEqual(idx["box-anchor-v1","R1-Q"]["truncated_with_self"],3)


if __name__=="__main__":
    unittest.main()

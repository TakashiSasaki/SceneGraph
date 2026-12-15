"""Offline tests. No experiment runner or output modification."""
from collections import Counter
import json
import unittest

import audit
import collect


class AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snapshot = collect.collect()
        cls.entries = audit.reconcile(cls.snapshot)

    def test_append_and_sequence(self):
        data = b'{"event_seq":1,"task_id":"a","state":"planned"}\n{"event_seq":2,"task_id":"a","state":"running"}\n{'
        committed = collect.unpack(data,True)
        self.assertEqual(collect.task_table(committed)["a"]["state"],"running")
        with self.assertRaises(ValueError):
            collect.unpack(data)
        with self.assertRaises(ValueError):
            collect.task_table(committed[1:])

    def test_not_measured(self):
        self.assertEqual(len(self.entries),501)
        self.assertEqual(Counter(r["split"] for r in self.entries),{"development":270,"independent":231})
        for r in self.entries:
            self.assertNotIn("完了",r["判定"])
            if r["split"]=="independent":
                self.assertEqual(r["関連記録"],"-")
                self.assertEqual(r["判定"],"独立実写不足")
            if r["recognition"] in ("R3","R4") and r["variant"].endswith("-local"):
                self.assertEqual(r["範囲"],"未接続")

    def test_media_counts(self):
        data = self.snapshot["materials"]["inventory"]
        self.assertEqual(sum(data[k]["clips"] for k in ("ego","tum","external"))+data["storage"]["recordings"],30)
        self.assertEqual((data["storage"]["sample"],data["storage"]["input"]),(59,54))
        self.assertEqual(data["public"]["input"],38)
        self.assertEqual(len(data["synthetic"]["inventory"]),8)
        self.assertEqual(data["synthetic"]["questions"],80)
        self.assertFalse(data["external"]["physical_independence"])

    def test_no_credit_from_other_split(self):
        one = {"runs":{"outside":dict(path="independent_media/scene_probe/runs/scene-v1",
                                     dataset="ego",outputs={"R1-Q":{"ok":12}})}}
        self.assertEqual(audit.exports(one,["R1-Q"],"K2"),"-")
        one["runs"]["dev"]=dict(path="runs/a",dataset="ego",outputs={"R6-withD-Q":{"ok":2}})
        self.assertEqual(audit.exports(one,["R6-withD-Q","R6-withD-G"],"K2"),"-")
        one["runs"]["other"]=dict(path="runs/b",dataset="ego",selection="complement-xxx",
                                  outputs={"R1-Q":{"ok":510}})
        self.assertEqual(audit.exports(one,["R1-Q"],"K2"),"-")

    def test_outcomes(self):
        for row in self.snapshot["runs"].values():
            self.assertEqual(row["terminal"]+row["open"],row["logical"])
            self.assertLessEqual(row["success"],row["terminal"])
            self.assertEqual(sum(sum(x.values()) for x in row["outputs"].values()),row["exported"])
        tum = self.snapshot["runs"]["tum-pilot-v1"]
        self.assertEqual(tum["open"],0)
        self.assertLess(tum["success"],tum["terminal"])
        qa = self.snapshot["runs"]["storage-qa-v1"]
        self.assertEqual((qa["logical"],qa["starts"],qa["states"]["reused"]),(60,54,6))

    def test_saved_render(self):
        self.assertEqual(audit.products(self.snapshot),audit.products(json.loads(collect.packed(self.snapshot))))
        for path in ("../other","a/b","..","a.txt"):
            with self.assertRaises(ValueError):
                audit.destination(path)


if __name__=="__main__":
    unittest.main()

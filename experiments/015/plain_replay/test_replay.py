import json
import unittest
import replay


class Aliases(unittest.TestCase):
    def test_aliases_keep_axes_and_direction(self):
        raw = {"nodes":[{"type":"person", "id":"n1", "bbox":[0,100,500,900]},
                        {"type":"hat", "id":"n2", "bbox":[50,200,220,450]}],
               "edges":[{"from":"n1", "predicate":"wearing", "to":"n2"}]}
        for m in ("Q","G"):
            rows = {k:replay.parse(m,json.dumps(raw),k,"ok") for k in replay.MODES}
            self.assertEqual(rows["strict"]["status"], "invalid")
            self.assertEqual(rows["edges"]["status"], "invalid")
            self.assertFalse(rows["nodes"]["edges"])
            self.assertEqual(rows["both"]["edges"], [dict(subject_id="J"+m+"/n1",predicate="wearing",object_id="J"+m+"/n2")])
            self.assertEqual(rows["both"]["nodes"][0]["bbox"],[0,.1,.5,.9] if m=="Q" else [.1,0,.9,.5])

    def test_do_not_invent_missing_parts(self):
        self.assertEqual(replay.parse("Q",'{"nodes":[{"id":"n1","type":"hat"}],"edges":[]}',"both","ok")["status"],"invalid")
        self.assertEqual(replay.parse("G",'{"nodes":[{"id":"n1"}],"edges": [',"both","truncated")["status"],"truncated")
        raw = {"nodes":[{"type":"hat","label":"dog"}],
               "edges":[{"from":"n2","to":"n1","subject_id":"n1"}]}
        self.assertEqual(replay.alias(raw,"both"),raw)


if __name__ == "__main__":
    unittest.main()

"""Check the P7 review with source responses only. No model or network access."""
import base64
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import p7_review as viewer
from p7_review import case, log, p7


class TestReview(unittest.TestCase):
    def test_two_archived_replies(self):
        jobs, ref = p7.design()
        sample = {k: v for k, v in jobs.items() if k.startswith("G/registered-same/")}
        with TemporaryDirectory() as d:
            folder = Path(d).resolve()
            results = dict(rows=[], config_sha256="test")
            for i, (task, (meta, _, _, nodes)) in enumerate(sample.items()):
                unique = format(i, "032x")
                path = p7.selected(folder, {"selected_attempt_id": unique})
                path.mkdir(parents=True)
                out = log.read(case.DIR / (meta["view"]+"-output.json"))
                log.write(path/"output.json", out)
                reply = out["result"]
                results["rows"].append(dict(task=task, outcome=out["outcome"], attempt=unique,
                    seconds=reply["seconds"], reason=reply.get("error"),
                    result=p7.interpret("G", reply, nodes, ref)))
            data, table = viewer.collect(folder, sample, ref, results)
            scores = list(csv.DictReader(table.decode().splitlines(), delimiter="\t"))
            self.assertEqual([x["outcome"] for x in scores], ["invalid", "ok"])
            self.assertGreater(int(scores[0]["blank"]), 0)
            self.assertEqual(scores[1]["incoming"], "1")
            self.assertEqual(scores[1]["unique"], "0")
            self.assertIn(p7.TARGET, data["original"]["global"]["blank"])
            self.assertEqual(data["original"]["local"]["incoming"][0]["subject_id"], "n901")
            for sha, uri in data["images"].items():
                self.assertEqual(log.digest(base64.b64decode(uri.split(",")[1])), sha)
            self.assertEqual(set(data["tasks"]), set(sample))
            body = viewer.render(data)
            self.assertEqual(body, viewer.render(data))
            self.assertNotIn(b"__P7_DATA__", body)
            with self.assertRaises(ValueError):
                viewer.collect(folder, sample, ref, dict(results, rows=results["rows"][:1]))

    def test_text_does_not_end_script(self):
        sample = {"text": "</script><a href='x'>X</a>&"}
        doc = viewer.render(sample).decode()
        content = doc.split('<script id="data" type="application/json">')[1].split("</script>")[0]
        self.assertNotIn("<", content)
        self.assertEqual(json.loads(content), sample)

    def test_duplicate_and_blank_are_independent(self):
        row = dict(id="n10", label="", kind="item")
        flags = viewer.diagnostics(dict(data={"nodes": [row, dict(row, label="one")]}), False)
        self.assertEqual(flags, dict(blank=["n10"], duplicates=["n10"], incoming=[], bad_kind=[]))


if __name__ == "__main__":
    unittest.main()

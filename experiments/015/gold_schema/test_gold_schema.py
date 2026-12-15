"""CPU fixtures. All mock HTTP calls and fake journals stay under gold_schema/.local."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

import gold_probe as cli
import gold_plan as gp
from gold_scores import replay, tables
from test_schema import Client, GOOD, job_fixture


def sample(ident):
    j = job_fixture()
    j["unit"]["gt"]["id"] = ident
    base = dict(j["base"], case="Q/"+ident, ident=ident, run="parent", arm="original",
                started="earlier", server="Q-111111111111", split="dev8", attempt="mock-first",
                raw_file="unused", raw_sha256="fixture", request_sha256="unused",
                wire_sha256=j["ticket"]["transport"]["canonical_sha256"])
    return dict(j, base=base)


class GoldTest(unittest.TestCase):
    def setUp(self):
        root = gp.HERE/".local"
        root.mkdir(exist_ok=True)
        tmp = TemporaryDirectory(dir=root)
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.plan = [sample("fixture1"),sample("fixture2")]
        self.work = gp.schedule(self.plan)
        self.cfg = dict(run=self.tmp.name, planned=len(self.work))
        gp.write(self.tmp/"manifest.json", dict(run_id=self.tmp.name, config=self.cfg,
                 config_sha256=gp.digest(self.cfg), experiment=gp.EXPERIMENT))
        self.log = cli.Journal(self.tmp, gp.digest(self.cfg))
        cli.reserve(self.log, self.work)

    def trial(self, replies):
        client = Client(self.tmp, replies)
        for j in self.work:
            cli.execute(self.log, client, j)
        count = client.calls
        opened = cli.Journal(self.tmp, gp.digest(self.cfg))
        cli.reserve(opened, self.work)
        for j in self.work:
            cli.execute(opened, client, j)
        self.assertEqual(client.calls, count)
        return replay(self.tmp, self.cfg, self.work)

    def test_order(self):
        self.assertEqual(self.work, gp.schedule(self.plan[::-1]))
        self.assertEqual(Counter(j["ticket"]["arm"] for j in self.work[::2]),
                         {"repeat":1, "subject_first":1})
        self.assertRaises(ValueError, gp.schedule, self.plan[:1])
        self.assertRaises(ValueError, gp.schedule, [self.plan[0]]*2)
        self.assertRaises(ValueError, cli.reserve, self.log, self.work[::-1])

    def test_one_difference(self):
        for j in self.work:
            t = j["ticket"]
            a,b,info = gp.prepare(j["spec"],j["unit"]["data"],t["arm"])
            self.assertEqual(json.loads(a),json.loads(b))
            self.assertEqual(a == b,t["arm"] == "repeat")
            self.assertEqual(gp.digest(a),t["reference"]["wire_sha256"])
            self.assertEqual(info["after"]["fields"]["edges"],gp.KEYS[t["arm"]])
            if a != b:
                gp.wire.verify_diff(a,b)
            self.assertNotIn(t["ident"],b.decode())
            self.assertNotIn("source_scope",b.decode())

    def test_wrong_unchanged_metadata(self):
        j = next(x for x in self.work if x["ticket"]["arm"] == "repeat")
        wrong = dict(j, req=dict(j["req"], transport=dict(j["ticket"]["transport"], bytes=0)))
        client = Client(self.tmp,[GOOD])
        self.assertRaises(ValueError, gp.send, client, self.tmp, wrong)
        self.assertEqual(client.calls,0)

    def test_change_and_drift(self):
        responses = [GOOD if j["ticket"]["arm"] == "subject_first" else
                     (j["base"]["raw_text"],"stop") for j in self.work]
        rows = self.trial(responses)
        data, groups = tables(self.cfg,self.work,rows)
        totals = groups["Q/dev8"]
        self.assertEqual(totals["scores"]["subject_first"]["correct"],2)
        self.assertEqual(totals["contrasts"]["repeat__subject_first"]["counts"]["pure_reversal"],2)
        self.assertEqual(totals["contrasts"]["original__repeat"]["rates"]["edges_changed"],
                         dict(changed=0, compared=2, rate=0.0))
        self.assertEqual(len(data["changes.jsonl"].splitlines()),6)
        self.assertEqual(len(data["responses.jsonl"].splitlines()),6)
        folder = self.tmp/"test-report"
        gp.scoring.fix(folder,data,False)
        gp.scoring.fix(folder,data,True)
        self.assertRaises(ValueError,tables,self.cfg,self.work,rows[::-1])
        self.assertRaises(ValueError,tables,self.cfg,self.work,rows[:-1])
        wire = next(self.tmp.rglob("wire.bin"))
        wire.write_bytes(b"tampered")
        self.assertRaises(ValueError,replay,self.tmp,self.cfg,self.work)

    def test_direction_spontaneous_change(self):
        rows = self.trial([GOOD]*4)
        _, groups = tables(self.cfg,self.work,rows)
        contrasts = groups["Q/all"]["contrasts"]
        self.assertEqual(contrasts["original__repeat"]["rates"]["hit_changed"]["rate"],1)
        self.assertEqual(contrasts["repeat__subject_first"]["rates"]["hit_changed"]["rate"],0)

    def test_empty_and_interrupted(self):
        rows = self.trial([('{"edges":[]}',"stop")]*2+[(GOOD[0][:-2],"length"),b"not json"])
        self.assertEqual([r["first_status"] for r in rows],["ok","ok","truncated","invalid"])
        _, groups = tables(self.cfg,self.work,rows)
        stats = groups["Q/dev8"]["contrasts"]["repeat__subject_first"]
        self.assertEqual(stats["rates"]["edges_changed"],dict(changed=0,compared=1,rate=0.0))
        self.assertIsNone(stats["rates"]["first_key_changed"]["rate"])
        self.assertEqual(stats["counts"]["comparable"],1)

    def test_first_error_and_invalid_edge(self):
        rows = self.trial([TimeoutError("test"), GOOD,
                           (GOOD[0].replace('"B"','"A"'),"stop"), GOOD,
                           (GOOD[0].replace('"B"','"Z"'),"stop")])
        self.assertEqual((rows[0]["first_status"],rows[0]["last_status"]),("failed","ok"))
        self.assertFalse(rows[0]["hit"])
        self.assertIsNone(rows[0]["wire_sha256"])
        self.assertEqual([rows[i]["issues"][0]["reason"] for i in [1,3]],["self","unknown"])
        _, groups = tables(self.cfg,self.work,rows)
        stats = groups["Q/all"]["contrasts"]["repeat__subject_first"]
        self.assertEqual(stats["rates"]["edges_changed"],dict(changed=0,compared=0,rate=None))

    def test_reject_missing_and_wrong_order(self):
        client = Client(self.tmp,[GOOD]*4)
        cli.execute(self.log,client,self.work[1])
        self.assertRaises(ValueError,replay,self.tmp,self.cfg,self.work)
        self.assertRaises(ValueError,cli.reserve,self.log,self.work)
        for j in self.work:
            cli.execute(self.log,client,j)
        self.assertRaises(ValueError,replay,self.tmp,self.cfg,self.work)

    def test_saved_plan(self):
        folder = gp.HERE/"preflight"
        cfg = gp.read(folder/"config.json")
        tickets = list(gp.stream_rows(folder/"requests.jsonl"))
        self.assertEqual(gp.digest(gp.lines(tickets)),cfg["requests_sha256"])
        self.assertEqual(len(tickets),160)
        self.assertEqual(len({(t["model"],t["transport"]["wire_sha256"]) for t in tickets}),160)
        counts = Counter((t["model"],t["split"],t["arm"],t["slot"]) for t in tickets)
        self.assertEqual(len(counts),16)
        for (_,split,_,_), n in counts.items():
            self.assertEqual(n,4 if split=="dev8" else 16)
        for a,b in zip(tickets[::2],tickets[1::2],strict=True):
            for k in ("case","reference","meta_sha256","crop_sha256","prompt_sha256","spec_sha256"):
                self.assertEqual(a[k],b[k])
            self.assertEqual([a["slot"],b["slot"]],[1,2])
            self.assertNotEqual(a["arm"],b["arm"])


if __name__ == "__main__":
    unittest.main()

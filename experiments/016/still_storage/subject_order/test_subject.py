"""Offline controls. No network and no writes to a research run."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import infer as n
import score


class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg, cls.images, cls.links, cls.graphs, cls.deps, cls.tickets = n.load()

    def test_scope(self):
        self.assertEqual(len(self.graphs), 288)
        self.assertEqual(len(self.tickets), 4829)
        self.assertEqual(set(self.links), set().union(*map(set, self.deps.values())))
        self.assertEqual(len({(t["model"],t["wire_sha256"]) for t in self.tickets}), 4082)
        self.assertEqual(len({(t["model"],t["wire_sha256"],t["mapping"]) for t in self.tickets}), 4829)

    def test_replay_wire(self):
        for group in n.EXPECTED:
            t = next(t for t in self.tickets if t["model"]+t["stage"] == group)
            copy, req, raw, body, prev = n.material(self.cfg, self.images, self.links[t["id"]])
            self.assertEqual(t, copy)
            k = t["id"]
            parent = n.SOURCE/self.links[k]["path"]
            original = parent.with_name("response.bin").read_bytes()
            self.assertEqual(n.digest(json.loads(body)), t["original_sha256"])
            self.assertNotEqual(n.digest(body), t["original_sha256"])
            edge = json.loads(body)["response_format"]["json_schema"]["schema"]["properties"]["edges"]["items"]
            self.assertEqual(list(edge["properties"]), ["subject_id","predicate","object_id"])
            with TemporaryDirectory() as tmp:
                run = Path(tmp)/"offline"
                server = n.wire.vision.Server(t["model"], run)
                server.url = "http://offline.invalid"
                baseline = n.read(parent)["result"]
                for name in ("start.json","props.json"):
                    n.write(server.folder/name, (n.SOURCE/"servers"/baseline["server"]/name).read_bytes())
                sent = []
                def stub(url, data, **kwargs):
                    sent.append(data)
                    return SimpleNamespace(request=SimpleNamespace(body=data), content=original, status_code=200,
                                           json=lambda:json.loads(original), ok=True)
                server.client.post = stub
                fp = n.digest(self.cfg)
                n.write(run/"manifest.json", dict(config=self.cfg, config_sha256=fp, run_id=run.name))
                log = n.Journal(run, fp)
                log.plan(k, group, t["stage"], t["unit"], inputs=[t["parent"]], meta=n.meta(t))
                def send(folder):
                    return n.invoke(server, folder, req, raw, body, t["stage"])
                log.execute(k, req, send, cacheable=False)
                log.execute(k, req, send, cacheable=False)
                server.client.close()
                self.assertEqual(sent, [body])
                self.assertEqual(log.result(k)["edges"], prev)
                self.assertEqual(n.pending(log, [t], t["model"]), [])
                snap = score.Snapshot(run)
                with patch.object(score, "RUN", run):
                    current, proof = score.child(snap, log.artifacts, t, req, raw, body)
                    self.assertEqual(current, prev)
                    self.assertEqual(proof["parent"], t["attempt"])

                    (run/proof["folder"]/"wire.bin").write_bytes(n.packed(json.loads(body)))
                    with self.assertRaises(ValueError):
                        score.child(snap, log.artifacts, t, req, raw, body)

    def test_incomplete_not_sent(self):
        t = self.tickets[0]
        log = SimpleNamespace(tasks={t["id"]:{"state":"running"}}, tries={t["id"]:[{}]})
        with self.assertRaises(ValueError):
            n.pending(log,[t],t["model"])

    def test_invalid_answer(self):
        with patch.object(n.wire,"send",return_value={"_outcome":"truncated"}):
            self.assertEqual(n.invoke(None,None,{},None,None,"P"), {"_outcome":"truncated"})
        with patch.object(n.wire,"send",side_effect=TimeoutError):
            with self.assertRaises(RuntimeError):
                n.invoke(None,None,{},None,None,"P")

    def test_failure_and_provenance(self):
        graph = dict(outcome="ok",nodes=[{"id":"a"},{"id":"b"}],edges=[])
        link = dict(subject_id="a",object_id="b",predicate="inside")
        other = dict(subject_id="b",object_id="a",predicate="inside")
        both = n.assemble(graph,["x","y"],{"x":[link],"y":[link,other]})
        self.assertEqual(both["edges"],[dict(link,via="x"),dict(other,via="y")])
        failed = n.assemble(graph,["x","y"],{"x":[link],"y":None})
        self.assertEqual(failed,dict(outcome="relation_failed",nodes=[],edges=[]))
        self.assertEqual(graph, n.assemble(graph,[],{}))
        earlier = dict(failed, outcome="upstream_failed")
        self.assertEqual(n.assemble(earlier,[],{}),earlier)


if __name__ == "__main__":
    unittest.main()

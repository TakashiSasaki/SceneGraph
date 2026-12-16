"""Offline payload, graph and replay controls. Mock responses never appear in the study folder."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import infer as n
import score as s
from test_photo_order import Stub


class Inventory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.images=n.parent.inputs()
        cls.raw=n.parent.frame_bytes(cls.images[0])
        cls.requests=[json.loads(x) for x in (n.HERE/"plan/requests.jsonl").read_bytes().splitlines()]

    def test_body_changes_are_nested(self):
        for m in ("Q","G"):
            a,b,c=[n.spec(m,self.raw,k) for k in n.ARMS]
            for q in (a,b,c):
                t=q.pop("transport")
                body=n.wire.serialized(n.wire.original.canonical_payload(q,self.raw),t["arm"])
                self.assertEqual(n.digest(body),t["wire_sha256"])
                self.assertEqual(t["layout"]["root"],["nodes","edges"])
            self.assertEqual(a,n.rec.graph_request(m,self.raw))
            self.assertEqual(b,dict(a,prompt=a["prompt"]+n.EXTRA))
            self.assertEqual(c["schema"]["properties"]["nodes"]["items"]["properties"].pop("label"),
                             {"type":"string","enum":list(n.LABELS)})
            del b["schema"]["properties"]["nodes"]["items"]["properties"]["label"]
            self.assertEqual(b,c)

    def test_sender_rejects_unplanned_instruction_without_call(self):
        with TemporaryDirectory() as temp:
            server=Stub("Q",Path(temp))
            spec=n.spec("Q",self.raw,"list")
            spec["prompt"]+="other"
            with self.assertRaises(ValueError):
                n.once(server,Path(temp),spec,self.raw)
            self.assertEqual(server.calls,0)

    def test_no_per_image_label_selection(self):
        self.assertEqual(len(self.requests),336)
        for k in n.ARMS:
            for model in ("Q","G"):
                sub=[p for p in self.requests if p["arm"]==k and p["request"]["model"]==model]
                self.assertEqual(len({p["id"] for p in sub}),56)
                self.assertEqual(len({p["request"]["prompt"] for p in sub}),1)
                self.assertEqual(len({n.digest(p["request"]["schema"]) for p in sub}),1)

    def test_full_archive_and_no_resend(self):
        cfg=n.read(n.HERE/"plan/plan.json")
        tickets=[p for p in self.requests if p["id"]==self.images[0]["id"] and p["request"]["model"]=="Q"]
        asset={"mock":True}
        cfg.update(run="test-v1",planned=len(tickets),sources=cfg["sources"][:1],assets=n.digest(asset))
        with TemporaryDirectory() as temp,patch.object(n.trial,"once",n.once),redirect_stdout(StringIO()):
            out=Path(temp).resolve()/"test-v1"
            n.trial.write(out/"assets.json",asset)
            journal=n.trial.setup(out,cfg,tickets)
            server=Stub("Q",out)
            for _ in range(2):
                n.trial.invoke(journal,cfg,tickets,server)
            self.assertEqual(3,server.calls)
            results=s.audit_child(cfg,tickets,out)
            self.assertEqual(["ok","truncated","invalid"],[r["outcome"] for r in results])
            self.assertTrue(all(r["first_key"]=="nodes" for r in results))
            raw=out/results[0]["source_ref"]
            raw.with_name("wire.bin").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                s.audit_child(cfg,tickets,out)

    def test_enum_restriction_does_not_forbid_empty_array(self):
        req=n.spec("G",self.raw,"enum")
        self.assertFalse(req["schema"]["properties"]["nodes"].get("minItems"))
        empty={"nodes":[],"edges":[]}
        self.assertFalse(n.rec.decode("G",empty)["nodes"])
        self.assertEqual(s.first_key('   {"edges": ['),"edges")


if __name__=="__main__":
    unittest.main()

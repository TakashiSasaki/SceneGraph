"""CPU-only checks. All fabricated responses stay under a scoped temporary directory."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import schema_probe as cli
from pair_wire import (HERE, REPORT, MODES, SOURCE_KEYS, TARGET_KEYS, verify_diff, prepare, changed, packed,
                       digest, read, write, vision, requests, send, roles, classify)
from schema_scores import prefix, replay, fix, tables, pair, decorate, counts
from test_probe import case


def job_fixture():
    u = case()
    j = next(iter(roles.jobs([u])))
    spec = j["spec"]
    _,_,info = prepare(spec,u["data"])
    t = dict(task_id="fake",condition="condition",case=u["id"],model=spec["model"],mode=j["mode"],
             crop_sha256=digest(u["data"]),ident=u["gt"]["id"],transport=info,
             reference=dict(wire_sha256=info["canonical_sha256"]))
    e = dict(object_id="A",predicate="holding",subject_id="B")
    obj = dict(edges=[e])
    r = dict(artifact=u["original"]["artifact"],first_status="ok",attempts=1,raw_text=json.dumps(obj),
             crop_sha256=t["crop_sha256"],mode=j["mode"],case=u["id"],conditions=u["conditions"],
             task="fake-parent",**classify(u,spec,j["meta"],{"data":obj}))
    return dict(j,ticket=t,req=dict(spec,transport=info),base=r)


class Client:
    def __init__(self,folder,replies):
        self.calls = 0
        self.replies = iter(replies)
        self.m = "Q"
        self.folder = folder/"servers"/"Q-000000000000"
        self.url = "http://localhost.invalid"
        weights,projection = [w["path"] for w in vision.WEIGHTS[:2]]
        self.model = weights
        self.client = SimpleNamespace(post=self.post)
        write(self.folder/"start.json",dict(cmd=[str(vision.BINARY),"-m",weights,"--mmproj",projection]))
        write(self.folder/"props.json",dict(model_path=weights))

    def call(self,*args):
        return vision.Server.call(self,*args)

    def post(self,url,**opts):
        self.calls += 1
        answer = next(self.replies)
        if isinstance(answer,Exception):
            raise answer
        res = requests.Response()
        res.request = requests.Request("POST",url,data=opts["data"],headers=opts["headers"]).prepare()
        res.status_code = 200
        if isinstance(answer,bytes):
            res._content = answer
        else:
            choice = dict(message=dict(content=answer[0]),finish_reason=answer[1])
            res._content = packed(dict(model=self.model,choices=[choice]))
        return res


GOOD = ('{"edges":[{"subject_id":"A","predicate":"holding","object_id":"B"}]}',"stop")


class SchemaTest(unittest.TestCase):
    def setUp(self):
        root = HERE/".local"
        root.mkdir(exist_ok=True)
        tmp = TemporaryDirectory(dir=root)
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.j = job_fixture()
        self.cfg = dict(fixture=True,planned=1)

    def trial(self,replies):
        f,cfg,j = self.tmp,self.cfg,self.j
        write(f/"manifest.json",dict(run_id=f.name,config=cfg,config_sha256=digest(cfg),
                                     experiment="015-dev8-pair-schema"))
        journal = cli.Journal(f,digest(cfg))
        cli.reserve(journal,[j])
        server = Client(f,replies)
        cli.execute(journal,server,j)
        calls = server.calls
        self.assertIs(server.client.post.__self__,server)
        reopened = cli.Journal(f,digest(cfg))
        cli.reserve(reopened,[j])
        cli.execute(reopened,server,j)
        self.assertEqual(server.calls,calls)
        row, = replay(f,cfg,[j])
        return row

    def test_exact_member_order(self):
        before,after,info = prepare(self.j["spec"],self.j["unit"]["data"])
        self.assertEqual(json.loads(before),json.loads(after))
        self.assertEqual(info["before"]["fields"]["edges"],SOURCE_KEYS)
        self.assertEqual(info["after"]["fields"]["edges"],TARGET_KEYS)
        self.assertEqual(info["after"]["required_fields"],info["before"]["required_fields"])
        self.assertEqual(len(before),len(after))
        self.assertNotEqual(before,after)
        self.assertRaises(ValueError,verify_diff,before,before)
        self.assertRaises(ValueError,changed,after)
        for action in ["required","enum","other_order","body","image","settings"]:
            obj = json.loads(after)
            schema = obj["response_format"]["json_schema"]["schema"]
            it = schema["properties"]["edges"]["items"]
            if action=="required":
                it["required"].reverse()
            elif action=="enum":
                it["properties"]["predicate"]["enum"].reverse()
            elif action=="other_order":
                obj["response_format"] = dict(reversed(list(obj["response_format"].items())))
            elif action=="body":
                obj["messages"][0]["content"][1]["text"] += "x"
            elif action=="image":
                obj["messages"][0]["content"][0]["image_url"]["url"] += "x"
            else:
                obj["seed"] += 1
            altered = json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode()
            with self.subTest(action=action),self.assertRaises(ValueError):
                verify_diff(before,altered)

    def test_no_send_unexpected_plan(self):
        j = self.j
        server = Client(self.tmp,[GOOD])
        wrong = dict(j["req"],transport=dict(j["req"]["transport"],bytes=1))
        self.assertRaises(ValueError,send,server,self.tmp,wrong,j["unit"]["data"])
        self.assertEqual(server.calls,0)

    def test_success_and_wire_tamper(self):
        r = self.trial([GOOD])
        self.assertTrue(r["hit"])
        self.assertNotEqual(r["canonical_sha256"],r["wire_sha256"])
        self.assertTrue(r["evidence"][0]["receipt"])
        a = decorate(self.j["base"],SOURCE_KEYS)
        b = decorate(r,TARGET_KEYS)
        change = pair(a,b)
        self.assertTrue(change["first_key_changed"] and change["reversed_to_hit"] and change["pure_reversal"])
        self.assertTrue(change["clean_gain"])
        self.assertRaises(ValueError,pair,a,dict(b,candidates=[]))
        wire, = self.tmp.rglob("wire.bin")
        wire.write_bytes(b"bad fixture")
        self.assertRaises(ValueError,replay,self.tmp,self.cfg,[self.j])

    def test_empty(self):
        r = self.trial([('{"edges":[]}',"stop")])
        self.assertEqual(r["outcome"],"empty")
        self.assertIsNone(prefix(r["raw_text"],TARGET_KEYS)["first_key"])

    def test_invalid_id(self):
        r = self.trial([(GOOD[0].replace('"B"','"Z"'),"stop")])
        self.assertEqual(r["issues"][0]["reason"],"unknown")
        self.assertFalse(r["normal_empty"])

    def test_bad_http_body(self):
        r = self.trial([b"broken json"])
        self.assertEqual(r["first_status"],"invalid")
        self.assertFalse(r["hit"])

    def test_truncation(self):
        r = self.trial([(GOOD[0][:-2]+',{"subject_id":',"length")])
        x = prefix(r["raw_text"],TARGET_KEYS)
        self.assertEqual(x["complete_edges"],1)
        self.assertEqual(x["first_key"],"subject_id")
        self.assertNotEqual(r["first_status"],"ok")
        self.assertFalse(r["edges"])
        self.assertEqual(prefix('{"edges":[{"subject_id":',TARGET_KEYS)["first_key"],"subject_id")

    def test_prioritise_first(self):
        r = self.trial([TimeoutError("offline"),GOOD])
        self.assertEqual((r["first_status"],r["last_status"],r["attempts"]),("failed","ok",2))
        self.assertFalse(r["hit"])
        self.assertIsNone(r["wire_sha256"])
        self.assertTrue(r["evidence"][1]["receipt"])

    def test_reports_replay(self):
        old,new = [],[]
        for m in "QG":
            for mode in MODES:
                a = dict(self.j["base"],model=m,case=m,mode=mode)
                old.append(dict(self.j,base=a))
                new.append(dict(a,first_status="invalid",edges=[],details=[],issues=[{"reason":"missing"}],
                                hit=False,reverse=False,outcome="failed",raw_text=None))
        data,groups = tables(dict(planned=len(old)),old,new)
        self.assertEqual(groups["Q/all"]["subject_first"]["failed"],4)
        self.assertEqual(groups["G/all"]["paired"]["comparable"],0)
        p = self.tmp/"fixture"
        fix(p,data,False)
        fix(p,data,True)
        (p/"summary.json").write_bytes(b"x")
        self.assertRaises(ValueError,fix,p,data,True)
        self.assertRaises(ValueError,tables,dict(planned=len(old)),old,new[:-1])

    def test_reference_counts(self):
        rows = [json.loads(x) for x in (REPORT/"evidence.jsonl").read_bytes().splitlines()]
        summaries = read(REPORT/"summary.json")["unique"]
        for m in "QG":
            for mode in MODES:
                group = counts([decorate(r,SOURCE_KEYS) for r in rows if r["model"]==m and r["mode"]==mode])
                prior = summaries[m+"/"+mode]["total"]
                self.assertEqual({k:group[k] for k in prior},prior)
        self.assertEqual(digest((HERE/"preflight/requests.jsonl").read_bytes()),
                         read(HERE/"preflight/config.json")["requests_sha256"])


if __name__=="__main__":
    unittest.main()

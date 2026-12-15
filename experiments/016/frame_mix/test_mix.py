"""Use native PNGs and simulated model outputs. Existing R4 controls are read-only."""
import unittest
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import run_mix as x
from test_stage_packets import Simulated,never


class Model(Simulated):
    @property
    def m(self):
        return self.model

    def post(self,url,data,headers,timeout):
        if self.stage=="graph":
            self.stage="relationships"
        return super().post(url,data,headers,timeout)


def parent(source,label,key,name,failure=False):
    nodes = []
    if label and not failure:
        nodes = [dict(id="n1",bbox=[.2,.3,.45,.4],label=label,color="",text="",kind="item")]
    return dict(source,condition=key,task_id=key+"/"+source["id"],nodes=nodes,edges=[],
                outcome="truncated" if failure else "ok",run_id=name,source_ref="mock/"+name)


@contextmanager
def fixture(model="Q",block="shuffle",cases=("ok","failed","empty")):
    temp = x.HERE/".local"
    temp.mkdir(exist_ok=True)
    data,cid = "tum","freiburg1_desk"
    video = x.split.video(data,cid)
    rows = x.split.choose(data,cid,block)[:len(cases)]
    pools = {}
    for case,row in zip(cases,rows,strict=True):
        orig = x.split.metadata(row)
        label = "book" if case!="empty" else None
        g = parent(orig,label,"R1-"+model,"one",case=="failed")
        d = parent(orig,label,"R2-D","detect")
        pools[orig["id"]] = x.parents.combine(orig,model,g,d)
    cfg = x.config(data,cid,block,model,rows,dict(pools=x.digest(pools)),{},True)
    with TemporaryDirectory(dir=temp) as tmp,patch.object(x.base.v.Server,"running",never), \
            patch.object(x.base,"Detector",never):
        folder = Path(tmp)/"mock"
        folder.mkdir()
        x.register(folder,cfg,pools)
        yield folder,cfg,video,rows,pools


def step(args,server):
    folder,cfg,video,rows,pools = args
    journal = x.Journal(folder,x.register(folder,cfg,pools))
    todo = [row for row in rows if not x.done(journal.tasks,cfg,x.split.metadata(row)["id"])]
    try:
        x.advance(journal,cfg,video,todo,pools,server)
    finally:
        x.stage.export(journal,cfg)


class MixTests(unittest.TestCase):
    def test_pilot(self):
        src = x.local.Source("tum-pilot-v1")
        active = 0
        for s in src.sources.values():
            raw = src.raw(s["id"])
            for m in "QG":
                actual = src.pool("R4-"+m,s["id"],raw)
                vlm,d = (src.row(tid) for tid in actual["parents"])
                own = x.parents.combine(s,m,vlm,d)
                for key in ("nodes","parents","trace","pool_sha256","missing","source_task"):
                    self.assertEqual(own[key],actual[key])
                if own["nodes"]:
                    expected = dict(x.base.graph_request(m,raw,own["nodes"]),
                                    source_scope=x.base.upstream("R4-"+m),trace=own["trace"])
                    self.assertEqual(expected,src.evidence(actual["source_task"])[0])
                    active += 1
                with self.assertRaises(ValueError):
                    x.parents.combine(s,m,vlm,dict(d,sha256="bad"))
        self.assertGreater(active,0)
        src.check_pin()

    def test_both_models(self):
        for model in "QG":
            with fixture(model) as args:
                server = Model(model)
                step(args,server)
                step(args,server)
                self.assertEqual(len(server.requests),3)
                result = x.verify(*args)
                self.assertEqual(result["outcomes"],dict(ok=6,upstream_failed=3))
                self.assertEqual(server.requests[0]["primary_ids"],server.requests[1]["primary_ids"])
                self.assertNotEqual(server.requests[0]["image_sha256"],server.requests[1]["image_sha256"])
                self.assertEqual(server.requests[2]["source_scope"],["R1-"+model,"R2-D"])

    def test_resume(self):
        with fixture(block="equal",cases=("ok",)) as args:
            server = Model("Q",interrupt=2)
            with self.assertRaises(KeyboardInterrupt):
                step(args,server)
            step(args,server)
            self.assertEqual(len(server.requests),4)
            self.assertEqual(x.verify(*args)["outcomes"],dict(ok=3))

    def test_preflight(self):
        with fixture(block="rest",cases=("ok",)) as args:
            folder,cfg,_,_,pools = args
            step(args,Model("Q"))
            self.assertEqual(x.verify(*args)["verified_tasks"],6)
            with self.assertRaises(ValueError):
                x.register(folder,dict(cfg,max_depth=1),pools)
            p = next(folder.rglob("crop.json"))
            p.write_bytes(b"{}")
            with self.assertRaises(ValueError):
                x.verify(*args)

    def test_raw_control(self):
        pilot = x.local.Source("tum-pilot-v1")
        for model in "QG":
            expected = {r["frame_id"]:dict(r,offset_ms=r["t_ms"]-round(1000*r["time_s"]))
                        for r in pilot.sources.values()}
            with patch.object(x.split,"location",return_value=pilot.folder):
                rows,assets,folder,proof = x.parents.graph_inputs("tum","mock","equal",model,expected)
            self.assertEqual((len(rows),assets,folder,proof),(6,pilot.cfg["assets"],pilot.folder,pilot.pin))


if __name__=="__main__":
    unittest.main()

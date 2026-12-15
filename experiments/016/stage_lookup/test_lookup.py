import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from collections import Counter
import lookup as x
import frame_cases as fc


def data():
    # Real TUM pilot, existing detector controls only, never exported as R5.
    src = x.rank.REPORTS/"tum-v1"
    cfg = x.read(src/"registry.json")["provenance"]
    tags = ["R2-D","R2-geo"]
    inputs = [v for v in x.rank.rows_from(src/"observations.jsonl.gz") if v["condition"] in tags]
    info = dict(dataset="tum",run=cfg["source"],clips=dict(Counter(i["clip_id"] for i in cfg["frames"].values())),
                search=tags,selection="pilot",config="control")
    return info,inputs


class Tests(unittest.TestCase):
    def test_comparison(self):
        info,inputs = data()
        src = x.connect(info,inputs,{})
        indexes,lex,summary = x.lexical(src)
        self.assertEqual((len(indexes),len(lex),len(summary["levels"])),(12,480,8))
        self.assertEqual(sum(r["native"]["state"]=="unsupported" for r in lex),360)
        original = x.rank.rows_from(x.rank.REPORTS/"tum-v1"/"groups.jsonl.gz")
        expected = [g for g in original if g["info"]["condition"] in info["search"]]
        observed = x.rank.make_partitions(src,False)
        self.assertEqual(x.digest(expected),x.digest(observed))
        self.assertTrue(any(r["top"]["item"] for r in lex if r["level"]==4))

    def test_integrity(self):
        info,inputs = data()
        for bad in (inputs[:-1],inputs+[inputs[0]],[dict(inputs[0],source_run="other"),*inputs[1:]],
                    [dict(inputs[0],frame_id="later"),*inputs[1:]]):
            with self.assertRaises(ValueError):
                x.connect(info,bad,{})
        with self.assertRaisesRegex(ValueError,"K2 coverage"):
            x.connect(dict(info,selection="all"),inputs,{})

    def test_evidence(self):
        original = x.read(x.HERE/"registered.json")
        self.assertEqual(sum(r["records"] for r in original.values()),8400)
        with self.assertRaisesRegex(ValueError,"registration changed"):
            x.reference(dict(next(iter(original.values())),config="bad"))

    def test_eviction(self):
        cache = x.Cache()
        for i in range(170):
            cache[i] = i
        self.assertEqual((min(cache),len(cache)),(42,128))

    def test_r1_per_clip(self):
        info,inputs = data()
        runs = {clip:"origin-"+clip for clip in info["clips"]}
        info.update(runs=runs)
        converted = [dict(r,source_run=runs[r["frame_id"].split(":")[0]]) for r in inputs]
        source = x.connect(info,converted,{})
        self.assertEqual(len(source["metadata"]),6)
        self.assertEqual({r["source_run"] for r in source["observed"]},set(runs.values()))
        with self.assertRaisesRegex(ValueError,"foreign stage"):
            x.connect(info,inputs,{})

    def test_r1_reject_partial(self):
        info = fc.registered("ego-k2-r1-staged-Q-v1")
        def fail(name):
            return dict(name=name,weights=x.read(x.s.run_path("ego-pilot-v1")/"manifest.json")["config"]["assets"],
                        proof=dict(all_complete=False))
        with patch.object(fc,"collect",side_effect=fail), self.assertRaisesRegex(ValueError,"wrong R1 source"):
            fc.origins(info)

    def test_r5_mock(self):
        import sys
        with patch.dict(sys.modules,{"replay":x.audit}),patch.object(sys,"path",[str(x.EXP/"stage_audit"),*sys.path]):
            from test_stage_audit import demo
        for model in "QG":
            with demo(model) as (arc,frame):
                arc.verified = x.Cache()
                log = x.audit.replay(arc)
                self.assertEqual(sum(e["stage"]=="grounding" for e in log),4)
                for mode in x.MODES:
                    row = arc.row(x.s.condition(model,mode)+"/"+frame["id"])
                    self.assertEqual(x.compact(row,arc.name)["outcome"],"ok")

    def test_replay_temporary(self):
        info,inputs = data()
        x.LOCAL.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=x.LOCAL) as temp, patch.object(x,"registry",return_value=info), \
             patch.object(x,"verified",return_value=(inputs,{})),patch.object(x,"LOCAL",x.Path(temp)/"raw"), \
             patch.object(x,"REPORTS",x.Path(temp)/"tables"):
            x.execute("control",True)
            x.execute("control",False)
            with (x.REPORTS/"control-search"/"lexical.json").open("ab") as output:
                output.write(b" ")
            with self.assertRaisesRegex(ValueError,"lexical replay"):
                x.execute("control",False)


if __name__=="__main__":
    unittest.main()

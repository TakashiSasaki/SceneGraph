"""Check the 8-clip lookup, fixed clip deadline and independent diagram controls."""
import csv
from io import StringIO
import unittest

import ego_lookup as e
import ego_view
import pilot_time as b


def records(blob):
    return list(csv.DictReader(StringIO(blob.decode("utf-8")),delimiter="\t"))


class EgoLookup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables=e.tables()

    def test_counts_and_levels(self):
        lex=records(self.tables["lexical.tsv.gz"])
        orders=records(self.tables["by-question.tsv.gz"])
        self.assertEqual(len(lex),4000)
        self.assertEqual(len(orders),10240)
        i=[x for x in lex if x["level"]=="I4"]
        self.assertEqual(len(i),960)
        self.assertEqual(sum(x["state"]=="confirmed"for x in i),14)
        self.assertEqual(sum(x["returned"]=="1"for x in i),93)
        self.assertTrue(all(x["state"] in ("caption_only","unknown")for x in lex if x["level"]=="I0"))
        self.assertTrue(all(x["native_state"]=="unsupported"for x in lex if x["level"]in ("I1","I2","I3")))
        s=records(self.tables["methods.tsv"])
        self.assertEqual(len(s),128)
        self.assertTrue(all(int(x["questions"])==80 and int(x["frames"])==8 for x in s))
        self.assertTrue(all(int(x["lexical_return"])+int(x["ranked_without_lexical"])==int(x["returned"])
                            for x in s))
        self.assertTrue(all(int(x["query_ms"])>=int(x["seen_ms"])for x in orders))

    def test_pairs_and_prior(self):
        p=records(self.tables["pairs.tsv"])
        self.assertEqual(len(p),960)
        self.assertTrue(all(sum(int(x[k])for k in ("left_only","right_only","neither","both"))==80 for x in p))
        over=records(self.tables["overlap.tsv"])
        self.assertEqual(len(over),320)
        self.assertEqual(sum(int(x["matching_orders"])for x in over),1280)
        self.assertTrue(all(float(x["e5_max_diff"])<.000001 and float(x["siglip_max_diff"])<.000001 for x in over))

    def test_changed_order(self):
        row=e.read_rows(e.OLD,"ranks")[0]
        changed=dict(row,orders={})
        self.assertRaises(Exception,list,e.overlap({1:row},{1:changed}))

    def test_credits_and_template(self):
        metadata,clips=ego_view.sources()
        self.assertEqual(len(clips),8)
        page=ego_view.page()
        self.assertIn(metadata["attribution_source"],page)
        self.assertIn("aspect-ratio:8/5",page)
        self.assertNotIn("60問",page)


class Regeneration(unittest.TestCase):
    def test_detector_exits_before_language_models(self):
        import repeat_pilots as cli
        from unittest.mock import patch
        with patch.object(cli.subprocess,"run")as runner:
            cli.generate("trial","diagrams",cli.ORDER)
        self.assertEqual(runner.call_count,2)
        first,second=runner.call_args_list
        self.assertEqual(first.args[0][-5:],["run","trial","diagrams","prepare","D"])
        self.assertEqual(second.args[0][-7:],["run","trial","diagrams","Q","G","verifyQ","verifyG"])
        for cmd in first,second:
            self.assertTrue(cmd.kwargs["check"])
            self.assertEqual(cmd.kwargs["cwd"],cli.d.ROOT)
        with patch.object(cli.subprocess,"run",side_effect=cli.subprocess.CalledProcessError(1,["child"]))as run:
            self.assertRaises(cli.subprocess.CalledProcessError,cli.generate,"trial","ego",cli.ORDER)
            self.assertEqual(run.call_count,1)
        for stages in (("prepare","D"),("D",),("Q","G","verifyQ","verifyG")):
            self.assertEqual(cli.batches(stages),(stages,))

    def test_underlying_guard_without_loading_models(self):
        import repeat_pilots as cli
        from contextlib import nullcontext
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from io import StringIO
        from contextlib import redirect_stdout
        from argparse import Namespace
        m=cli.model
        class Fixed:
            parent=m.HERE.parent
            def __init__(self,root):
                self.root=root
            def __truediv__(self,key):
                if key!="runs":
                    raise ValueError(key)
                return self.root/key
        actual=[]
        def process(j,source,stage):
            actual.append(stage)
        with TemporaryDirectory()as temp,patch.object(m,"HERE",Fixed(Path(temp))), \
                patch.object(m,"ROOT",Path(temp)),patch.object(m,"sources",return_value=[self._sample()]), \
                patch.object(m,"check_model_files",return_value={}),patch.object(m,"monitor",return_value=nullcontext()), \
                patch.object(m,"process",side_effect=process),patch.object(m,"export",return_value=None),redirect_stdout(StringIO()):
            for batch in cli.batches(cli.ORDER):
                m.run(Namespace(run="pilot-boundary",selection="pilot",dataset="ego",stages=list(batch)))
        self.assertEqual(tuple(actual),cli.ORDER)

    @staticmethod
    def _sample():
        return dict(id="frame001",sha256="a"*64)

    def test_recipe(self):
        import repeat_pilots as cli
        from unittest.mock import Mock,patch
        import sys
        cuda=Mock()
        cuda.cuda.is_available.return_value=True
        runtime=Mock()
        with patch.dict(sys.modules,{"torch":Mock(cuda=cuda),"infer":runtime}), \
             patch.object(cli,"inputs"),patch.object(cli.trajectory,"run")as timeline, \
             patch.object(cli.model,"run")as predict:
            for k in cli.RUNS:
                cli.generate("check-4",k,cli.ORDER[2:])
        self.assertEqual([r.args[0].dataset for r in predict.call_args_list],["synthetic","ego"])
        self.assertEqual([r.args[0].run for r in predict.call_args_list],
                         ["repeat-diagrams-check-4","repeat-ego-check-4"])
        self.assertEqual(timeline.call_args.args[0].sampling,"anchor")
        self.assertEqual(timeline.call_args.args[0].clip,b.CLIP)
        self.assertEqual(timeline.call_args.args[0].stages,list(cli.ORDER[2:]))
        for bad in ("../d",".","c:/dir","A","q"*30):
            self.assertRaises(Exception,cli.labels,bad)
        for invalid in (["D","D"],["verifyQ","Q"],["test"],[]):
            self.assertRaises(Exception,cli.schedule,"sample","ego",invalid)


class Anchors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g=b.read(b.DEST/b.FRAMES)
        cls.pred=list(b.rows(b.DEST/b.OUTPUT))

    def test_deadline(self):
        sets=list(b.groupings(self.g))
        self.assertEqual(len(sets),16)
        self.assertEqual(sets[-1][1][0]["t_ms"],12067)
        vals=b.compute(self.g,self.pred)
        rows=records(vals["by-question.tsv.gz"])
        self.assertEqual(len(rows),2560)
        self.assertTrue(all(x["at_ms"]=="18967"for x in rows))
        top=[x for x in rows if x["selection"]=="first8" and x["condition"]=="R2-D" and x["returned"]=="1"]
        self.assertEqual(len(top),6)
        self.assertEqual(sum(int(x["earlier"])for x in top),5)
        for name,frames,source in sets:
            clocks={f["t_ms"] for f in frames}
            self.assertTrue(all(int(x["seen_ms"])in clocks for x in rows
                                if x["selection"]==name and x["returned"]=="1"))
        pairs=records(vals["pairs.tsv"])
        self.assertEqual(len(pairs),48)
        self.assertTrue(all(sum(int(r[k])for k in ("both","left_only","right_only","neither"))==10 for r in pairs))

    def test_source_and_time_binding(self):
        for changes in (dict(run_id="wrong"),dict(t_ms=20000),dict(sha256="changed")):
            changed=[dict(self.pred[0],**changes),*self.pred[1:]]
            self.assertRaises(Exception,b.validated,self.g,changed)
        self.assertRaises(Exception,b.validated,self.g,self.pred[:-1])


if __name__=="__main__":
    unittest.main()

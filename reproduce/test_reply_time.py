import csv
from copy import deepcopy
import gzip
import io
import unittest

import graph_pairs as gp
import reply_time as rt
import reply_view as view
import reply_evidence as ev
from tum_lookup import read_rows, unique


class Records(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks,cls.raw,cls.blocks=rt.get_data()
        cls.outputs=read_rows(ev.COST,"graphs")
        cls.result,cls.calls=rt.analyze(cls.tasks,cls.raw,cls.blocks)
        cls.rows=gp.extract(cls.tasks,cls.raw,cls.outputs,expected=(424,211))
        cls.result.update(gp.panels(cls.rows))
        cls.result["paired.tsv"]=rt.tsv(rt.paired(cls.calls))
        cls.result["repeats.tsv"]=rt.tsv(list(rt.compare_settings(cls.calls)))

    def read(self,key):
        return list(csv.DictReader(io.StringIO(self.result[key].decode()),delimiter="\t"))

    def test_git_tables(self):
        for name,body in self.result.items():
            blob=(ev.COST/name).read_bytes()
            self.assertEqual(gzip.decompress(blob)if name.endswith(".gz")else blob.replace(b"\r\n",b"\n"),body)

    def test_actual_vs_scheduled(self):
        entry,=self.read("total.tsv")
        self.assertEqual([int(entry[k])for k in ("tasks","calls","upstream_failed","no_candidates")],[3504,2705,792,7])
        self.assertEqual(sum(int(entry[k])for k in ("truncated","invalid","description","empty","nodes","edges")),2705)
        self.assertEqual(len({c["server"]for c in self.calls}),int(entry["servers"]))
        self.assertGreater(float(entry["truncated_s"]),float(entry["call_s"])/2)
        self.assertTrue(all(c["call_us"]==c["prompt_us"]+c["generate_us"]+c["other_us"] for c in self.calls))

    def test_unpaired_image(self):
        calls=[dict(c)for c in self.calls]
        next(w for w in calls if w["mode"]=="direct")["source"]="a"*64
        with self.assertRaisesRegex(ValueError,"unpaired"):
            rt.paired(calls)

    def test_wrong_output_identity(self):
        p=list(self.outputs)
        p[0]=dict(p[0],sha256="f"*64)
        with self.assertRaisesRegex(ValueError,"frame mismatch"):
            gp.extract(self.tasks,self.raw,p)

    def test_missing_graph(self):
        with self.assertRaisesRegex(ValueError,"inventory"):
            gp.extract(self.tasks,self.raw,self.outputs[:-1])

    def test_invalid_output_cannot_count(self):
        x=next(q for q in self.outputs if q["nodes"])
        with self.assertRaisesRegex(ValueError,"failed row"):
            gp.features(dict(x,outcome="truncated"),"reply")
        z=deepcopy(next(q for q in self.outputs if q["edges"]))
        z["edges"][0]["subject_id"]=z["edges"][0]["object_id"]
        with self.assertRaisesRegex(ValueError,"invalid exported edge"):
            gp.features(z,"reply")

    def test_graph_coverage(self):
        summary=unique(self.read("structural.tsv"),"panel","run","condition")
        for panel,method,nums in [("base","R1-Q",[424,292,40,7]),("base","R1-G",[424,122,121,117]),
                                  ("full","R3-G",[211,190,188,176]),("full","R3-Q",[211,209,187,171])]:
            row=summary[panel,"all",method]
            self.assertEqual([int(row[k])for k in ("images","valid","has_nodes","has_edges")],nums)
        for v in summary.values():
            self.assertEqual(sum(int(v[k])for k in ("blocked","no_candidates","invalid","truncated","valid")),int(v["images"]))
            self.assertEqual(int(v["valid"]),int(v["has_nodes"])+int(v["empty"]))

    def test_paired_counts(self):
        for p in self.read("contrasts.tsv"):
            self.assertEqual(sum(int(p[k])for k in ("both","left_only","right_only","neither")),int(p["images"]))
            self.assertEqual(int(p["both"])+int(p["right_only"]),int(p["right_total"]))
            self.assertEqual(int(p["both"])+int(p["left_only"]),int(p["left_total"]))
        with self.assertRaisesRegex(ValueError,"unmatched"):
            list(gp.contrast(self.rows,"R1-Q","R3-Q"))

    def test_prefix_decides_without_future(self):
        text="Sun pen cup box "*10
        self.assertEqual(rt.first_hit(text,"caption",True)["four10"],len(text))
        self.assertIsNone(rt.first_hit(text[:-1],"caption")["four10"])
        g='{"edges":['+','.join(['{"subject_id":"a","predicate":"on","object_id":"b"}']*8)
        self.assertEqual(rt.first_hit(g,"graph",True)["main"],len(g))
        self.assertIsNone(rt.first_hit(g[:-1],"graph")["main"])
        self.assertIsNone(rt.mark(dict(main=len(g),chars=len(g)),"main",3072))

    def test_not_every_length_flag_predicts_truncation(self):
        direct=[r for r in self.calls if r["condition"]=="R1-Q"]
        plain=rt.assessment(direct,"length_only",3072)
        guarded=rt.assessment(direct,"main",3072)
        self.assertEqual([guarded[k]for k in ("flagged","missed","valid_flagged")],[103,18,0])
        self.assertEqual(plain["nonempty_flagged"],5)

    def test_duplicate_reply(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            rt.analyze(self.tasks+[self.tasks[0]],self.raw,self.blocks)

    def test_html(self):
        data=view.bundle()
        self.assertEqual(data["media"],0)
        self.assertFalse(any(r["file"]for r in data["cases"]))
        self.assertEqual(view.html(data),(ev.COST/"view.html").read_bytes().replace(b"\r\n",b"\n"))
        attack="</script><script>throw 1</script>"
        self.assertNotIn(attack.encode(),view.html({"name":attack}))


if __name__=="__main__":
    unittest.main()

"""Check the separation of candidate availability, naming and query results. No models are loaded."""
from copy import deepcopy
import unittest

import still_refine as m
import repeat_refine as repeat
import refine_view as view


class Refinement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=m.inputs()+list(m.s.rows(m.DEST/m.PRED))
        cls.idx=m.validated(cls.data)
        cls.cases=m.s.photos()
        cls.photo=next(c for c in cls.cases if cls.idx["R3-G",c]["nodes"])
        cls.frames,cls.detail=m.flow(cls.idx,cls.cases)

    def test_coverage(self):
        self.assertEqual(len(self.data),608)
        self.assertEqual(len(self.frames),304)
        self.assertEqual(sum(r["phase"]=="later"for r in self.frames),224)
        self.assertEqual(sum(r["phase"]=="previous"for r in self.frames),80)
        self.assertEqual(sum(r["kept"]for r in self.detail),sum(r["nodes"]for r in self.frames))
        for k in ("R4-G","R6-noD-Q","R6-noD-G","R6-withD-Q","R6-withD-G"):
            cases=[r for r in self.frames if r["condition"]==k]
            self.assertEqual(sum(r["status"]=="upstream_failed" for r in cases),26)
            self.assertTrue(all(not r["requested"] and r["offered"]=="-"for r in cases if r["failed"]!="-"))

    def test_same_inputs(self):
        paired=list(m.duplicated(self.idx,self.cases))
        self.assertEqual(len(paired),228)
        head=[r for r in paired if r["left"]=="R3-Q"]
        self.assertEqual(len(head),38)
        self.assertTrue(all(x["same_prompt"]==1 for x in head if x["both_requests"]))
        for r in paired:
            if not r["both_requests"]:
                self.assertEqual((r["same_prompt"],r["same_ref"],r["same_output"]),("-","-","-"))

    def test_release_destinations(self):
        from restore import destination,FINAL_STILLS,ROOT
        name=FINAL_STILLS+"public-v1/manifest.json"
        self.assertEqual(destination(ROOT,name),ROOT/name)
        for item in ("other/manifest.json","public-v1/model.bin","public-v1/../other/tasks.jsonl"):
            with self.assertRaises(ValueError):
                destination(ROOT,FINAL_STILLS+item)

    def test_new_run_and_empty_candidates(self):
        copy=[dict(row,run_id="repeat-public-test-base")for row in self.data]
        idx=m.validated(copy,"repeat-public-test-base")
        self.assertEqual(len(idx),len(self.idx))
        self.assertEqual(m.candidate_rows([]),m.candidate_rows(self.detail).splitlines(keepends=True)[0])
        g=m.s.read(m.s.GOLD)
        ctx=self.cases,g["boxes"],m.s.questions(),g["absent"]
        k="R3-Q"
        changed={(k,c):dict(idx[k,c],edges=[])for c in self.cases}
        group=m.s.matching(k,changed,*ctx)
        files=m.parent_tables(changed,{k:group},ctx,[k])
        self.assertEqual(len(files["parent-cases.tsv"].splitlines()),1)
        self.assertEqual(len(files["parent-queries.tsv"].splitlines()),55)
        self.assertEqual(files["parent-cases.tsv"],(m.DEST/"parent-cases.tsv").read_bytes().splitlines(True)[0])

    def test_mutations(self):
        key="R3-G",self.photo
        wrong=deepcopy(self.idx[key])
        wrong["nodes"][0]["bbox"]=[0,0,0,0]
        with self.assertRaises(ValueError):
            m.prepare({**self.idx,key:wrong},*key)
        changed=[dict(self.data[0],sha256="wrong")]+self.data[1:]
        for altered in (changed,self.data[:-1],self.data+[self.data[0]]):
            with self.assertRaises(ValueError):
                m.validated(altered)

    def test_blocked_or_empty(self):
        key="R4-G",self.photo
        blocked=dict(self.idx[key],outcome="upstream_failed",nodes=[],edges=[])
        bad=dict(self.idx["R1-G",self.photo],outcome="invalid",nodes=[],edges=[])
        idx={**self.idx,key:blocked,("R1-G",self.photo):bad}
        self.assertEqual(m.prepare(idx,*key)[2],["R1-G"])
        with self.assertRaises(ValueError):
            m.prepare({**idx,key:dict(blocked,outcome="ok")},*key)
        empty={**idx,key:dict(blocked,outcome="ok"),("R1-G",self.photo):dict(bad,outcome="ok"),
               ("R2-D",self.photo):dict(bad,outcome="ok")}
        self.assertEqual(m.prepare(empty,*key)[2:4],([],[]))

    def test_loss_partition(self):
        data=view.base.table(m.DEST,"losses.tsv.gz")
        self.assertEqual(len(data),5008)
        parts=list(m.reasons(data))
        counts=m.unique(view.base.table(m.DEST,"methods.tsv"),"condition")
        for v in parts:
            self.assertEqual(sum(n for k,n in v.items() if k not in ("condition","boxes")),626)
            self.assertEqual(v["named"],int(counts[v["condition"],]["named"]))
        delta=view.base.table(m.DEST,"probe-changes.tsv")
        self.assertEqual(len(delta),486)
        self.assertTrue(all((x["case"]=="positive" and x["measure"]=="hit1")or
                            (x["case"]=="absent"and x["measure"]=="returned") for x in delta))

    def test_view_and_inputs(self):
        result=view.bundle(False)
        self.assertEqual(len(result["cases"]),23)
        self.assertEqual(sum(len(c)for c in result["cases"].values()),874)
        self.assertEqual(sum(len(f["questions"])for data in result["cases"].values()for f in data.values()),8740)
        self.assertTrue(all(not f["review"]["failed"]=="-" for data in result["cases"].values()
                            for f in data.values() if f["state"]=="upstream_failed"))

    def test_disputes_are_diagnostic_only(self):
        rows=view.base.table(m.DEST,"parent-queries.tsv")
        self.assertEqual(len(rows),432)
        totals=view.base.table(m.DEST,"parent-diffs.tsv")
        self.assertEqual(len(totals),48)
        for row in totals:
            self.assertEqual(int(row["after"])-int(row["before"]),int(row["delta"]))
        photos=[r for r in rows if r["condition"]=="R3-Q"]
        lost=[r for r in photos if r["top1_a"]!=r["top1_b"]]
        self.assertEqual(len(lost),3)
        self.assertTrue(all(r["top1_b"]=="1" and r["query"]=="机はどこ" for r in lost))
        self.assertEqual(sum(r["case"]=="absent" and r["returned_a"]!=r["returned_b"] for r in photos),1)
        for (k,c),orig in self.idx.items():
            if k not in m.NEW:
                continue
            before=deepcopy(orig)
            alt,trace=m.without_competing(self.cases[c],orig)
            self.assertEqual(orig,before)
            self.assertEqual(orig["nodes"],alt["nodes"])
            flags={x["node"]for x in trace}
            self.assertEqual(alt["edges"],[e for e in orig["edges"]if not(
                e["subject_id"]in flags and e["predicate"]in m.s.bridge.PARENTS)])
        self.assertTrue(all(x["affected"]=="1" or x["order_changed"]=="0"for x in rows))

    def test_comparison_drops_whole_photos(self):
        import csv,gzip
        from collections import defaultdict
        totals=defaultdict(dict)
        with gzip.open(m.DEST/"photo-counts.tsv.gz","rt",encoding="utf8")as fp:
            for x in csv.DictReader(fp,delimiter="\t"):
                key=x["condition"],x["metric"]
                self.assertNotIn(x["photo"],totals[key])
                totals[key][x["photo"]]=int(x["count"]),int(x["n"])
        with (m.DEST/"comparisons.tsv").open(encoding="utf8")as fp:
            table=list(csv.DictReader(fp,delimiter="\t"))
        self.assertEqual(len(table),1260)
        self.assertEqual(len(totals),126)
        for row in table:
            measure=row["metric"]
            a,b=[totals[row[s],measure]for s in ("left","right")]
            self.assertEqual(a.keys(),b.keys())
            self.assertEqual(len(a),30 if measure in ("position","named") else 9 if measure=="absent_return"else 27)
            values=[]
            for dropped in a:
                keys=a.keys()-{dropped}
                left=sum(a[x][0]for x in keys)
                right=sum(b[x][0]for x in keys)
                values.append(100*(right-left)/sum(a[x][1]for x in keys))
            self.assertAlmostEqual(float(row["min_pp"]),min(values),places=5)
            self.assertAlmostEqual(float(row["max_pp"]),max(values),places=5)

    def test_inconsistent_pair(self):
        counts={"a":{"named":{"x":(1,2),"y":(0,9)}},"b":{"named":{"x":(0,2),"y":(1,9)}}}
        pair=dict(left="a",right="b",metric="named",n=11,delta=0)
        result=m.sensitivity(pair,counts)
        self.assertEqual((result["delta_pp"],result["min_drop"],result["max_drop"]),(0,"y","x"))
        self.assertLess(result["equal_photo_pp"],0)
        counts["a"]["named"]["x"]=(1,3)
        with self.assertRaises(ValueError):
            m.sensitivity(pair,counts)

    def test_repeat_scope(self):
        step=repeat.schedule("trial1",repeat.STAGES[1:])
        self.assertEqual(step.run,"repeat-public-trial1-base")
        self.assertEqual((step.dataset,step.selection),("public","all"))
        for stages in ([],["D","Q"],["Q","Q"],["verifyG","G"],["verifyX"]):
            with self.assertRaises(ValueError):
                repeat.schedule("trial1",stages)
        with self.assertRaises(ValueError):
            repeat.schedule("../public",["Q"])


if __name__=="__main__":
    unittest.main()

"""Controls for child → immediate parent, conflicts and source bindings in the synthetic pilot."""
from copy import deepcopy
import csv
from io import StringIO
import unittest

import pilot_diagrams as d

NAME="R6-withD-G"


def control(gold,reverse=False):
    """Scripted perfect geometry, no inference."""
    by_frame=d.defaultdict(list)
    for e in gold["events"]:
        by_frame[e["frame_id"]].append(e)
    for fid,frame in d.clips().items():
        nodes=[]
        edges=[]
        for e in by_frame[fid]:
            child=e["entity_id"]
            nodes.append(dict(id=child,bbox=e["bbox"],label=e["features"]["name"]))
            if e["parent_id"]:
                a,b=child,e["parent_id"]
                if reverse:
                    a,b=b,a
                edges.append(dict(subject_id=a,object_id=b,predicate=e["relation"]))
        yield dict(run_id=d.RUN,id=fid.replace(":","_"),t_ms=frame["t_ms"],sha256=frame["photo_sha256"],
                   frame_id=fid,condition=NAME,outcome="ok",task_id=NAME+"/"+fid.replace(":","_"),
                   text="",nodes=nodes,edges=edges)


def score(data,gold):
    return d.method(NAME,d.verify_rows(data,[NAME]),d.check_gold(gold),gold["truth"])


class DiagramControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gold=d.read(d.LABELS)
        cls.raw=list(d.rows(d.DATA))

    def test_scripted_vs_inverted(self):
        good,_,rows,_=score(list(control(self.gold)),self.gold)
        self.assertEqual(good["edges"],240)
        for field in ("position","named","parent_box","typed_link","named_link","two_steps","route"):
            self.assertEqual(good[field],194)
        self.assertTrue(all(x["stage"]=="linked" for x in rows))
        inv,_,_,_=score(list(control(self.gold,True)),self.gold)
        self.assertEqual((inv["position"],inv["route"],inv["raw_reverse"],inv["reverse_predicate"]),(194,0,194,194))
        self.assertEqual(inv["raw_forward"],0)
        self.assertGreater(inv["conflicts"],0)

    def test_type_not_geometry(self):
        data=list(control(self.gold))
        node=next(e for e in self.gold["events"] if e["kind"]=="item")
        edge=next(x for r in data for x in r["edges"] if x["subject_id"]==node["entity_id"])
        edge["predicate"]="on" if node["relation"]=="inside" else "inside"
        out,_,records,_=score(data,self.gold)
        self.assertEqual(out["route"],194)
        self.assertEqual(out["typed_link"],193)
        self.assertEqual(out["named_link"],193)
        self.assertEqual(1,sum(x["stage"]=="wrong_predicate"for x in records))

    def test_no_cycles_or_cross_frame(self):
        ids=d.check_gold(self.gold)
        item=next(x for x in ids.values() if x["kind"]=="item")
        parents=d.route(item,ids)
        first=parents[0]
        for overwrite,n in ((dict(parent_id=item["entity_id"]),1),(dict(frame_id="elsewhere"),0),
                            (dict(status="unknown"),0)):
            changed={**ids,first["entity_id"]:dict(first,**overwrite)}
            log,count=d.chain(item,item,changed,parents)
            self.assertEqual((len(log),count),(n,n))

    def test_strict_bindings(self):
        self.assertRaises(Exception,d.verify_rows,self.raw[:-1],d.METHODS)
        self.assertRaises(Exception,d.verify_rows,self.raw+[self.raw[0]],d.METHODS)
        self.assertRaises(Exception,d.verify_rows,[dict(self.raw[0],sha256="bad"),*self.raw[1:]],d.METHODS)
        gold=deepcopy(self.gold)
        item=next(e for e in gold["events"]if e["kind"]=="item")
        item["parent_id"]=item["entity_id"]
        self.assertRaises(Exception,d.check_gold,gold)

    def test_accounting(self):
        outputs=d.compute(self.raw,self.gold)
        def records(k):
            return list(csv.DictReader(StringIO(outputs[k].decode()),delimiter="\t"))
        items=records("items.tsv.gz")
        changes=records("changes.tsv")
        self.assertEqual(len(records("scenes.tsv")),16*8)
        self.assertEqual(len(items),14*194)
        self.assertEqual(len(changes),91*len(d.SCORES))
        self.assertTrue(all(int(v["items"])==int(v["gain"])+int(v["loss"])+int(v["both"])+int(v["neither"])
                            and int(v["delta"])==int(v["gain"])-int(v["loss"])for v in changes))
        self.assertEqual(0,sum(int(v["raw_forward"]) for v in items))
        self.assertEqual(35,sum(int(v["raw_reverse"]) for v in items))
        for key in d.SPATIAL:
            a,b,c=[x for x in records("sensitivity.tsv") if x["condition"]==key]
            for f in ("pair","forward","reverse"):
                self.assertGreaterEqual(int(a[f]),int(b[f]))
                self.assertGreaterEqual(int(b[f]),int(c[f]))


if __name__=="__main__":
    unittest.main()

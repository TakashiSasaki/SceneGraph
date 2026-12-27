"""Evidence boundaries for detector-only box history. No GPU or local run folder needed."""
from copy import deepcopy
import unittest
from unittest.mock import patch

import box_control as control
import box_history as box
import box_orders as orders
import box_replay as replay
import box_view as view
from tum_lookup import unique


class DetectorControl(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref,cls.frames,cls.sources,_=box.inputs()
        cls.orig=box.detector_reference(cls.sources)
        cls.methods,cls.answers,cls.changes,cls.repeats=box.collect()
        cls.indexes,cls.lex=orders.lexical(orders.LEX_OLD,set(box.DINO))
        cls.data,_=orders.ranks(box.BASELINE,set(box.DINO))

    def test_coverage(self):
        self.assertEqual(len(self.frames),60)
        self.assertEqual(len(self.orig),120)
        self.assertEqual(len(self.methods),12)
        self.assertEqual(len(self.answers),120)
        self.assertEqual(len(self.changes),120)
        self.assertEqual((len(self.indexes),len(self.lex),len(self.data)),(8,320,160))
        self.assertEqual(len(self.repeats),18)
        self.assertTrue(all(r["same_output"] for r in self.repeats))

    def test_same_outputs_and_deadline(self):
        by=unique(self.methods,"condition","selection")
        for cond in box.DINO:
            subset=[by[cond,k] for k in ("last","eight","all")]
            self.assertEqual([x["frames"] for x in subset],[1,8,60])
            self.assertEqual([x["returned"]for x in subset],[1,6,7])
            self.assertEqual([x["accepted"]for x in subset],[0,0,190])
            self.assertEqual([x["confirmed"]for x in subset],[0,2,2])
            self.assertEqual({x["source"]for x in subset},{box.SOURCE})
        self.assertTrue(all(x["at_ms"]==18967 for x in self.answers))

    def test_pairs(self):
        for cond in box.DINO:
            pairs=[x for x in self.changes if (x["condition"],x["first"],x["second"])==(cond,"eight","all")]
            gain,=[r for r in pairs if r["response"]=="gained"]
            self.assertEqual((gain["name_b"],gain["state_b"],gain["seen_b"]),("キーボード","unknown",14233))
            self.assertEqual({r["name_b"]:r["delta_ms"] for r in pairs
                              if r["response"]=="both"and r["delta_ms"]},{"本":333,"椅子":1233,"モニター":3267})
            self.assertFalse(any(r["response"]=="lost" for r in pairs))

    def test_changed_input_and_nodes_rejected(self):
        for name,value in (("sha256","wrong"),("run_id","different"),("t_ms",-10),
                           ("condition","R2-Q"),("nodes",[{}]),("source_ref","other")):
            with self.subTest(field=name),self.assertRaises(ValueError):
                box.validate([dict(self.orig[0],**{name:value})]+self.orig[1:],self.sources,box.SOURCE,box.DINO)
        with self.assertRaises(ValueError):
            box.validate(self.orig[:-1],self.sources,box.SOURCE,box.DINO)
        with self.assertRaises(ValueError):
            box.validate(self.orig+[self.orig[0]],self.sources,box.SOURCE,box.DINO)

    def test_pair_boundaries(self):
        single=next(x for x in self.answers if x["selection"]=="last")
        for change in ({"condition":"other"},{"question":"qxx"},{"selection":"pivot"},{"at_ms":0}):
            other=dict(single,selection="all")
            other.update(change)
            with self.assertRaises(ValueError):
                box.contrast(single,other)

    def test_alignment(self):
        self.assertEqual(control.match(self.answers,self.lex),20)
        self.assertEqual(orders.align(self.data,self.lex,2),40)
        false=deepcopy(self.lex)
        row=next(x for x in false if x["sample"]=="K2" and x["level"]=="I4" and x["returned"])
        row["entity"]="wrong"
        with self.assertRaises(ValueError):
            control.match(self.answers,false)
        with self.assertRaises(ValueError):
            orders.align(self.data,false,2)

    def test_incompatible_restores(self):
        for det,raw in ((True,False),(False,True)):
            with self.assertRaises(ValueError):
                replay.replay(detector=det,raw=raw,saved_box=True)
        with self.assertRaises(RuntimeError):
            replay.blocked()

    def test_view_is_portable(self):
        result=view.bundle(detector=True)
        self.assertEqual(len(result["photos"]),60)
        self.assertEqual(sum(bool(x["src"])for x in result["photos"].values()),4)
        self.assertEqual(view.build(result),(control.DEST/"view.html").read_bytes())
        self.assertTrue(all((r["event"]=="-")== (r["returned"]==0)for r in result["answers"]))
        with patch.object(view,"sha",return_value="bad"),self.assertRaises(ValueError):
            view.bundle(detector=True)


if __name__=="__main__":
    unittest.main()

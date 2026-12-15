"""CPU fixtures. No inference, masks, runtime stages or output outside this directory."""
from evidence import HERE, publish, validate
from link_text import (STATES, METHODS, assignment, word_info, pairs_with_text,
                       inside, tokens, attach, fraction)
from read_text import ocr, rect
from check_ocr import audit
from measure_text import delta, frame_data, unit_state
from inspect_words import coverage, location, image_rect
from summary import paired
import numpy as np
from PIL import Image
from tempfile import TemporaryDirectory
import os
import unittest


def node(id,words,*,unique=None,x=0.,v=0,label="box"):
    return dict(id=id,bbox=[x,0,x+.1,.1],rgb=[v]*48,label=label,
                words={w:[[1,1]] for w in words},unique=list(words if unique is None else unique))


def options(a,b):
    return pairs_with_text(a,b,dict(trusted=False))


class TextTests(unittest.TestCase):
    def test_token_filters(self):
        self.assertEqual(tokens(dict(normalized="milk 1234 and 123456 c0de",conf=60)),["milk","123456","c0de"])
        self.assertEqual(tokens(dict(normalized="milk",conf=59.99)),[])
        self.assertEqual(os.environ["OMP_THREAD_LIMIT"],"1")
        self.assertEqual(rect([.013,.098,.61,.9],(100,100)),(1,9,61,90))
        self.assertTrue(inside([0,0,.85,1],[0,0,1,1]))
        self.assertFalse(inside([0,0,.79,1],[0,0,1,1]))

    def test_assignment_without_text(self):
        pairs = options([node("a",[])],[node("b",[]),node("c",[],x=.8,v=255)])
        for method in METHODS:
            for reverse in (False,True):
                self.assertEqual(assignment(pairs,method,"any",reverse),{("a","b")})

    def test_one_way(self):
        x = node("a",["salt"])
        y = node("b",["salt","other","item","brand","display"],x=.8,v=255)
        choices = options([x],[y])
        a = assignment(choices,"text","any",False)
        b = assignment(choices,"text","any",True)
        self.assertEqual(a,{("a","b")})
        self.assertEqual(b,set())
        self.assertFalse(a&b)
        self.assertFalse(assignment(choices,"appearance","any",False))

    def test_reused_text(self):
        x = node("a",["salt"],unique=[])
        y = node("b",["salt"],x=.8,v=255,label="can")
        pairs = options([x],[y])
        self.assertEqual(word_info(x,y)["state"],"shared_ambiguous")
        self.assertEqual(assignment(pairs,"text","any",False),{("a","b")})
        self.assertFalse(assignment(pairs,"unique","any",False))
        self.assertFalse(assignment(pairs,"text","same",False))

    def test_owner_not_token(self):
        before,after = [node("a",["sugar"])],[node("b",["sugar"])]
        clear = dict(pred_id="n",other_higher=False,other_equal=False)
        rows = list(frame_data(before,after,{"a":{"a":"i"},"b":{"b":"j"}},
                               {"a":{"i":clear},"b":{"j":clear}},"a","b"))
        self.assertEqual(rows[0]["category"],"wrong_identity")
        self.assertEqual(rows[0]["state"],"shared_unique")
        self.assertTrue(rows[0]["mask_clear"])
        self.assertEqual(unit_state("i","i"),"same_identity")
        self.assertEqual(unit_state(None,None),"unresolved")

    def test_inputs_separated(self):
        self.assertEqual(word_info(node("x",[]),node("y",[]))["state"],"neither_read")
        self.assertEqual(word_info(node("x",["salt"]),node("y",["soup"]))["state"],"disjoint")
        self.assertEqual(word_info(node("x",["salt"]),node("y",[]))["state"],"one_read")
        w = "5\t1\t1\t1\t1\t1\t1\t1\t5\t5\t88.0\tSOUP\n"
        rows = [dict(raw=w,angle=0,size=[100,100],rect=None,frame="i",ordinal=0,status="ok")]
        obs = [dict(nodes=[node("x",[]),node("y",[]),node("z",[],x=.8)],frame="i")]
        out = attach(obs,{"i":Image.new("RGB",(100,100))},rows)[0]["nodes"]
        self.assertEqual([n["unique"] for n in out],[[],[],[]])
        self.assertEqual([sorted(n["words"]) for n in out],[["soup"],["soup"],[]])
        self.assertEqual(ocr.back([0,0,.4,.6],90),[.4,0,1,.4])

    def test_paired_delta(self):
        before = {"one":dict(category="unresolved",shared=[])}
        after = {"two":dict(category="same_identity",shared=["salt"])}
        edits,counts = delta(before,after,{})
        self.assertEqual(len(edits),2)
        self.assertEqual(counts["added_same_identity"],1)
        self.assertEqual(counts["removed_without_shared"],1)

    def test_warning_vs_failure(self):
        report = audit(b"JOB 0\nWarning\nDONE 1\nJOB 1\nDONE 0\n",2)
        self.assertEqual(report["native_stderr"],{"0":["Warning"]})
        self.assertEqual(report["returned_false"],[1])
        with self.assertRaises(ValueError):
            audit(b"JOB 0\n",1)

    def test_report_reconciles(self):
        key = ("common","R2-D","any","stride2","forward")
        row = dict(zip(("group","condition","label","cadence","direction"),key))
        row.update(opportunities=1,both=1,sequences=1,failed_pairs=0,same_identity=0,robust_same=0,
                   wrong_identity=0,unresolved=0,unbroken=0,fragmented=1,forward_only=0,backward_only=0)
        variant = dict(row,same_identity=1,added_same_identity=1,removed_same_identity=0,
                       added_wrong_identity=0,removed_wrong_identity=0,added_unresolved=0,removed_unresolved=0)
        self.assertEqual(paired({key:row},[variant])["same_identity"]["more"],1)
        with self.assertRaises(ValueError):
            paired({key:row},[dict(variant,added_same_identity=2)])

    def test_shared_word_on_mask(self):
        frame = (200,100)
        word = dict(bbox=[.2,.2,.6,.8])
        box = image_rect(dict(rect=[20,10,120,60]),word,frame)
        self.assertEqual(box,(40,20,80,50))
        self.assertEqual(image_rect(dict(rect=None),word,frame),(40,20,120,80))
        mask = np.zeros((100,200),dtype=np.uint8)
        mask[20:50,40:60] = 255
        self.assertEqual(coverage(mask,box),.5)
        self.assertEqual(location(.5,.8),"one_majority")
        self.assertEqual(location(.6,.8),"both_majority")
        self.assertEqual(location(None,.9),"unresolved")
        with self.assertRaises(ValueError):
            coverage(mask,(0,0,220,5))

    def test_corruption(self):
        with TemporaryDirectory(dir=HERE) as tmp:
            stage = HERE/tmp/"stage"
            publish(stage,{},{"raw":b"test"},False)
            with self.assertRaises(FileExistsError):
                publish(stage,{},{"raw":b"replace"},False)
            with self.assertRaises(ValueError):
                publish(stage,{},{"raw":b"drift"},True)
            (stage/"raw").write_bytes(b"bad")
            with self.assertRaises(ValueError):
                validate(stage,["raw"])


if __name__=="__main__":
    unittest.main()

import gzip
import unittest

import numpy as np

import detail as d
import camera


class TestPanel(unittest.TestCase):
    def test_observed_mask_cannot_escape_solo(self):
        spec=dict(size=[2,1],inventory=[dict(index=1,id="x")],parts=[["cuboid",1]])
        ref=dict(scene="s",nodes=dict(x=dict(pixels=1)),hidden=[])
        original=np.array([[1,0]])
        with self.assertRaises(ValueError):
            camera.observations("x",spec,gzip.compress(np.array([1,0,0,1],dtype="<u2").tobytes()),original,ref)

    def test_limits(self):
        x=dict(id="x",pixels=5,category="can",code="K1")
        p=dict(image="t",id="x",visible_px="5",solo_px="10",frame_px="1000",category="can",
               code="K1",visible_text_px="0")
        self.assertEqual(d.attributes("t",x,p),("middle","partial","none"))
        self.assertEqual(d.attributes("t",x,dict(p,solo_px="5")),("small","clear","none"))
        self.assertEqual(d.attributes("t",x,dict(p,solo_px="60")),("large","low","none"))

    def test_competition_and_merged_candidates(self):
        a=dict(id="a",category="bottle",bbox=[0,0,.5,1])
        b=dict(a,id="b",bbox=[.5,0,1,1])
        n=dict(label="bottle",id="n1",bbox=[0,0,1,1])
        q=dict(n,id="n2",bbox=[0,0,.5,1])
        mixed,dupes=d.merge_and_duplicates([n,q],[a,b],{"a":"n1"})
        self.assertEqual(mixed,{"n1":["a","b"]})
        self.assertEqual(dupes,{"n2":["a"]})
        self.assertEqual(d.miss_status(b,[n],None),"shared")
        self.assertEqual(d.miss_status(b,[q],None),"no_box")
        self.assertEqual(d.miss_status(b,[dict(n,label="jar")],None),"name")

    def test_chain(self):
        q=dict(target="key",path=["key","box","room"],predicates=["inside","located_in"])
        a=dict(full=False,found=True,expected=["n1","n2","n3"])
        def ask(ans,edges):
            return d.pinpoint(dict(status="ok"),q,ans,{"room":"no_box"},edges,True)
        self.assertEqual(ask(a,{("n2","inside","n1")}),"reverse")
        self.assertEqual(ask(dict(a,found=False),set()),"ranking")
        self.assertEqual(ask(a,{("n1","inside","n2"),("n1","inside","n3")}),"competing")
        self.assertEqual(ask(dict(a,expected=["n1","n2",None]),{("n1","inside","n2")}),"parent_no_box")
        self.assertEqual(ask(dict(a,full=True),set()),"full")

    def test_camera_inventory(self):
        values=d.load_pixels()
        self.assertEqual(len(values),191)
        self.assertTrue(all(0<int(x["visible_px"])<=int(x["solo_px"]) for x in values.values()))
        self.assertTrue(all(not int(x["part_difference"]) for x in values.values() if x["code"]!="-"))


if __name__=="__main__":
    unittest.main()

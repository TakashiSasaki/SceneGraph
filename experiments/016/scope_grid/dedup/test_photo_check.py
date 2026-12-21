import unittest
import photo_check as pc


class PhotosTest(unittest.TestCase):
    def test_integrity(self):
        source=dict(id="p98",nodes=[dict(id="n3"),dict(id="n1")],edges=[])
        row=dict(ids=["n3","n1"],source=pc.digest(source),result=pc.digest(source),edges=[])
        self.assertEqual(pc.recover(source,row),source)
        with self.assertRaises(ValueError):
            pc.recover(source,dict(row,ids=["n1","n3"]))
        with self.assertRaises(ValueError):
            pc.recover(source,dict(row,ids=["n3","n3","n1"]))
        with self.assertRaises(ValueError):
            pc.recover(source,dict(row,edges=[dict(subject_id="n3",object_id="n1")]))

    def test_lost_one_gained_one(self):
        old=dict(objects=[dict(id="a",typed="n2"),dict(id="b",typed=None)])
        new=dict(objects=[dict(id="a",typed=None),dict(id="b",typed="n6")])
        a=dict(original_full=1,stable_full=1,original_found=1)
        b=dict(original_full=1,stable_full=0,original_found=1)
        details,counts=pc.differences(old,new,[dict(child="a",hit=True)],[dict(child="a",hit=False)],a,b)
        self.assertEqual(details["typed"],dict(gained=["b"],lost=["a"]))
        self.assertEqual((counts["inside_lost"],counts["stable_full_lost"],counts["original_full_lost"]),(1,1,0))

    def test_keep_original_name_and_order(self):
        row=dict(id="a",score=.9,bbox=[0,0,1,1],label="box")
        other=dict(row,id="b",label="bottle",score=.7)
        group=pc.subset([other,row])
        self.assertEqual(group["types"],[other,row])
        self.assertEqual(group["known"],[row])


if __name__=="__main__":
    unittest.main()

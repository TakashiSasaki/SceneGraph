import unittest
import assess as a


def target(i,start,end,event="in"):
    return dict(key=str(i),item="book",container="bag",action=event,start=start,end=end,boxes={start:[0.,0.,.5,.8]})


def event(i,frame,kind="in"):
    return dict(key=str(i),item="book",container="bag",action=kind,x=300,y=500,frame=frame,
                evidence=dict(t_us=1000*frame,id="f"+str(frame)))


class TestScoring(unittest.TestCase):
    def test_cardinality_before_distance(self):
        self.assertEqual(a.assign([target(1,0,20),target(2,10,11)],[event(3,10),event(4,19)]),{0:1,1:0})
        self.assertEqual(len(a.assign([target(1,0,20)],[event(0,8),event(1,8)])),1)

    def test_margin_and_confusion(self):
        gt=[target(1,0,20,"pretend")]
        self.assertFalse(a.assign(gt,[event(3,10)]))
        self.assertTrue(a.assign(gt,[event(3,10)],direction=False))
        self.assertFalse(a.assign(gt,[event(3,21,"pretend")]))
        self.assertTrue(a.assign(gt,[event(3,35,"pretend")],margin=15))
        self.assertFalse(a.assign(gt,[event(3,36,"pretend")],margin=15))

    def test_pretend_does_not_clear(self):
        gs=[target(1,10,20),target(2,30,40,"pretend")]
        ps=[event(1,10),event(2,31,"pretend")]
        row=a.lookup("c","book",gs,ps)
        self.assertEqual((row["hit"],row["position_hit"]),(1,1))
        row=a.lookup("c","book",gs+[target(3,50,60,"out")],ps)
        self.assertEqual((row["hit"],row["missed_removal"]),(0,1))
        self.assertEqual(a.lookup("c","book",[],ps)["no_reference_hint"],1)

    def test_labelled_subset(self):
        if not a.TRUTH.exists():
            self.skipTest("public subset required")
        gt=list(a.stream_rows(a.TRUTH))
        ids=["Q","G","QD","GD"]
        rows=[dict(clip=x["video"],condition=k,status="ok",start=i,events=[]) for k in ids
              for x in gt for i in range(0,x["metadata"]["num_frames"],90)]
        sm,lines=a.collect(ids,rows,gt)
        self.assertEqual(len(rows),816)
        self.assertEqual(len(lines["last"]),400)
        self.assertEqual(len(lines["events"]),312)
        self.assertEqual(sm["summary"]["Q"]["labels"],78)
        self.assertEqual(sm["summary"]["G"]["search"]["hit"],0)
        with self.assertRaises(ValueError):
            a.collect(ids,rows[1:],gt)


if __name__=="__main__":
    unittest.main()

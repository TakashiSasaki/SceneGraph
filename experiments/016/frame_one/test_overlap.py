import unittest
import overlap as o


class Conflicts(unittest.TestCase):
    def candidate(self, label, score, bbox=(0,0,1,1)):
        return dict(label=label,id=label,bbox=bbox,score=score)

    def reduce(self, policy, *nodes):
        row = dict(frame_id="f",edges=[],outcome="ok",nodes=nodes)
        selected, details = o.reduce(row,policy)
        self.assertEqual(len(details),len(nodes))
        return selected["nodes"]

    def test_score(self):
        left, right = self.candidate("tool",.36), self.candidate("bottle",.32)
        self.assertEqual(self.reduce("keep",right,left),[right,left])
        self.assertEqual(self.reduce("best",right,left),[left])
        self.assertFalse(self.reduce("abstain",right,left))

    def test_same_class_and_others(self):
        a,b,c = self.candidate("book",.5), self.candidate("book",.3), self.candidate("box",.6,(0,0,.3,.3))
        self.assertEqual(self.reduce("abstain",a,b,c),[a,b,c])

    def test_chained(self):
        a = self.candidate("a",.7,(0,0,.8,1))
        b = self.candidate("b",.6,(.08,0,.88,1))
        c = self.candidate("c",.4,(.16,0,.96,1))
        self.assertEqual(self.reduce("best",b,c,a),[c,a])
        self.assertFalse(self.reduce("abstain",c,b,a))

    def test_tie(self):
        a,b = self.candidate("a",.5), self.candidate("b",.5)
        self.assertEqual(self.reduce("best",a,b),[a])
        self.assertEqual(self.reduce("best",b,a),[b])


if __name__ == "__main__":
    unittest.main()

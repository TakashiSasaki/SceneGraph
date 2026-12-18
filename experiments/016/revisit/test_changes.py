from collections import Counter
import unittest
from changes import cases, geometry, identity, objects, anchor
from itertools import combinations
def collision(spec):
 groups={}
 for k,i,loc,size,col,rot,_ in spec["parts"]:
  if k=="text" or not i:continue
  key=spec["inventory"][i-1]["id"]
  a,b,c=size
  if k=='ring':size=(a,c,b)
  lo=[x-d/2 for x,d in zip(loc,size)];hi=[x+d/2 for x,d in zip(loc,size)]
  groups.setdefault(key,[]).append((lo,hi))
 def overlaps(x,y):
  return any(all(min(v,w)-max(a,b)>1e-5 for (a,v,b,w) in zip(x1,x2,y1,y2)) for x1,x2 in groups[x] for y1,y2 in groups[y])
 return set(tuple(sorted((x,y))) for x,y in combinations(groups,2) if overlaps(x,y))

class LayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = list(cases())
        cls.lookup = {(m["clip_id"], m["visit"], m["view"]):s for m,s in cls.data}

    def test_count(self):
        self.assertEqual(len(self.lookup), 160)
        self.assertEqual(Counter(m["visit"] for m,s in self.data), dict(
            baseline=48,repeat=48,item=16,group=16,removed=16,new=16))
        self.assertEqual(len({m["frame_id"] for m,s in self.data}),160)

    def test_same_inventory_and_lighting(self):
        for m, s in self.data:
            if m["visit"] != "repeat":
                continue
            old = self.lookup[m["clip_id"],"baseline",m["view"]]
            self.assertNotEqual(s["camera"],old["camera"])
            self.assertEqual({k for k in s if s[k]!=old[k]}, {"phase","camera"})
            self.assertEqual(identity(s),identity(old))

    def test_fixed_camera(self):
        for m, s in self.data:
            if m["visit"]=="baseline":
                continue
            old = self.lookup[m["clip_id"],"repeat",m["view"]]
            self.assertEqual((s["lights"],s["camera"],s["seed"]),(old["lights"],old["camera"],old["seed"]))

    def test_no_added_intersections(self):
        for m, s in self.data:
            if m["view"] or m["visit"] in ("baseline","repeat"):
                continue
            old = self.lookup[m["clip_id"],"baseline",0]
            pairs = {tuple(sorted("focus" if k=="replacement" else k for k in z)) for z in collision(s)}
            self.assertEqual(pairs-collision(old),set(),m["id"])

    def test_item_and_group(self):
        for m, s in self.data:
            before = self.lookup[m["clip_id"],"baseline",m["view"]]
            if m["visit"]=="item":
                self.assertNotEqual(objects(s)["focus"]["parent"],objects(before)["focus"]["parent"])
                self.assertEqual(len(m["changed"]), 1 if m["scene"]==2 else 3)
            if m["visit"]=="group":
                self.assertGreaterEqual(len(m["changed"]),2)
                self.assertEqual(objects(before).keys(),objects(s).keys())

    def test_out_then_new(self):
        for m, s in self.data:
            if m["visit"]!="new":
                continue
            old = self.lookup[m["clip_id"],"baseline",m["view"]]
            empty = self.lookup[m["clip_id"],"removed",m["view"]]
            self.assertEqual(objects(old).keys()-{"focus"},objects(empty).keys())
            self.assertEqual(objects(s).keys()-{"replacement"},objects(empty).keys())
            self.assertEqual(anchor(old,"focus"),anchor(s,"replacement"))
            self.assertNotEqual(geometry(old,"focus"),geometry(s,"replacement"))
            for field in ("parent","category","relation"):
                self.assertEqual(objects(old)["focus"][field],objects(s)["replacement"][field])


if __name__=="__main__":
    unittest.main()

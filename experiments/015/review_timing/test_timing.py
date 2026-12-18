import unittest
from make_packet import key_for, PROTOCOL, METHODS, page, PRIVATE, PUBLIC, read
from durations import aggregate, status


def fixture():
    mapping={"case1":[dict(method=METHODS[0]),dict(method=METHODS[1])],"case2":[dict(method=METHODS[0])]}
    item=dict(case_id="case1",protocol=PROTOCOL,reviewer="test",time="2000-01-01T01:00:00Z",
              active_ms=2500,away_ms=400,elapsed_ms=2900,subject="正しい",object="正しい",relation="不明",
              note="fixture")
    return mapping,item


class TimingTest(unittest.TestCase):
    def test_shared_case(self):
        m,r=fixture()
        row=aggregate(m,[r,r])["reviewers"]["test"]
        self.assertEqual(row["overall"]["remaining"],1)
        self.assertEqual(row["overall"]["first"]["visible_total_s"],2.5)
        self.assertEqual(row["with_revisions"]["n"],1)
        self.assertEqual(row["by_method"][METHODS[0]]["first"]["n"],1)
        self.assertEqual(row["by_method"][METHODS[1]]["first"]["n"],1)

    def test_revisions(self):
        m,r=fixture()
        r2=dict(r,time="2000-01-01T01:02:00Z",active_ms=1000,elapsed_ms=1400,relation="誤り")
        row=aggregate(m,[r2,r,dict(r,reviewer="other")])["reviewers"]["test"]
        self.assertEqual(row["overall"]["first"]["visible_median_s"],2.5)
        self.assertEqual(row["with_revisions"]["visible_total_s"],3.5)
        self.assertEqual(row["overall"]["latest"],{"誤り":1})
        self.assertEqual(row["revisions"],1)

    def test_invalid(self):
        m,r=fixture()
        for change in [dict(time="2000-01-01T01:01:03"), dict(note=""),dict(protocol="foreign"),
                       dict(case_id="absent"),dict(reviewer=" "),dict(active_ms=-1),dict(elapsed_ms=1),
                       dict(active_ms=True),dict(subject=""),dict(relation="誤り")]:
            with self.assertRaises(ValueError):
                aggregate(m,[r,dict(r,**change)])

    def test_blinding_and_empty(self):
        cases=read(PUBLIC/"cases.json")
        mapping=read(PRIVATE/"mapping.json")
        self.assertEqual(set(mapping),{r["case_id"] for r in cases})
        self.assertFalse(status([])["reviewers"])
        html=page(cases).decode()
        self.assertNotIn("/*ITEMS*/",html)
        for term in [*METHODS,"Qwen","Gemma","DINO","dev8-v1","004/runs","014/runs","response.bin"]:
            self.assertNotIn(term,html)
        for row in cases:
            self.assertEqual(set(row),{"case_id","image","a","b","predicate"})
            self.assertTrue((PUBLIC/row["image"]).exists())
            for side in ("a","b"):
                self.assertEqual(set(row[side]),{"bbox","label"})

    def test_image_and_geometry(self):
        from PIL import Image
        from collections import Counter
        from math import ceil
        from origins import digest, sha
        images=read(PRIVATE/"images.json")
        mapping=read(PRIVATE/"mapping.json")
        cases=read(PUBLIC/"cases.json")
        dims={}
        for c in cases:
            path=PUBLIC/c["image"]
            if path not in dims:
                with Image.open(path) as im:
                    im.load()
                    dims[path]=(im.size,sha(path))
            (w,h),checksum=dims[path]
            self.assertEqual(path.name,digest([PROTOCOL,checksum])[:16]+".jpg")
            for record in mapping[c["case_id"]]:
                self.assertEqual(images[record["image"]]["sha256"],checksum)
                self.assertEqual(record["edge"]["predicate"],c["predicate"])
            a,b=c["a"]["bbox"],c["b"]["bbox"]
            left,top=max(0,min(a[0],b[0])-.04)*w,max(0,min(a[1],b[1])-.04)*h
            right,bottom=min(1,max(a[2],b[2])+.04)*w,min(1,max(a[3],b[3])+.04)*h
            factor=1500/max(right-left,bottom-top)
            for x,y,r,d in (a,b):
                self.assertTrue(0<=left<=x*w<r*w<=right<=w)
                self.assertTrue(0<=top<=y*h<d*h<=bottom<=h)
                self.assertTrue((r*w-left)*factor<=ceil((right-left)*factor)+1e-8)
                self.assertTrue((d*h-top)*factor<=ceil((bottom-top)*factor)+1e-8)
        self.assertEqual(len(dims),8)
        self.assertEqual(sum(Counter(c["case_id"] for c in cases).values()),len(mapping))

    def test_direction_and_self(self):
        im={"sha256":"x"}
        a=dict(uid="n1",bbox=[0,0,.25,.5],label="cup")
        b=dict(uid="n2",bbox=[0,0,.5,.5],label="box")
        key=lambda i,j:key_for(im,dict(subject_id=i,object_id=j,predicate="on"),{"a":a,"b":b})[0]
        self.assertNotEqual(key("a","b"),key("b","a"))
        with self.assertRaises(ValueError):
            key("a","a")


if __name__=="__main__":
    unittest.main()

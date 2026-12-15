import unittest
import evaluate as e
from evaluate import r, s


BOX = [.1,.1,.4,.5]
OTHER = [.6,.5,.9,.8]
TIME = [round(i*1_000_000/30) for i in range(91)]
C = "single-20"


def node(name,score,box):
    return dict(label="book",score=score,id=name,bbox=box,raw_index=[0,int(name[1:])])


def row(f,*nodes):
    x = dict(clip="video_1",frame=f,id=f"video_1_{f:06d}",t_us=TIME[f],nodes=list(nodes),status="ok",condition=C)
    return dict(x,requests=[r.job_id(x,"single",i) for i in range(5)])


def question(limit="full"):
    frames = [row(0,node("n1",.98,BOX)),row(30),row(60,node("n4",.4,BOX)),row(90,node("n2",.7,OTHER),
              node("n1",.7,OTHER),node("n3",.65,OTHER))]
    return next(r.project("video_1",TIME,limit,C,frames))


def gt(*fs):
    return {k:{1:dict(label="book",track=1,bbox=BOX)} for k in fs}


class Cases(unittest.TestCase):
    def test_time_position_and_ties(self):
        q = question()
        self.assertEqual([x["node"] for x in q["orders"]["latest"][:3]],["n1","n2","n3"])
        a,b,c = [e.assess_one(q,gt(0,60,90),TIME,m) for m in r.RULES]
        self.assertTrue(a["opportunity"] and not a["second_3"] and a["rank_second"]==4)
        self.assertTrue(b["second_3"] and not b["second_1"] and b["rank_second"]==2)
        self.assertTrue(c["any_1"] and c["three_1"] and not c["second_1"])

    def test_unknown(self):
        a = e.assess_one(question(),{},TIME,"latest")
        self.assertEqual(a["reason"],"no_annotation")
        self.assertEqual((e.counts([a])["unverified_offer"],e.counts([a])["n"]),(1,0))

    def test_prefix(self):
        q = question("mid")
        self.assertEqual(q["selected"],[0,30])
        self.assertEqual(e.assess_one(q,gt(0,60,90),TIME,"latest")["last"],0)
        q["orders"]["latest"] = question()["orders"]["latest"]
        with self.assertRaisesRegex(ValueError,"future"):
            e.assess_one(q,gt(0,60,90),TIME,"latest")

    def test_sparse(self):
        a = e.assess_one(question(),gt(0,55),TIME,"latest")
        self.assertEqual(a["reason"],"no_near_sample")
        b = e.assess_one(question(),gt(90),TIME,"latest")
        self.assertTrue(b["reason"]=="no_matching_detection" and not b["any_1"])
        c = e.assess_one(question(),gt(60),TIME,"latest")
        self.assertEqual(c["first_gap_us"],-1_000_000)
        self.assertFalse(c["second_1"])

    def test_bad_request(self):
        bad = row(0)
        bad["requests"][0] += "extra"
        with self.assertRaisesRegex(ValueError,"source"):
            list(r.project("video_1",TIME,"full",C,[bad]))

    def test_cluster(self):
        questions = [("a",1),("a",2),("b",3)]
        base = {q:{"ok":False} for q in questions}
        changed = {q:{"ok":q[0]=="a"} for q in questions}
        a = e.paired(base,changed,["a","b"],e.bootstrap(["a","b"]),"ok")
        self.assertEqual((a["n"],a["delta"],a["lo"],a["hi"],a["draws"]),(3,2,0,100,10000))

    def test_official_empty(self):
        times = r.times()
        refs = e.assess.refs()
        pts = s.official_timeline(refs)
        self.assertEqual(times,{k:list(v.values()) for k,v in pts.items()})
        labels = {ref["video"]:s.references(ref)[0] for ref in refs}
        frames = []
        queries = []
        for clip,ts in times.items():
            for c in r.CONDITIONS:
                group = c.split("-")[0]
                selected = []
                for f in s.grid(len(ts)):
                    x = dict(frame=f,clip=clip,t_us=ts[f],id=f"{clip}_{f:06d}",condition=c,
                             status="ok",edges=[],nodes=[])
                    selected.append(dict(x,requests=[r.job_id(x,group,i) for i in range(5)]))
                frames.extend(selected)
                for limit in r.DEADLINES:
                    queries.extend(r.project(clip,ts,limit,c,selected))
        s.index(frames,refs,pts)
        rows = e.evaluate(queries,labels,pts)
        self.assertEqual((len(queries),len(rows)),(1000,3000))
        for report in e.summarize(rows):
            self.assertEqual(report["second_1"]+report["answered"],0)
            if report["rule"]=="latest" and report["condition"]==C and report["label"]=="all":
                print(report)
                self.assertEqual(report["n"]+report["unlabelled"],125)
        self.assertEqual({m["delta"] for m in e.contrasts(rows)},{0})


if __name__=="__main__":
    unittest.main()

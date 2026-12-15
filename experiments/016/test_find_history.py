"""Negative and positive controls for offline lookup."""
import unittest
from copy import deepcopy
from collections import Counter
from find_history import locate,make_scene,parse,relative,trace,stream_rows,HERE
from render_search import assess,correspondence
from render_rest import normalize


def objects():
    return [
        dict(id="s",label="desk",bbox=[0,0,1,1],text=""),
        dict(id="a",label="box",bbox=[.05,.05,.95,.95],text="A1"),
        dict(id="b",label="box",bbox=[.07,.1,.85,.85],text="B1"),
        dict(id="c",label="bottle",bbox=[.24,.23,.31,.5],text="P7",color="red"),
        dict(id="d",label="bottle",bbox=[.41,.21,.54,.54],text="P70",color="red"),
        dict(id="e",label="battery",bbox=[.56,.21,.7,.54],text="")
    ]


def fixture(ms=0,extra=None):
    edges=[dict(subject_id=k,object_id=p,predicate="on" if k=="a" else "inside")
           for k,p in [("a","s"),("b","a"),("c","b"),("d","b"),("e","b")]]
    return make_scene(dict(id=str(ms),clip_id="x",t_ms=ms,task_id="t",run_id="run",frame_id="x:"+str(ms),
           source_ref="source",sha256="",condition="R1-Q",outcome="ok",nodes=objects(),edges=edges+(extra or [])))


class SearchChecks(unittest.TestCase):
    def test_mark_is_not_partial(self):
        q="「P7」と記されたボトルはどこにありますか？"
        self.assertEqual(len(locate([fixture()],q,0,1)["ranked"]),2)
        self.assertEqual(len(locate([fixture()],q,0,2)["ranked"]),1)
        self.assertEqual(locate([fixture()],q.replace("P7","P8"),0,2)["state"],"unknown")

    def test_route(self):
        r=locate([fixture()],"「P7」と記されたボトルの置き場所",0,3)["ranked"][0]
        self.assertEqual([n["id"] for n in r["path"]],list("sabc"))
        self.assertTrue(r["located"])

    def test_conflict_and_cycle(self):
        self.assertEqual(trace(fixture(extra=[dict(subject_id="c",object_id="a",predicate="inside")]),"c")[1],
                         "conflicting_parents")
        self.assertEqual(trace(fixture(extra=[dict(subject_id="s",object_id="b",predicate="inside")]),"c")[1],"cycle")

    def test_no_future(self):
        a,b=fixture(700),fixture(60700)
        b["nodes"]["c"]["text"]="P8"
        self.assertEqual(locate([a,b],"ボトルを最後に見た場面",700),locate([a],"ボトルを最後に見た場面",700))
        self.assertEqual(locate([a,b],"「P7」と記されたボトルを最後に見た時刻",60700)["ranked"][0]["time"],700)
        self.assertEqual(locate([a,b],"「P7」と記されたボトルの場所",60700)["state"],"unknown")
        self.assertEqual(locate([a,b],"30秒後のボトルの場所",30000)["state"],"unknown")

    def test_relative(self):
        self.assertFalse(relative(fixture(),"d","left",False))
        self.assertEqual(relative(fixture(),"d","left",True),["c"])
        self.assertEqual(relative(fixture(),"d","right",True),["e"])
        self.assertEqual(relative(fixture(),"d","adjacent",True),["c","e"])
        self.assertFalse(relative(fixture(),"e","right",True))

    def test_count(self):
        candidates=[fixture(),fixture(700)]
        self.assertEqual(locate(candidates,"「B1」の箱の直下の物",700,3)["counts"],{"x:0":3,"x:700":3})
        self.assertEqual(locate(candidates,"机にあるボトルの総数",700,3)["counts"],{"x:0":2,"x:700":2})
        self.assertEqual(locate(candidates,"机にあるボトルの総数",700,2)["state"],"unsupported")

    def test_confirm(self):
        a=parse("T1の画像だけで、「A4」の箱の中に携帯電話があることを確認できますか？")
        self.assertEqual((a["scope"],a["scope_code"],a["category"],a["code"]),("box","a4","phone",None))
        b=parse("2回目に撮った画像に限ると、「P7」と記されたボトルが「A1」の箱の内側にあるかどうかは分かりますか？")
        self.assertEqual((b["category"],b["code"],b["scope_code"]),("bottle","p7","a1"))

    def test_time_condition(self):
        g=fixture()
        g["condition"]="R1-G"
        with self.assertRaises(ValueError):
            locate([g,fixture()],"ボトル",700)
        with self.assertRaises(ValueError):
            locate([fixture()],"缶",-1)

    def test_all_questions(self):
        expected=Counter({"find":96,"contents":24,"recursive":24,"last":24,"movement":24,
                          "confirm":15,"within":24,"gap":9})
        for name in ("queries","paraphrases"):
            preds=[parse(q["text"]) for q in stream_rows(HERE/"render3d_queries"/(name+".jsonl"))]
            self.assertEqual(Counter(x["mode"] for x in preds),expected)
            self.assertTrue(all(x["category"] for x in preds))

    def test_strict_path(self):
        s=fixture()
        r=locate([s],"「P7」と記されたボトル",0,4)
        r.update(id="q",clip="x",form="queries",condition="R1-Q")
        ref=dict(time=0,size=[1,1],boxes={k:n["bbox"] for k,n in s["nodes"].items()},
                 inv={k:dict(category=n["category"],parent=None if k=="s" else s["links"][k][0][1],
                             relation=None if k=="s" else s["links"][k][0][0]) for k,n in s["nodes"].items()})
        ids={"x:0":correspondence(s,ref)}
        t=dict(segment="x",at_ms=0,paths=[{"item":"c"}],task="mark")
        self.assertTrue(assess(r,t,{"x:0":ref},ids)["exact_1"])
        r["ranked"][0]["path"][1]["relation"]="inside"
        self.assertFalse(assess(r,t,{"x:0":ref},ids)["exact_1"])

    def test_canonical(self):
        self.assertEqual(normalize([{"i":1},{"i":2}],b'{"i":1}{"i":2}'),b'{"i":1}\n{"i":2}\n')
        with self.assertRaises(ValueError):
            normalize([{"i":1}],b'{"i":1}{"i":2}')


if __name__=="__main__":
    unittest.main()

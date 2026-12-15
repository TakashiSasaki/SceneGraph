import unittest
import compare as c


def frame(t, phrase="", status="ok"):
    return dict(scene_id="r", split="development", sources_sha256="f", frame_id=f"f{t}",
                through_ms=None, clip_id="c", selected=["K0","K1","K2","K4"], t_ms=t, k4_order=100-t)


def obs(t, name="box", text="", status="ok"):
    return {"R1-G":dict(task_id=f"R1-G/f{t}", t_ms=t, frame_id=f"f{t}", source_ref=f"a/{t}",
                        condition="R1-G", outcome=status, nodes=[
                            dict(id="a", kind="container", label=name, text=text, bbox=[.1,.1,.2,.2]),
                            dict(id="b", kind="furniture", label="shelf", bbox=[0,0,1,1])],
                        edges=[dict(predicate="on",subject_id="a",object_id="b")])}


def run(data, k="K2", t=100):
    p = c.partition("c", [frame(i) for i in data], {"f"+str(i): r for i,r in data.items()}, "R1-G", k)
    q = dict(segment="c", text="箱を最後に見た場所", at_ms=t, query_id="1")
    return p, list(c.results(p, [q]))


class Compare(unittest.TestCase):
    def test_expiry(self):
        p, r = run({20:obs(20)})
        self.assertEqual([e["native"]["state"] for e in r], ["unsupported"]*3+["confirmed"])
        self.assertEqual([e["top"]["depth"] for e in r], [0,0,1,1])
        self.assertIn("expired",r[2]["top"]["issues"])
        self.assertNotIn("expired",r[3]["top"]["issues"])
        self.assertEqual(r[3]["top"]["seen"],20)
        self.assertEqual(c.aggregate(r)["pairs"]["K2/R1-G/I3-I4"]["removed_expiry"],1)

    def test_truncated(self):
        p, r = run({1:obs(1,status="truncated")})
        self.assertEqual(p["outcomes"],{"truncated":1})
        self.assertTrue(all(e["top"]["item"] is None for e in r))

    def test_attribute(self):
        _, r = run({2:obs(2,"item","箱")})
        self.assertEqual([bool(e["top"]["item"]) for e in r], [False,True,True,True])

    def test_tracking(self):
        d={1:obs(1),2:obs(2)}
        tracked,_=run(d)
        independent,_=run(d,"K4")
        self.assertEqual(len(tracked["index"]["entities"]),2)
        self.assertEqual(len(independent["index"]["entities"]),4)
        self.assertEqual(independent["tasks"][0]["t_ms"],2)

    def test_future(self):
        with self.assertRaisesRegex(ValueError,"question scope"):
            run({4:obs(4)},t=3)


if __name__ == "__main__":
    unittest.main()

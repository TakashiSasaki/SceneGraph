import unittest
import effects as e


class Steps(unittest.TestCase):
    def test_unique_is_stricter_than_direct(self):
        f = ("a","inside","b")
        correct = e.link_status({f}, *f)
        self.assertEqual(correct, dict(state="forward", choices=1, unique=1, strict=1))
        competing = e.link_status({f,("a","on","c")}, *f)
        self.assertEqual(competing, dict(state="forward", choices=2, unique=0, strict=0))
        both = e.link_status({f,("b","inside","a")}, *f)
        self.assertEqual(both, dict(state="both", choices=1, unique=1, strict=0))
        none = e.link_status({("a","left_of","b")}, *f)
        self.assertEqual(none, dict(state="none", choices=0, unique=0, strict=0))

    def test_left_of_uses_own_neighbors(self):
        f = ("a","left_of","b")
        self.assertEqual(e.link_status({f,("a","on","c")}, *f)["strict"], 1)
        self.assertEqual(e.link_status({f,("a","left_of","c")}, *f)["strict"], 0)

    def test_input_not_inflated_by_multiple_ids(self):
        common = dict(stage="P",model="Q",wire="input",one=True)
        a,b,c = [dict(common,change=x) for x in ("identical_reversal","semantic_same","semantic_same")]
        table = {(r["model"],r["unit"],r["scope"]):r for r in e.frequencies([a,b,c])}
        self.assertEqual(table["Q","request","one"]["total"],3)
        self.assertEqual(table["Q","input","one"]["total"],1)
        self.assertEqual(table["Q","input","one"]["mixed"],1)

    def test_evidence_and_reversal(self):
        calls = {"t":dict(image="photo", change="identical_reversal")}
        raw = {"t":[{("B","on","A"):0}, {("A","on","B"):0}]}
        scores, wrappers = [], []
        for variant in ("original","reverse","subject"):
            f = variant!="original"
            edge = dict(subject_id="A" if f else "B",predicate="on",object_id="B" if f else "A",via="t")
            g = dict(id="photo",condition="Q",edges=[edge])
            wrappers.append(dict(graph=g,variant=variant,dependencies=["t"]))
            objects = [dict(id="item",typed="A",target="desk",predicate="on",both=True,hit=f,reverse=not f),
                       dict(id="desk",typed="B")]
            scores.append(dict(id="photo",condition="Q",variant=variant,medium="real",source=e.digest(g),
                               counts=dict(both=1),objects=objects))
        r, = e.paths(scores,wrappers,calls,raw)
        self.assertEqual((r["original_state"],r["reverse_state"],r["subject_state"]), ("reverse","forward","forward"))
        self.assertEqual(r["subject_strict"],1)
        raw["t"][1] = {}
        with self.assertRaisesRegex(ValueError,"raw response"):
            e.paths(scores,wrappers,calls,raw)


if __name__ == "__main__":
    unittest.main()

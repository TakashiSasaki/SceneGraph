import unittest
import photo_catalog as a
from rank import image_index, retrieve
from design import ask, universe, CUES, ORDERS


def picture(i, k=1, linked=False):
    nodes = [dict(id=f"n{j}", label="box", text="", color="", bbox=[0, .6, .2, 1]) for j in range(k)]
    edges = []
    if linked:
        nodes.append(dict(id="parent", label="shelf", bbox=[0, .2, .8, 1]))
        edges.append(dict(subject_id="n0", predicate="on", object_id="parent"))
    return image_index(dict(id=i, image=i*64, nodes=nodes, edges=edges, outcome="ok"))


Q = dict(ja="箱", code=None, label="box", hint="", adjacent=False)


def judge(cards, photo):
    case = dict(image=photo, predicates=["on"])
    prior = dict(medium="synthetic", scene="shelf", outcome="ok", expected=["n0", "parent"])
    return a.judge_target(cards, case, prior, False)


class PhotoSearchTests(unittest.TestCase):
    def test_no_answer_keys(self):
        q = dict(Q, predicates=["inside"], image="correct", path=["secret"], id="positive", target="secret")
        self.assertEqual(ask(q), Q)
        refs = dict(a=dict(scene="desk"), b=dict(scene="desk"), c=dict(scene="shelf"))
        self.assertEqual(universe(refs, "a", "all"), universe(refs, "c", "all"))
        self.assertEqual(universe(refs, "a", "scene"), ("a", "b"))

    def test_repeated_id_across_photos(self):
        cards = retrieve([picture("b"), picture("a", 1, True)], Q, "parsed", "plain")
        old, new = judge(cards, "b"), judge(cards, "a")
        self.assertEqual((old["target1"], old["target3"], old["full3"]), (0, 1, 0))
        self.assertEqual(new["full1"], 1)
        self.assertEqual(a.judge_query(cards, [old])["inspect3"], 1)
        self.assertEqual(a.judge_query(cards, [new, old])["inspect3"], 0)

    def test_tie_is_not_within_photo(self):
        cards = retrieve([picture("a", 3), picture("b", 2)], Q, "parsed", "plain")
        self.assertEqual([(x["best"], x["worst"]) for x in cards], [(1,3), (2,4), (3,5), (1,4), (2,5)])
        self.assertEqual(judge(cards, "b")["possible3"], 1)
        self.assertEqual(judge(cards, "b")["certain3"], 0)

    def test_diversity_and_link(self):
        images = [picture("b", 2, True), picture("a", 4)]
        self.assertEqual([x["image"] for x in retrieve(images, Q, "parsed", "spread")],
                         list("ababaa"))
        self.assertEqual(judge(retrieve(images, Q, "parsed", "linked"), "b")["full1"], 1)

    def test_color_and_position(self):
        img = picture("a", 2)
        img["nodes"][1].update(bbox=[.4, .6, .6, 1], color="blue")
        q = dict(Q, hint="bottom_left", ja="左下の青い箱")
        self.assertEqual([x["node"] for x in retrieve([img], q, "parsed", "plain")], ["n0", "n1"])
        self.assertEqual([x["node"] for x in retrieve([img], q, "color", "plain")], ["n1", "n0"])
        self.assertEqual([x["node"] for x in retrieve([img], q, "strict", "plain")], ["n1"])

    def test_same_string_requires_all_results(self):
        images = [picture(i, 1, True) for i in "abcde"]
        cards = retrieve(images, Q, "parsed", "plain")
        stats = a.judge_query(cards, [judge(cards, i) for i in "abcde"])
        self.assertEqual((stats["some3"], stats["every3"], stats["every10"]), (1, 0, 1))
        self.assertEqual((stats["guides3"], stats["inspect3"], stats["unlisted"]), (3, 0, 0))

    def test_strict_code(self):
        img = picture("a", 2, True)
        img["nodes"][0]["text"] = "P70"
        img["nodes"][1]["text"] = "no. p7"
        self.assertEqual([x["node"] for x in retrieve([img], dict(Q, code="P7"), "strict", "plain")],
                         ["n1"])

    def test_removal_preserves_order(self):
        images = [picture("a", 4), picture("b", 3, True), picture("c", 1, True)]
        for order in ORDERS:
            for cue in CUES:
                cards = retrieve(images, Q, cue, order)
                reduced = retrieve([images[0], images[2]], Q, cue, order)
                self.assertEqual([(x["image"], x["node"]) for x in cards if x["image"] != "b"],
                                 [(x["image"], x["node"]) for x in reduced])

    def test_empty_and_partial(self):
        self.assertEqual(judge([], "a")["target10"], 0)
        g = dict(id="a", image="a", nodes=[{}], edges=[], outcome="invalid")
        with self.assertRaises(ValueError):
            image_index(g)


if __name__ == "__main__":
    unittest.main()

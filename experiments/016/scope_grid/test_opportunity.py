import unittest

from opportunity import validate_prompt, trace_groups, flags


def node(i, w, kind="unknown"):
    return dict(id=i, bbox=[0, 0, w, w], kind=kind)


class OpportunityTests(unittest.TestCase):
    def setUp(self):
        self.child, self.box = node("c", .1), node("p", .9)
        self.nodes = [self.child, self.box]
        self.edge = dict(subject_id="c", predicate="inside", object_id="p")

    def test_prompt_validation(self):
        msg = ('Input boxes use xyxy at 0..1. [{"id":"p"},{"id":"c"}]'
               ' Only these IDs are primary subjects: ["p"].')
        validate_prompt(msg, ["p"], ["c"])
        with self.assertRaisesRegex(ValueError, "different roles"):
            validate_prompt(msg, ["p", "c"], [])
        with self.assertRaisesRegex(ValueError, "different roles"):
            validate_prompt(msg, ["p"], ["other"])

    def trace(self, one_group=True, limited=False, depth=1, invalid=False, remove=False):
        def call(path, main, extra):
            if limited and "." not in path:
                return path, None, True
            if invalid and "c" in main:
                return path, None, False
            keep = [x for x in self.nodes if x["id"] in main and not (remove and x["id"] == "p")]
            edges = [self.edge] if "c" in main and "p" in main + extra else []
            return path, dict(nodes=keep, edges=edges), False
        groups = [self.nodes] if one_group else [[x] for x in self.nodes]
        roots, leaves, graph = trace_groups(self.nodes, groups, depth, call)
        edges = {(x["subject_id"], x["predicate"], x["object_id"]) for x in graph["edges"]}
        return flags("c", "p", "inside", roots, leaves, {x["id"] for x in graph["nodes"]}, edges)

    def test_subject_in_another_group(self):
        x = self.trace(one_group=False)
        self.assertTrue(x["both"] and x["large"] and x["gain"])
        self.assertFalse(x["initial"] or x["leaf"] or x["usable"])

    def test_context_role(self):
        self.box["kind"] = "container"
        x = self.trace(one_group=False)
        self.assertFalse(x["base"])
        self.assertTrue(x["initial"] and x["usable"] and x["linked"])

    def test_split_can_remove_parent(self):
        x = self.trace(limited=True)
        self.assertTrue(x["initial"])
        self.assertFalse(x["leaf"] or x["linked"])
        self.box["kind"] = "container"
        self.assertTrue(self.trace(limited=True)["linked"])

    def test_truncated_or_invalid_does_not_count(self):
        for x in (self.trace(limited=True, depth=0), self.trace(invalid=True)):
            self.assertTrue(x["initial"] and x["leaf"])
            self.assertFalse(x["usable"] or x["kept"] or x["linked"])

    def test_discarded_endpoint(self):
        x = self.trace(remove=True)
        self.assertTrue(x["usable"])
        self.assertFalse(x["kept"] or x["linked"])

    def test_absent_endpoint(self):
        x = flags(None, "p", "inside", {}, {}, set(), set())
        self.assertEqual(sum(x.values()), 0)

    def test_self_pair(self):
        with self.assertRaisesRegex(ValueError, "identical IDs"):
            flags("c", "c", "inside", {}, {}, set(), set())

    def test_reversed_edge_is_not_a_hit(self):
        z = dict(primary=["c"], shown=["c", "p"], large=["c"], valid=True, limited=False)
        x = flags("c", "p", "inside", {"c":z}, {"c":z}, {"c","p"}, {("p","inside","c")})
        self.assertTrue(x["kept"] and x["loss"])
        self.assertFalse(x["linked"])


if __name__ == "__main__":
    unittest.main()

"""No photo, model or restored responses needed."""
from types import SimpleNamespace
import unittest

from compare_fixed import Overlay, compare, g


def edge(a="a", b="b"):
    return dict(subject_id=a,predicate="holding",object_id=b)


def graph(*edges,failed=False):
    return dict(nodes=[dict(uid=x) for x in ("a","b")],edges=list(edges),failed=["pair"] if failed else [])


class Fixed(unittest.TestCase):
    def test_missing_is_not_a_negative(self):
        self.assertEqual(compare(graph(),graph())["outcome"],"both_empty")
        self.assertEqual(compare(graph(),graph(failed=True))["outcome"],"incomplete")
        self.assertEqual(compare(graph(edge()),graph())["outcome"],"gpu_only")
        self.assertEqual(compare(graph(),graph(edge()))["outcome"],"cpu_only")

    def test_forward_and_reverse(self):
        a,b=edge(),edge("b","a")
        self.assertEqual(compare(graph(a,b),graph(b,a))["outcome"],"same_nonempty")
        info=compare(graph(a),graph(b))
        self.assertEqual(info["outcome"],"both_nonempty_different")
        self.assertEqual(info["common"],0)
        self.assertEqual(info["added"],[["b","holding","a"]])
        self.assertEqual(info["removed"],[["a","holding","b"]])

    def test_recheck_uses_current_full_image_and_pair_answers(self):
        # The GPU trial need not have predicted this edge. The CPU can create a
        # new verification dependency on a pair already asked in other methods.
        nodes=[dict(uid="OQ/"+k) for k in ("a","b")]
        full=g.link_id("Q","F","img","OQ",nodes)
        pair=g.link_id("Q","P","img","OQ",nodes)
        tasks={tid:dict(outcome="ok",meta=dict(display={"a":"OQ/a","b":"OQ/b"}))
               for tid in ("Q/objects/img","graph/A-OQ-FQ/img",full,pair)}
        base=SimpleNamespace(tasks=tasks)
        def assemble(replies):
            view=Overlay(base,replies)
            def add(cid,method):
                c=dict(condition_id=cid,relation_model="Q",method=method,nodes="OQ")
                return view.build(c,"img",{"OQ":nodes})[1]
            add("A-OQ-FQ","F")
            return add("C-VQ","verify")
        yes=dict(data=dict(edges=[edge()]))
        no=dict(data=dict(edges=[]))
        self.assertEqual(assemble({full:no})["edges"],[])
        with self.assertRaises(KeyError):
            assemble({full:yes})
        self.assertEqual(assemble({full:yes,pair:None})["failed"],[pair])
        self.assertEqual(assemble({full:yes,pair:no})["verification"][0]["decision"],"remove")
        self.assertEqual(assemble({full:yes,pair:yes})["verification"][0]["decision"],"keep")


if __name__=="__main__":
    unittest.main()

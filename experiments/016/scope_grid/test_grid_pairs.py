import unittest
import grid_pairs as p


def cell(mode, run, image, key):
    def item(i):
        layer = dict(box=i,typed=i if key==i else None,typed_hit=i==key)
        return dict(id=i,parent="p",predicate="inside",pool=layer,generated=layer,scored=layer,
                    two_inside=dict(box=False,typed=False))
    return dict(mode=mode,run=run,image=image,status="ok" if key=="a" else "incomplete",
                counts=dict(pooled=1),objects=[item("a"),item("b")])


class Pairs(unittest.TestCase):
    def test_same_number_different_objects(self):
        pairs = [p.contrast("threshold",cell("r5-global","old",i,"a"),cell("r5-global","new",i,"b"))
                 for i in p.FRAME_IDS]
        self.assertEqual(pairs[0]["pool_typed_gain_ids"],"b")
        self.assertEqual(pairs[0]["scored_typed_hit_loss_ids"],"a")
        row, = p.summarize(pairs)
        self.assertEqual((row["scored_typed_gain"],row["scored_typed_loss"],row["newly_incomplete"]),(6,6,6))
        with self.assertRaisesRegex(ValueError,"partial"):
            p.summarize(pairs[1:])

    def test_reference_mismatch(self):
        with self.assertRaisesRegex(ValueError,"reference"):
            p.contrast("depth",cell("r5-local","left","x","a"),cell("r5-local","right","y","b"))

    def test_vary_depth_and_direction(self):
        pairs = [p.contrast("depth",cell("r1-local","left",i,"b"),cell("r1-local","right",i,"a"))
                 for i in p.FRAME_IDS]
        row, = p.summarize(pairs)
        self.assertEqual(row["recovered"],6)
        self.assertEqual(row["two_typed_loss"],0)

    def test_invalid_reasons(self):
        event = dict(stage="relationships",run="run",task="pair",attempt="test",source_ref="out",
                     error="invalid",tokens=35,hit_limit=False,items=0,outcome="invalid")
        out = dict(data=dict(nodes=[dict(id="a",label="box",kind="container")]*2))
        issue = p.inspect_problem(event,out)
        self.assertEqual(issue["duplicates"],["a"])
        self.assertFalse(issue["empty_label"] or issue["bad_kind"])
        out["data"]["nodes"] = [dict(id="a",label="",kind="container")]
        self.assertTrue(p.inspect_problem(event,out)["empty_label"])

    def test_repeat_is_not_a_prediction(self):
        event = dict(stage="review",run="run",task="review",attempt="test",source_ref="out",
                     error="length",tokens=4096,hit_limit=False,items=0,outcome="truncated")
        edge = '{"subject_id":"n1","predicate":"inside","object_id":"n2"}'
        result = p.inspect_problem(event,dict(text='{"edges":['+edge+","+edge+',{"subject'))
        self.assertEqual(result["written_edges"]["repeated"],1)
        self.assertEqual(result["outcome"],"truncated")


if __name__=="__main__":
    unittest.main()

"""The immediate parent, ancestors and ranking time are separate observables."""
import unittest
import render_paths as p


def fixture():
    inv={"room":dict(parent=None),"desk":dict(parent="room",relation="located_in"),
         "phone":dict(parent="desk",relation="on",category="phone")}
    frames=dict(inv=inv,boxes=dict.fromkeys(inv))
    nodes={k:dict(id=k,category=k)for k in inv}
    return dict(outcome="ok",frame_id="f",nodes=nodes,links={"phone":[["on","desk"]],
                "desk":[["located_in","room"]]}),frames


def measure(scene,frames):
    maps={k:k for k in scene["nodes"]}
    row,details=p.object_steps(scene,frames,(maps,maps),"phone")
    return row,p.nearby(scene,frames,(maps,maps),"phone",row)


class Coverage(unittest.TestCase):
    def test_root_and_local(self):
        scene,frames=fixture()
        self.assertTrue(measure(scene,frames)[0]["valid_path"])
        del scene["nodes"]["room"]
        scene["links"].pop("desk")
        loss,local=measure(scene,frames)
        self.assertTrue(loss["complete_masks"]and local["right_parent"]and local["right_inner"])
        self.assertFalse(loss["all_boxes"]or local["right_all"])
        frames["boxes"].pop("room")
        self.assertFalse(measure(scene,frames)[0]["complete_masks"])

    def test_conflict_and_wrong_type(self):
        for links in ([["inside","desk"]],[["on","room"]],[["on","desk"],["on","room"]]):
            scene,frames=fixture()
            scene["links"]["phone"]=links
            flags,local=measure(scene,frames)
            self.assertTrue(flags["all_boxes"])
            self.assertFalse(local["right_parent"]or local["right_all"])

    def test_unusable_prefix(self):
        scene,frames=fixture()
        scene.update(nodes={},outcome="invalid")
        flags,local=measure(scene,frames)
        self.assertEqual(p.first_miss(list(flags.values())+[False]*3),"processing")
        self.assertFalse(any(local.values()))
        with self.assertRaises(ValueError):
            p.first_miss([False,True]+[False]*8)

    def test_can_be_correct_in_history_but_not_top_answer(self):
        entry={k:True for k in p.LOCAL}
        score=p.by_rank({("f","phone"):entry},{"candidates":[{"when":False}]})
        self.assertTrue(score["available"]["right_parent"])
        self.assertFalse(score["first"]["right_parent"])

    def test_invalid_parent_path(self):
        scene,frames=fixture()
        frames["inv"]["room"]["parent"]="desk"
        with self.assertRaises(ValueError):
            measure(scene,frames)


if __name__=="__main__":
    unittest.main()

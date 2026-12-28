"""Exact matching within a response, with and without new object IDs."""
import unittest

import node_copies as c


def obj(k, **update):
    row = dict(id=f"n{k}", kind="item", label="poster", text="Poster", color="yellow", bbox=[0, 0, 5, 5])
    row.update(update)
    return row


class Copies(unittest.TestCase):
    def test_repeated_object_with_new_ids(self):
        r = c.node_stats([obj(i) for i in range(1,66)])
        self.assertEqual((r["ids"], r["boxes"], r["distinct"], r["repeated"]), (65,1,1,64))
        self.assertEqual((r["most"],r["max_ids"],r["longest"],r["last"]), (65,65,65,65))

    def test_same_id_repeated_is_not_another_id(self):
        r = c.node_stats([obj(1),obj(1)])
        self.assertEqual((r["most"],r["max_ids"]), (2,1))

    def test_alternating_content_and_same_box(self):
        r = c.node_stats([obj(i, label=str(i%2)) for i in range(10)])
        self.assertEqual((r["boxes"], r["distinct"], r["most"], r["longest"]), (1,2,5,1))

    def test_all_five_fields_must_match(self):
        part = [obj(1),obj(2, color="Yellow"),obj(3, bbox=[0,0,4,5]),obj(4,kind="container"),
                obj(5, text="poster"),obj(6,label="poster ")]
        self.assertEqual(c.node_stats(part)["distinct"], 6)
        with self.assertRaises(ValueError):
            c.node_stats([obj(1, bbox=None)])

    def test_partial_last_item_does_not_count(self):
        import json
        t = json.dumps(dict(nodes=[obj(1),obj(2)]))[:-3]
        nodes = [v for k,v in c.gl.complete_objects(t) if k == "nodes"]
        self.assertEqual(c.node_stats(nodes)["complete"], 1)
        self.assertEqual(c.node_stats([])["longest"], 0)


if __name__ == "__main__":
    unittest.main()

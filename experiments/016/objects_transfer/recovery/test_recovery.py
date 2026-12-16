import unittest

import evaluate as e


def node(key, label="book"):
    return dict(id=key,label=label,kind="item",color="white",text="",bbox=[110,210,750,870])


def detector(key="d1", label="book"):
    return dict(id=key,label=label,bbox=[.21,.11,.87,.75])


class TestReplay(unittest.TestCase):
    def test_repeated_tail_is_only_a_length_diagnostic(self):
        self.assertEqual({"suffix_chars":4,"copies":7},e.repetition("hat:"+"tan_"*7+"  "))
        self.assertEqual(0,e.repetition("1_"*30)["copies"])
        self.assertEqual(0,e.repetition("book book")["copies"])

    def test_failed_detector_is_not_an_empty_success(self):
        items,_ = e.individual("Q",dict(nodes=[node("n1")]))
        origin = {"Q":dict(status="ok",nodes=items)}
        for d in e.r.MAIN:
            origin[d] = dict(status="invalid",nodes=[])
            origin["Q+"+d] = dict(status="upstream_failed",nodes=[])
        arms,_ = e.variants("Q",origin,items,True)
        for d in e.r.MAIN:
            self.assertEqual(items,arms["Q+"+d+".backup"]["nodes"])
            for suffix in ("fallback","valid","position","agreement"):
                out = arms["Q+"+d+"."+suffix]
                self.assertEqual("upstream_failed",out["status"])
                self.assertFalse(out["nodes"])

    def test_empty_is_location_only_and_box_order_is_model_specific(self):
        raw = dict(nodes=[node("n1"," "),node("n2","notebook"),node("n3","BOOKS")])
        g,issues = e.individual("G",raw)
        q,_ = e.individual("Q",raw)
        self.assertEqual([.21,.11,.87,.75], g[0]["bbox"])
        self.assertEqual([.11,.21,.75,.87], q[0]["bbox"])
        self.assertEqual([" ","notebook","BOOKS"],[n["label"] for n in g])
        self.assertEqual(dict(empty=1,outside=1),issues)
        self.assertEqual([None,None,"book"],[e.r.canonical(n["label"]) for n in g])

    def test_both_duplicates_and_bad_boxes_dropped(self):
        raw = [node("n1"),node("n1","shelf"),node("n2"),node("n3"),node("n99"),node("n5")]
        raw[2]["bbox"][2] = 110
        raw[3]["bbox"][3] = 1001
        good, issues = e.individual("G",dict(nodes=raw))
        self.assertEqual(["n5"],[i["id"] for i in good])
        self.assertEqual(dict(duplicate=2,bad_id=1,invalid=2),issues)

    def test_competing_labels_cannot_duplicate_unnamed_item(self):
        items,_ = e.individual("G",dict(nodes=[node("n1","")]))
        proposals = [detector(),detector("d2","box")]
        used, links = e.anchored(items,proposals,False)
        self.assertEqual((1,1),(len(used["nodes"]),len(links)))
        self.assertFalse(links[0]["known"])
        self.assertFalse(e.anchored(items,proposals,True)[0]["nodes"])

    def test_known_name_rejects_conflicting_label(self):
        items,_ = e.individual("G",dict(nodes=[node("n1")]))
        for rule in (True, False):
            self.assertFalse(e.anchored(items,[detector("d2","box")],rule)[0]["nodes"])
            self.assertTrue(e.anchored(items,[detector()],rule)[0]["nodes"])

    def test_failed_whole_result_and_truncation_stay_separate(self):
        origin = {"G":dict(status="truncated",nodes=[])}
        for d in e.r.MAIN:
            origin[d] = dict(status="ok",nodes=[detector()])
            origin["G+"+d] = dict(status="upstream_failed",nodes=[])
        arms,_ = e.variants("G", origin, [], False)
        for d in e.r.MAIN:
            k = "G+"+d
            self.assertFalse(arms[k]["nodes"])
            for arm in ("backup","fallback","valid"):
                self.assertEqual([detector()],arms[k+"."+arm]["nodes"])
            for arm in ("position","agreement"):
                self.assertFalse(arms[k+"."+arm]["nodes"])
        self.assertEqual("truncated",arms["G.valid"]["status"])

    def test_one_to_one_positions_without_labels(self):
        gold = dict(img=dict(boxes=[detector(),detector("d2")]))
        positions = dict(img={"G.any":[detector("d3","xyz")]})
        values = e.tab(e.position_rows(gold,positions)["positions.tsv"])
        self.assertEqual(3,len(values))
        self.assertTrue(all((r["matched"],r["boxes"],r["complete"])==("1","2","0") for r in values))

    def test_partial_union_preserves_valid_subset(self):
        origin = {"G":dict(status="invalid",nodes=[])}
        for d in e.r.MAIN:
            origin[d] = dict(status="ok",nodes=[detector()])
            origin["G+"+d] = dict(status="upstream_failed",nodes=[])
        items,_ = e.individual("G",dict(nodes=[node("n1",""),node("n2","book")]))
        arms,_ = e.variants("G",origin,items,True)
        self.assertEqual("ok",arms["G.valid"]["status"])
        for d in e.r.MAIN:
            self.assertEqual(["n2"],[x["id"] for x in arms["G+"+d+".valid"]["nodes"]])
        self.assertFalse(origin["G"]["nodes"])


if __name__=="__main__":
    unittest.main()

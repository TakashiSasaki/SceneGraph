from unittest import TestCase,main
import household_repeat as repeat
from household_failures import summarize


class Cases(TestCase):
    def test_prefix_is_not_a_graph(self):
        text='{"edges":[{"subject_id":"n1","predicate":"on","object_id":"n1"},{"object_id":"n2"'
        row=dict(kind="R1",first_key="edges",tokens=4096,status="truncated",nodes=0,edges=0,**repeat.probe(text))
        summary=summarize([row])
        self.assertEqual(summary["truncated_self_only"],1)
        self.assertFalse(summary["ok_empty"])
        self.assertFalse(summary["with_links"])

    def test_both_directions(self):
        text='[{"object_id":"z","predicate":"on","subject_id":"b"},'
        text+='{"object_id":"b","predicate":"on","subject_id":"z"}]'
        d=repeat.probe(text)
        self.assertEqual((d["triples"],d["peak_edge"],d["self_count"]),(2,1,0))

    def test_duplicate_ignores_key_order(self):
        text='{"edges":[{"object_id":"n1","predicate":"on","subject_id":"n1"},'
        text+='{"subject_id":"n1","object_id":"n1","predicate":"on"}]}'
        self.assertEqual(repeat.probe(text)["peak_edge"],2)

    def test_partial_description_distinct_from_empty(self):
        s="The visible text on the can reads ACME."
        d=repeat.probe(s+s)
        self.assertEqual(d["peak_segment"],2)
        a=summarize([dict(kind="R0",tokens=4096,status="truncated",**d),
                     dict(kind="R1",tokens=12,status="ok",nodes=0,edges=0,first_key="nodes",**repeat.probe("{}"))])
        self.assertEqual((a["truncated_repeat"],a["ok_empty"]),(1,1))


if __name__=="__main__":
    main()

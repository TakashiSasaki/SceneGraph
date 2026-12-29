"""Regression tests for counters and changes of subject in archived TUM responses."""
import unittest

import tum_numbered_output as no


class Fields(unittest.TestCase):
    def test_count_open_value_separate_from_closed(self):
        sample = '{"id":"n2","label":"a A","text":"a","color":"red_red-RED'
        self.assertEqual(no.repeated_word(sample), (3,11,"color","red"))
        self.assertEqual(no.repeated_word('{"id":"n2","other":"n n n n"}'),(0,0,"-","-"))
        self.assertEqual(no.repeated_word('{"label":"box","text":"box"}')[0],1)

    def test_distinct_edges(self):
        def edge(i, parent="n1", predicate="on"):
            return dict(predicate=predicate,subject_id="n"+str(i),object_id=parent)
        self.assertEqual(no.numbered_edges([]),0)
        self.assertEqual(no.numbered_edges([edge(2),edge(4),edge(5),edge(5),edge(6),edge(7)]),3)
        self.assertEqual(no.numbered_edges([edge(2),edge(3,"n8"),edge(4,"n8","in")]),1)

    def test_closed_blank_labels_cannot_be_fixed_by_appending(self):
        cases = []
        rows = no.scan(4,False,cases)
        self.assertEqual(len(rows),899)
        self.assertEqual(len(cases),9)
        office = [r for r in cases if r["clip"]=="freiburg3_long_office_household"]
        self.assertEqual(len(office),6)
        bad = {int(r["frame"].split(":")[1]):(r["nodes"],r["blank"],r["unique_boxes"]) for r in office if r["blocked"]}
        self.assertEqual(bad,{1644:(47,44,23),1680:(47,45,21),1711:(46,41,18),1783:(47,46,21)})
        self.assertEqual(sorted(r["consecutive_subjects"] for r in office),[49,50,50,50,95,95])
        self.assertEqual(sum(r["blocked"] for r in cases),4)

    def test_normal_output_can_include_counters(self):
        table = no.scan(3,False)
        self.assertEqual(len(table),531)
        totals = {x["outcome"]:x for x in no.aggregate(table) if x["clip"]=="all"}
        cuts = totals["truncated"]
        self.assertEqual([cuts[k] for k in ("frames","periodic","in_label","in_text","without_period","numbered_no_period")],
                         [44,41,40,1,3,1])
        self.assertEqual(totals["ok"]["numbered"],3)
        unusual = {int(r["frame"].split(":")[1]):r for r in table if r["outcome"]=="truncated" and not r["period"]}
        self.assertEqual(set(unusual),{308,1259,1521})
        for r in unusual.values():
            self.assertEqual((r["clip"],r["boundary"],int(r["generated"]),int(r["spare"])),
                             ("freiburg2_desk","output",4096,3828))
        self.assertEqual([unusual[308][k] for k in ("nodes","edges","not_written","consecutive_subjects")],[16,96,80,95])
        self.assertEqual([unusual[1259][k] for k in ("word_field","word","occurrences","value_chars")],["label","container",495,6057])
        self.assertEqual([unusual[1521][k] for k in ("field","first_number","last_number","counter")],["label",3,686,684])


if __name__=="__main__":
    unittest.main()

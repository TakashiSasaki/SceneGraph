"""Public evidence cannot turn an unlabeled prediction into a negative verdict."""
import unittest

import evaluate_public as report
from official import HERE,read,src,stream_rows


def annotation(line,primary=False):
    return dict(id="case",group="wearing",line=line,predicate="wearing",primary=primary,
                subject=dict(label="person",bbox=[0,0,.6,1]),object=dict(label="hat",bbox=[0,0,.6,.2]))


def graph():
    a = annotation(1)
    return dict(image="case",nodes=[dict(a["subject"],uid="p"),dict(a["object"],uid="h")],
                edges=[dict(subject_id="p",predicate="wearing",object_id="h")],status="ok")


class Audit(unittest.TestCase):
    def test_assignment_and_priority(self):
        refs = [annotation(8),annotation(9,True)]
        refs[0]["object"]["bbox"][-1] = .19
        rows,witnesses = report.score_cube(graph(),refs,[],set())
        self.assertEqual(rows[90]["annotated"],1)
        self.assertEqual(rows[100]["annotated"],2)
        self.assertEqual(rows[100]["matched"],1)
        self.assertEqual(set(witnesses["matched"]),{9})

    def test_bidirectional(self):
        g = graph()
        g["edges"].append(dict(subject_id="h",predicate="wearing",object_id="p"))
        values,_ = report.score_cube(g,[annotation(2,True)],[],set())
        self.assertEqual([values[90][k] for k in ("matched","opposite","unidirectional")],[1,1,0])

    def test_repeated_absent_node(self):
        g = graph()
        g["nodes"].append(dict(g["nodes"][1],uid="h2"))
        g["edges"].append(dict(g["edges"][0],object_id="h2"))
        rows,_ = report.score_cube(g,[annotation(2,True)],[],{"hat"})
        self.assertEqual([rows[90][k] for k in ("absent","absent_emitted","absent_boxes","absent_edges")],
                         [1,1,2,2])

    def test_unknowns_and_subclasses(self):
        item = dict(description="Man",confidence=0)
        self.assertEqual(src.state("person",[item],False)[0],"unknown")
        item["description"] = "Person"
        self.assertEqual(src.state("person",[item],False)[0],"absent")
        self.assertEqual(src.state("person",[item],True)[0],"conflict")
        self.assertEqual(src.state("person",[],False)[0],"unknown")

    def test_overlap_is_separate(self):
        g = graph()
        q = dict(annotation(1),decision="positive_overlap",candidate_id="c",kind="predicate")
        values,witnesses = report.score_cube(g,[annotation(2,True)],[q],set())
        self.assertEqual(values[90]["positive_overlap"],1)
        self.assertEqual(values[90]["other_predicate"],0)
        self.assertEqual(len(witnesses["candidates"][0]["emitted"]),1)

    def test_fixed_records(self):
        audit = list(stream_rows(HERE/"references/candidates.jsonl"))
        self.assertEqual(len(audit),83)
        self.assertEqual([(q["image"],q["matched_lines"],q["identical_boxes"])
                           for q in audit if q["decision"]=="positive_overlap"],[("1504029bef1d4819",[66699],1)])
        self.assertEqual(read(HERE/"references/receipt.json")["grouped"]["90"],98)
        self.assertEqual(read(HERE/"results/receipt.json")["views"],4860)

"""Small behavioral checks for triplet scoring and graph direction."""
import unittest
import evaluate


class TripletScoring(unittest.TestCase):
    def setUp(self):
        self.target = {'subject': {'label': 'person', 'bbox': [0, 0, 0.4, 1]},
                       'object': {'label': 'hat', 'bbox': [0, 0, 0.2, 0.2]},
                       'predicate': 'wearing'}
        self.person = {'id': 'a', 'label': 'man', 'bbox': [0, 0, 0.4, 1]}
        self.hat = {'id': 'b', 'label': 'fedora', 'bbox': [0, 0, 0.2, 0.2]}

    def score(self, nodes, edges):
        return evaluate.score({'nodes': nodes, 'edges': edges}, self.target)[:2]

    def test_alias_and_direction(self):
        nodes = [self.person, self.hat]
        self.assertEqual(self.score(nodes, [{'subject_id': 'a', 'predicate': 'wears', 'object_id': 'b'}]), (True, True))
        self.assertEqual(self.score(nodes, [{'subject_id': 'b', 'predicate': 'wearing', 'object_id': 'a'}]), (True, False))

    def test_iou_threshold_and_missing_nodes(self):
        hat = {**self.hat, 'bbox': [0, 0, 0.09, 0.2]}  # IoU 0.45
        edge = [{'subject_id': 'a', 'predicate': 'wearing', 'object_id': 'b'}]
        self.assertEqual(self.score([self.person, hat], edge), (False, False))

    def test_same_node_cannot_serve_as_both_ends(self):
        target = {'subject': self.target['subject'], 'object': self.target['subject'], 'predicate': 'on'}
        graph = {'nodes': [self.person], 'edges': [{'subject_id': 'a', 'predicate': 'on', 'object_id': 'a'}]}
        self.assertEqual(evaluate.score(graph, target)[:2], (False, False))


if __name__ == '__main__':
    unittest.main()

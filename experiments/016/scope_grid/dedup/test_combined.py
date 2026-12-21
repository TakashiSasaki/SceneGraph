import unittest
from combined import measure


class TestCombined(unittest.TestCase):
    def setUp(self):
        self.ids = {str(i) for i in range(13)}
        self.first = [str(i) for i in range(12)]
        self.mapping = {"item":"0", "inner":"12", "outer":"1"}
        self.target = {"item":"inner", "inner":"outer"}

    def compute(self, groups, mapping=None):
        return measure(groups, self.ids, self.mapping if mapping is None else mapping, self.target, {"item"})

    def test_two_steps_different_inputs(self):
        outcome = self.compute([(self.first,["12"]),(["12"],["1"])])
        self.assertEqual(outcome["chain"], ["item"])
        self.assertEqual(outcome["counts"]["item_shown"], 1)
        self.assertEqual(outcome["counts"]["helpers"], 2)

    def test_only_primary_child_can_select(self):
        outcome = self.compute([(self.first,[]),(["12"],["0","1"])])
        self.assertEqual(outcome["shown"], ["inner"])
        self.assertEqual(outcome["chain"], [])

    def test_lost_middle(self):
        outcome = self.compute([(self.first,["12"]),(["12"],["1"])], {"item":"0","outer":"1"})
        self.assertEqual(outcome["both"], [])

    def test_invalid_helpers_and_keys(self):
        for groups in ([(self.first,["0"]),(["12"],[])], [(self.first,["bad"]),(["12"],[])],
                       [(self.first,[]),(["12","1"],[])], [(self.first,[])],
                       [(self.first,[]),(["12"],self.first[:4])]):
            with self.assertRaises(ValueError):
                self.compute(groups)
        with self.assertRaises(ValueError):
            self.compute([(self.first,[]),(["12"],[])], {"item":"1","inner":"1"})

    def test_empty_pool_retains_denominator(self):
        result = measure([],set(),{},self.target,{"item"})
        self.assertEqual(result["counts"]["items"],1)
        self.assertEqual(result["counts"]["calls"],0)


if __name__ == "__main__":
    unittest.main()

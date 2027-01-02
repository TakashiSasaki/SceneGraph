"""Check interval definitions on a frozen window and on small arithmetic fixtures."""
import unittest
from unittest.mock import patch

import vm_reuse as vm


class HandoffTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = list(vm.observations("sg021-tum-g-20270102-u1"))

    def test_window(self):
        summary = {x["group"]: x for x in vm.summarize(self.rows)}
        self.assertEqual(len(self.rows), 40)
        self.assertEqual((summary["new_vm"]["intervals"], summary["second"]["intervals"]), (20, 19))
        self.assertEqual(sum(x["group"] == "other_job" for x in self.rows), 1)
        self.assertEqual((summary["new_vm"]["retried"], summary["new_vm"]["retry_truncated"]), (6, 6))
        self.assertEqual(summary["second"]["failed"], 0)
        self.assertEqual(summary["new_vm"]["median_handoff_s"], 650.013)
        self.assertEqual(summary["second"]["median_handoff_s"], 322.547)

    def test_medians_and_device_groups(self):
        row = self.rows[-1]
        values = [dict(row, group="third_or_later", ready_s=x, gap_s=y, handoff_s=x+y)
                  for x, y in [(1, 40), (5, 30), (80, 1)]]
        values.append(dict(row, device="second test device"))
        out = list(vm.summarize(values))
        self.assertEqual(len(out), 2)
        sample = next(x for x in out if x["group"] == "third_or_later")
        self.assertEqual((sample["intervals"], sample["median_handoff_s"]), (3, 41))
        self.assertNotEqual(sample["median_handoff_s"], sample["median_ready_s"] + sample["median_gap_s"])

    def test_missing_endpoint(self):
        with patch.object(vm, "table", return_value=[]):
            with self.assertRaisesRegex(ValueError, "unknown end"):
                list(vm.observations("missing"))


if __name__ == "__main__":
    unittest.main()

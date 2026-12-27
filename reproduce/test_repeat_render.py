"""Guard a separate GPU rerun and the split between primary and later camera angles."""
import unittest
import repeat_render as rep


class Repeat(unittest.TestCase):
    def test_safe_names(self):
        src,report=rep.locations("study-02")
        self.assertEqual(src.name,"repeat-render-study-02")
        self.assertTrue(report.is_relative_to(rep.ROOT/".local/render-repeats"))
        for k in ("orig/../x","trial_one","9",""):
            with self.assertRaises(ValueError):
                rep.locations(k)

    def test_only_next_stages(self):
        rep.validate_steps(["D"],[])
        prior=[{"event":"end","stage":"D"}]
        rep.validate_steps(["Q","G","verifyQ","verifyG"],prior)
        for stages,history in [(["D","Q"],[]),(["Q"],[]),(["G"],prior),(["D"],prior)]:
            with self.assertRaises(ValueError):
                rep.validate_steps(stages,history)

    def test_recover_original_group_order_without_changing_within_group_ranking(self):
        rows=[dict(condition=k,clip=c) for c in ("r01","r02") for k in rep.METHODS]
        ordered=rep.original_order(rows)
        self.assertEqual(ordered[:8],rows[:4]+rows[14:18])
        self.assertEqual(ordered[8:12],rows[4:6]+rows[18:20])
        self.assertEqual(ordered[12:],rows[6:14]+rows[20:])

    def test_main_and_later_are_disjoint(self):
        frames,expected=rep.audit.catalog()
        extra=rep.extra_views.supplemental()
        self.assertEqual(len(frames),144)
        self.assertEqual(len(extra),54)
        self.assertFalse(set(frames)&{r["id"]for r in extra})


if __name__=="__main__":
    unittest.main()

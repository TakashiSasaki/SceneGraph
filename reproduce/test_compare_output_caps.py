"""Protection against confusing an output limit, an exhausted context and a valid stop."""
from pathlib import Path
import unittest

import compare_output_caps as caps


def reply(p, g, finish="length"):
    return dict(usage=dict(prompt_tokens=p, completion_tokens=g, total_tokens=p+g),
                choices=[dict(finish_reason=finish, message=dict(content="", reasoning_content="x"))])


class LengthTests(unittest.TestCase):
    def test_token_accounting_and_stop_are_distinct(self):
        for p, g, expected in [(100,512,"output"), (7800,392,"context"), (7680,512,"both")]:
            result = caps.boundary(reply(p,g), 512, 8192)
            self.assertEqual((result["boundary"], result["auxiliary"], result["empty"]), (expected,1,1))
        self.assertEqual(caps.boundary(reply(7680,512,"stop"),512,8192)["boundary"], "stop")

    def test_no_guessing_on_unexplained_truncation(self):
        for value in [reply(16,100), reply(16,513), reply(7700,512), reply(16,10,"rejected")]:
            with self.assertRaises(ValueError):
                caps.boundary(value,512,8192)
        bad = reply(200,512)
        bad["usage"]["total_tokens"] += 1
        with self.assertRaises(ValueError):
            caps.boundary(bad,512,8192)

    def test_completed_sentences_only(self):
        self.assertEqual(caps.sentences("Blue box. Blue box. Red? Blue box"), {"Blue box.":2, "Red?":1})

    def test_bad_attempt_path_is_rejected_before_access(self):
        with self.assertRaises(ValueError):
            caps.arm(Path("."), dict(attempt="a"*32,ref="../data"), 512)

    def test_per_request_thresholds_keep_unknown_locations_separate(self):
        r = dict(later=768, repeat=0, empty=1, auxiliary=1, matched=1, correct=1, held=0, wrong=0)
        other = dict(r, later=770, matched=0, correct=0)
        s = caps.summarize([r,other], "all")
        self.assertEqual((s["n"], s["median"], s["le768"], s["le1024"]), (2,769,1,2))
        self.assertEqual((s["correct"],s["unmatched_returned"],s["wrong"]), (1,1,0))


if __name__ == "__main__":
    unittest.main()

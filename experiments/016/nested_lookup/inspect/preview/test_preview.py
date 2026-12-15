"""Local PyAV smoke and rejection tests. No files or network needed."""
from fractions import Fraction
from types import SimpleNamespace
import unittest

from preview import av, np, windows, distinct, encode, audit, TICK


def solid(ms, value=110):
    raw = np.full((48, 64), 128, np.uint8)
    raw[:32] = value
    frame = av.VideoFrame.from_ndarray(raw, format="yuv420p")
    frame.time_base, frame.pts = TICK, ms
    return frame


class PreviewTests(unittest.TestCase):
    def test_privacy_floor_and_tied_pts(self):
        samples = [dict(clip_id="n03", first="0", t_ms=t) for t in (83363, 84400)]
        source = [0, 83362, 83363, 83363, 84400, 84863, 86000]
        src = SimpleNamespace(decode=lambda video: map(solid, source))
        a, b = windows(src, samples)
        self.assertEqual(a[-1], 84863)
        kept, skipped = distinct(a[1])
        self.assertEqual([i for i, _, _ in kept], [2, 4])
        self.assertEqual(skipped, [3])
        self.assertEqual([ms for _, ms, _ in b[1]], [83363, 83363, 84400, 84863])

    def test_intra_vfr_and_pixel_check(self):
        frames = [(i, ms, solid(ms, 30 + 80*i)) for i, ms in enumerate((500, 535, 610))]
        durations = {0: 35, 35: 75, 110: 36}
        data = encode(frames, durations, Fraction(25))
        self.assertLess(audit(data, frames, 1, durations)["max_frame_yuv_mae"], 5)
        self.assertEqual(data, encode(frames, durations, Fraction(25)))
        with self.assertRaisesRegex(ValueError, "YUV"):
            audit(data, [frames[0], (1, 535, solid(535, 220)), frames[2]], 1, durations)
        with self.assertRaisesRegex(ValueError, "alignment"):
            audit(data, frames, 1, {0: 34, 35: 76, 110: 36})

    def test_incomplete_prefix(self):
        src = SimpleNamespace(decode=lambda video: map(solid, (0, 10)))
        with self.assertRaisesRegex(ValueError, "end of source"):
            list(windows(src, [dict(clip_id="n01", t_ms=10)]))


if __name__ == "__main__":
    unittest.main()

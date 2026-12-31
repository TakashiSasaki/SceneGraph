"""Standard-library checks. No account, models or graphics accelerator required."""
import ast
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

import build
from cases import check
import verify as v


class TestInputs(unittest.TestCase):
    def test_observations(self):
        start = "2026-12-31T00:00:00Z"
        a = dict(t="2026-12-31 00:00:02 UTC", elapsed_s=2, status="QUEUED", terminal=False)
        b = dict(t="2026-12-31T00:04:00.01Z", elapsed_s=240, status="COMPLETE", terminal=True)
        self.assertEqual(v.check_observations(start,[a,b])["elapsed_s"],240)
        for rows in ([a,dict(b,elapsed_s=2)], [dict(a,terminal=True)], [b,b],
                     [dict(a,t=b["t"],elapsed_s=240),a]):
            with self.assertRaises(ValueError):
                v.check_observations(start,rows)

    def test_split(self):
        rows, keys = check()
        self.assertEqual(keys['synthetic_01'], 'LEFT')
        self.assertEqual(keys['synthetic_02'], 'RIGHT')
        self.assertNotEqual(keys['s08_t0_00'], keys['s08_t2_00'])
        self.assertEqual(keys['s08_t1_00'], 'UNKNOWN')
        for shape in ('None', 'TpuV5E8', 'TpuV6E8'):
            for kind in ('control', 'full'):
                code = build.assemble('sg019-build-test', shape, kind)
                spec = ast.literal_eval(ast.parse(code).body[0].value)
                self.assertEqual(spec['cases'], rows[:2] if kind == 'control' else rows)
                self.assertEqual(spec['backend'], 'cpu' if shape == 'None' else 'tpu')
                self.assertNotIn(b'gold.json', code)
                self.assertNotIn(keys['s08_t0_00'].encode(), code)
                self.assertNotIn(b'kernelSessionId', code)
                self.assertNotIn(b'tokenizedJupyterUrl', code)

    def test_grade(self):
        full = {'output': ' ラック１段 / C17 / 内箱1 / 小袋1\n', 'stop': 'end_of_turn'}
        key = 'ラック1段/C17/内箱1/小袋1'
        self.assertEqual(v.grade(full, key), 'correct')
        self.assertEqual(v.grade(dict(full, stop='length'), key), 'truncated')
        self.assertEqual(v.grade(full, None), 'ungraded')
        for bad in ('ラック1段', 'C17', key + 'です', ''):
            self.assertEqual(v.grade(dict(full, output=bad), key), 'incorrect')

    def test_records(self):
        v.check_sessions()
        for sub in sorted(v.OUT.glob('*/submission.json')):
            result = v.verify(sub.parent)
            with self.subTest(run=result['run']), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp) / sub.parent.name
                for f in sub.parent.glob('*'):
                    if f.is_file():
                        v.put(folder / f.name, f.read_bytes())
                path = folder / 'source.py'
                path.write_bytes(path.read_bytes() + b'\n')
                with self.assertRaisesRegex(ValueError, 'source digest'):
                    v.verify(folder)
                path.write_bytes((sub.parent / path.name).read_bytes())
                report = folder / 'result.json'
                if report.exists():
                    changed = deepcopy(v.read(report))
                    changed['success'] = not changed['success']
                    report.write_bytes(v.packed(changed))
                    with self.assertRaisesRegex(ValueError, 'result identity'):
                        v.verify(folder)


if __name__ == '__main__':
    unittest.main()

"""Development evidence checks. Tests use only the first published depth pair."""
import tempfile
import unittest
from pathlib import Path

from evidence06 import Sources, fixed, grid, storage_pairs
from audit06 import FULL, collect, ledger, publish


class Altered(Sources):
    def __init__(self, suffix):
        super().__init__()
        self.suffix = suffix

    def track(self, path, digest, expected=None):
        if str(path).replace("\\", "/").endswith(self.suffix):
            digest = "0" * 64
        return super().track(path, digest, expected)


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = fixed(Sources())

    def test_only_intended_transitions(self):
        expected = {"all-sampled", "parent+adjacent+nearest3", "appearance+text+parent"}
        for n in range(1, 13):
            if 2 <= n <= 4:
                expected.add({2: "subdivide1", 3: "subdivide2", 4: "tile"}[n])
            out = ledger(self.old, n)
            changed = [x for x in out if x["判定05"] != x["判定06"]]
            self.assertEqual(len(changed), len(expected))
            self.assertEqual({x["variant"] for x in changed}, expected)
            for row in changed:
                self.assertEqual((row["split"], row["判定06"]), ("development", FULL))
            for old, new in zip(self.old, out, strict=True):
                self.assertEqual(old, {k: new[k] for k in old})
                if old["split"] == "independent" or old["stage"] in ("record", "search"):
                    self.assertEqual(new["判定06"], old["判定05"])
                    self.assertEqual(new["追試"], "")

    def test_missing_key(self):
        with self.assertRaisesRegex(ValueError, "unassigned IDs"):
            ledger([x for x in self.old if x["variant"] != "subdivide1"], 3)

    def test_previous_status(self):
        bad = [dict(x, 判定05=FULL) if x["variant"] == "all-sampled" else x for x in self.old]
        with self.assertRaisesRegex(ValueError, "development/pairs"):
            ledger(bad, 1)

    def test_tampered_evidence(self):
        for path, fn in (("progress-05/ledger.tsv", fixed),
                         ("storage/reports/photos.jsonl.gz", storage_pairs),
                         ("context/raw/replay.jsonl.gz", fixed),
                         ("context/predictions/links.jsonl.gz", fixed),
                         ("directions/totals.tsv", fixed),
                         ("context/query/reports/summary.tsv", fixed),
                         ("reappear/predictions/ranks.jsonl.gz", fixed),
                         ("across/reports/summary.tsv", fixed),
                         ("b20-v1/objects.jsonl.gz", lambda src: grid(src, 1)),
                         ("b30-v1/events.jsonl.gz", lambda src: grid(src, 1)),
                         ("Q-t0-d0/photos.tsv", lambda src: grid(src, 1))):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, path):
                fn(Altered(path))

    def test_first_block(self):
        self.assertEqual(grid(Sources(), 1), [dict(block="Q-t0-d0", graphs=36, tasks=973,
                                                 comparisons=42, ok=8, hits=0, paths=0)])
        for n in (0, 13):
            with self.assertRaises(ValueError):
                grid(Sources(), n)

    def test_immutable_snapshot(self):
        results = collect(1)
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "trial"
            publish(results, dest, True)
            publish(collect(1), dest, False)
            with self.assertRaises(FileExistsError):
                publish(results, dest, True)
            (dest / "ledger.tsv").write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "snapshot mismatch"):
                publish(results, dest, False)


if __name__ == "__main__":
    unittest.main()

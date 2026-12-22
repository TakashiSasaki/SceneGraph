"""Offline estimates must match the restore plan and never modify the cache."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from estimate import estimate
from restore import catalog


class Plan(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.d = Path(folder.name)
        self.data = {"groups": {"pair": ["a", "b"]}, "files": {
            x: dict(bytes=len(x), files=2, expanded=34, sha256=hashlib.sha256(x.encode()).hexdigest())
            for x in ("a", "b")}}

    def test_disjoint_and_shared(self):
        with patch("restore.urlopen", side_effect=AssertionError):
            r = estimate(self.data, ["b", "pair", "b"], self.d/"absent")
        self.assertEqual([m["name"] for m in r["archives"]], ["b", "a"])
        self.assertEqual((r["download_bytes"], r["uncached_bytes"], r["expanded_bytes"], r["entries"]),
                         (2, 2, 68, 4))
        self.assertFalse((self.d/"absent").exists())
        with self.assertRaises(ValueError):
            estimate(self.data, ["typo"], self.d)

    def test_verified_and_incomplete(self):
        (self.d/"a.zip").write_bytes(b"a")
        (self.d/"b.zip.partial").write_bytes(b"")
        r = estimate(self.data, ["pair"], self.d)
        self.assertEqual([m["state"] for m in r["archives"]], ["verified", "partial"])
        self.assertEqual(r["uncached_bytes"], 1)
        (self.d/"a.zip").write_bytes(b"b")
        (self.d/"b.zip.partial").write_bytes(b"bb")
        r = estimate(self.data, ["pair"], self.d)
        self.assertEqual([m["state"] for m in r["archives"]], ["conflict", "conflict"])
        self.assertEqual(r["uncached_bytes"], 2)
        self.assertEqual((self.d/"a.zip").read_bytes(), b"b")
        self.assertEqual((self.d/"b.zip.partial").read_bytes(), b"bb")

    def test_catalog(self):
        data = catalog()
        r = estimate(data, ["all", *data["groups"]], self.d)
        self.assertEqual(set(data["groups"]["all"]), set(data["files"]))
        self.assertEqual(len(r["archives"]), len(data["files"]))
        self.assertEqual(r["uncached_bytes"], sum(m["bytes"] for m in data["files"].values()))


if __name__ == "__main__":
    unittest.main()

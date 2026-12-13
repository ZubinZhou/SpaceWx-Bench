"""Exercise offline failure modes for the storm study. No archive access."""

import tempfile
import unittest
import warnings
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np

import replay
from refit import fill
from score import dt, keyed, metrics


class TestStorm(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.archive = self.folder / "candidate.zip"
        self.dest = self.folder / "inputs"
        self.path = "SpaceWx-Bench-" + replay.REVISION + "/companions/time-transfer/storm-grid/a"
        import hashlib

        digest = hashlib.sha256(b"expected").hexdigest()
        context = patch.object(replay, "CONTROL", {"a": digest})
        context.start()
        self.addCleanup(context.stop)

    def test_input(self):
        with ZipFile(self.archive, "w") as z:
            z.writestr(self.path, b"expected")
            z.writestr("unrelated", "do not read")
        replay.unpack(self.archive, self.dest)
        self.assertEqual([p.name for p in self.dest.iterdir()], ["a"])

    def test_incorrect_value(self):
        with ZipFile(self.archive, "w") as z:
            z.writestr(self.path, b"changed")
        with self.assertRaises(ValueError):
            replay.unpack(self.archive, self.dest)

    def test_other_revision(self):
        with ZipFile(self.archive, "w") as z:
            z.writestr(self.path.replace(replay.REVISION, "other"), b"expected")
        with self.assertRaises(ValueError):
            replay.unpack(self.archive, self.dest)

    def test_oversize(self):
        with ZipFile(self.archive, "w") as z:
            z.writestr(self.path, b"x" * 1_000_001)
        with self.assertRaises(ValueError):
            replay.unpack(self.archive, self.dest)

    def test_duplicate_object(self):
        with warnings.catch_warnings(), ZipFile(self.archive, "w") as z:
            warnings.simplefilter("ignore", UserWarning)
            z.writestr(self.path, b"expected")
            z.writestr(self.path, b"expected")
        with self.assertRaises(FileExistsError):
            replay.unpack(self.archive, self.dest)

    def test_unique_issue(self):
        with self.assertRaises(ValueError):
            keyed([{"id": "x"}, {"id": "x"}], "id")

    def test_clock(self):
        for t in ("2024-01-01T00:00:00", "2024-01-01T00:00:00+01:00"):
            with self.assertRaises(ValueError):
                dt(t)

    def test_gap_policy(self):
        means = np.arange(120, dtype=np.float32)
        train = np.tile(means, (2, 1))
        past = np.full((1, 24, 5), np.nan, dtype=np.float32)
        past[0, 3, 2] = 700.0
        past[0, -1, 2] = 999.0
        a = fill(past, train, "carry").reshape(24, 5)
        b = fill(past, train, "mean").reshape(24, 5)
        self.assertEqual(a[0, 2], 2)
        self.assertEqual(a[2, 2], 12)
        self.assertEqual(a[4, 2], 700)
        self.assertEqual(a[22, 2], 700)
        self.assertEqual(a[23, 2], 999)
        self.assertEqual(b[4, 2], 22)
        np.testing.assert_array_equal(a[:, 1], means[1::5])

    def test_weighting(self):
        total = np.array([[8.0], [9.0]])
        n = np.array([2, 1])
        self.assertAlmostEqual(metrics(total, n, "pooled")[0], (17 / 3) ** 0.5)
        self.assertAlmostEqual(metrics(total, n, "equal")[0], (13 / 2) ** 0.5)


if __name__ == "__main__":
    unittest.main()

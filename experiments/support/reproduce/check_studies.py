"""Offline checks for the optional study runner, including interrupted archive transfers."""

from hashlib import sha256, md5
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import main, TestCase
from unittest.mock import patch, Mock
from zipfile import ZipFile

import replay_studies as runner

sys.path.insert(0, str(runner.EX / "magnet"))
import retrieve as magnet
from check_replay import compare


class Checks(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = b"example"
        self.file = {
            "bytes": 7,
            "sha256": sha256(self.data).hexdigest(),
            "md5": md5(self.data).hexdigest(),
        }

    def test_registry(self):
        names = runner.materials()
        self.assertEqual(len(names), 42)
        for key, h in names.items():
            self.assertIn(Path(key).suffix, {".md", ".csv", ".json"})
            self.assertRegex(h, r"^[a-f0-9]{64}$")

    def test_study_cache(self):
        def fixture(url, target):
            with ZipFile(target, "x") as z:
                prefix = "SpaceWx-Bench-" + runner.REV + "/companions/"
                z.writestr(prefix + "a.json", self.data)
                z.writestr(prefix + "script.py", "do not load")

        with (
            patch.object(runner, "materials", return_value={"a.json": self.file["sha256"]}),
            patch.object(runner, "retrieve", side_effect=fixture) as get,
        ):
            with self.assertRaises(FileNotFoundError):
                runner.prepare(self.root, True)
            get.assert_not_called()
            folder = runner.prepare(self.root, False)
            self.assertEqual(list(folder.iterdir()), [folder / "a.json"])
            self.assertEqual(runner.prepare(self.root, True), folder)
            (folder / "a.json").write_bytes(b"altered")
            for offline in (True, False):
                with self.assertRaises(ValueError):
                    runner.prepare(self.root, offline)
            get.assert_called_once()

    def test_multiple_paths(self):
        with self.assertRaises(ValueError):
            runner.unpack_selected(
                self.root / "unused.zip",
                self.root,
                runner.REV,
                {"a": ("same.json", ""), "b": ("same.json", "")},
            )

    def test_magnet_cache(self):
        cache = self.root / "magnet"
        with (
            patch.object(magnet, "FILES", {"public.zip": self.file}),
            patch.object(magnet, "download") as get,
        ):
            with self.assertRaises(FileNotFoundError):
                magnet.verify(cache, True)
            get.assert_not_called()
            file = cache / "public.zip"
            file.write_bytes(self.data)
            magnet.verify(cache, True)
            file.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                magnet.verify(cache, False)
            get.assert_not_called()

    def test_magnet_resume(self):
        dest = self.root / "public.zip"
        pending = dest.with_suffix(".zip.partial")
        pending.write_bytes(self.data[:2])
        with (
            patch.object(magnet, "FILES", {"public.zip": self.file}),
            patch.object(magnet, "part", return_value=self.data[2:]) as part,
        ):
            magnet.download(None, dest, 7)
            self.assertEqual(part.call_args.args[-3:], (2, 6, 7))
            self.assertEqual(dest.read_bytes(), self.data)
            self.assertFalse(pending.exists())

    def test_zenodo_ranges(self):
        session = Mock()
        response = session.get.return_value.__enter__ = Mock()
        session.get.return_value.__exit__ = Mock(return_value=False)
        r = response.return_value
        r.headers = {"Content-Range": "bytes 0-6/7"}
        r.iter_content.return_value = [self.data]
        r.status_code = 206
        self.assertEqual(magnet.part(session, "example", 0, 6, 7), self.data)
        r.status_code = 200
        with self.assertRaises(ValueError):
            magnet.part(session, "example", 0, 6, 7)
        r.status_code = 206
        with self.assertRaises(ValueError):
            magnet.part(session, "example", 1, 6, 7)
        r.iter_content.return_value = [self.data, b"!"]
        with self.assertRaises(ValueError):
            magnet.part(session, "example", 0, 6, 7)
        r.status_code = 429
        r.headers = {"Retry-After": "181"}
        with self.assertRaises(ValueError):
            magnet.part(session, "example", 0, 6, 7)

    def test_magnet_metrics(self):
        ref = dict(n=1, nt=[0.0])
        for bad in (
            {},
            dict(n=True, nt=[0.0]),
            dict(n=2, nt=[0.0]),
            dict(n=1, nt=[]),
            dict(n=1, nt=[float("nan")]),
            dict(n=1, nt=[0.0001]),
        ):
            with self.assertRaises(ValueError):
                compare(bad, ref, [], "test")
        gaps = []
        compare(dict(n=1, nt=[1.0e-9]), ref, gaps, "test")
        self.assertEqual(gaps, [1.0e-9])


if __name__ == "__main__":
    main()

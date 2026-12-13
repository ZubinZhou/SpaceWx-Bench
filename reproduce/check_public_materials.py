"""Offline fault tests for the public materials and legacy release downloaders."""
import hashlib
from io import BytesIO
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch
from urllib.error import HTTPError
import warnings
from zipfile import ZipFile, ZipInfo

import fetch_release as legacy
import public_materials as public


class Reply(BytesIO):
    status = 200

    def __init__(self, data, size=None):
        super().__init__(data)
        self.headers = {"Content-Length": str(size if size is not None else len(data))}


class Interrupted(Reply):
    def read(self, n=-1):
        if self.tell():
            raise TimeoutError("interrupted after partial body")
        return super().read(n)


class Checks(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / "out"
        self.body = b"expected"
        self.artifact = dict(file="test.zip", commit=public.REVISION,
                             sha256=hashlib.sha256(self.body).hexdigest())

    def test_frozen_inventory(self):
        paths = public.required_files()
        self.assertEqual(84, len(paths))
        self.assertEqual(73, sum(k.startswith("expected/") for k,h in paths.values()))
        self.assertEqual(7, sum(k.startswith("references/") for k,h in paths.values()))
        self.assertEqual({"release.zip"}, {k for k,h in paths.values() if "/" not in k})
        self.assertEqual(3, sum(k.startswith("companions/horizons-vectors/") for k in paths))

    def test_archive(self):
        root = "SpaceWx-Bench-" + public.REVISION + "/"
        paths = {"a": ("expected/a", self.artifact["sha256"])}
        with patch.object(public, "required_files", return_value=paths), patch("builtins.print"):
            for kind in ("wrong", "repeat", "absent", "link", "valid"):
                with self.subTest(kind=kind):
                    file = self.root / (kind + ".zip")
                    with ZipFile(file, "x") as z:
                        z.writestr(root + "../../outside", b"ignored")
                        if kind != "absent":
                            info = ZipInfo(root + "a")
                            if kind == "link":
                                info.external_attr = (stat.S_IFLNK | 0o777) << 16
                            z.writestr(info, b"changed" if kind == "wrong" else self.body)
                            if kind == "repeat":
                                with warnings.catch_warnings():
                                    warnings.simplefilter("ignore", UserWarning)
                                    z.writestr(root + "a", self.body)
                    if kind == "valid":
                        public.prepare(self.out, archive=file)
                        self.assertEqual((self.out/"expected/a").read_bytes(), self.body)
                        self.assertEqual(1, sum(p.is_file() for p in self.out.rglob("*")))
                        with self.assertRaises(FileExistsError):
                            public.prepare(self.out, archive=file)
                    else:
                        with self.assertRaises(ValueError):
                            public.prepare(self.out, archive=file)
                        self.assertFalse(self.out.exists())
                    self.assertFalse((self.root/"outside").exists())

    def test_subset_ignores_unrequested_members(self):
        with ZipFile(self.root/"sample.zip", "x") as z:
            z.writestr("SpaceWx-Bench-"+public.REVISION+"/included", self.body)
        files = {"included": ("release.zip", self.artifact["sha256"]),
                 "elsewhere": ("references/unused", self.artifact["sha256"])}
        with patch.object(public, "required_files", return_value=files), patch("builtins.print"):
            for invalid in (set(), {"unknown"}):
                with self.assertRaises(ValueError):
                    public.prepare(self.out, archive=self.root/"sample.zip", subset=invalid)
            public.prepare(self.out, archive=self.root/"sample.zip", subset={"release.zip"})
        self.assertEqual([x.name for x in self.out.iterdir()], ["release.zip"])
        self.assertEqual((self.out/"release.zip").read_bytes(), self.body)

    def test_retry(self):
        responses = [Interrupted(b"partial data"), Reply(b"short", size=10), Reply(self.body)]
        with patch.object(public, "urlopen", side_effect=responses) as get, patch.object(public.time, "sleep"), \
                patch("builtins.print"):
            public.retrieve("https://example.invalid/zip", self.out)
            self.assertEqual(3, get.call_count)
            self.assertEqual(self.body, self.out.read_bytes())

    def test_no_retry_missing(self):
        missing = HTTPError("https://example.invalid/zip", 404, "absent", {}, None)
        with patch.object(public, "urlopen", side_effect=missing) as get, self.assertRaises(HTTPError):
            public.retrieve("https://example.invalid/zip", self.out)
        self.assertEqual(1, get.call_count)
        self.assertFalse(self.out.exists())

    def test_api_replaces_partial(self):
        with patch.object(legacy, "urlopen", side_effect=[Interrupted(b"stale content"), Reply(self.body)]) as get:
            self.assertEqual(self.body, legacy.fetch(self.artifact, self.out).read_bytes())
            alternate = get.call_args.args[0]
            self.assertTrue(alternate.full_url.endswith("test.zip?ref=" + public.REVISION))
            self.assertEqual(alternate.get_header("Accept"), "application/vnd.github.raw+json")
            self.assertEqual(self.body, legacy.fetch(self.artifact, self.out).read_bytes())
            self.assertEqual(2, get.call_count)

    def test_wrong_digest_fails(self):
        for results in ([Reply(b"changed")], [TimeoutError(), Reply(b"changed")]):
            with patch.object(legacy, "urlopen", side_effect=results) as get, self.assertRaises(ValueError):
                legacy.fetch(self.artifact, self.out)
            self.assertEqual(len(results), get.call_count)
            self.assertFalse((self.out / self.artifact["file"]).exists())

    def test_local_only(self):
        source = self.root / "copy"
        source.write_bytes(self.body)
        with patch.object(legacy, "urlopen", side_effect=AssertionError("no network")):
            path = legacy.fetch(self.artifact, self.out, source)
            self.assertEqual(path.read_bytes(), self.body)
            path.write_bytes(b"wrong local copy")
            with self.assertRaises(ValueError):
                legacy.fetch(self.artifact, self.out, source)


if __name__ == "__main__":
    main()

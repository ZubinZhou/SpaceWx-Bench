"""Obtain the pinned records kit. Optionally verify a predownloaded ZIP."""

from pathlib import Path
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile
from urllib.request import urlopen, Request

URL = "https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/full-materials/companions/records/SpaceWx-Bench-Records.zip"
EXPECTED = "caae96368b06266abff10c6b421e4a7b508e170b20a700dbab0b82d39de03ecb"
LENGTH = 6_137_706


def obtain(archive=None):
    if archive is not None:
        data = archive.read_bytes()
    else:
        with urlopen(
            Request(URL, headers={"User-Agent": "SpaceWx-Bench offline kit"}),
            timeout=80,
        ) as response:
            if response.geturl() != URL:
                raise ValueError("unexpected redirect")
            data = response.read(LENGTH + 1)
    if len(data) != LENGTH or sha256(data).hexdigest() != EXPECTED:
        raise ValueError("The records kit does not match this revision")
    return data


def unpack(data, root):
    root.mkdir(exist_ok=False, parents=True)
    with ZipFile(BytesIO(data)) as z:
        expected = {
            line[66:]: line[:64] for line in z.read("SHA256SUMS").decode().splitlines()
        }
        if sorted(z.namelist()) != sorted([*expected, "SHA256SUMS"]):
            raise ValueError("inventory")
        for k in z.namelist():
            dest = root / k
            if not dest.resolve().is_relative_to(root.resolve()):
                raise ValueError("filename")
            payload = z.read(k)
            if k in expected and sha256(payload).hexdigest() != expected[k]:
                raise ValueError(k)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as f:
                f.write(payload)
    print("Verified files", len(expected) + 1, EXPECTED)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--archive", type=Path)
    a = p.parse_args()
    unpack(obtain(a.archive), a.out)

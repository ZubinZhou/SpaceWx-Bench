"""Rebuild the exact article kit from component releases. CPython 3.11, no packages."""

import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile, ZipInfo, ZIP_STORED

ROOT = "https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/"
COMPONENTS = {
    "six": (
        "3567f774dd4a34c60488a0eaa439f5de2f04418f/companions/transfer/history/paper/SpaceWx-Bench-KDD.zip",
        76_235_467,
        "746a70b1bce20f80b62b84c641da57ec2917f293c7d65a9de127915c9ca45ec4",
    ),
    "study": (
        "96a8e81bdc0a6ae4d51ddf6e6b40171264c2cac8/companions/records/SpaceWx-Bench-Records.zip",
        6_137_706,
        "caae96368b06266abff10c6b421e4a7b508e170b20a700dbab0b82d39de03ecb",
    ),
    "additions": (
        "e7e998e77b0b90da4cd4d987e653edc0d13af6a6/companions/records/paper/Additions.zip",
        1_814_924,
        "b2590ff30d9daa195550398d3aef5582f5e7d3baa3619ccd53adb34141c68f4b",
    ),
}
EXPECTED = "943e9a9ffc233b24418c0df87a64d71c79881d98de459e96fc78821de385d1c2"


def component(key, path):
    url, size, pin = COMPONENTS[key]
    if path is None:
        url = ROOT + url
        print("Reading", url, flush=True)
        stream = urlopen(
            Request(url, headers={"User-Agent": "SpaceWx-Bench kit"}), timeout=120
        )
    else:
        stream = path.open("rb")
    with stream as f:
        if path is None and f.geturl() != url:
            raise ValueError("unexpected redirect")
        data = f.read(size + 1)
    if len(data) != size or sha256(data).hexdigest() != pin:
        raise ValueError(key + " failed the size or digest test")
    return data


def rebuild(additions, six, study):
    with ZipFile(BytesIO(additions)) as archive:
        files = {k: archive.read(k) for k in archive.namelist()}
    files["Six-tasks.zip"] = six
    files["SpaceWx-Bench-Records.zip"] = study
    result = BytesIO()
    with ZipFile(result, "w") as z:
        for k, payload in sorted(files.items()):
            item = ZipInfo(k, date_time=(2026, 12, 16, 0, 0, 0))
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            z.writestr(item, payload, compress_type=ZIP_STORED)
    data = result.getvalue()
    if sha256(data).hexdigest() != EXPECTED:
        raise ValueError("combined digest differs")
    return data


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path, help="new ZIP file")
    for key in COMPONENTS:
        p.add_argument(
            "--" + key, type=Path, help="use this local ZIP in place of a download"
        )
    a = p.parse_args()
    if a.out.exists() or a.out.is_symlink():
        p.error("choose an unused output path")
    try:
        data = rebuild(**{k: component(k, getattr(a, k)) for k in COMPONENTS})
        with a.out.open("xb") as f:
            f.write(data)
        print("Verified", len(data), EXPECTED)
    except (OSError, ValueError) as e:
        p.error(str(e))


if __name__ == "__main__":
    main()

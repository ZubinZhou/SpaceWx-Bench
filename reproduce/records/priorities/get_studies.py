"""Download or verify the three pinned numerical studies. CPython standard library."""

import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = "https://raw.githubusercontent.com/ZubinZhou/SpaceWx-Bench/"
FILES = {
    "SpaceWx-Bench-KDD.zip": (
        "e7e998e77b0b90da4cd4d987e653edc0d13af6a6/companions/records/paper/",
        84188325,
        "943e9a9ffc233b24418c0df87a64d71c79881d98de459e96fc78821de385d1c2",
    ),
    "SpaceWx-Bench-Lead-Audit.zip": (
        "19a7bfb9cef3974133f9a1eea8e3e901abeae66a/companions/records/leads/",
        6204526,
        "be4d425ed8aacc529d130a7d94385eaba373608fc2f116c67017357b813b87ff",
    ),
    "SpaceWx-Bench-Horizons.zip": (
        "683c9855195b99e6886cbc8150489be471c31cca/companions/records/horizon/",
        8809340,
        "124f04dc6562bafea60a5c5d8a050b111df64ba8e9645095b84e8595dcb42e58",
    ),
}


def check(path, download=False):
    path = path.resolve()
    if download:
        path.mkdir(parents=True, exist_ok=True)
    results = {}
    for name, (loc, size, pin) in FILES.items():
        file = path / name
        if file.resolve() != file or file.is_symlink():
            raise ValueError(name)
        if not file.exists() and download:
            url = ROOT + loc + name
            print("Downloading", name, flush=True)
            req = Request(
                url,
                headers={
                    "Accept-Encoding": "identity",
                    "User-Agent": "SpaceWx-Bench numerical materials",
                },
            )
            with urlopen(req, timeout=150) as f:
                if f.geturl() != url or f.status != 200:
                    raise ValueError("unexpected response")
                buf = f.read(size + 1)
            if len(buf) != size or hashlib.sha256(buf).hexdigest() != pin:
                raise ValueError("unexpected download for " + name)
            with file.open("xb") as f:
                f.write(buf)
            del buf
        if not file.is_file():
            raise FileNotFoundError(str(file))
        with file.open("rb") as f:
            if (
                file.stat().st_size != size
                or hashlib.file_digest(f, "sha256").hexdigest() != pin
            ):
                raise ValueError("unexpected local file " + name)
        results[name] = pin
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--offline", action="store_true", help="verify local copies only")
    args = p.parse_args()
    print(json.dumps(check(args.directory, not args.offline), indent=2))

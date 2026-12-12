"""Fetch or verify an immutable Space Weather Forecast Benchmark archive."""

import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
from shutil import copyfileobj
import stat
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile


REGISTRY = Path(__file__).resolve().parents[1] / "ARTIFACTS.json"
PUBLIC_PREFIX = "https://raw.githubusercontent.com/Jokerzhouzhibin/Space-Weather-Forecast-Bench"


def digest(path):
    result = sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def fetch(artifact, directory, source=None):
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / artifact["file"]
    if destination.exists():
        if digest(destination) != artifact["sha256"]:
            raise ValueError(f"An existing archive has an unexpected SHA-256: {destination}")
        return destination

    url = f"{PUBLIC_PREFIX}/{artifact['commit']}/releases/{artifact['file']}"
    with TemporaryDirectory(dir=directory) as staging:
        download = Path(staging) / artifact["file"]
        stream = source.open("rb") if source else urlopen(url, timeout=60)
        with stream, download.open("xb") as out:
            copyfileobj(stream, out)
        if digest(download) != artifact["sha256"]:
            raise ValueError(f"Unexpected SHA-256 for {artifact['file']}")
        # The target lives next to the checked temporary file on the same volume.
        if destination.exists():
            raise FileExistsError(destination)
        download.rename(destination)
    return destination


def extract(archive, destination):
    if destination.exists():
        raise FileExistsError(f"Select a new extraction directory: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as staging, ZipFile(archive) as bundle:
        output = (Path(staging) / "source").resolve()
        output.mkdir()
        for member in bundle.infolist():
            path = PurePosixPath(member.filename)
            if (not path.parts or path.is_absolute() or ".." in path.parts or "\\" in member.filename
                    or ":" in member.filename or stat.S_ISLNK(member.external_attr >> 16)):
                raise ValueError(f"Unsafe archive member: {member.filename!r}")
        bundle.extractall(output)
        if destination.resolve() != destination or output.parent.parent != destination.parent.resolve():
            raise ValueError("The extraction path changed")
        output.rename(destination)


def main():
    items = json.loads(REGISTRY.read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", choices=items)
    parser.add_argument("--directory", type=Path, default=Path(".replay/artifacts"))
    parser.add_argument("--source", type=Path, help="Verify and copy an existing archive instead of downloading it")
    parser.add_argument("--extract", type=Path, help="Extract verified files into this new directory")
    args = parser.parse_args()
    if args.source and digest(args.source) != items[args.artifact]["sha256"]:
        parser.error("Unexpected SHA-256 for --source")
    archive = fetch(items[args.artifact], args.directory.resolve(), args.source)
    if args.extract:
        extract(archive, args.extract.resolve())
    print(archive)


if __name__ == "__main__":
    main()

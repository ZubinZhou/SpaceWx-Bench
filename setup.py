"""Install the same pinned, small runtime files as the starter archive."""

import hashlib
from pathlib import Path
from setuptools import setup
from setuptools.command.build_py import build_py


class Runtime(build_py):
    def run(self):
        super().run()
        for line in Path("reproduce/RUNTIME.sha256").read_text(encoding="utf8").splitlines():
            expected, name = line.split("  ", 1)
            path = Path(name)
            if (
                path.is_absolute()
                or ".." in path.parts
                or hashlib.sha256(path.read_bytes()).hexdigest() != expected
            ):
                raise ValueError("Invalid starter asset: " + name)
            out = Path(self.build_lib) / "spacewx/_runtime" / name
            out.parent.mkdir(exist_ok=True, parents=True)
            self.copy_file(str(path), str(out))


setup(cmdclass={"build_py": Runtime})

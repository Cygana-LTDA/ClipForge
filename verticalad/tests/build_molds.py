"""Work folders built once and handed to each test as they were (test_build_blocks.py, test_build_plan.py): the
synthetic raw file and the first build of the same edit were the same 2 to 10 s in every test.

What keeps the tests as independent as when each one built its own:
- build.py writes absolute paths (the plan, the receipts, the concat lists), and its receipts also hold the file id,
  size and time of the raw file and of every output (keys.file_stamp, in media/): in a plain copy it would redo what the
  test expects to see reused. So a mold is built at `site`, every test works at `site`, one at a time, and the files
  put back there are the very ones of the build: hard links to `files`, with the same id, path, size and time;
- a second folder, `copy`, has the bytes. A file some test wrote in place is put right from it before the next test
  gets it, and `copy` itself, which no test can reach, is hashed each time: if it changed, the suite stops;
- the shared media cache is inside the folder, with the links the build made between it and the work folder."""
from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path


def fingerprint(folder: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(folder.rglob("*")):
        digest.update(path.relative_to(folder).as_posix().encode("utf-8") + b"\0")
        if path.is_file():
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


class Molds:
    def __init__(self, root: Path):
        self.root = root
        self.site = root / "site"               # where every mold is built and every test works
        self._made: dict[str, tuple[str, dict[str, int], object]] = {}

    def folder(self, name: str) -> Path:
        return self.root / "copy" / name

    def workspace(self, name: str, make) -> tuple[Path, object]:
        """(site as `make(site)` left it, what it returned). `make` fills the site and runs only the first time;
        what it returns must not be changed by the caller."""
        if name not in self._made:
            self._clear()
            result = make(self.site)
            shutil.copytree(self.site, self.folder(name))
            shutil.copytree(self.site, self.root / "files" / name, copy_function=os.link)
            times = {p.relative_to(self.site).as_posix(): p.stat().st_mtime_ns for p in self.site.rglob("*") if p.is_file()}
            self._made[name] = (fingerprint(self.folder(name)), times, result)
        expected, times, result = self._made[name]
        assert fingerprint(self.folder(name)) == expected, f"o molde {name} foi alterado por um teste"
        self._clear()
        for rel, mtime in times.items():
            file, good = self.root / "files" / name / rel, self.folder(name) / rel
            if file.stat().st_mtime_ns != mtime or file.read_bytes() != good.read_bytes():
                file.write_bytes(good.read_bytes())         # in place: the id stays
                os.utime(file, ns=(mtime, mtime))
        shutil.copytree(self.root / "files" / name, self.site, copy_function=os.link)
        return self.site, result

    def _clear(self) -> None:
        if self.site.exists():
            shutil.rmtree(self.site)

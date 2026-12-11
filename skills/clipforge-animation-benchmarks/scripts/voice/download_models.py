"""Download the pinned voice-benchmark model files and record their provenance.

Standard library only, so it runs in any Python. Files are fetched from the
`resolve/<revision>` URL of each Hugging Face repository listed in
`models.json`. A file that already exists with the published SHA-256 is
reused; a partial `.part` file is resumed with an HTTP range request. The
published LFS hash is the acceptance gate: a mismatch deletes only that
benchmark-owned `.part` file and fails the run instead of keeping bad weights.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHUNK = 4 * 1024 * 1024


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def fetch(url: str, target: Path, attempts: int = 6) -> None:
    partial = target.with_name(target.name + ".part")
    target.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(1, attempts + 1):
        offset = partial.stat().st_size if partial.exists() else 0
        request = urllib.request.Request(url, headers={"User-Agent": "clipforge-voice-bench/1"})
        if offset:
            request.add_header("Range", f"bytes={offset}-")
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                # A server that ignores the range answers 200: restart the file.
                mode = "ab" if offset and response.status == 206 else "wb"
                with partial.open(mode) as stream:
                    while block := response.read(CHUNK):
                        stream.write(block)
            os.replace(partial, target)
            return
        except OSError as error:  # urllib errors derive from OSError
            print(f"retry {attempt}/{attempts} {target.name}: {error}", file=sys.stderr, flush=True)
            time.sleep(min(60, 5 * attempt))
    raise RuntimeError(f"Download failed after {attempts} attempts: {url}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models-root", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True, help="Provenance JSON to write")
    parser.add_argument("--only", action="append", help="Model id from models.json; repeatable")
    args = parser.parse_args()

    spec = json.loads((HERE / "models.json").read_text(encoding="utf-8"))
    selected = [model for model in spec["models"] if not args.only or model["id"] in args.only]
    if args.only and len(selected) != len(set(args.only)):
        parser.error("Unknown model id in --only")

    provenance = json.loads(args.manifest.read_text(encoding="utf-8")) if args.manifest.exists() else {"files": []}
    known = {(item["model"], item["path"]): item for item in provenance["files"]}
    for model in selected:
        root = args.models_root / model["id"]
        for entry in model["files"]:
            target = root / entry["path"]
            url = f"https://huggingface.co/{model['repo']}/resolve/{model['revision']}/{entry['path']}"
            expected = entry.get("sha256")
            if target.exists() and (expected is None or target.stat().st_size == entry.get("bytes", target.stat().st_size)):
                actual = sha256_file(target)
                if expected and actual != expected:
                    raise RuntimeError(f"Existing file does not match the published hash: {target}")
            else:
                print(f"downloading {model['id']}/{entry['path']}", flush=True)
                fetch(url, target)
                actual = sha256_file(target)
                if expected and actual != expected:
                    target.unlink()
                    raise RuntimeError(f"SHA-256 mismatch for {url}")
            known[(model["id"], entry["path"])] = {
                "model": model["id"], "repo": model["repo"], "revision": model["revision"], "license": model["license"],
                "path": entry["path"], "url": url, "bytes": target.stat().st_size, "sha256": actual,
                "publishedSha256Verified": bool(expected),
            }
            print(f"ok {model['id']}/{entry['path']} {target.stat().st_size}", flush=True)
            provenance["files"] = sorted(known.values(), key=lambda item: (item["model"], item["path"]))
            args.manifest.parent.mkdir(parents=True, exist_ok=True)
            temporary = args.manifest.with_suffix(".tmp")
            temporary.write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
            os.replace(temporary, args.manifest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

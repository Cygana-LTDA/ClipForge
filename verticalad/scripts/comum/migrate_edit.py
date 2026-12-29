"""Migrate an edit.json from clipforge.vertical-ad-edit v1 to v2 (references/edit-json.md).

usage: .venv/Scripts/python.exe verticalad/scripts/comum/migrate_edit.py IN.json OUT.json
       [--source-width W]

- The single `source` becomes `sources: {"main": {"file": ...}}` and every take gets `"source": "main"`.
- v2 normalizes each source to 1080 px wide before `frame.scale`, while v1 scaled the decoded raw
  frame. To keep the same framing, `frame.scale` is multiplied by decodedWidth / 1080 (rotation
  applied; ffprobe reads it unless --source-width is given). cropX, cropY and face are pixels of the
  scaled plate / output frame and stay as they are. A 1080-wide raw keeps its scale untouched.
- Relative paths that are relative to the edit.json folder (`source`, `music.file`,
  `overlay.timeline/html/css`, `output`, `cover.output` and those of `hooks[]`) are rebased when OUT
  lives in another folder.
- OUT is never overwritten, and the migrated document is validated with adlib.load_edit before it
  is published. The input file is only read.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder, scheduler/ and the repository on sys.path)
import adlib
from media import media_tools

# Fields whose relative paths start at the edit.json folder (see references/edit-json.md).
EDIT_RELATIVE = (("music", "file"), ("overlay", "timeline"), ("overlay", "html"), ("overlay", "css"), ("cover", "output"))


def rebase(p: str, src_dir: Path, dst_dir: Path) -> str:
    """Path text relative to dst_dir that points where `p` (relative to src_dir) pointed. Absolute
    paths stay absolute; a path on another drive cannot be relative and becomes absolute."""
    if Path(p).is_absolute() or src_dir.resolve() == dst_dir.resolve():
        return p
    target = (src_dir / p).resolve()
    try:
        return Path(os.path.relpath(target, dst_dir.resolve())).as_posix()
    except ValueError:
        return target.as_posix()


def migrate(d: dict, src_dir: Path, dst_dir: Path, source_width: int | None) -> dict:
    """v1 document -> v2 document (pure apart from the caller-provided decoded width)."""
    if d.get("version") != 1:
        raise ValueError(f"only version 1 can be migrated (got {d.get('version')!r})")
    out = {}
    for key, value in d.items():               # keep the key order of the original document
        if key == "version":
            out[key] = 2
        elif key == "source":
            out["sources"] = {adlib.MAIN_SOURCE_ID: {"file": rebase(value, src_dir, dst_dir)}}
        else:
            out[key] = copy.deepcopy(value)
    for parent, key in EDIT_RELATIVE:
        if isinstance(out.get(parent), dict) and isinstance(out[parent].get(key), str):
            out[parent][key] = rebase(out[parent][key], src_dir, dst_dir)
    for doc in (out, *(out.get("hooks") or [])):
        if isinstance(doc.get("output"), str):
            doc["output"] = rebase(doc["output"], src_dir, dst_dir)
        if doc is not out and isinstance((doc.get("cover") or {}).get("output"), str):
            doc["cover"]["output"] = rebase(doc["cover"]["output"], src_dir, dst_dir)
    for t in out["takes"]:
        # "source" right after "id" so the take reads like the v2 examples
        items = list(t.items())
        t.clear()
        for i, (k, v) in enumerate(items):
            t[k] = v
            if i == 0:
                t["source"] = adlib.MAIN_SOURCE_ID
        t.setdefault("source", adlib.MAIN_SOURCE_ID)
    if source_width is None:
        raise ValueError("decoded source width unknown")
    if source_width != 1080:
        fr = out.setdefault("frame", {})
        scale = float(fr.get("scale", (adlib.NEUTRAL_FRAME if out.get("defaults") == "neutral" else adlib.FRAME_DEFAULTS)["scale"]))
        # v1: plate = W*scale wide; v2: plate = 1080*scale' wide -> scale' = scale * W / 1080
        fr["scale"] = round(scale * source_width / 1080, 6)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("input", help="edit.json v1 to read")
    ap.add_argument("output", help="new v2 file to write; an existing file is refused")
    ap.add_argument("--source-width", type=int, help="decoded width of the raw (rotation applied); default: ffprobe")
    args = ap.parse_args(argv)
    src, dst = Path(args.input).resolve(), Path(args.output).resolve()
    if dst.exists():
        print(f"error: {dst} exists; migrate_edit.py never overwrites (pick a new name)", file=sys.stderr)
        return 2
    ed = adlib.load_edit(src)                  # validates the v1 input
    if ed.version != 1:
        print(f"error: {src} is already version {ed.version}", file=sys.stderr)
        return 2
    width = args.source_width
    if width is None:
        s = ed.sources.get(adlib.MAIN_SOURCE_ID)
        if s is None or not s.path.is_file():
            print(f"error: source {s.path if s else '(none)'} not found; pass --source-width to migrate without it",
                  file=sys.stderr)
            return 2
        width = media_tools.probe_source(str(s.path))["width"]
    if width <= 0:
        print("error: --source-width must be > 0", file=sys.stderr)
        return 2
    doc = migrate(json.loads(src.read_text(encoding="utf-8")), src.parent, dst.parent, width)
    text = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
    dst.parent.mkdir(parents=True, exist_ok=True)
    # validate the migrated document next to OUT (relative paths resolve the same way), then publish
    # it with an exclusive create so a file that appeared meanwhile is not replaced
    tmp = dst.with_name(f".{dst.name}.migrating.json")
    tmp.write_text(text, encoding="utf-8")
    try:
        new = adlib.load_edit(tmp)
        if new.total_frames != ed.total_frames:
            raise ValueError(f"migrated edit has {new.total_frames} frames, the original {ed.total_frames}")
        with open(dst, "x", encoding="utf-8", newline="\n") as f:
            f.write(text)
    except FileExistsError:
        print(f"error: {dst} appeared during the migration; not overwritten", file=sys.stderr)
        return 2
    finally:
        tmp.unlink(missing_ok=True)
    old_scale = ed.data.get("frame", {}).get("scale", adlib.FRAME_DEFAULTS["scale"])
    media_tools.log(f"wrote {dst} (v2, source width {width}, frame.scale {old_scale} -> {doc.get('frame', {}).get('scale', old_scale)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

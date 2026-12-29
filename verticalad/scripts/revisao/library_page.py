"""The pictures of the vertical ad's interface scenes and caption looks, on the module's own template and renderer.

  python verticalad/scripts/revisao/library_page.py --out FOLDER [--item element/chat] [--item caption/caixa]

A process of its own: the ad's scripts are loose names on the import path. One browser session draws everything."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401
import caption_options  # noqa: E402
import capstyle  # noqa: E402
import module_home  # noqa: E402
import overlay_folder  # noqa: E402
import preview  # noqa: E402
from media import media_tools  # noqa: E402

SAMPLES = Path(__file__).with_name("library_samples.js")
BRAND = "pixel"                       # any kit serves: it only lends the font and the colours
FPS, SECONDS, AT = 10, 10, 9
WORDS = [("Isto", False), ("é", False), ("destaque", True), ("na", False), ("legenda", False)]
PLATE = {"element": "0x16181d", "caption": "0x5a6270"}      # a caption is read on a picture, which is never black


def _caption(look: dict, start: float) -> dict:
    """The words of the look on screen, all entered, with the emphasised one among them."""
    count = look["captions"].get("maxWords", 3)
    chosen = [WORDS[2]] if count == 1 else WORDS[:count]
    style = capstyle.resolve(look["captions"].get("style"), None)
    return {"w": [[text, start] for text, _ in chosen], "k": [i for i, (_, key) in enumerate(chosen) if key], "c": "g", "end": start + SECONDS,
            **({"s": style} if style else {})}


def _page(folder: Path, scenes: list[str], looks: list[dict]) -> Path:
    shutil.copytree(module_home.MODULE_DIR / "template", folder)
    kit_folder = module_home.BRANDS_DIR / BRAND
    kit = json.loads((kit_folder / "brand.json").read_text(encoding="utf-8"))
    for name in {f for key, f in kit["logos"].items() if key != "onDark"}:
        shutil.copy2(kit_folder / name, folder / name)
    font = kit_folder / kit["font"]["file"]
    shutil.copy2(font, folder / font.name)
    (folder / "brand.css").write_text(overlay_folder.brand_css(kit["colors"], font.name), encoding="utf-8")
    end = (len(scenes) + len(looks)) * SECONDS
    module_home.write_js(folder / "timing.js", "TIMING", {"takes": [], "words": {}, "endCard": end + 60, "total": end + 60})
    module_home.write_js(folder / "captions.js", "CAPS", [_caption(look, (len(scenes) + i) * SECONDS) for i, look in enumerate(looks)])
    module_home.write_js(folder / "hook.js", "HOOK", {"id": None, "title": None})
    (folder / "timeline.js").write_text(f"window.SAMPLE_IDS = {json.dumps(scenes)};\n" + SAMPLES.read_text(encoding="utf-8"), encoding="utf-8")
    return folder / "overlay.html"


def _cut(png: Path, kind: str) -> str:
    """The FFmpeg crop around what was drawn: `w:h:x:y`."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(png), "-vf", "alphaextract", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    alpha = np.frombuffer(raw, np.uint8).reshape(preview.H, preview.W) > 24
    if not alpha.any():
        raise RuntimeError("nada foi desenhado")
    rows, cols = np.flatnonzero(alpha.any(1)), np.flatnonzero(alpha.any(0))
    x0, x1, y0, y1 = cols[0], cols[-1] + 1, rows[0], rows[-1] + 1
    room = 40
    w = min(preview.W, max(x1 - x0 + 2 * room, 860 if kind == "caption" else 0))      # captions at one scale, so their sizes compare
    h = min(preview.H, max(y1 - y0 + 2 * room, w // 3))
    x, y = (min(max(0, (a + b) // 2 - s // 2), limit - s) for a, b, s, limit in ((x0, x1, w, preview.W), (y0, y1, h, preview.H)))
    return ":".join(str(int(v) // 2 * 2) for v in (w, h, x, y))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, required=True, help="pasta onde gravar as imagens")
    ap.add_argument("--item", action="append", required=True, help="uma cena ou legenda, como element/chat (repetível)")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    kit = json.loads((module_home.BRANDS_DIR / BRAND / "brand.json").read_text(encoding="utf-8"))
    looks = [k for k in caption_options.load_looks(caption_options.LOOKS, kit["colors"]) if f"caption/{k['id']}" in a.item]
    scenes = [i.removeprefix("element/") for i in a.item if i.startswith("element/")]
    names = [f"element/{s}" for s in scenes] + [f"caption/{k['id']}" for k in looks]
    a.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="clipforge-library-") as tmp:
        page = _page(Path(tmp) / "page", scenes, looks)
        frames = [(i * SECONDS + AT) * FPS for i in range(len(names))]
        preview.render_ui(page, Path(tmp) / "ui", FPS, frames, None, ["--browser", "software"])
        for name, frame in zip(names, frames):
            png, out = Path(tmp) / f"ui/o_{frame:04d}.png", a.out / f"{name.replace('/', '-')}.jpg"
            try:
                kind = name.split("/")[0]
                media_tools.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={PLATE[kind]}:s={preview.W}x{preview.H}", "-i", str(png),
                                 "-filter_complex", f"[0][1]overlay=format=auto,crop={_cut(png, kind)}", "-frames:v", "1", "-update", "1", "-q:v", "3", str(out)])
                print(json.dumps({"item": name, "file": str(out)}), flush=True)
            except Exception as error:
                print(json.dumps({"item": name, "why": f"não desenhou: {error}"[:300]}, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

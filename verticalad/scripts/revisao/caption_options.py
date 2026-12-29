"""Caption options of a video, side by side on one of its own frames, before anyone chooses.

Two ads with very different requests came out with the same caption (23/12/2026) because nobody saw that there were
others. This draws the looks of verticalad/caption-looks.json (or `--looks FILE`, the same format) with the video's
font, colours, words and picture, and writes the exact fields of each one:

    python verticalad/scripts/revisao/caption_options.py EDIT --work DIR [--take R1] [--at 4.2] [--looks looks.json]

Needs the overlay stage (`build.py --stages words,overlay`); with base.mp4 the picture is the real one, without it dark
grey. Writes DIR/review/legendas.png (two columns, made for a phone) and legendas.json. The entrance (`enter`) is
movement: the sheet only names it. Changes neither the edit nor the overlay."""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import adlib
import capstyle
import module_home
import preview
from media import media_tools

LOOKS = module_home.MODULE_DIR / "caption-looks.json"
CROP_TOP, CROP_H = 700, 760   # output rows shown of the 1920: the same in every cell, so a different height shows
CELL_W, LABEL_H = 540, 92
ENTER_PT = {"pop": "cada palavra salta", "fade": "cada palavra aparece suave", "cut": "cada palavra entra seca", "group": "grupo inteiro de uma vez"}


def with_kit(value, colors: dict):
    """The look with every "@key" (or "@key|#RRGGBB") replaced by the kit's colour."""
    if isinstance(value, dict):
        return {k: with_kit(v, colors) for k, v in value.items()}
    if isinstance(value, str) and value.startswith("@"):
        key, _, other = value[1:].partition("|")
        if key not in colors and not other:
            raise ValueError(f"o kit da marca não tem a cor {key!r}")
        return colors.get(key, other)
    return value


def load_looks(path: Path, colors: dict) -> list[dict]:
    looks = json.loads(Path(path).read_text(encoding="utf-8")).get("looks")
    if not isinstance(looks, list) or not looks:
        raise ValueError(f"{path}: precisa de uma lista `looks`")
    out = []
    for look in looks:
        captions = with_kit(look["captions"], colors)
        words = captions.get("maxWords", 3)
        if not isinstance(words, int) or isinstance(words, bool) or not 1 <= words <= 12:
            raise ValueError(f"{look['id']}: maxWords de 1 a 12")
        capstyle.validate_style(captions.get("style", {}), f"{look['id']}: style")
        out.append({"id": look["id"], "name": look["name"], "note": look.get("note", ""), "captions": captions})
    return out


def words_of(caps: list[dict], start: float, end: float) -> list[tuple[str, float, bool]]:
    """[(text, time, keyword)] of the caption groups that start inside one take."""
    return [(w[0], w[1], i in g["k"]) for g in caps if start - 0.02 <= g["w"][0][1] < end for i, w in enumerate(g["w"])]


def regroup(words: list, n: int, t: float, phase: str) -> dict:
    """The group of n words shown at t, as if captions.maxWords were n, already settled (every word entered)."""
    now = max((i for i, w in enumerate(words) if w[1] <= t), default=0)
    first = min(now // n * n, max(0, len(words) - n)) if n > 1 else now
    chosen = words[first:first + n]
    return {"w": [[w[0], t - 1] for w in chosen], "k": [i for i, w in enumerate(chosen) if w[2]], "c": phase, "end": t + 1}


def default_moment(words: list) -> float:
    """Just after the first keyword (the caption looks differ most there), else after the third word."""
    key = next((w[1] for w in words if w[2]), None)
    return (key if key is not None else words[min(2, len(words) - 1)][1]) + 0.2


def sheet_filter(looks: list[dict], t: float, fps: int, folder: Path, font: str | None) -> str:
    """Inputs: 0 the plate, 1.. one transparent interface frame per look."""
    f = preview.ff_font(font)
    n, h = len(looks), round(CROP_H * CELL_W / preview.W / 2) * 2
    parts = [f"[0:v]trim=start_frame={round(t * fps)}:end_frame={round(t * fps) + 1},setpts=PTS-STARTPTS,split={n}" + "".join(f"[b{i}]" for i in range(n))]
    for i, look in enumerate(looks):
        name, note = folder / f"n{i}.txt", folder / f"o{i}.txt"
        name.write_text(f"{i + 1}. {look['name']}", encoding="utf-8")
        note.write_text(look["note"], encoding="utf-8")
        quoted = [str(p).replace("\\", "/").replace(":", "\\:") for p in (name, note)]
        parts.append(f"[b{i}][{i + 1}:v]overlay=0:0:format=auto,crop={preview.W}:{CROP_H}:0:{CROP_TOP},scale={CELL_W}:{h},"
                     f"pad={CELL_W}:{h + LABEL_H}:0:{LABEL_H}:color=0x101010,"
                     f"drawtext={f}textfile='{quoted[0]}':x=16:y=14:fontsize=30:fontcolor=white,"
                     f"drawtext={f}textfile='{quoted[1]}':x=16:y=54:fontsize=24:fontcolor=0xBBBBBB,"
                     f"drawbox=0:0:{CELL_W}:{h + LABEL_H}:color=0x404040:t=1[c{i}]")
    cell = "|".join(f"{(i % 2) * CELL_W}_{(i // 2) * (h + LABEL_H)}" for i in range(n))
    parts.append("".join(f"[c{i}]" for i in range(n)) + (f"xstack=inputs={n}:layout={cell}:fill=black[v]" if n > 1 else "copy[v]"))
    return ";".join(parts)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("edit", help="edit.json of the video")
    ap.add_argument("--work", required=True, help="work folder of the build (words and overlay done; base.mp4 is optional)")
    ap.add_argument("--take", help="take whose words and picture are shown (default: the first with a caption)")
    ap.add_argument("--at", type=float, help="output second to show (default: the first keyword of the take)")
    ap.add_argument("--looks", default=str(LOOKS), help="JSON with the options (default: verticalad/caption-looks.json)")
    args = ap.parse_args(argv)
    ed = adlib.load_edit(args.edit)
    work = Path(args.work).resolve()
    overlay = work / "overlay"
    if not (overlay / "captions.js").exists():
        raise SystemExit(f"{overlay} sem legenda: rode build.py {args.edit} --work {args.work} --stages words,overlay antes")
    colors = {**json.loads((module_home.BRANDS_DIR / ed.data["brand"] / "brand.json").read_text(encoding="utf-8"))["colors"], **ed.data.get("colors", {})}
    try:
        looks = load_looks(Path(args.looks), colors)
    except (ValueError, KeyError, OSError) as e:
        raise SystemExit(f"opções de legenda: {e}")
    caps = json.loads((overlay / "captions.js").read_text(encoding="utf-8").split("=", 1)[1].strip().rstrip(";"))
    takes = [k for k in ed.takes if words_of(caps, k.out, k.out_end) and args.take in (None, k.id)]
    if not takes:
        raise SystemExit(f"nenhuma legenda no trecho {args.take}" if args.take else "o vídeo não tem legenda")
    k = takes[0]
    words = words_of(caps, k.out, k.out_end)
    t = args.at if args.at is not None else min(default_moment(words), k.out_end - 1 / ed.fps)
    if not k.out <= t < k.out_end:
        raise SystemExit(f"--at {t:g}: o trecho {k.id} vai de {k.out:.2f} a {k.out_end:.2f} s")
    phase = next((g["c"] for g in reversed(caps) if g["w"][0][1] <= t), caps[0]["c"])
    review = work / "review"
    review.mkdir(exist_ok=True)
    frame, inputs = round(t * ed.fps), []
    base = work / "base.mp4"
    with tempfile.TemporaryDirectory(dir=review, prefix="legendas-") as tmp:
        tmp = Path(tmp)
        page = tmp / "overlay"
        shutil.copytree(overlay, page)
        for i, look in enumerate(looks):
            style = capstyle.resolve(look["captions"].get("style"), None)
            group = regroup(words, look["captions"].get("maxWords", 3), frame / ed.fps, phase)
            module_home.write_js(page / "captions.js", "CAPS", [{**group, **({"s": style} if style else {})}])
            preview.render_ui(page / "overlay.html", tmp / f"ui{i}", ed.fps, [frame], None, adlib.browser_args(ed))
            inputs += ["-i", str(tmp / f"ui{i}" / f"o_{frame:04d}.png")]
        plate = ["-i", str(base)] if base.exists() else ["-f", "lavfi", "-i", f"color=c=0x2a2a2a:s={preview.W}x{preview.H}:r={ed.fps}:d={ed.total:.3f}"]
        media_tools.run(["ffmpeg", "-v", "error", "-y", *plate, *inputs, "-filter_complex",
                         sheet_filter(looks, frame / ed.fps, ed.fps, tmp, preview.find_font()), "-map", "[v]", "-frames:v", "1", "-update", "1", str(review / "legendas.png")])
    (review / "legendas.json").write_text(json.dumps({"edit": str(ed.path), "take": k.id, "at": round(t, 3), "looks": looks}, ensure_ascii=False, indent=1), encoding="utf-8")
    for i, look in enumerate(looks, 1):
        enter = ENTER_PT[look["captions"].get("style", {}).get("enter", "pop")]
        media_tools.log(f"{i}. {look['name']} ({enter}): \"captions\": {json.dumps(look['captions'], ensure_ascii=False)}")
    media_tools.log(f"wrote {review / 'legendas.png'} (trecho {k.id}, {t:.2f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

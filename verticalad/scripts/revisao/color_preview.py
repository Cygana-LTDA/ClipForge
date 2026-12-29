"""Compare the neutral baseline and the edit's grade on one matching frame per take.

--ref TAKE:x,y,w,h (2026-12-09, IRISAC «O desconto das duas»): measure the white on an object chosen
by hand (the sheet of paper, a white shirt) instead of the brightest areas of the frame. The
automatic white (qc.white_cast) read the wall under an amber LED: R-G +15 and B-G -20 in the wide
shots, while the close of the paper, the only real neutral, read -4.5/+2.7 without any correction,
and a correction made from the wall made it worse. x, y, w, h are pixels of the OUTPUT frame
(1080x1920, after the take's framing), on the same frame the row shows (the middle of the take);
the box is outlined in magenta on both sides of the sheet and its cast goes to the JSON (`ref`).
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import ad_files
import adcolor
import adlib
import layer_plan
import plate_filters
import qc
from media import media_tools
from render_lock import SHORT, render_turn

WIDTH, HEIGHT = 270, 480
OUT_W, OUT_H = 1080, 1920
REF_COLOR = (255, 0, 255)
REF_RE = re.compile(r"^\s*([^:]+):\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*$")


def parse_ref(text: str) -> tuple[str, tuple[int, int, int, int]]:
    """'R5:420,880,240,160' -> ('R5', (420, 880, 240, 160)): a box of the 1080x1920 output frame."""
    m = REF_RE.match(text or "")
    if not m:
        raise ValueError(f"--ref {text!r}: use TAKE:x,y,w,h (pixels of the 1080x1920 frame), e.g. R5:420,880,240,160")
    x, y, w, h = map(int, m.groups()[1:])
    if w < 8 or h < 8 or x + w > OUT_W or y + h > OUT_H:
        raise ValueError(f"--ref {text!r}: the box must be at least 8x8 px and inside the 1080x1920 frame")
    return m.group(1).strip(), (x, y, w, h)


def thumb_box(box: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    """Output-frame box -> (x0, y0, x1, y1) on one side of the sheet row (WIDTH x HEIGHT)."""
    sx, sy = WIDTH / OUT_W, HEIGHT / OUT_H
    x, y, w, h = box
    x0, y0 = int(x * sx), int(y * sy)
    return x0, y0, max(x0 + 1, int(round((x + w) * sx))), max(y0 + 1, int(round((y + h) * sy)))


def ref_cast(side: np.ndarray, box: tuple[int, int, int, int]) -> dict | None:
    """Mean R-G and B-G (0-255) and luma of the unclipped pixels of the box on one side (H, W, 3)
    of a sheet row; None when every pixel is clipped (no channel information left)."""
    x0, y0, x1, y1 = thumb_box(box)
    px = side[y0:y1, x0:x1].reshape(-1, 3).astype(np.float32)
    px = px[px.max(axis=1) < 250]
    if not len(px):
        return None
    c = px.mean(axis=0)
    luma = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    return {"rg": round(float(c[0] - c[1]), 1), "bg": round(float(c[2] - c[1]), 1), "luma": round(float(luma), 1)}


def outline(row: np.ndarray, box: tuple[int, int, int, int]) -> None:
    """Draw the box (1 px, magenta) on both sides of a sheet row, in place."""
    x0, y0, x1, y1 = thumb_box(box)
    for off in (0, WIDTH):
        row[y0, off + x0:off + x1] = REF_COLOR
        row[y1 - 1, off + x0:off + x1] = REF_COLOR
        row[y0:y1, off + x0] = REF_COLOR
        row[y0:y1, off + x1 - 1] = REF_COLOR


def sample_pair(ed: adlib.Edit, take: adlib.Take, at: float, tonemap: bool) -> np.ndarray:
    # a frame in the middle of the take, for a grade whose numbers move
    clock = int(round((take.out + at - take.video_start) * ed.fps)) if adcolor.is_document(ed.data.get("grade")) else 0
    before = plate_filters.take_video_filter(ed, take, tonemap, colour=adcolor.plate(ed, take, tonemap, grade=adcolor.NO_LOOK, clock=clock, count=1))
    after = plate_filters.take_video_filter(ed, take, tonemap, colour=adcolor.plate(ed, take, tonemap, clock=clock, count=1))
    thumbnail = f"scale={WIDTH}:{HEIGHT}:flags=bilinear,format=rgb24"
    # Split one decoded source so both sides show the same frame, with the production
    # HDR conversion, framing and zoom. Downscale only for the review image.
    graph = (f"[0:v]split[raw_left][raw_right];[raw_left]{before},{thumbnail}[left];"
             f"[raw_right]{after},{thumbnail}[right];[left][right]hstack[out]")
    result = subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-filter_complex_threads", "2",
         "-ss", f"{at:.6f}", "-i", ad_files.take_picture(take), "-filter_complex", adcolor.ready(graph),
         "-map", "[out]", "-frames:v", "1", "-threads:v", "1", "-f", "rawvideo", "-"],
        capture_output=True,
    )
    if result.returncode != 0 or len(result.stdout) != HEIGHT * WIDTH * 2 * 3:
        raise RuntimeError(f"Não foi possível comparar a cor do trecho {take.id}: "
                           f"{result.stderr.decode(errors='replace').strip() or 'quadro indisponível'}")
    return np.frombuffer(result.stdout, dtype=np.uint8).reshape(HEIGHT, WIDTH * 2, 3)


def ref_line(take_id: str, ref: dict) -> str:
    """One terminal line per --ref: both casts and the qc.cast_advice of the edited side."""
    def cast(c):
        return "tudo estourado" if c is None else f"R-G {c['rg']:+.1f}, B-G {c['bg']:+.1f} (luma {c['luma']:.0f})"
    x, y, w, h = ref["box"]
    verdict = ref["advice"] or ("branco neutro (|R-G| e |B-G| até 8)" if ref["edited"] else "sem medida")
    return f"{take_id} ref {x},{y},{w},{h}: neutro {cast(ref['neutral'])}; edição {cast(ref['edited'])}: {verdict}"


def write_preview(ed: adlib.Edit, takes: list[adlib.Take], review: Path, refs: dict | None = None) -> Path:
    rows, measurements = [], []
    is_hdr = {}
    for take in takes:
        source = ad_files.take_picture(take)
        if take.video_tonemap == "auto" and source not in is_hdr:
            is_hdr[source] = media_tools.is_hdr(source)
        tonemap = layer_plan.wants_tonemap(take.video_tonemap, is_hdr.get(source, False))
        at = take.video_start + (take.end - take.start) / 2
        row = sample_pair(ed, take, at, tonemap)
        entry = {
            "take": take.id, "source": take.video_source, "sourceSeconds": round(at, 6),
            "neutral": qc.frame_stats(row[None, :, :WIDTH, :]),
            "edited": qc.frame_stats(row[None, :, WIDTH:, :]),
        }
        for box in (refs or {}).get(take.id, []):
            neutral, edited = ref_cast(row[:, :WIDTH], box), ref_cast(row[:, WIDTH:], box)
            entry.setdefault("ref", []).append({
                "box": list(box), "neutral": neutral, "edited": edited,
                "advice": qc.cast_advice(edited["rg"], edited["bg"]) if edited else None})
            row = row.copy()
            outline(row, box)
        rows.append(row)
        measurements.append(entry)
    report = {
        "columns": ["neutral", "edited"],
        "grade": ed.data.get("grade", "lotus-dark"),
        "rows": measurements,
    }
    sheet = np.concatenate(rows, axis=0)
    review.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=review) as staging:
        image = Path(staging) / "color-preview.png"
        summary = image.with_suffix(".json")
        result = subprocess.run(
            ["ffmpeg", "-v", "error", "-nostdin", "-f", "rawvideo", "-pixel_format", "rgb24",
             "-video_size", f"{WIDTH * 2}x{sheet.shape[0]}", "-i", "pipe:0", "-frames:v", "1",
             "-threads:v", "1", "-update", "1", str(image)],
            input=sheet.tobytes(), capture_output=True,
        )
        if result.returncode != 0 or not image.is_file():
            raise RuntimeError(f"Não foi possível salvar a prévia de cor: {result.stderr.decode(errors='replace')}")
        summary.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        published = image.replace(review / image.name)
        summary.replace(review / summary.name)
    return published


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("edit", help="edit.json of the video")
    parser.add_argument("--work", required=True,
                        help="work folder of the build; the sheet and its JSON go to its review folder")
    parser.add_argument("--take", action="append", help="take id (repeat to compare a subset)")
    parser.add_argument("--hook", help="compare a hook instead of the main version")
    parser.add_argument("--ref", action="append", metavar="TAKE:x,y,w,h",
                        help="measure the white on this box of the 1080x1920 frame of the take (a sheet of paper, "
                             "a white shirt) instead of the brightest areas; repeatable; the take joins the sheet")
    args = parser.parse_args()
    ed = adlib.load_edit(args.edit, hook=args.hook)
    refs: dict[str, list] = {}
    for text in args.ref or []:
        try:
            tid, box = parse_ref(text)
            ed.take(tid)
        except (ValueError, KeyError) as ex:
            parser.error(str(ex))
        refs.setdefault(tid, []).append(box)
    takes = ed.takes
    if args.take:
        try:
            takes = [ed.take(take_id) for take_id in dict.fromkeys(args.take + [t for t in refs if t not in args.take])]
        except KeyError as ex:
            parser.error(str(ex))
    work = Path(args.work).resolve()
    selected = work / "hooks" / args.hook if args.hook else work
    # A few frames: short, before waiting builds; no encode. It has the CPU of the build's `frames` and not its memory.
    with render_turn(f"{work.name}: prévia de cor", SHORT, stage="frames", memory_label="color-preview"):
        image = write_preview(ed, takes, selected / "review", refs)
    print(f"{image} | esquerda: neutro, direita: edição | linhas: {', '.join(take.id for take in takes)}")
    if refs:
        report = json.loads(image.with_suffix(".json").read_text(encoding="utf-8"))
        for row in report["rows"]:
            for ref in row.get("ref", []):
                print(ref_line(row["take"], ref))
    print(image.with_suffix(".json"))


if __name__ == "__main__":
    main()

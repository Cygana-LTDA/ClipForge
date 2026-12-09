"""Compare the neutral baseline and the edit's grade on one matching frame per take."""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np

import adlib
import build
import qc
from render_lock import SHORT, render_turn

WIDTH, HEIGHT = 270, 480


def sample_pair(ed: adlib.Edit, take: adlib.Take, at: float, tonemap: bool) -> np.ndarray:
    before = build.take_video_filter(ed, take, tonemap, grade="neutral")
    after = build.take_video_filter(ed, take, tonemap)
    thumbnail = f"scale={WIDTH}:{HEIGHT}:flags=bilinear,format=rgb24"
    # Split one decoded source so both sides show the same frame, with the production
    # HDR conversion, framing and zoom. Downscale only for the review image.
    graph = (f"[0:v]split[raw_left][raw_right];[raw_left]{before},{thumbnail}[left];"
             f"[raw_right]{after},{thumbnail}[right];[left][right]hstack[out]")
    result = subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-filter_complex_threads", "2",
         "-ss", f"{at:.6f}", "-i", build.take_picture(take), "-filter_complex", graph,
         "-map", "[out]", "-frames:v", "1", "-threads:v", "1", "-f", "rawvideo", "-"],
        capture_output=True,
    )
    if result.returncode != 0 or len(result.stdout) != HEIGHT * WIDTH * 2 * 3:
        raise RuntimeError(f"Não foi possível comparar a cor do trecho {take.id}: "
                           f"{result.stderr.decode(errors='replace').strip() or 'quadro indisponível'}")
    return np.frombuffer(result.stdout, dtype=np.uint8).reshape(HEIGHT, WIDTH * 2, 3)


def write_preview(ed: adlib.Edit, takes: list[adlib.Take], review: Path) -> Path:
    rows, measurements = [], []
    is_hdr = {}
    for take in takes:
        source = build.take_picture(take)
        if take.video_tonemap == "auto" and source not in is_hdr:
            is_hdr[source] = adlib.is_hdr(source)
        tonemap = build.wants_tonemap(take.video_tonemap, is_hdr.get(source, False))
        at = take.video_start + (take.end - take.start) / 2
        row = sample_pair(ed, take, at, tonemap)
        rows.append(row)
        measurements.append({
            "take": take.id, "source": take.video_source, "sourceSeconds": round(at, 6),
            "neutral": qc.frame_stats(row[None, :, :WIDTH, :]),
            "edited": qc.frame_stats(row[None, :, WIDTH:, :]),
        })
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("edit")
    parser.add_argument("--work", required=True)
    parser.add_argument("--take", action="append", help="take id (repeat to compare a subset)")
    parser.add_argument("--hook", help="compare a hook instead of the main version")
    args = parser.parse_args()
    ed = adlib.load_edit(args.edit, hook=args.hook)
    takes = ed.takes
    if args.take:
        try:
            takes = [ed.take(take_id) for take_id in dict.fromkeys(args.take)]
        except KeyError as ex:
            parser.error(str(ex))
    work = Path(args.work).resolve()
    selected = work / "hooks" / args.hook if args.hook else work
    with render_turn(f"{work.name}: prévia de cor", SHORT):  # a few frames: short job, goes before waiting builds
        image = write_preview(ed, takes, selected / "review")
    print(f"{image} | esquerda: neutro, direita: edição | linhas: {', '.join(take.id for take in takes)}")
    print(image.with_suffix(".json"))


if __name__ == "__main__":
    main()

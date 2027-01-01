"""What is in a stretch of a recording that nobody knows yet: where the camera cuts and where the faces are (docs/index.html#mapa-planos).

    python shots.py shots <recording> --from A --to B --fps F --pictures <new.rgb>     the shots of [A, B), seconds of the file
    python shots.py faces <pictures.rgb> --size 270x480                        the faces of pictures that are ready

Prints one line of JSON and decides nothing: whoever asked proposes the window. `problem` is null, or says why no face was looked for: the cuts
are still good then. The cuts are the ones of media/matte.py and the faces the ones of media/face_net.py. Never downloads.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))     # here and in the copy of the API, which keeps these folders (ClipForge.Api.csproj)
from media import matte, media_tools  # noqa: E402
from media.face_net import SIDE, FaceNet  # noqa: E402
from media.weights import ModelMissing  # noqa: E402

APART = 1 / 30        # the montage takes two points of a window only this far from each other, in seconds
STEP = .25            # seconds between two looks inside a shot: someone who walks is not lost from one to the next
_TIME = re.compile(r"\bpts_time:(-?\d+(?:\.\d*)?)")


def face_net():
    """(the network, None) or (None, why there is none)."""
    try:
        return FaceNet(), None
    except ModelMissing as error:
        return None, str(error)
    except ImportError:
        return None, "O onnxruntime não está instalado no Python do ClipForge (worker/requirements.txt)."


def found(net, picture) -> list[list[float]]:
    """[sure, x, y, width, height] of each face, in fractions of the picture."""
    h, w = picture.shape[:2]
    return [] if net is None else [[round(v, 4) for v in (sure, x0 / w, y0 / h, (x1 - x0) / w, (y1 - y0) / h)]
                                   for sure, x0, y0, x1, y1 in net.faces(picture)]


def either(terms: list[str]) -> str:
    """The sum of the terms, in halves: the expression parser of FFmpeg refuses a long row of them."""
    if len(terms) == 1:
        return terms[0]
    half = len(terms) // 2
    return f"({either(terms[:half])}+{either(terms[half:])})"


def looks(source: str, start: float, end: float, cuts: list[float], size: tuple[int, int], chain: list[str], frame: float):
    """(seconds, RGB) of the first and the last frame of each shot and of one every STEP between them, from a single decode."""
    firsts = ["isnan(prev_selected_t)", f"gte(t-prev_selected_t,{STEP})"]
    # the frame that crosses an instant: the cut itself, and a little before it or before the end, which is the last of a shot. In a recording of
    # 50 or 60 frames that one is not the very last: its point in the window has to be APART from the one of the next shot.
    for at in [*cuts, *(c - .5 * frame - max(frame, APART) for c in [*cuts, end])]:
        firsts.append(f"gte(t,{at - start:.4f}-0.0005)*not(gte(prev_t,{at - start:.4f}-0.0005))")
    with tempfile.TemporaryDirectory(prefix="clipforge-looks-") as work, open(Path(work) / "said.txt", "w+b") as said:
        # In a file: with hundreds of cuts it is longer than a command line of Windows.
        graph = Path(work) / "looks.ffgraph"
        graph.write_text(",".join([f"select='{either(firsts)}'", "showinfo=checksum=0", *chain, f"scale={size[0]}:{size[1]}:flags=area", "format=rgb24"]), encoding="utf-8")
        run = subprocess.Popen(["ffmpeg", "-hide_banner", "-nostdin", "-nostats", "-v", "info", "-protocol_whitelist", "file",
                                "-ss", f"{start:.4f}", "-t", f"{end - start:.4f}", "-i", source, "-an", "-/filter:v", str(graph), "-fps_mode", "passthrough", "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stderr=said)
        pictures, length = [], size[0] * size[1] * 3
        try:
            while len(data := run.stdout.read(length)) == length:
                pictures.append(np.frombuffer(data, np.uint8).reshape(size[1], size[0], 3))
        finally:
            run.stdout.close()
            run.wait()
        said.seek(0)
        text = said.read().decode("utf-8", "replace")
    times = [start + float(t) for line in text.splitlines() if "showinfo" in line and (m := _TIME.search(line)) for t in m.groups()]
    if run.returncode or data or len(times) != len(pictures) or not pictures:
        raise RuntimeError(f"o FFmpeg não leu os quadros: {text[-400:]}")
    return list(zip(times, pictures))


def shots(source: str, start: float, end: float, fps: float, pictures: Path) -> dict:
    """`fps` is the rate of the recording when it was imported. The file is not asked: one that kept only some pieces has the clock of the
    original with holes in it, and its average rate comes out tens of times lower."""
    info = media_tools.probe_source(source)
    frame = 1 / fps
    cuts = [c for c in matte.detect_cuts(source, start, end) if start + frame / 2 < c < end - frame / 2]
    scale = SIDE / max(info["width"], info["height"])
    size = (round(info["width"] * scale / 2) * 2, round(info["height"] * scale / 2) * 2)
    net, problem = face_net()
    answer = []
    seen = looks(source, start, end, cuts, size, media_tools.to_sdr(info["hdr"]), frame)
    with open(pictures, "xb") as sheet:
        for a, b in zip([start, *cuts], [*cuts, end]):
            own = [one for one in seen if a - frame / 4 <= one[0] < b - frame / 4]
            if not own:
                continue
            for picture in (own[0][1], own[len(own) // 2][1], own[-1][1]):
                sheet.write(picture.tobytes())
            answer.append({"start": round(a, 4), "end": round(b, 4), "looks": [{"seconds": round(t, 4), "faces": found(net, rgb)} for t, rgb in own]})
    return {"problem": problem, "width": info["width"], "height": info["height"], "pictureWidth": size[0], "pictureHeight": size[1], "shots": answer}


def faces(pictures: Path, width: int, height: int) -> dict:
    data = np.fromfile(pictures, np.uint8)
    if not data.size or data.size % (width * height * 3):
        raise ValueError("the pictures are not whole")
    net, problem = face_net()
    return {"problem": problem, "pictures": [found(net, one) for one in data.reshape(-1, height, width, 3)]}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    kinds = parser.add_subparsers(dest="kind", required=True)
    one = kinds.add_parser("shots")
    one.add_argument("recording")
    one.add_argument("--from", dest="start", type=float, required=True)
    one.add_argument("--to", dest="end", type=float, required=True)
    one.add_argument("--fps", type=float, required=True)
    one.add_argument("--pictures", type=Path, required=True, help="new file: the first, the middle and the last picture of each shot, in RGB")
    two = kinds.add_parser("faces")
    two.add_argument("pictures", type=Path)
    two.add_argument("--size", required=True, type=lambda text: tuple(int(v) for v in text.split("x")))
    args = parser.parse_args(argv)
    answer = shots(args.recording, args.start, args.end, args.fps, args.pictures) if args.kind == "shots" else faces(args.pictures, *args.size)
    print(json.dumps(answer, allow_nan=False, separators=(",", ":")))     # ASCII: whoever reads it may be on another code page


if __name__ == "__main__":
    main()

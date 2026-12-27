"""Cuts the person out of a stretch of a recording, for the colour masks of Edição (docs/index.html#cor-mascaras).

The network, its weights and the way it is run are the ones of the vertical ad (verticalad/scripts/recorte/matte.py), read and never changed here. What differs is what
Edição needs: only the mask, one picture for each frame of the file with the very time it has there, so that whoever trims or moves a segment samples the mask as it samples
the recording.

    python person.py <recording> <out.nut> --stream 0 --time-base 1/90000 --from-pts A --to-pts B --size 720x1280 --seek S

Prints one line of JSON: {"frames": n}. With no frame in the stretch nothing is written. Never downloads: without the weights it ends with code 3.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import threading
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "verticalad" / "scripts" / "recorte"))
import matte  # noqa: E402

NO_WEIGHTS = 3
WARMUP = matte.DEFAULT_WARMUP     # seconds before the stretch, for the network to know the scene
OPENED = 1.0     # seconds before a segment that it also opens (PersonCut.Before): a frame held for longer began in a block that nobody opens
FULL_SIDE = matte.WIDTH * matte.DEFAULT_RATIO     # the shorter side the network looks at: .25 of 1080, as its authors advise
_FRAME = re.compile(r"\bn: *\d+ +pts: *(-?\d+)\b")
_CUT = re.compile(r"lavfi\.scd\.score")


def weights() -> Path:
    """The one file whose bytes were tested. A variable of the machine may say where it is, never that it is another."""
    try:
        path = matte.find_model()
    except matte.ModelMissing:
        return refuse()
    with open(path, "rb") as file:
        return path if hashlib.file_digest(file, "sha256").hexdigest() == matte.MODEL_SHA256 else refuse()


def refuse():
    print("weights", file=sys.stderr)
    raise SystemExit(NO_WEIGHTS)


def frames(source: str, stream: int, base: str, start: int, end: int, size: tuple[int, int], seek: float):
    """(pts, is it the first after a cut, RGB) of each frame of [start, end). When none falls in the warm-up, the one that is on the screen at `start` comes first."""
    width, height = size
    chain = (f"settb={base},trim=end_pts={end},scale={width}:{height}:flags=area,"
             f"scdet=threshold={matte.CUT_THRESHOLD:g},showinfo=checksum=0,format=rgb24")
    run = subprocess.Popen(["ffmpeg", "-hide_banner", "-nostdin", "-nostats", "-v", "info", "-copyts", "-noaccurate_seek", "-ss", f"{max(0, seek):.6f}",
                            "-protocol_whitelist", "file", "-i", source, "-map", f"0:{stream}", "-vf", chain, "-fps_mode", "passthrough", "-f", "rawvideo", "-"],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    times: list[tuple[int, bool]] = []
    said: list[str] = []
    ready = threading.Condition()

    def listen():
        cut = False
        for raw in run.stderr:
            line = raw.decode("utf-8", "replace")
            if _CUT.search(line) and "showinfo" not in line:
                cut = True
            elif "showinfo" in line and (found := _FRAME.search(line)):
                with ready:
                    times.append((int(found.group(1)), cut))
                    ready.notify()
                cut = False
            elif "showinfo" not in line:
                said.append(line)
                del said[:-20]
        with ready:
            times.append((0, False))     # the end: nobody waits for a line that will not come
            ready.notify()

    threading.Thread(target=listen, daemon=True).start()
    index, bytes_, held = 0, width * height * 3, None
    up, down = (int(part) for part in base.split("/"))
    warm = start + round(WARMUP * down / up)
    try:
        while (data := run.stdout.read(bytes_)) and len(data) == bytes_:
            with ready:
                ready.wait_for(lambda: len(times) > index)
            frame = (*times[index], np.frombuffer(data, np.uint8).reshape(height, width, 3))
            index += 1
            if frame[0] < start:
                held = frame
                continue
            if held and frame[0] >= warm:
                yield held
            held = None
            yield frame
        if run.wait() != 0:
            raise SystemExit("ffmpeg: " + "".join(said))
        if held:
            yield held
    finally:
        run.kill()


def when(times: list[int]) -> str:
    """The time of the frame N as an expression of FFmpeg, balanced because it refuses one a hundred levels deep."""
    runs: list[tuple[int, int, int]] = []     # first frame, its time, step
    for index, time in enumerate(times):
        if runs and time == runs[-1][1] + (index - runs[-1][0]) * runs[-1][2]:
            continue
        runs.append((index, time, times[index + 1] - time if index + 1 < len(times) else 0))

    def tree(some):
        if len(some) == 1:
            first, time, step = some[0]
            return f"{time}+{step}*(N-{first})"
        half = len(some) // 2
        return f"if(lt(N,{some[half][0]}),{tree(some[:half])},{tree(some[half:])})"
    return tree(runs)


def write(raw: Path, out: Path, times: list[int], base: str, size: tuple[int, int]) -> None:
    graph = out.with_suffix(".ffgraph")
    graph.write_text(f"[0:0]settb={base},setpts='{when(times)}'[mask]", encoding="utf-8")
    try:
        subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-xerror", "-y", "-copyts", "-f", "rawvideo", "-pixel_format", "gray", "-video_size",
                        f"{size[0]}x{size[1]}", "-framerate", "30", "-i", str(raw), "-/filter_complex", str(graph), "-map", "[mask]", "-fps_mode", "passthrough",
                        "-enc_time_base", base.replace("/", ":"), "-c:v", "ffv1", "-level", "3", "-g", "1", "-slices", "4", "-threads", "1", "-fflags", "+bitexact",
                        "-f", "nut", str(out)], check=True)
        # A mask one frame late would trail the person, so the times are read back before anyone uses it.
        probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "packet=pts:stream=time_base", "-of", "json", str(out)],
                                          check=True, capture_output=True).stdout)
        up, down = (int(part) for part in base.split("/"))
        got_up, got_down = (int(part) for part in probe["streams"][0]["time_base"].split("/"))
        got = [int(packet["pts"]) for packet in probe["packets"]]
        if [time * got_up * down for time in got] != [time * up * got_down for time in times]:
            raise SystemExit("the times of the mask are not the ones of the recording")
    finally:
        graph.unlink(missing_ok=True)


def cut_out(network: matte.Rvm, stream, start: int, raw: Path, late: int = 0) -> list[int]:
    """Runs the network over the frames and writes the masks of the ones from `start` on. Returns their times. When the first is more than `late` after `start`, or there is
    none, the one that is on the screen until then is written before it."""
    times: list[int] = []
    before = mask = shown = None
    with open(raw, "wb") as file:
        for time, cut, rgb in stream:
            # A frame with no history is looked at a few times, as the vertical ad does, and a repeated one does not move the network on.
            if before is None or cut:
                network.reset()
                mask = network.step(rgb, matte.SETTLE_PASSES)[1]
            elif not np.array_equal(before, rgb):
                mask = network.step(rgb)[1]
            before = rgb
            if time < start:
                shown = (time, mask.tobytes())
                continue
            if shown and time > start + late:
                times.append(shown[0])
                file.write(shown[1])
            shown = None
            times.append(time)
            file.write(mask.tobytes())
        if shown:
            times.append(shown[0])
            file.write(shown[1])
    return times


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("out", type=Path)
    parser.add_argument("--stream", type=int, required=True)
    parser.add_argument("--time-base", required=True)
    parser.add_argument("--from-pts", type=int, required=True)
    parser.add_argument("--to-pts", type=int, required=True)
    parser.add_argument("--size", required=True)
    parser.add_argument("--seek", type=float, required=True)
    asked = parser.parse_args()
    model = weights()
    size = tuple(int(side) for side in asked.size.split("x"))
    up, down = (int(part) for part in asked.time_base.split("/"))
    first = asked.from_pts - round(WARMUP * down / up)
    raw = asked.out.with_suffix(".gray")
    try:
        network = matte.Rvm(matte._session(model), min(1.0, FULL_SIDE / min(size)))
        times = cut_out(network, frames(asked.source, asked.stream, asked.time_base, first, asked.to_pts, size, asked.seek), asked.from_pts, raw,
                        round(OPENED * down / up))
        if times:
            write(raw, asked.out, times, asked.time_base, size)
        print(json.dumps({"frames": len(times)}))
    except BaseException:
        asked.out.unlink(missing_ok=True)
        raise
    finally:
        raw.unlink(missing_ok=True)


if __name__ == "__main__":
    main()

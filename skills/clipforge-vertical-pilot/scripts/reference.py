"""Compose the fixed reference cut independently from the pilot API and its filter graph."""

import json
import math
from pathlib import Path
import shutil
import tempfile
import time

from fixture import FPS, ROOT, ffmpeg


def script_marks():
    words = json.loads((ROOT / "input" / "transcript.json").read_text(encoding="utf-8"))["segments"]
    end_first = math.ceil(words[1]["end"] * FPS)
    end_second = math.ceil(words[4]["end"] * FPS)
    cut = end_first - 15
    return (
        [(15, end_first), (150, end_second)],
        [("Golden", 0, math.ceil(words[0]["end"] * FPS) - 15), ("lantern.", 48, cut),
         ("Harbor", cut, cut + math.ceil(words[3]["end"] * FPS) - 150),
         ("light.", cut + 48, cut + end_second - 150)],
    )


def reference_cut(target):
    inputs = ROOT / "input"
    shots, cues = script_marks()
    with tempfile.TemporaryDirectory(prefix="reference-stage-", dir=ROOT) as staging:
        work = Path(staging)
        shutil.copyfile(inputs / "font.ttf", work / "font.ttf")
        (work / "graphic.txt").write_text("FIELD NOTES - THE LANTERN", encoding="utf-8")
        for i, (text, _, _) in enumerate(cues):
            (work / f"cue{i}.txt").write_text(text, encoding="utf-8")

        # Use fixed, independently authored expressions. FFmpeg's crop filter cannot
        # follow changing input geometry from a dynamic scale filter frame by frame.
        def picture(input_index, length, zoom, x, y):
            return (f"[{input_index}:v]trim=end_frame={length},setpts=PTS-STARTPTS,"
                    "scale=1080:1920,"
                    f"zoompan=z='{zoom}':x='(iw-iw/zoom)*({x})':y='(ih-ih/zoom)*({y})':d=1:s=360x640:fps=30,"
                    f"setsar=1[p{input_index}]")

        lengths = [end - start for start, end in shots]
        filters = [
            picture(0, lengths[0], "1+.35*min(on/24,1)", ".5+.25*min(on/24,1)", ".5-.25*min(on/24,1)"),
            picture(1, lengths[1], "1.13+.39*min(on/25,1)", ".7-.47*min(on/25,1)", ".25+.41*min(on/25,1)"),
            "[p0][p1]concat=n=2:v=1:a=0[main]",
            "[2:v]scale=132:234[insert]",
            "[main][insert]overlay=214:232:shortest=1:enable='between(n,48,77)'[cut]",
        ]
        layers = ["[cut]drawbox=x=18:y=56:w=324:h=56:color=0x12223f:t=fill:enable='between(n,8,41)'",
                  "drawtext=fontfile=font.ttf:textfile=graphic.txt:fontsize=20:x=(w-text_w)/2:y=74:"
                  "fontcolor=0xffdf74:enable='between(n,8,41)'"]
        for i, (_, start, end) in enumerate(cues):
            active = f"enable='between(n,{start},{end - 1})'"
            layers.extend([f"drawbox=x=24:y=528:w=312:h=72:color=0x101928:t=fill:{active}",
                           f"drawtext=fontfile=font.ttf:textfile=cue{i}.txt:fontsize=31:"
                           f"x=(w-text_w)/2:y=548:fontcolor=white:{active}"])
        filters.append(",".join(layers) + ",format=yuv420p[picture]")
        filters += [f"[{i}:a]atrim=end_sample={length * 1600},asetpts=PTS-STARTPTS[a{i}]"
                    for i, length in enumerate(lengths)]
        filters.append("[a0][a1]concat=n=2:v=0:a=1,lowpass=f=3300[spoken]")
        # The audio reference uses hand-authored envelopes around spoken intervals.
        cues_in_seconds = "+".join(f"between(t,{start / FPS:.8f},{end / FPS:.8f})" for _, start, end in cues)
        filters.extend([f"[3:a]volume='if(gt({cues_in_seconds},0),0.12,0.52)':eval=frame[bed]",
                        "[spoken][bed]amix=inputs=2:duration=first:normalize=0[audio]"])
        started = time.perf_counter()
        ffmpeg("-ss", shots[0][0] / FPS, "-i", inputs / "source.mp4", "-ss", shots[1][0] / FPS, "-i",
               inputs / "source.mp4", "-stream_loop", "-1", "-i", inputs / "broll.mp4", "-i", inputs / "music.wav",
               "-filter_complex", ";".join(filters), "-map", "[picture]", "-map", "[audio]",
               "-c:v", "libx264", "-crf", "17", "-preset", "fast", "-threads", "2", "-c:a", "aac", "-b:a", "160k",
               target, cwd=work)
        return (time.perf_counter() - started) * 1000

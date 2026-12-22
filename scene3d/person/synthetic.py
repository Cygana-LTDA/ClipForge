"""A synthetic «recording» to test the person chain end to end without the real one (F2).

The real recording of the pilot (Leon speaking in front of a plain wall, following the recording
sheet) does not exist yet. This module fakes exactly what the chain consumes, with no RVM and no
Whisper:

- `raw.mp4`: 1080x1920 at 30 fps, a plain wall and an animated standing silhouette (head, hair,
  neck, torso, arms with a gesture, legs), drawn where a person on the scene's floor mark would be
  seen by a phone placed as the sheet says (same height, distance and 26 mm-equivalent lens). So the
  identity layer (scale 1, x 0, y 0) puts her on the mark, as with a real recording made by the
  sheet. Its audio is a speech-like signal (voiced bursts at the word times), so the ad's audio
  stage has a voice to level;
- `matte/`: fgr.mp4 + pha.mp4 + matte.json in the format of matte.py --out (fgr = the raw frame,
  as RVM's foreground estimate; pha = the silhouette's anti-aliased alpha; `source` and `sourceId`
  pointing at raw.mp4), which is what takes[].layers[].matte accepts as a folder;
- `whisper.json`: Whisper-like words of the take (text, start, end in seconds of the take audio),
  one per token of the take text, at the burst times, for the ad's words stage in the E2E test.

The figure is a test object, never content: it is grey-blue cartoon on purpose, so a board made
with it can never be mistaken for the real person.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

from scene3d.render.tools import ffmpeg_path
from scene3d.validate import registry as R
from scene3d.validate.edit import text_words

from . import placement

FPS = R.FRAME["fps"]
W, H = R.FRAME["width"], R.FRAME["height"]
WALL = np.array([154, 166, 158], np.float32)      # plain wall, like the sheet asks
COLORS = {"skin": (196, 146, 116), "hair": (46, 34, 28), "shirt": (34, 52, 92), "pants": (54, 54, 60),
          "shoes": (24, 24, 26)}
PRE_ROLL = 1.0          # seconds recorded before the take (the matte warm-up of the sheet)
POST_ROLL = 0.5
SR = 48000


def _capsule(X, Y, a, b, r):
    """Coverage (0-1, 1 px anti-aliasing) of a capsule from a to b with radius r."""
    ax, ay = a
    bx, by = b
    px, py = X - ax, Y - ay
    vx, vy = bx - ax, by - ay
    t = np.clip((px * vx + py * vy) / max(1e-6, vx * vx + vy * vy), 0, 1)
    d = np.hypot(px - t * vx, py - t * vy) - r
    return np.clip(0.5 - d, 0, 1)


def _ellipse(X, Y, c, rx, ry):
    q = np.hypot((X - c[0]) / rx, (Y - c[1]) / ry)
    d = (q - 1) * min(rx, ry)
    return np.clip(0.5 - d, 0, 1)


def _torso(X, Y, cx, y0, y1, w0, w1):
    t = np.clip((Y - y0) / max(1e-6, y1 - y0), 0, 1)
    half = (w0 + (w1 - w0) * t) / 2
    dx = half - np.abs(X - cx)
    dy = np.minimum(Y - y0, y1 - Y)
    return np.clip(np.minimum(dx, dy) + 0.5, 0, 1)


def figure_frame(t: float, fig: dict, words: list[tuple[float, float]] | None = None) -> tuple[np.ndarray, np.ndarray]:
    """(rgb uint8 (H, W, 3), alpha uint8 (H, W)) of the silhouette at time t (seconds of the raw)."""
    Hp = fig["pixelHeight"]
    cx = fig["centerU"] + 6.0 * math.sin(2 * math.pi * 0.35 * t)
    top = fig["topV"] + 2.0 * math.sin(2 * math.pi * 0.7 * t)
    x0, x1 = int(max(0, cx - 0.45 * Hp)), int(min(W, cx + 0.45 * Hp))
    y0, y1 = int(max(0, top - 0.05 * Hp)), int(min(H, top + 1.02 * Hp))
    rgb = np.empty((H, W, 3), np.float32)
    rgb[:] = WALL
    alpha = np.zeros((H, W), np.float32)
    if x0 >= x1 or y0 >= y1:
        return rgb.astype(np.uint8), alpha.astype(np.uint8)
    Y, X = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    talking = any(a - 0.1 <= t <= b + 0.2 for a, b in (words or []))
    gesture = 0.5 + 0.5 * math.sin(2 * math.pi * 0.9 * t) if talking else 0.15
    parts = []
    head_c = (cx, top + 0.068 * Hp)
    parts.append(("pants", _capsule(X, Y, (cx - 0.05 * Hp, top + 0.52 * Hp), (cx - 0.058 * Hp, top + 0.965 * Hp), 0.042 * Hp)))
    parts.append(("pants", _capsule(X, Y, (cx + 0.05 * Hp, top + 0.52 * Hp), (cx + 0.058 * Hp, top + 0.965 * Hp), 0.042 * Hp)))
    parts.append(("shoes", _ellipse(X, Y, (cx - 0.066 * Hp, top + 0.988 * Hp), 0.055 * Hp, 0.016 * Hp)))
    parts.append(("shoes", _ellipse(X, Y, (cx + 0.066 * Hp, top + 0.988 * Hp), 0.055 * Hp, 0.016 * Hp)))
    parts.append(("shirt", _torso(X, Y, cx, top + 0.15 * Hp, top + 0.55 * Hp, 0.25 * Hp, 0.19 * Hp)))
    sh_l, sh_r = (cx - 0.115 * Hp, top + 0.175 * Hp), (cx + 0.115 * Hp, top + 0.175 * Hp)
    el_l = (cx - 0.15 * Hp, top + 0.34 * Hp)
    hand_l = (cx - 0.135 * Hp, top + 0.5 * Hp)
    ang = math.radians(20 + 75 * gesture)                       # the right forearm rises while talking
    el_r = (cx + 0.15 * Hp, top + 0.34 * Hp)
    hand_r = (el_r[0] - 0.14 * Hp * math.sin(ang) * 0.6, el_r[1] + 0.15 * Hp * math.cos(ang) - 0.02 * Hp)
    for a, b in ((sh_l, el_l), (sh_r, el_r)):
        parts.append(("shirt", _capsule(X, Y, a, b, 0.036 * Hp)))
    parts.append(("skin", _capsule(X, Y, el_l, hand_l, 0.03 * Hp)))
    parts.append(("skin", _capsule(X, Y, el_r, hand_r, 0.03 * Hp)))
    parts.append(("skin", _capsule(X, Y, (cx, top + 0.11 * Hp), (cx, top + 0.16 * Hp), 0.024 * Hp)))
    parts.append(("skin", _ellipse(X, Y, head_c, 0.05 * Hp, 0.066 * Hp)))
    hair = _ellipse(X, Y, (head_c[0], head_c[1] - 0.018 * Hp), 0.053 * Hp, 0.052 * Hp) * (Y < head_c[1] - 0.012 * Hp)
    parts.append(("hair", hair))
    region = rgb[y0:y1, x0:x1]
    a_reg = alpha[y0:y1, x0:x1]
    for name, cov in parts:
        c = np.array(COLORS[name], np.float32)
        region[:] = region * (1 - cov[..., None]) + c * cov[..., None]
        np.maximum(a_reg, cov, out=a_reg)
    return np.clip(rgb + 0.5, 0, 255).astype(np.uint8), np.clip(alpha * 255 + 0.5, 0, 255).astype(np.uint8)


def word_times(tokens: list[str], seconds: float) -> list[tuple[float, float]]:
    """Evenly spaced words inside the take, with short pauses (seconds of the take)."""
    n = max(1, len(tokens))
    a, b = 0.3, max(0.6, seconds - 0.35)
    step = (b - a) / n
    return [(round(a + i * step, 3), round(a + i * step + step * 0.82, 3)) for i in range(n)]


def words_json(edit) -> dict:
    """The words.json of an edit (scene3d/validate/edit.py EditInfo) before any voice: each take's words
    evenly spaced over it, in OUTPUT seconds, with `synthetic: true`. The mark is what keeps these
    invented times out of an approval and of the delivery (edit.synthetic_words)."""
    out: dict = {"synthetic": True}
    for k in edit.takes:
        if k.has_words:
            t0 = k.start_frame / edit.fps
            out[k.id] = [[w, round(t0 + a, 4), round(t0 + b, 4)]
                         for w, (a, b) in zip(k.words, word_times(k.words, k.frames / edit.fps))]
    return out


def speech_audio(path: Path, seconds: float, bursts: list[tuple[float, float]]) -> Path:
    """Mono 48 kHz WAV: voiced bursts (harmonics of a ~125 Hz glottal tone with a moving formant)
    at the word times, quiet room noise between them."""
    n = int(round(seconds * SR))
    t = np.arange(n) / SR
    rng = np.random.default_rng(7)
    out = rng.normal(0, 0.002, n)
    for i, (a, b) in enumerate(bursts):
        s, e = int(a * SR), min(n, int(b * SR))
        if e <= s:
            continue
        tt = t[s:e] - a
        f0 = 118 + 14 * math.sin(i * 1.7) + 6 * np.sin(2 * np.pi * 5 * tt)
        phase = 2 * np.pi * np.cumsum(f0) / SR
        formant = 500 + 900 * (0.5 + 0.5 * math.sin(i * 2.3))
        v = sum(np.sin(h * phase) / h * np.exp(-((h * f0 - formant) / 600.0) ** 2) for h in range(1, 30))
        env = np.sin(np.pi * np.clip(tt / (b - a), 0, 1)) ** 0.6
        out[s:e] += 0.25 * v * env
    out = np.clip(out, -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((out * 32767).astype("<i2").tobytes())
    return path


def _encoder(path: Path, pix_in: str, pix_out: str, extra_in: list[str] | None = None, profile: str = "high444",
             crf: int = 12) -> subprocess.Popen:
    color = (["-vf", "scale=out_color_matrix=bt709:out_range=tv", "-colorspace", "bt709", "-color_primaries", "bt709",
              "-color_trc", "bt709"] if pix_in == "rgb24" else [])
    cmd = [ffmpeg_path(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", pix_in, "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", *(extra_in or []), *color, "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
           "-profile:v", profile, "-pix_fmt", pix_out]
    if extra_in:
        cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
    return subprocess.Popen([*cmd, str(path)], stdin=subprocess.PIPE)


def real_audio(path: Path, src: Path, seconds: float) -> Path:
    """A real voice WAV (e.g. a narration draft) placed after PRE_ROLL of silence and padded to
    `seconds`, mono 48 kHz like speech_audio(). The source is only read."""
    run = subprocess.run([ffmpeg_path(), "-v", "error", "-y", "-i", str(src), "-af",
                          f"adelay={int(PRE_ROLL * 1000)}:all=1,apad", "-t", f"{seconds:.4f}", "-ac", "1",
                          "-ar", str(SR), "-c:a", "pcm_s16le", str(path)], capture_output=True, timeout=300)
    if run.returncode != 0:
        raise RuntimeError(f"FFmpeg não preparou o áudio: {run.stderr.decode('utf-8', 'replace')[-300:]}")
    return path


def make_recording(out: Path, camera: dict, mark, height: float, take_seconds: float, text: str, *,
                   audio: Path | None = None, words: list | None = None) -> dict:
    """Writes raw.mp4, matte/ and whisper.json in `out`; returns the summary (also synthetic.json).

    With `audio` (a real voice, e.g. the narration draft of the pilot) and `words` ([(text, start,
    end)] in seconds of that audio, from its Whisper transcript, the time authority), the recording
    carries that voice and the figure gestures on those words; whisper.json then holds those words
    unchanged. Without them, the voice is synthetic and the words evenly spaced over `text`."""
    out = Path(out)
    (out / "matte").mkdir(parents=True, exist_ok=True)
    fig = placement.figure(camera, mark, height)
    total = PRE_ROLL + take_seconds + POST_ROLL
    frames = int(round(total * FPS))
    if words is not None:
        tokens = [w[0] for w in words]
        times = [(float(w[1]), float(w[2])) for w in words]
    else:
        tokens = text_words(text)
        times = word_times(tokens, take_seconds)
    bursts = [(a + PRE_ROLL, b + PRE_ROLL) for a, b in times]
    wav = real_audio(out / "voz.wav", Path(audio), total) if audio else speech_audio(out / "voz.wav", total, bursts)
    raw = out / "raw.mp4"
    enc_raw = _encoder(raw, "rgb24", "yuv420p", ["-i", str(wav)], profile="high", crf=16)
    enc_fgr = _encoder(out / "matte" / "fgr.mp4", "rgb24", "yuv444p")
    enc_pha = _encoder(out / "matte" / "pha.mp4", "gray", "gray")
    try:
        for i in range(frames):
            rgb, a = figure_frame(i / FPS, fig, bursts)
            b = rgb.tobytes()
            enc_raw.stdin.write(b)
            enc_fgr.stdin.write(b)
            enc_pha.stdin.write(a.tobytes())
    finally:
        for e in (enc_raw, enc_fgr, enc_pha):
            e.stdin.close()
            e.wait()
    if any(e.returncode for e in (enc_raw, enc_fgr, enc_pha)):
        raise RuntimeError("FFmpeg falhou ao gravar a gravação sintética")
    wav.unlink()
    from . import adlink
    sid = adlink.media_cache().source_id(raw)
    info = {"schema": "clipforge.vertical-ad-matte", "version": 1, "source": str(raw.resolve()), "sourceId": sid,
            "start": 0.0, "end": round(frames / FPS, 4), "fps": FPS, "frames": frames, "width": W, "height": H,
            "tonemap": False, "warmupFrames": 0, "warmStart": 0.0, "cuts": [], "innerCuts": [], "ratio": 0.25,
            "model": "synthetic (scene3d.person.synthetic)", "modelId": "synthetic", "secondsPerFrame": 0.0}
    (out / "matte" / "matte.json").write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8")
    whisper = [{"text": w, "start": a, "end": b, "probability": 0.95} for w, (a, b) in zip(tokens, times)]
    (out / "whisper.json").write_text(json.dumps(whisper, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    summary = {"raw": str(raw), "matte": str(out / "matte"), "whisper": str(out / "whisper.json"),
               "takeStart": PRE_ROLL, "takeEnd": round(PRE_ROLL + take_seconds, 4), "frames": frames,
               "figure": fig, "words": whisper}
    (out / "synthetic.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return summary


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scene3d.person.synthetic",
                                 description="Gravação sintética (silhueta animada) para testar a cadeia da pessoa.")
    ap.add_argument("--document", type=Path, required=True)
    ap.add_argument("--take", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    from scene3d.validate.document import validate_file
    res = validate_file(a.document)
    if not res.valid:
        for i in res.issues:
            print(i.line(), file=sys.stderr)
        return 1
    scene = res.resolved
    room = scene.room_of_take(a.take)
    if room is None or not room.data.get("cast"):
        print(f"o take {a.take} não tem sala com pessoa", file=sys.stderr)
        return 2
    person = room.data["cast"][0]
    k = scene.edit.take(a.take)
    raw_text = json.loads(Path(scene.edit.path).read_text(encoding="utf-8-sig"))
    text = next(t.get("text", "") for t in raw_text["takes"] if t.get("id") == a.take)
    s = make_recording(a.out, scene.data["camera"], person["mark"], float(person.get("height", R.TYPICAL_PERSON_HEIGHT_M)),
                       k.frames / scene.fps, text)
    print(json.dumps({k2: v for k2, v in s.items() if k2 != "words"}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

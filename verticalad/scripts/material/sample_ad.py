"""An edit.json that runs from start to end without a recording: raws, voices, words and track made by code.

Usage (from the repository root):
    python verticalad/scripts/material/sample_ad.py <edit.json> --out <pasta>

The examples of the Skill and the test fixture describe videos whose footage is not in the repository (it is public:
no person, client or downloaded media). This command copies the edit and its overlay files to --out, with the edit's
own choices (`overlay.color` included: present or absent, it stays so), and makes there what they ask for:
- one raw per source of the edit (1080x1920, 30 fps): a drawn figure, placed where `frame.face` says, whose mouth
  follows the sound, and a synthetic voice that says each take's words at known times. It is noise with the rhythm of
  speech, not speech: nobody recognizes it, Whisper included;
- the track of `music`, in the edit's bpm and with the drop at `dropAt`, and its note (made by code, not approved);
- the words of every take in the shared cache, marked `synthetic: true`. So the build needs neither Whisper nor its
  queue, and refuses the delivery without --allow-synthetic-words (docs/index.html#contratos).

It prints the build command. It is for tests, for trying a caption or a scene, and for checking that a change of code
keeps the frames: never for a delivery. It never writes next to the original edit nor over a file it did not make.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import adlib  # noqa: E402
import speech  # noqa: E402
import take_speech  # noqa: E402
from media import media_cache  # noqa: E402

MARK = "sample-ad.json"                    # in --out: this folder was made here and may be made again
FPS, W, H = 30, 1080, 1920
SMALL = 3                                  # the picture is drawn at 1/3 and enlarged by FFmpeg
SR = 48000
EDGE = 0.12                                # silence before the first word and after the last one (s)
PITCH = (118.0, 205.0, 150.0, 240.0)       # one voice per source
VOWELS = {"a": (750, 1250), "e": (480, 1900), "i": (300, 2250), "o": (480, 880), "u": (330, 750)}
PLAIN = str.maketrans("áàâãéêíóôõúüç", "aaaaeeiooouuc")


def spaced_words(text: str, seconds: float) -> list[dict]:
    """The words of a take text at times proportional to their length, relative to the take."""
    tokens = [t["text"] for t in speech.parse_marked_text(text)]
    weights = [len(speech.norm(t)) + 1.5 for t in tokens]
    step = (seconds - 2 * EDGE) / sum(weights)
    if step <= 0:
        raise ValueError(f"take de {seconds:.2f} s é curto demais para {text!r}")
    out, t = [], EDGE
    for token, weight in zip(tokens, weights):
        out.append({"text": token, "start": round(t, 3), "end": round(t + step * (weight - 0.5), 3), "p": 1.0})
        t += step * weight
    return out


def say(word: str, seconds: float, pitch: float) -> np.ndarray:
    """One word: a vowel after another, each one a harmonic series under its two formants."""
    n = int(seconds * SR)
    t = np.arange(n) / SR
    vowels = [c for c in speech.norm(word).translate(PLAIN) if c in VOWELS] or ["e"]
    out = np.zeros(n)
    for i, v in enumerate(vowels):
        a, b = i * n // len(vowels), (i + 1) * n // len(vowels)
        s = t[a:b]
        for h in range(1, int(3000 / pitch)):
            f = h * pitch
            gain = sum(np.exp(-((f - c) / 160.0) ** 2) * g for c, g in zip(VOWELS[v], (1.0, 0.45))) + 0.02
            out[a:b] += gain / h ** 0.3 * np.sin(2 * np.pi * f * s + h)
        ramp = min(int(0.018 * SR), (b - a) // 2)
        shape = np.ones(b - a)
        shape[:ramp] = np.linspace(0.05, 1, ramp)
        shape[-ramp:] = np.linspace(1, 0.05, ramp)
        out[a:b] *= shape
    return 0.22 * out / max(1e-9, np.abs(out).max())


def voice(takes: list, seconds: float, pitch: float) -> np.ndarray:
    """The sound of one raw: room noise at about -60 dB and every take's words at their times."""
    track = np.random.default_rng(7).normal(0, 0.0008, int(seconds * SR))
    for k in takes:
        for w in spaced_words(k.text, k.end - k.start):
            sound = say(w["text"], w["end"] - w["start"], pitch)
            at = int((k.start + w["start"]) * SR)
            track[at:at + len(sound)] += sound[:len(track) - at]
    return track


def write_wav(path: Path, sound: np.ndarray) -> None:
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR)
        f.writeframes((np.clip(sound, -1, 1) * 32767).astype("<i2").tobytes())


def _ellipse(img: np.ndarray, cx: float, cy: float, rx: float, ry: float, colour) -> None:
    y0, y1 = max(0, int(cy - ry - 2)), min(img.shape[0], int(cy + ry + 3))
    x0, x1 = max(0, int(cx - rx - 2)), min(img.shape[1], int(cx + rx + 3))
    yy, xx = np.mgrid[y0:y1, x0:x1]
    r = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
    a = np.clip((1 - r) * min(rx, ry) + 0.5, 0, 1)[..., None]
    img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - a) + np.array(colour, float) * a


def figure(face: tuple[float, float], shirt, wall) -> np.ndarray:
    """A drawn figure against a wall, with the face at `face` (raw px) and the hands near the bottom: no real person."""
    h, w = H // SMALL, W // SMALL
    fx, fy = face[0] / SMALL, face[1] / SMALL
    yy, xx = np.mgrid[0:h, 0:w]
    light = 1.12 - 0.35 * np.hypot((xx - w * .25) / w, (yy - h * .2) / h)
    img = light[..., None] * np.array(wall, float)
    skin, dark = (201, 150, 121), (58, 44, 40)
    r = 44.0
    _ellipse(img, fx, fy + 5.2 * r, 2.5 * r, 3.6 * r, shirt)
    _ellipse(img, fx, fy + 1.45 * r, .45 * r, .7 * r, tuple(c * .85 for c in skin))
    _ellipse(img, fx, fy - .25 * r, 1.02 * r, 1.25 * r, dark)
    _ellipse(img, fx, fy, .86 * r, 1.12 * r, skin)
    for side in (-1, 1):
        _ellipse(img, fx + side * .34 * r, fy - .12 * r, .1 * r, .1 * r, (30, 26, 26))
        _ellipse(img, fx + side * 1.15 * r, min(h - 40, fy + 5.6 * r), .5 * r, .42 * r, skin)
    return img


def draw_raw(path: Path, sound: np.ndarray, takes: list, frames: int, look: int) -> None:
    """The raw file: `sound` under a figure whose mouth opens with it. Frames without speech repeat the still one."""
    fr = takes[0].frame if takes else adlib.FRAME_DEFAULTS
    face = ((fr["face"][0] + fr["cropX"]) / fr["scale"], (fr["face"][1] + fr["cropY"]) / fr["scale"])
    still = figure(face, ((46, 84, 120), (120, 70, 60))[look % 2], ((156, 150, 142), (120, 132, 138))[look % 2])
    step = SR // FPS
    level = np.sqrt((sound[:frames * step].reshape(frames, step) ** 2).mean(axis=1))
    opening = np.clip(level / 0.09, 0, 1)
    pictures = []
    for i in range(7):                                  # seven mouth openings, drawn once
        img = still.copy()
        _ellipse(img, face[0] / SMALL, face[1] / SMALL + 22, 12, 1.4 + 1.6 * i, (96, 40, 44))
        pictures.append(np.clip(img, 0, 255).astype(np.uint8).tobytes())
    wav = path.with_suffix(".wav")
    write_wav(wav, sound)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W // SMALL}x{H // SMALL}", "-r", str(FPS),
           "-i", "-", "-i", str(wav), "-vf", f"scale={W}:{H}:flags=bicubic:out_color_matrix=bt709,format=yuv420p",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-g", str(FPS), "-colorspace", "bt709", "-color_primaries", "bt709",
           "-color_trc", "bt709", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(path)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for f in range(frames):
            p.stdin.write(pictures[int(round(opening[f] * 6))])
    finally:
        p.stdin.close()
        code = p.wait()
        wav.unlink(missing_ok=True)
    if code:
        raise RuntimeError(f"o FFmpeg não gravou {path.name} (código {code})")


def draw_track(path: Path, seconds: float, bpm: float, drop: float) -> None:
    """A plain loop: a soft chord, and from the drop on a kick on every beat."""
    t = np.arange(int(seconds * SR)) / SR
    out = sum(0.05 * np.sin(2 * np.pi * f * t) for f in (220.0, 277.18, 329.63))
    out *= np.where(t < drop, 0.6, 1.0)
    beat = 60.0 / bpm
    phase = np.mod(t - drop, beat)
    out += np.where(t >= drop, 0.5 * np.exp(-phase * 18) * np.sin(2 * np.pi * 55 * phase * (1 + np.exp(-phase * 30))), 0)
    write_wav(path, out)
    path.with_name(f"{path.stem} - licença.txt").write_text(
        "Título: Faixa de exemplo\nAutor: sample_ad.py (ClipForge)\n"
        "Origem: gerada por código; nenhuma gravação ou obra de terceiros foi usada\n"
        f"Aprovação: pendente (só para exemplo e teste)\nBPM: {bpm:g}\nVirada: {drop:.3f}\n", encoding="utf-8")


def track_seconds(ed: adlib.Edit, music: dict) -> float:
    end = music.get("ending")
    need = float(music["dropAt"]) + ed.total + 1
    if isinstance(end, dict):
        need = max(need, float(end["start"]) + 8)           # the bar alignment may move the ending
    return need


def make(edit: Path, out: Path, log=print) -> Path:
    """Everything the edit needs, in `out`; the path of its own edit.json."""
    edit, out = Path(edit).resolve(), Path(out).resolve()
    if out == edit.parent:
        raise SystemExit("--out tem de ser outra pasta: o edit.json original não é tocado")
    if out.exists() and any(out.iterdir()) and not (out / MARK).is_file():
        raise SystemExit(f"{out} já tem arquivos que não são deste comando; escolha uma pasta nova")
    ed = adlib.load_edit(edit)
    other = [s.id for s in ed.sources.values() if s.kind not in ("camera", "screen")]
    if other or any(k.layers for k in ed.takes):
        raise SystemExit("este comando só faz gravações comuns: o edit usa " + (", ".join(other) or "camadas (layers)"))
    out.mkdir(parents=True, exist_ok=True)
    (out / MARK).write_text(json.dumps({"from": edit.name}), encoding="utf-8")
    overlay = ed.data["overlay"]
    for rel in [overlay[k] for k in ("timeline", "html", "css") if overlay.get(k)] + list((overlay.get("data") or {}).values()):
        target = (out / rel).resolve()
        if not target.is_relative_to(out):
            raise SystemExit(f"{rel}: o arquivo do overlay precisa estar na pasta do edit.json")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ed.rel(rel), target)

    d = json.loads(json.dumps(ed.data))
    for n, sid in enumerate(ed.sources):
        name = f"bruto-{sid}.mp4"
        if ed.version == 1:
            d["source"] = name
        else:
            d["sources"][sid]["file"] = name
        mine = [k for k in ed.takes if k.source == sid]
        shown = [k for k in ed.takes if k.video_source == sid]
        ends = [k.end for k in mine] + [((k.video_ramp or {}).get("end") or k.video_start + k.end - k.start) for k in shown]
        frames = int((max(ends, default=1.0) + 0.5) * FPS)
        sound = voice([k for k in mine if k.audio == "voice"], frames / FPS, PITCH[n % len(PITCH)])
        draw_raw(out / name, sound, mine or shown, frames, n)
        log(f"{name}: {frames / FPS:.1f} s, {len(mine)} trecho(s)")
    music = d.get("music")
    if music:
        music["file"] = "trilha.wav"
        music["license"] = "Gerada por código (sample_ad.py); só para exemplo"
        draw_track(out / "trilha.wav", track_seconds(ed, music), float(music.get("bpm") or 120), float(music["dropAt"]))
    d["output"] = str(out / "entrega" / "exemplo.mp4")
    if d.get("cover"):
        d["cover"]["output"] = str(out / "entrega" / "capa.png")
    for i, hook in enumerate(d.get("hooks") or []):
        hook["output"] = str(out / "entrega" / f"exemplo-{hook['id']}.mp4")
        if isinstance(hook.get("cover"), dict):
            hook["cover"]["output"] = str(out / "entrega" / f"capa-{hook['id']}.png")
    path = out / "edit.json"
    path.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    seed_words(path)
    return path


def seed_words(edit: Path) -> None:
    """The words of every voice take in the shared cache, as synthetic: known times, never heard."""
    ed = adlib.load_edit(edit)
    versions = [ed, *(adlib.load_edit(edit, hook=h) for h in ed.hook_ids)]
    for k in (k for v in versions for k in v.takes if k.audio == "voice"):
        entry, meta = take_speech.shared_words(k, ed.data.get("hotwords", ""), ed.data.get("language", "pt"))
        media_cache.write_entry_json(entry, {**meta, "synthetic": True, "words": spaced_words(k.text, k.end - k.start)})


def main() -> None:
    ap = argparse.ArgumentParser(description="Make the raws, voices, words and track an example edit.json needs, by code.")
    ap.add_argument("edit", help="edit.json of an example (verticalad/tests/fixtures/ad or examples/ of the Skill)")
    ap.add_argument("--out", required=True, help="new folder for the runnable copy, e.g. artifacts/vertical-ad/_exemplos/<nome>")
    args = ap.parse_args()
    path = make(args.edit, args.out)
    print(f"pronto. Monte com:\n  .venv\\Scripts\\python.exe verticalad/scripts/montagem/build.py \"{path}\" "
          f"--work \"{path.parent / 'work'}\" --no-whisper --allow-synthetic-words")


if __name__ == "__main__":
    main()

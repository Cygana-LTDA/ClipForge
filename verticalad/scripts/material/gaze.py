"""Is the presenter looking at the camera? Head pose plus eyes, from MediaPipe's Face Landmarker.

Optional. MediaPipe lives in its own venv (never the ClipForge .venv: Whisper and onnxruntime share the
numpy there) under ``~/.cache/clipforge/mediapipe`` (``CLIPFORGE_MEDIAPIPE_DIR``) and is called as a
subprocess (gaze_worker.py). Without the venv or the model everything works as before: ``gaze`` stays
``unknown`` and the strips are for a person to look at.

What it measures: ``gazeAngle``, the degrees between where the eyes point and the camera. The iris alone
is not enough: with the head turned, centred eyes look away, and turned eyes can still look at the lens.
So the eye rotation (the ``eyeLook*`` scores) is added to the head's (the transformation matrix), and
the target is the lens seen from where the face is, not "straight ahead".

``gaze`` is only labelled ``camera`` or ``away`` once the angles were compared with strips a person
marked (``--calibrate``); until then ``gazeAngle`` is evidence and the label stays ``unknown``.

The frames never leave the machine, but MediaPipe Tasks sends usage and performance metrics of its API to
Google (privacy notice of the PyPI package, 2026-06-05), and that notice names no switch. The package
therefore only gets in with ``--install --accept-metrics``, typed by someone who knows that.

usage: .venv/Scripts/python.exe verticalad/scripts/material/gaze.py --status
       gaze.py --install --accept-metrics
       gaze.py --calibrate marks.json --map speakers.json
marks.json: [{"start": 12.3, "end": 14.0, "gaze": "camera"}, ...], times of the raw, from the user's review.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
from media import face as facelib
from media import media_tools

ENV = "CLIPFORGE_MEDIAPIPE_DIR"
VERSION = "1.5.0"
REQUIREMENTS = Path(__file__).with_name("requirements-gaze.txt")
WORKER = Path(__file__).with_name("gaze_worker.py")
MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/"
             "face_landmarker.task")
MODEL_BYTES = 3758596
MODEL_SHA256 = "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"
MODEL_LICENSE = "Apache-2.0"
FPS = 4.0                   # as the strips, so every sample is a picture the user can look at
WIDTH = 540                 # the whole frame, never a crop: the pose assumes the lens is at its centre
BLOCK = 120                 # frames per worker call (~190 MB at 540x960)
TIMEOUT = 600.0
# Eye rotation at a score of 1. Estimates (the scores are not angles): --calibrate judges the sum.
EYE_YAW_DEG = 30.0
EYE_PITCH_DEG = 25.0
BLINK = 0.5                 # eyes closed: no gaze in this frame
UNSURE_DEG = 3.0            # each side of the calibrated cut stays unknown
MIN_MARKS = 5               # words of each kind before a calibration means anything
MIN_AGREEMENT = 0.9


def home() -> Path:
    return Path(os.environ.get(ENV) or Path.home() / ".cache" / "clipforge" / "mediapipe")


def venv_python() -> Path:
    return home() / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def model_path() -> Path:
    return home() / "face_landmarker.task"


def unavailable() -> str | None:
    """Why the gaze cannot be measured here (Portuguese), or None. A model with another SHA-256 is not run."""
    if not venv_python().is_file():
        return "MediaPipe não instalado"
    if not model_path().is_file():
        return "falta o modelo face_landmarker.task"
    if hashlib.sha256(model_path().read_bytes()).hexdigest() != MODEL_SHA256:
        return "face_landmarker.task com SHA-256 diferente do fixado"
    return None


# ---------------------------------------------------------------- geometry (pure)

def camera_angle(matrix, eyes: dict) -> float | None:
    """Degrees between the gaze and the line from the face to the lens; None with the eyes closed.

    `matrix`: 4x4 pose, face to camera space (x right, y up, the lens at the origin looking to -z; the
    face looks along its own +z). The `eyes` scores are named for the SUBJECT's sides: the subject's left
    is the picture's right, +x."""
    m = np.asarray(matrix, float)
    if m.shape != (4, 4) or not np.isfinite(m).all():
        raise ValueError("matriz de pose inválida")
    if not np.allclose(m[3], (0, 0, 0, 1), atol=1e-3):
        m = m.T                                      # translation in the last row: the other storage order
        if not np.allclose(m[3], (0, 0, 0, 1), atol=1e-3):
            raise ValueError("matriz de pose inválida")
    g = lambda k: float(eyes.get(k, 0.0))
    if min(g("eyeBlinkLeft"), g("eyeBlinkRight")) > BLINK:
        return None
    yaw = math.radians(EYE_YAW_DEG * (g("eyeLookOutLeft") - g("eyeLookInLeft")
                                      + g("eyeLookInRight") - g("eyeLookOutRight")) / 2)
    pitch = math.radians(EYE_PITCH_DEG * (g("eyeLookUpLeft") + g("eyeLookUpRight")
                                          - g("eyeLookDownLeft") - g("eyeLookDownRight")) / 2)
    look = m[:3, :3] @ np.array([math.sin(yaw) * math.cos(pitch), math.sin(pitch), math.cos(yaw) * math.cos(pitch)])
    lens = -m[:3, 3]
    size = float(np.linalg.norm(look) * np.linalg.norm(lens))
    if size < 1e-9:
        raise ValueError("matriz de pose inválida")
    return math.degrees(math.acos(float(np.clip(look @ lens / size, -1.0, 1.0))))


def classify(angle: float | None, calibration: dict | None) -> str:
    if angle is None or calibration is None:
        return "unknown"
    if angle <= calibration["cameraMaxDeg"]:
        return "camera"
    return "away" if angle >= calibration["awayMinDeg"] else "unknown"


def span_angle(samples: list[tuple[float, float | None]], start: float, end: float) -> float | None:
    """Median angle of the samples inside a word, half a sample step wider (words are shorter than 1/FPS)."""
    pad = 0.5 / FPS
    got = [a for t, a in samples if a is not None and start - pad <= t <= end + pad]
    return round(float(np.median(got)), 1) if got else None


def calibrate(pairs: list[tuple[float, str]]) -> dict:
    """Cut that best separates (angle, the user's mark), with its agreement. Raises when the marks are
    too few or do not separate: then the angle does not say what the user sees."""
    count = {k: sum(1 for _, g in pairs if g == k) for k in ("camera", "away")}
    if min(count.values()) < MIN_MARKS:
        raise ValueError(f"marcas insuficientes ({count['camera']} camera, {count['away']} away; mínimo {MIN_MARKS} de cada)")
    values = sorted({a for a, _ in pairs})
    cuts = [(a + b) / 2 for a, b in zip(values, values[1:])]
    # balanced: most of a raw looks at the lens, and "always camera" must not pass for a good cut
    score = lambda c: (sum(a <= c for a, g in pairs if g == "camera") / count["camera"]
                       + sum(a > c for a, g in pairs if g == "away") / count["away"]) / 2
    best = max(cuts, key=score, default=None)
    if best is None or score(best) < MIN_AGREEMENT:
        raise ValueError(f"o ângulo concorda com só {0 if best is None else score(best):.0%} das marcas (mínimo {MIN_AGREEMENT:.0%})")
    return {"cameraMaxDeg": round(best - UNSURE_DEG, 1), "awayMinDeg": round(best + UNSURE_DEG, 1),
            "agreement": round(score(best), 3), "marks": count, "model": MODEL_SHA256}


def load_calibration() -> dict | None:
    """The calibration of this machine, or None (absent, unreadable or made for another model)."""
    try:
        c = json.loads((home() / "gaze-calibration.json").read_text(encoding="utf-8"))
        ok = c["model"] == MODEL_SHA256 and 0 <= float(c["cameraMaxDeg"]) <= float(c["awayMinDeg"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return c if ok else None


# ---------------------------------------------------------------- subprocess

def run_worker(frames: np.ndarray, seed: tuple[float, float] | None) -> list[dict | None]:
    n, h, w, _ = frames.shape
    fd, name = tempfile.mkstemp(prefix="gaze-", suffix=".rgb")
    os.close(fd)
    try:
        frames.tofile(name)
        r = subprocess.run([str(venv_python()), "-I", str(WORKER), str(model_path()), name, str(w), str(h), str(n),
                            *(f"{v:.1f}" for v in seed or (-1, -1))], capture_output=True, timeout=TIMEOUT)
    finally:
        Path(name).unlink(missing_ok=True)
    if r.returncode != 0:
        raise RuntimeError(f"gaze_worker saiu com {r.returncode}: {r.stderr.decode('utf-8', 'replace')[-600:]}")
    try:
        doc = json.loads(r.stdout.decode("utf-8").strip().splitlines()[-1])
        got = doc["frames"]
        if doc["mediapipe"] != VERSION or len(got) != n:
            raise ValueError(f"mediapipe {doc['mediapipe']}, {len(got)} de {n} quadros")
    except (ValueError, KeyError, TypeError, IndexError) as e:
        raise RuntimeError(f"resposta inválida do gaze_worker: {e}") from e
    return got


def measure(source: str, spans: list[tuple[float, float]], seed=None) -> list[tuple[float, float | None]]:
    """[(time, angle or None)] at FPS inside `spans` (seconds of the raw). `seed(t)`: face position in raw
    pixels at that time, or None; it picks the presenter when there is more than one face."""
    times = sorted({round(k / FPS, 3) for a, b in spans for k in range(int(a * FPS), int(b * FPS) + 2)})
    fw = facelib.probe_frame(source)[0]
    last = facelib.last_frame_time(source)
    out = []
    for i in range(0, len(times), BLOCK):
        block = times[i:i + BLOCK]
        got = [(t, f) for t, f in zip(block, facelib.grab_frame_samples(source, block, WIDTH, last=last)) if f is not None]
        if not got:
            continue
        at = seed(block[len(block) // 2]) if seed else None
        faces = run_worker(np.stack([f for _, f in got]), None if at is None else (at[0] * WIDTH / fw, at[1] * WIDTH / fw))
        out += [(t, None if p is None else camera_angle(p["matrix"], p["eyes"])) for (t, _), p in zip(got, faces)]
    return out


def label_words(source: str, words: list[dict], spans: list[tuple[float, float]], seed=None) -> dict | None:
    """Fill ``gazeAngle`` and ``gaze`` of the words; the ``gazeModel`` block for speakers.json, or None
    (with the reason in the log) when this machine cannot measure it or MediaPipe failed."""
    why = unavailable()
    if why is None:
        try:
            samples = measure(source, spans, seed)
        except (RuntimeError, ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as e:
            why = f"MediaPipe falhou ({str(e)[:300]})"
    if why is not None:
        media_tools.log(f"olhar não medido: {why}; gaze fica unknown, confira as tiras (references/pre-requisitos.md)")
        return None
    cal = load_calibration()
    for w in words:
        w["gazeAngle"] = span_angle(samples, w["start"], w["end"])
        w["gaze"] = classify(w["gazeAngle"], cal)
    if cal is None:
        media_tools.log("olhar medido (gazeAngle), sem calibração: gaze fica unknown até rodar gaze.py --calibrate com marcas do usuário")
    return {"tool": f"mediapipe {VERSION}", "calibrated": cal is not None,
            **({k: cal[k] for k in ("cameraMaxDeg", "awayMinDeg", "agreement")} if cal else {})}


# ---------------------------------------------------------------- command line

METRICS_NOTICE = (
    "O MediaPipe processa os quadros nesta máquina, mas envia ao Google métricas de uso e desempenho da API\n"
    "(aviso de privacidade do pacote no PyPI, 05/06/2026), e o aviso não diz como desligar isso.\n"
    f"Será baixado: mediapipe {VERSION} e dependências do PyPI (~130 MB, {REQUIREMENTS.name}) e o modelo\n"
    f"{MODEL_URL} ({MODEL_BYTES} bytes, {MODEL_LICENSE}).")


def download_model() -> None:
    """Checked against the pinned size and SHA-256 before it takes the final name."""
    if model_path().is_file() and hashlib.sha256(model_path().read_bytes()).hexdigest() == MODEL_SHA256:
        return
    with urllib.request.urlopen(MODEL_URL, timeout=60) as r:
        data = r.read(MODEL_BYTES + 1)
    got = hashlib.sha256(data).hexdigest()
    if len(data) != MODEL_BYTES or got != MODEL_SHA256:
        raise SystemExit(f"modelo descartado: {len(data)} bytes, SHA-256 {got}; esperado {MODEL_BYTES}, {MODEL_SHA256}")
    tmp = model_path().with_suffix(".part")
    tmp.write_bytes(data)
    os.replace(tmp, model_path())


def install() -> None:
    if sys.version_info[:2] != (3, 12) or sys.platform != "win32":
        raise SystemExit("os pacotes fixados são de Python 3.12 em Windows x64")
    home().mkdir(parents=True, exist_ok=True)
    if not venv_python().is_file():
        subprocess.run([sys.executable, "-m", "venv", str(home() / "venv")], check=True)
    subprocess.run([str(venv_python()), "-m", "pip", "install", "--no-deps", "--require-hashes", "--only-binary=:all:",
                    "-r", str(REQUIREMENTS)], check=True)
    subprocess.run([str(venv_python()), "-m", "pip", "check"], check=True)
    download_model()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--status", action="store_true", help="say whether MediaPipe, the model and a calibration are in place")
    ap.add_argument("--install", action="store_true", help="download MediaPipe (own venv) and the model; needs --accept-metrics")
    ap.add_argument("--accept-metrics", action="store_true",
                    help="with --install: the user knows that MediaPipe sends usage metrics to Google and wants it anyway")
    ap.add_argument("--calibrate", default=None, metavar="MARKS", help="JSON with the user's marks of the strips (camera/away)")
    ap.add_argument("--map", default=None, help="with --calibrate: the speakers.json with gazeAngle of the same raw")
    args = ap.parse_args()
    if args.install:
        print(METRICS_NOTICE)
        if not args.accept_metrics:
            raise SystemExit("nada foi baixado: repita com --accept-metrics só com o ok do usuário")
        install()
    if args.calibrate:
        if not args.map:
            ap.error("--calibrate needs --map")
        marks = json.loads(Path(args.calibrate).read_text(encoding="utf-8"))
        words = json.loads(Path(args.map).read_text(encoding="utf-8"))["words"]
        if any(m["gaze"] not in ("camera", "away") for m in marks):
            raise SystemExit("cada marca precisa de gaze camera ou away")
        pairs = [(w["gazeAngle"], m["gaze"]) for m in marks for w in words
                 if w.get("gazeAngle") is not None and m["start"] <= (w["start"] + w["end"]) / 2 <= m["end"]]
        try:
            cal = calibrate(pairs)
        except ValueError as e:
            raise SystemExit(f"calibração não gravada: {e}")
        dest = home() / "gaze-calibration.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(cal, indent=2), encoding="utf-8")
        print(f"calibração gravada em {dest}: {json.dumps(cal)}")
    if args.status or not (args.install or args.calibrate):
        why = unavailable()
        print("olhar: " + (f"indisponível ({why})" if why else "disponível, "
                           + ("calibrado" if load_calibration() else "sem calibração (gaze fica unknown)")))


if __name__ == "__main__":
    main()

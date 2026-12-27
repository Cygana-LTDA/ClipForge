"""Procedural background music for vertical ads (numpy only: no samples, loops or third-party
material, so a generated track is free to use on Instagram, Facebook, TikTok, YouTube and in ads).

Every sound is synthesized here: band-limited wavetable oscillators (saw/square/triangle/sine
built from harmonics, so no aliasing), noise shaped in the frequency domain for drums and risers,
an FFT-convolution reverb with a synthetic decaying-noise impulse, a kick-keyed sidechain and a
look-ahead peak limiter. The same parameters and --seed always give the same samples.

Arrangement (bars at the requested tempo; the drop and the end fall exactly on bar lines):
  intro -> (groove when the drop is late) -> build (riser, roll, filter opening, half-beat gap)
  -> DROP at --drop-at -> groove with 4-bar phrases -> cadence bar (IV-V / VI-V) -> final hit
  on the tonic that rings out inside the last bar. The file ends on that bar line (no fade), so
  build.py can splice it or end the video on it.

Moods:
  tech-pulse  upbeat corporate/electronic, minor, ~122 BPM: four-on-the-floor, offbeat bass,
              16th plucks, pumping pads
  calm-tech   soft, major with 7ths, ~96 BPM: half-time kick, snaps, shaker, sub bass, bells
  punchy      energetic consumer brand, major, ~128 BPM: hard kick, clap+snare, offbeat
              octave bass, house chord stabs
All moods keep 1-4 kHz relatively clear (harmonic dip + master EQ) so speech stays intelligible.

usage:
  .venv/Scripts/python.exe verticalad/scripts/trilha/musicgen.py --mood tech-pulse
       [--bpm 122] [--key A] [--scale minor] [--duration 30 | --bars 16] [--drop-at 5] [--seed 1]
       (--out OUT.wav | --register [--dir Clips/_trilhas] [--id ID]) [--json]
  fit one video exactly (duration = edit total, drop on the anchor word):
  ... musicgen.py --mood punchy --edit EDIT.json --work artifacts/vertical-ad/<slug>/build
       [--drop-on R1:IRISAC] --register
  reajuste: the same track (mood, BPM, key, seed of an earlier musicgen track) at a new length:
  ... musicgen.py --from-track <id|file.wav> (--duration S [--drop-at S] | --edit EDIT.json --work DIR)
       (--out OUT.wav | --register [--dir Clips/_trilhas])
  escala e acordes à escolha (semitons a partir da tônica; acordes são graus da escala, a partir de 0, ou
  notas somadas, em qualquer quantidade):
  ... musicgen.py --mood calm-tech --bpm 72 --key E --scale 0,2,3,7,8 --chords 0,3,0+5+8,1,4,2 --duration 30 --register
  clima próprio (um JSON; o clima inteiro vai na linha «Gerador:» da nota, para refazer a faixa):
  ... musicgen.py --mood-file praia.json --duration 30 --register
       { "name": "praia", "base": "calm-tech", "family": "calm-tech", "bpm": 104, "key": "C", "impact": 0 }
  carrossel em motion (10/12/2026): cortes secos na batida e acento no corte do fecho:
  ... musicgen.py --mood punchy --duration 27 --drop-at 19.5 --cuts 19.5,24 --hit-at 24 --register
       --cuts escolhe sozinho, na faixa do mood (CUT_RANGE), o BPM em que a virada e o fim caem numa
       linha de compasso e todos os cortes caem na batida, e imprime a escolha (sem --drop-at, a
       virada é o primeiro corte). --hit-at (repetível) põe um acento (bumbo, prato, palma e impacto)
       nesse segundo, além da virada. Sem esses flags a saída é a mesma de antes, amostra por amostra.

Outputs a 48 kHz stereo 24-bit WAV and, beside it, "<id> - licença.txt" (origin, platforms,
parameters, seed, BPM, drop and outro times and, with --edit, --drop-on or an original that had
one, "Âncora da virada: <anchor>": catalog dropOn, the default anchor of music.py apply). --register writes both into the track folder and
adds the track to catalogo.json (music.py); existing files are never overwritten (exit 2).
A generated track is a candidate: the user must listen to it and approve it before a delivery.

Reajuste (--from-track, 2026-12-07, Pixel «O chamado»: the approved track had to follow a shorter
cut): the parameters come from the original's licence note, only the duration and the drop are
new. The new note says "Derivada de: <id>" (catalog field derivedFrom) and, when the original was
approved and the fitted tempo moved at most 3%, "Aprovação: herdada de <id>, mesmos parâmetros, só
a duração mudou"; otherwise the approval stays pending. The original's drop anchor is inherited
(after --drop-on and the edit's music.dropOn). A colliding id gets -2, -3, ... (never an
overwrite: the track folder only receives new files).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)

SR = 48000
GENERATOR = "musicgen.py v1 (clipforge-vertical-ad)"
PLATFORMS = ["instagram", "facebook", "tiktok", "youtube", "ads"]
ORIGIN_TEXT = "gerada por código (ClipForge musicgen), uso livre em todas as plataformas e anúncios"
TABLE = 2048
PEAK_CEIL = 10 ** (-1.5 / 20)          # sample-peak ceiling of the limiter
TRUE_PEAK = 10 ** (-1.2 / 20)          # final guarantee: true peak (4x oversampled) <= -1.2 dBTP
TAIL = 4.0                             # seconds rendered past the end (cropped)

PITCH = {"C": 0, "C#": 1, "DB": 1, "D": 2, "D#": 3, "EB": 3, "E": 4, "F": 5, "F#": 6, "GB": 6,
         "G": 7, "G#": 8, "AB": 8, "A": 9, "A#": 10, "BB": 10, "B": 11}
SCALES = {"major": [0, 2, 4, 5, 7, 9, 11], "minor": [0, 2, 3, 5, 7, 8, 10],
          "dorian": [0, 2, 3, 5, 7, 9, 10], "mixolydian": [0, 2, 4, 5, 7, 9, 10]}

MOODS = {
    "tech-pulse": {
        "title": "Tech Pulse", "bpm": 122, "key": "A", "scale": "minor", "prog": [0, 5, 2, 6], "sevenths": False,
        "kick": {"f0": 150, "f1": 52, "decay": 0.26, "drive": 1.6, "click": 0.25, "gain": 0.85},
        "pad": {"kind": "saw", "cut": (650, 2200), "gain": 0.34, "attack": 0.12, "release": 0.35},
        "pluck": {"kind": "square", "cut": (900, 3400), "gain": 0.3, "decay": 0.16, "step": 0.25,
                  "pattern": [0, 1, 2, 3, 1, 2, 3, 2, 0, 1, 2, 3, 2, 1, 2, 3], "echo": 0.75},
        "bass": {"kind": "saw", "cut": 320, "gain": 0.26, "pattern": "offbeat8"},
        "snare": "clap", "drop_kicks": [0, 1, 2, 3], "backbeat": [1, 3], "hats16": True, "openhat": True,
        "shaker": False, "stabs": False, "bell": False, "sidechain": (0.55, 0.22), "rt60": 1.3,
        "riser": (350, 9000, 0.22), "gap": 0.5, "impact": 0.45,
    },
    "calm-tech": {
        "title": "Calm Tech", "bpm": 96, "key": "D", "scale": "major", "prog": [0, 5, 3, 4], "sevenths": True,
        "kick": {"f0": 110, "f1": 50, "decay": 0.22, "drive": 1.0, "click": 0.05, "gain": 0.72},
        "pad": {"kind": "tri", "cut": (800, 1700), "gain": 0.3, "attack": 0.45, "release": 0.8},
        "pluck": {"kind": "tri", "cut": (1500, 3000), "gain": 0.34, "decay": 0.32, "step": 0.5,
                  "pattern": [0, 2, 1, 3, 2, 1, 3, 2], "echo": 0.75},
        "bass": {"kind": "tri", "cut": 260, "gain": 0.36, "pattern": "half"},
        "snare": "snap", "drop_kicks": [0, 1.5, 2], "backbeat": [1, 3], "hats16": False, "openhat": False,
        "shaker": True, "stabs": False, "bell": True, "sidechain": (0.22, 0.3), "rt60": 1.8,
        "riser": (300, 5000, 0.07), "gap": 0.0, "impact": 0.0,
    },
    "punchy": {
        "title": "Punchy", "bpm": 128, "key": "G", "scale": "major", "prog": [5, 3, 0, 4], "sevenths": False,
        "kick": {"f0": 180, "f1": 50, "decay": 0.3, "drive": 2.2, "click": 0.35, "gain": 0.9},
        "pad": {"kind": "saw", "cut": (600, 1100), "gain": 0.18, "attack": 0.08, "release": 0.3},
        "pluck": None,
        "bass": {"kind": "saw", "cut": 600, "gain": 0.24, "pattern": "octave8"},
        "snare": "clapsnare", "drop_kicks": [0, 1, 2, 3], "backbeat": [1, 3], "hats16": True, "openhat": True,
        "shaker": False, "stabs": {"kind": "saw", "cut": (700, 3200), "gain": 0.38, "decay": 0.16},
        "bell": False, "sidechain": (0.65, 0.2), "rt60": 1.1, "riser": (400, 11000, 0.28), "gap": 0.5, "impact": 0.6,
    },
}


# Faixa de BPM que o --cuts procura em cada mood (o punchy vai até 170: 160 BPM soa como 80, meio tempo).
CUT_RANGE = {"tech-pulse": (100.0, 140.0), "calm-tech": (80.0, 120.0), "punchy": (110.0, 170.0)}
# O arranjo tem detalhes que não são campo do clima (chimbal, caixa, brilho da subida): eles seguem a família.
# Cada clima de fábrica é a sua; um clima próprio diz a dele em `family`, ou fica com o arranjo comum (None).
FAMILY = {name: name for name in MOODS}
CUT_TOL = 0.001                 # s: um corte está na batida quando fica a até 1 ms de um tempo da grade


# ---------------------------------------------------------------- climas próprios (--mood-file)

BPM_MAX = 400                       # o gerador vai além, mas o app não lê uma faixa do catálogo acima disto
BPM_HEARD = (50, 200)               # fora daqui a faixa sai, com um aviso: ninguém ouviu os arranjos nesse andamento
WAVES = ("saw", "square", "tri", "sine", "bell")
CHOICES = {"snare": ("clap", "snap", "clapsnare"), "bass.pattern": ("offbeat8", "octave8", "half"),
           "bass.kind": WAVES, "pad.kind": WAVES, "pluck.kind": WAVES, "stabs.kind": WAVES}
OWN_MOOD = "; clima próprio "       # na linha «Gerador:» da nota: o JSON do clima, para refazer a faixa


def _number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and bool(np.isfinite(v))


def scale_steps(scale) -> tuple[str, list]:
    """(nome que vai para a nota, semitons) de uma escala: um nome de SCALES ou a própria lista, com quantas notas for."""
    if isinstance(scale, str) and scale in SCALES:
        return scale, SCALES[scale]
    try:
        steps = [float(x) for x in scale.split(",")] if isinstance(scale, str) else list(scale)
    except (TypeError, ValueError):
        steps = []
    if not steps or not all(map(_number, steps)) or steps[0] != 0 or steps[-1] >= 12 or any(b <= a for a, b in zip(steps, steps[1:])):
        raise ValueError(f"scale: use {', '.join(SCALES)}, ou os semitons a partir da tônica, de 0 a menos de 12 e em ordem, "
                         f"como 0,2,3,7,8; veio {scale!r}")
    steps = [int(s) if s == int(s) else s for s in steps]
    return ",".join(f"{s:g}" for s in steps), steps


def chord_list(chords, field: str = "prog") -> list:
    """Os acordes, um por compasso: cada um é um grau da escala (0 é a tônica; passa da escala e desce abaixo dela) ou a
    lista das suas notas, em semitons a partir da tônica. No terminal, «0,5,0+4+7»."""
    if isinstance(chords, str):
        try:
            chords = [[float(n) for n in c.split("+") if n.strip()] if "+" in c else int(c) for c in chords.split(",")]
        except ValueError:
            chords = None
    if not isinstance(chords, list) or not chords or not all(
            isinstance(c, int) and not isinstance(c, bool) or isinstance(c, list) and c and all(map(_number, c)) for c in chords):
        raise ValueError(f"{field}: uma lista de acordes; cada um é um grau inteiro da escala, a partir de 0, ou a lista das suas "
                         "notas em semitons a partir da tônica")
    return chords


def chord_text(chords: list) -> str:
    return ",".join("+".join(f"{n:g}" for n in c) + ("+" if len(c) == 1 else "") if isinstance(c, list) else str(c) for c in chords)


def _merge(field: str, base, new):
    """`new` sobre `base`, conferindo o tipo; um objeto troca só as chaves dadas."""
    if isinstance(base, dict) and isinstance(new, dict):
        unknown = sorted(set(new) - set(base))
        if unknown:
            raise ValueError(f"{field}: campo desconhecido {', '.join(unknown)} (use {', '.join(sorted(base))})")
        return {k: _merge(f"{field}.{k}", v, new[k]) if k in new else v for k, v in base.items()}
    if isinstance(base, tuple) and isinstance(new, list) and len(new) == len(base) and all(map(_number, new)):
        return tuple(new)
    if isinstance(base, list) and isinstance(new, list) and new and all(map(_number, new)):
        return new
    if field in CHOICES and new not in CHOICES[field]:
        raise ValueError(f"{field}: use {', '.join(CHOICES[field])}")
    if (_number(base) and _number(new)) or (type(base) is type(new) and not _number(base) and not isinstance(base, (list, tuple, dict))):
        return new
    raise ValueError(f"{field}: esperava algo como {json.dumps(base)}, veio {json.dumps(new)}")


def read_mood(data) -> tuple[str, dict, tuple[float, float], str | None]:
    """Clima próprio -> (nome, campos do gerador, faixa de BPM do --cuts, família). `base` é o clima de fábrica
    de onde vêm os campos que faltam; ValueError diz o campo e o que serve."""
    if not isinstance(data, dict):
        raise ValueError("o clima precisa ser um objeto JSON")
    name, base, family = data.get("name"), data.get("base"), data.get("family")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name):
        raise ValueError("name: use letras minúsculas, números e hífen")
    if name in FAMILY:
        raise ValueError(f"name: {name!r} é um clima de fábrica, que não muda; escolha outro nome")
    if base not in FAMILY:
        raise ValueError(f"base: use {', '.join(sorted(FAMILY))}")
    if family is not None and family not in FAMILY:
        raise ValueError(f"family: use {', '.join(sorted(FAMILY))}, ou tire o campo para o arranjo comum")
    mood = {**MOODS[base], "title": name.replace("-", " ").title()}
    for field, value in data.items():
        if field in ("name", "base", "family", "cutRange"):
            continue
        if field == "scale":
            mood[field] = scale_steps(value)[0]
            continue
        if field in ("prog", "cadence"):
            mood[field] = chord_list(value, field)
            continue
        if field == "final":
            mood[field] = chord_list([value], field)[0]
            continue
        if field not in mood:
            raise ValueError(f"campo desconhecido {field!r} (use {', '.join(sorted(mood))}, cadence, final, cutRange, family)")
        # um instrumento que a base desliga (None, False) segue o formato do clima de fábrica que o tem
        model = next((m[field] for m in (mood, *MOODS.values()) if isinstance(m[field], dict)), mood[field])
        off = field in ("pluck", "stabs") and value in (None, False)
        mood[field] = None if off else _merge(field, model, value)
    if mood["key"].upper() not in PITCH:
        raise ValueError("key: use uma nota, como A, C# ou Eb")
    if mood["pluck"] is None and not mood["bell"] and not mood["stabs"]:
        raise ValueError("pluck, stabs e bell desligados: o acorde final precisa de um deles")
    if not 0 < mood["bpm"] <= BPM_MAX:
        raise ValueError(f"bpm: acima de 0, até {BPM_MAX}")
    cut = data.get("cutRange", [mood["bpm"] * 0.8, mood["bpm"] * 1.25])
    if not isinstance(cut, list) or len(cut) != 2 or not all(map(_number, cut)) or not 0 < cut[0] < cut[1]:
        raise ValueError("cutRange: [menor BPM, maior BPM]")
    return name, mood, (float(cut[0]), float(cut[1])), family


def load_mood_file(path: Path) -> tuple[str, str]:
    """Acrescenta o clima do arquivo, só neste processo -> (nome, JSON compacto que vai para a nota)."""
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    name, mood, cut, family = read_mood(data)
    MOODS[name], CUT_RANGE[name] = mood, cut
    if family:
        FAMILY[name] = family
    return name, json.dumps(data, ensure_ascii=False, separators=(",", ":"))


# ---------------------------------------------------------------- timing plan

def bpm_for_cuts(duration: float, drop_at: float, cuts: list[float], lo: float, hi: float,
                 target: float) -> tuple[float, list[float]]:
    """--cuts: o andamento em [lo, hi] mais perto de `target` (em escala log) cuja grade, ancorada na
    virada, põe todos os cortes num tempo e deixa compassos inteiros da virada ao fim (o que o fit_plan
    mantém sem ajuste). -> (bpm, todos os bpm que servem, em ordem). ValueError quando nenhum serve."""
    if not 0 <= drop_at < duration:
        raise ValueError("--drop-at must be inside the track (0 <= drop-at < duration)")
    bad = [c for c in cuts if not 0 <= c < duration]
    if bad:
        raise ValueError(f"--cuts outside the track (0 to {duration:g} s): {', '.join(f'{c:g}' for c in bad)}")
    span = duration - drop_at
    ok = []
    for bars in range(1, 257):
        bar = span / bars
        bpm = 240.0 / bar
        if bpm > hi + 1e-9:
            break
        if bpm < lo - 1e-9:
            continue
        beat = bar / 4
        if all(abs((c - drop_at) / beat - round((c - drop_at) / beat)) * beat <= CUT_TOL for c in cuts):
            ok.append(bpm)
    if not ok:
        raise ValueError(f"no tempo in {lo:g}-{hi:g} BPM puts the cuts {', '.join(f'{c:g}' for c in cuts)} s on the "
                         f"beat with the drop at {drop_at:g} s and the end at {duration:g} s; change a card's length "
                         f"(the time from each cut to the drop must be whole beats)")
    best = min(ok, key=lambda b: (abs(np.log(b / target)), b))
    return best, sorted(ok)


def off_beat(times: list[float], info: dict) -> list[tuple[float, float]]:
    """(tempo, distância em s até a batida mais próxima) de cada instante fora da grade da faixa."""
    beat = info["barSeconds"] / 4
    out = []
    for t in times:
        k = (t - info["dropAt"]) / beat
        dist = abs(k - round(k)) * beat
        if dist > CUT_TOL:
            out.append((t, dist))
    return out


def fit_plan(bpm: float, *, duration: float | None, bars: int | None, drop_at: float, tol: float = 0.15) -> dict:
    """Bars, exact tempo and drop. With --bars the tempo is kept and the drop goes to the nearest
    bar line. With --duration the tempo is nudged (at most `tol`) so that the time from the drop
    to the end is a whole number of bars, or whole bars plus a 2-beat cadence bar (`half`, a quick
    IV-V / VI-V turnaround) when that is much closer to the requested tempo. The part before the
    drop starts mid-bar when needed (`partial`), so the drop is exactly at drop_at and the file
    ends exactly on a bar line (the start of the final bar + one bar)."""
    if bars is not None:
        if bars < 2:
            raise ValueError("--bars must be at least 2")
        bar = 240.0 / bpm
        k = min(max(int(round(drop_at / bar)), 0), bars - 1)
        return {"bpm": bpm, "bar": bar, "pre": k, "partial": 0.0, "post": bars - k, "half": False,
                "total": bars * bar, "drop": k * bar}
    if duration is None or not (0 <= drop_at < duration):
        raise ValueError("--drop-at must be inside the track (0 <= drop-at < duration)")
    span = duration - drop_at
    halves = span / (120.0 / bpm)                      # span in half bars at the requested tempo
    cands = []
    for m in {int(np.floor(halves)), int(np.ceil(halves)), int(np.floor(halves)) - 1, int(np.ceil(halves)) + 1}:
        if m < 2 or (m % 2 == 1 and m < 3):
            continue
        fitted = 240.0 * (m / 2) / span
        cands.append((abs(fitted / bpm - 1) + (0.03 if m % 2 else 0.0), m, fitted))
    score, m, fitted = min(cands)
    if abs(fitted / bpm - 1) > tol:
        options = ", ".join(f"{c[2]:.1f}" for c in sorted(cands, key=lambda c: c[0])[:2])
        raise ValueError(f"{span:.2f} s from the drop to the end do not fit whole bars near {bpm:g} BPM; "
                         f"pass --bpm {options}, or move --drop-at/--duration")
    bar = 240.0 / fitted
    k = int(np.floor(drop_at / bar + 1e-9))
    o = drop_at - k * bar
    if o < 1e-6:
        o = 0.0
    return {"bpm": fitted, "bar": bar, "pre": k, "partial": o, "post": (m + 1) // 2, "half": bool(m % 2),
            "total": duration, "drop": drop_at}


def sections(plan: dict, family: str | None) -> list[dict]:
    """Bar list: section name, position in the section and chord offset from the drop."""
    lead = 1 if plan["partial"] > 0 else 0
    drop_bar = lead + plan["pre"]
    nb = drop_bar + plan["post"]
    n_build = 0 if drop_bar == 0 else (1 if drop_bar < 4 or family == "calm-tech" and drop_bar < 6 else 2)
    body = drop_bar - n_build
    n_intro = body if body < 4 else max(2, body // 2)
    out = []
    for i in range(nb):
        j = i - drop_bar
        if i < n_intro:
            sec = "intro"
        elif i < body:
            sec = "groove"
        elif i < drop_bar:
            sec = "build"
        elif i == nb - 1:
            sec = "final"
        elif i == nb - 2 and (plan["post"] >= 3 or plan["half"]):
            sec = "cadence"
        else:
            sec = "drop"
        out.append({"i": i, "sec": sec, "rel": j, "beats": 2 if sec == "cadence" and plan["half"] else 4})
    beat = plan["bar"] / 4
    t = -(plan["bar"] - plan["partial"]) if plan["partial"] > 0 else 0.0
    for b in out:
        b["t0"] = t
        t += b["beats"] * beat
    for b in out:
        same = [x for x in out if x["sec"] == b["sec"]]
        b["pos"], b["n"] = same.index(b), len(same)
    return out


# ---------------------------------------------------------------- harmony

class Harmony:
    def __init__(self, key: str, scale: str, sevenths: bool):
        k = key.strip().upper().replace("♯", "#").replace("♭", "B")
        if k not in PITCH:
            raise ValueError(f"unknown key {key!r} (use C, C#, Db, ... B)")
        label, steps = scale_steps(scale)
        self.pc, self.scale, self.sevenths, self.name = PITCH[k], steps, sevenths, f"{key} {label}"
        self.bass_tonic = 33 + (self.pc - 9) % 12          # A1 (55 Hz) .. G#2 (104 Hz)

    def chord(self, deg, leading: bool = False) -> list[int]:
        """Semitone offsets from the tonic of a scale degree, or of a chord written note by note. leading=True raises the 3rd of a minor-key V
        (harmonic minor), so the cadence pulls to the tonic."""
        if isinstance(deg, list):
            return deg
        n, size = 4 if self.sevenths else 3, len(self.scale)
        out = [self.scale[(deg + 2 * i) % size] + 12 * ((deg + 2 * i) // size) for i in range(n)]
        if leading and (out[1] - out[0]) % 12 == 3:
            out[1] += 1
        return out

    def voiced(self, chord: list[int], lo: int) -> list[int]:
        """MIDI notes, each pitch class in [lo, lo+12): a closed voicing that moves little between
        chords. A semitone cluster (maj7 + root) is opened by moving the upper note an octave up."""
        v = sorted(lo + (self.pc + c - lo) % 12 for c in chord)
        for i in range(1, len(v)):
            if v[i] - v[i - 1] == 1:
                v[i] += 12
        return sorted(v)

    def bass(self, chord: list[int]) -> int:
        m = self.bass_tonic + chord[0] % 12
        return m - 12 if m > self.bass_tonic + 7 else m

    def cadence(self) -> list[list[int]]:
        minor = 3 in self.scale and 4 not in self.scale
        if len(self.scale) == 7:
            return [self.chord(5 if minor else 3), self.chord(4, leading=True)]
        # with another number of notes the degrees move: the ones that sound nearest to VI (or IV) and to V
        near = lambda semitone: min(range(len(self.scale)), key=lambda i: abs(self.scale[i] - semitone))
        return [self.chord(near(8 if minor else 5)), self.chord(near(7), leading=True)]


def hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


# ---------------------------------------------------------------- sound sources

def voice_dip(f: np.ndarray, depth_db: float) -> np.ndarray:
    """Gain bell centred on 2 kHz, about +-1 octave wide: leaves room for speech (1-4 kHz)."""
    return 10 ** (depth_db * np.exp(-0.5 * (np.log2(np.maximum(f, 1) / 2000) / 0.8) ** 2) / 20)


@lru_cache(maxsize=4096)
def wavetable(kind: str, f0: float, cutoff: int, dip: float = -5.0) -> np.ndarray:
    """One cycle of a band-limited waveform with a 12 dB/oct low-pass at `cutoff` and the voice dip."""
    kmax = max(1, min(TABLE // 2 - 1, int(16000 / f0)))
    k = np.arange(1, kmax + 1, dtype=float)
    f = k * f0
    if kind == "saw":
        a = 1 / k
    elif kind == "square":
        a = (k % 2) / k
    elif kind == "tri":
        a = (k % 2) / k ** 2 * np.where(((k - 1) // 2) % 2 == 0, 1, -1)
    elif kind == "sine":
        a = (k == 1).astype(float)
    elif kind == "bell":          # sine + soft 3rd harmonic
        a = (k == 1) + 0.18 * (k == 3) + 0.05 * (k == 5)
    else:
        raise ValueError(kind)
    a = a / np.sqrt(1 + (f / cutoff) ** 4) * voice_dip(f, dip)
    keep = np.abs(a) > np.abs(a).max() * 1e-4
    ph = 2 * np.pi * np.arange(TABLE) / TABLE
    w = np.sin(np.outer(ph, k[keep])) @ a[keep]
    return w / (np.abs(w).max() + 1e-12)


def lookup(table: np.ndarray, f: float, n: int, phase: float = 0.0) -> np.ndarray:
    ph = ((phase + f * np.arange(n) / SR) % 1.0) * TABLE
    i = ph.astype(np.int64)
    fr = ph - i
    return table[i] * (1 - fr) + table[(i + 1) % TABLE] * fr


def tone(kind: str, f: float, n: int, cut: int, cut2: int | None = None, bright=None, phase: float = 0.0) -> np.ndarray:
    x = lookup(wavetable(kind, round(f, 3), int(cut)), f, n, phase)
    if cut2 is not None and bright is not None:
        xb = lookup(wavetable(kind, round(f, 3), int(cut2)), f, n, phase)
        x = x + (xb - x) * bright
    return x


def ramp_in(e: np.ndarray, sec: float) -> np.ndarray:
    na = min(len(e), max(1, int(sec * SR)))
    e[:na] *= np.linspace(0, 1, na, endpoint=False)
    return e


def env_exp(n: int, tau: float, attack: float = 0.002) -> np.ndarray:
    return ramp_in(np.exp(-np.arange(n) / SR / tau), attack)


def adsr(n: int, hold: float, a: float, d: float, s: float, r: float) -> np.ndarray:
    t = np.arange(n) / SR
    e = np.where(t < a, t / max(a, 1e-4), s + (1 - s) * np.exp(-(t - a) / max(d, 1e-4)))
    at_hold = float(np.interp(hold, t, e)) if hold < t[-1] else float(e[-1])
    rel = t >= hold
    e[rel] = at_hold * np.exp(-(t[rel] - hold) / max(r / 5, 1e-3))
    tail = min(n, int(0.005 * SR))
    e[-tail:] *= np.linspace(1, 0, tail)
    return e


def shaped_noise(rng, n: int, lo: float, hi: float) -> np.ndarray:
    """White noise through smooth high-pass `lo` / low-pass `hi` magnitude curves (zero phase)."""
    X = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / SR)
    m = 1 / np.sqrt(1 + (lo / np.maximum(f, 1)) ** 4) / np.sqrt(1 + (f / hi) ** 4)
    x = np.fft.irfft(X * m, n)
    return x / (np.abs(x).max() + 1e-12)


class Drums:
    """One-shots rendered once per track from the seeded generator (a few variants each)."""

    def __init__(self, rng, k: dict, bar: float):
        self.rng = rng
        n = int(0.7 * SR); t = np.arange(n) / SR
        f = k["f1"] + (k["f0"] - k["f1"]) * np.exp(-t / 0.03)
        body = np.sin(2 * np.pi * np.cumsum(f) / SR) * env_exp(n, k["decay"], 0.0015)
        click = shaped_noise(rng, n, 2500, 9000) * env_exp(n, 0.004, 0.0003) * k["click"]
        kick = np.tanh(k["drive"] * (body + click)) / np.tanh(k["drive"])
        self.kick = kick * k["gain"]
        self.hat_c = [shaped_noise(rng, int(0.09 * SR), 5500, 16000) * env_exp(int(0.09 * SR), 0.022, 0.0005) for _ in range(3)]
        self.hat_o = [shaped_noise(rng, int(0.5 * SR), 5000, 15000) * env_exp(int(0.5 * SR), 0.15, 0.001) for _ in range(2)]
        self.shaker = [shaped_noise(rng, int(0.12 * SR), 4500, 12000) * adsr(int(0.12 * SR), 0.02, 0.012, 0.03, 0.0, 0.08) for _ in range(3)]
        ns = int(0.4 * SR); ts = np.arange(ns) / SR
        sn_body = (0.6 * np.sin(2 * np.pi * 190 * ts) * env_exp(ns, 0.05) + 0.3 * np.sin(2 * np.pi * 320 * ts) * env_exp(ns, 0.03))
        self.snare = [sn_body + (0.75 * shaped_noise(rng, ns, 4000, 11000) + 0.25 * shaped_noise(rng, ns, 700, 4000)) * env_exp(ns, 0.1, 0.001)
                      for _ in range(2)]
        self.clap = [self._clap() for _ in range(2)]
        self.snap = [0.5 * np.sin(2 * np.pi * 480 * ts) * env_exp(ns, 0.012) + shaped_noise(rng, ns, 3500, 10000) * env_exp(ns, 0.025, 0.0005)
                     for _ in range(2)]
        nc = int(2.6 * SR)
        self.crash = np.vstack([shaped_noise(rng, nc, 3500, 15000) + 0.3 * shaped_noise(rng, nc, 900, 3000) for _ in range(2)])
        self.crash_tau = 0.9
        self.bar = bar

    def _clap(self) -> np.ndarray:
        n = int(0.4 * SR); t = np.arange(n) / SR
        e = np.zeros(n)
        for d in (0.0, 0.009, 0.018, 0.026):
            e += np.where(t >= d, np.exp(-(t - d) / 0.005), 0)
        e += np.where(t >= 0.026, 0.6 * np.exp(-(t - 0.026) / 0.09), 0)
        x = (0.55 * shaped_noise(self.rng, n, 900, 4500) + 0.45 * shaped_noise(self.rng, n, 4500, 11000)) * e
        return x / (np.abs(x).max() + 1e-12)

    def crash_hit(self, tau: float | None = None) -> np.ndarray:
        n = self.crash.shape[1]
        return self.crash * env_exp(n, tau or self.crash_tau, 0.001)

    def crash_reversed(self, beat: float) -> np.ndarray:
        """The crash backwards, growing for one beat of `beat` seconds, or for all of it: below 24 BPM the beat is longer."""
        n = min(int(beat * SR), self.crash.shape[1])
        return self.crash_hit(0.6)[:, :n][:, ::-1] * np.linspace(0, 1, n) ** 2

    def pick(self, name: str) -> np.ndarray:
        v = getattr(self, name)
        return v[int(self.rng.integers(len(v)))]


def riser(rng, n: int, lo: float, hi: float) -> np.ndarray:
    """Noise band sweeping up from lo to hi (log), getting louder; stereo (2, n). STFT overlap-add."""
    B, hop = 2048, 1024
    win = np.sqrt(np.hanning(B + 1)[:B])
    out = np.zeros((2, n + B))
    f = np.fft.rfftfreq(B, 1 / SR)
    for ch in range(2):
        x = rng.standard_normal(n + B)
        for s in range(0, n, hop):
            p = s / max(1, n)
            c = lo * (hi / lo) ** p
            mask = np.exp(-0.5 * (np.log2(np.maximum(f, 1) / c) / 0.7) ** 2)
            seg = np.fft.irfft(np.fft.rfft(x[s:s + B] * win) * mask, B) * win
            out[ch, s:s + B] += seg * (0.15 + 0.85 * p ** 2)
    out = out[:, :n]
    return out / (np.abs(out).max() + 1e-12)


def reverb(x: np.ndarray, rt60: float, rng) -> np.ndarray:
    """FFT convolution with a decaying noise impulse per channel (250 Hz - 6 kHz, 20 ms pre-delay)."""
    n_ir = int(rt60 * SR)
    t = np.arange(n_ir) / SR
    pre = int(0.02 * SR)
    out = np.zeros_like(x)
    L = x.shape[1] + n_ir + pre
    nfft = 1 << int(np.ceil(np.log2(L)))
    for ch in range(2):
        ir = shaped_noise(rng, n_ir, 250, 6000) * np.exp(-6.9 * t / rt60)
        ir = np.concatenate([np.zeros(pre), ir / np.sqrt((ir ** 2).sum())])
        y = np.fft.irfft(np.fft.rfft(x[ch], nfft) * np.fft.rfft(ir, nfft), nfft)
        out[ch] = y[:x.shape[1]]
    return out


def duck_env(n: int, hits: list[int], depth: float, rel: float) -> np.ndarray:
    """Sidechain gain: dips by `depth` within 3 ms of each kick and recovers over `rel` seconds."""
    if not hits:
        return np.ones(n)
    last = np.full(n, -10 ** 9, dtype=np.int64)
    h = np.array(sorted(i for i in hits if 0 <= i < n), dtype=np.int64)
    last[h] = h
    last = np.maximum.accumulate(last)
    since = (np.arange(n) - last) / SR
    shape = np.clip(1 - since / rel, 0, 1) ** 2 * np.clip(since / 0.003, 0, 1)
    return 1 - depth * shape


def master_eq(x: np.ndarray) -> np.ndarray:
    """Zero-phase master curve: 30 Hz high-pass, -3.5 dB voice dip around 2 kHz, +1 dB air."""
    n = x.shape[1]
    f = np.fft.rfftfreq(n, 1 / SR)
    g = 1 / np.sqrt(1 + (30 / np.maximum(f, 1)) ** 4) * voice_dip(f, -3.5) * 10 ** (1.0 / 20 / np.sqrt(1 + (9000 / np.maximum(f, 1)) ** 4))
    return np.fft.irfft(np.fft.rfft(x, axis=1) * g, n, axis=1)


def true_peak(x: np.ndarray, factor: int = 4) -> float:
    """Inter-sample peak estimate: FFT upsampling by `factor` (channels in rows)."""
    n = x.shape[1]
    X = np.fft.rfft(x, axis=1)
    up = np.fft.irfft(X, n * factor, axis=1) * factor
    return float(np.abs(up).max())


def limiter(x: np.ndarray, ceil: float = PEAK_CEIL, look: float = 0.004, release: float = 0.12) -> np.ndarray:
    """Look-ahead peak limiter on 64-sample blocks (gain linked across channels), then a hard
    guarantee that no sample exceeds `ceil`."""
    B = 64
    n = x.shape[1]
    nb = -(-n // B)
    peak = np.pad(np.abs(x).max(0), (0, nb * B - n)).reshape(nb, B).max(1)
    need = np.minimum(1.0, ceil / np.maximum(peak, 1e-9))
    la = max(1, int(look * SR / B))
    ahead = np.array([need[i:i + la + 1].min() for i in range(nb)])
    coef = 1 - np.exp(-B / (release * SR))
    g = np.empty(nb); cur = 1.0
    for i in range(nb):
        cur = ahead[i] if ahead[i] < cur else cur + (ahead[i] - cur) * coef
        g[i] = cur
    gs = np.interp(np.arange(n), np.arange(nb) * B + B / 2, g)
    y = x * gs
    over = np.abs(y).max()
    return y * (ceil / over) if over > ceil else y


# ---------------------------------------------------------------- arrangement

class Track:
    def __init__(self, n: int):
        self.n = n
        self.bus = {k: np.zeros((2, n)) for k in ("drums", "bass", "music", "send", "fx")}
        self.kicks: list[int] = []

    def add(self, bus: str, x: np.ndarray, t: float, pan: float = 0.0, gain: float = 1.0) -> None:
        x = np.asarray(x, float)
        if x.ndim == 1:
            th = (np.clip(pan, -1, 1) + 1) * np.pi / 4
            x = np.vstack([x * np.cos(th), x * np.sin(th)]) * np.sqrt(2)
        i = int(round(t * SR))
        if i < 0:
            x = x[:, -i:]; i = 0
        j = min(self.n, i + x.shape[1])
        if j > i:
            self.bus[bus][:, i:j] += gain * x[:, :j - i]


def render(mood: str, *, bpm: float | None = None, key: str | None = None, scale=None, chords=None,
           seed: int = 1, duration: float | None = None, bars: int | None = None, drop_at: float = 5.0,
           hits: list[float] | None = None) -> tuple[np.ndarray, dict]:
    """-> (float32 array (n, 2) in [-1, 1], info dict with bpm, dropAt, outroAt, finalAt, duration...).
    `hits` (--hit-at): acentos extras nesses segundos (bumbo, prato, palma e impacto), sem consumir o
    gerador aleatório; sem eles a saída é idêntica à de antes e `info` não ganha a chave `hits`."""
    if mood not in MOODS:
        raise ValueError(f"unknown mood {mood!r} ({', '.join(MOODS)})")
    M = MOODS[mood]
    if duration is None and bars is None:
        duration = 30.0
    if bpm is not None and not (_number(bpm) and bpm > 0):
        raise ValueError(f"bpm: acima de 0, até {BPM_MAX}; veio {bpm!r}")
    asked = chords is not None                      # `chords` is the bar's own list further down
    prog = chord_list(chords, "chords") if asked else M["prog"]
    plan = fit_plan(float(bpm or M["bpm"]), duration=duration, bars=bars, drop_at=float(drop_at))
    if plan["bpm"] > BPM_MAX:
        raise ValueError(f"bpm: a faixa ficaria com {plan['bpm']:g} BPM; o app lê até {BPM_MAX}")
    hits = sorted(float(h) for h in (hits or ()))
    bad = [h for h in hits if not 0 <= h < plan["total"]]
    if bad:
        raise ValueError(f"--hit-at outside the track (0 to {plan['total']:g} s): {', '.join(f'{h:g}' for h in bad)}")
    H = Harmony(key or M["key"], scale or M["scale"], M["sevenths"])
    rng = np.random.default_rng(seed)
    bar, beat = plan["bar"], plan["bar"] / 4
    cut = (bar - plan["partial"]) if plan["partial"] > 0 else 0.0
    family = FAMILY.get(mood)
    secs = sections(plan, family)
    total_n = int(round(plan["total"] * SR))
    T = Track(total_n + int(TAIL * SR))
    D = Drums(rng, M["kick"], bar)

    def jit(v, amt=0.06):
        return v * (1 + amt * (rng.random() * 2 - 1))

    def kick(t, v=1.0):
        T.add("drums", D.kick, t, gain=v); T.kicks.append(int(round(t * SR)))

    def backbeat(t, v):
        name = {"clap": "clap", "snap": "snap", "clapsnare": "clap"}[M["snare"]]
        T.add("drums", D.pick(name), t, gain=jit(v)); T.add("send", D.pick(name), t, gain=v * 0.25)
        if M["snare"] == "clapsnare":
            T.add("drums", D.pick("snare"), t, gain=jit(v * 0.6))

    def chord_for(b):
        if b["sec"] == "final":
            return [(H.chord(M.get("final", 0)), 0, 4)]
        if b["sec"] == "cadence":
            cs = [H.chord(c) for c in M["cadence"]] if "cadence" in M else H.cadence()
            h = b["beats"] / len(cs)
            return [(c, i * h, h) for i, c in enumerate(cs)]
        return [(H.chord(prog[b["rel"] % len(prog)]), 0, 4)]

    def chord_at(chords, pos):
        return [c for c, sb, _ in chords if sb <= pos + 1e-9][-1]

    pad, pl, bs, st = M["pad"], M["pluck"], M["bass"], M["stabs"]
    for b in secs:
        t0, nbt = b["t0"], b["beats"]
        sec = b["sec"]
        chords = chord_for(b)
        last_build = sec == "build" and b["pos"] == b["n"] - 1
        gap = M["gap"] if last_build else 0.0
        in_drop = sec in ("drop", "cadence")
        bright_drop = sec in ("drop", "cadence", "final")

        # ---- pads (sustained chord, filter opens through the build)
        for ch, sb, nbeats in chords:
            if sec == "final":
                continue
            dur = nbeats * beat - (gap * beat if last_build else 0)
            n = int((dur + pad["release"]) * SR)
            if sec == "build":
                p0 = b["pos"] / b["n"]; p1 = (b["pos"] + 1) / b["n"]
                bright = np.clip(np.linspace(p0, p0 + (p1 - p0) * (dur + pad["release"]) / dur, n), 0, 1)
                bright *= 0.5 if family == "calm-tech" else 1.0
            else:
                bright = np.full(n, 1.0 if bright_drop else 0.0)
            env = adsr(n, dur, pad["attack"], 0.6, 0.8, pad["release"])
            g = pad["gain"] * (0.8 if sec == "intro" else 1.0)
            for m in H.voiced(ch, 53):
                for cents, pan in ((-9, -0.75), (0, 0), (9, 0.75)):
                    f = hz(m + cents / 100)
                    x = tone(pad["kind"], f, n, pad["cut"][0], pad["cut"][1], bright, rng.random()) * env
                    T.add("music", x, t0 + sb * beat, pan, g / 3)
                    T.add("send", x, t0 + sb * beat, pan, g / 3 * 0.35)

        # ---- arpeggio plucks
        if pl and sec in ("intro", "groove", "build", "drop", "cadence"):
            step = pl["step"] if sec != "intro" or family == "calm-tech" else 0.5
            gain = pl["gain"] * (0.55 if sec == "intro" else 0.8 if sec in ("groove", "build") else 1.0)
            nsteps = int(round(nbt / step))
            for s in range(nsteps):
                pos = s * step
                if last_build and pos >= 4 - gap - 1e-9:
                    break
                ch = chord_at(chords, pos)
                tones = H.voiced(ch, 60) + [H.voiced(ch, 60)[0] + 12]
                m = tones[pl["pattern"][s % len(pl["pattern"])] % len(tones)]
                if in_drop and b["rel"] % 8 >= 4 and family == "tech-pulse" and s % 4 == 3:
                    m += 12                                      # second phrase: octave flicks
                n = int((pl["decay"] * 5) * SR)
                tt = np.arange(n) / SR
                x = tone(pl["kind"], hz(m), n, pl["cut"][0], pl["cut"][1] if bright_drop else pl["cut"][0] + 600,
                         np.exp(-tt / 0.05)) * env_exp(n, pl["decay"], 0.002)
                v = jit(gain * (1.0 if s % 2 == 0 else 0.8))
                t = t0 + pos * beat
                T.add("music", x, t, -0.25, v)
                T.add("send", x, t, 0, v * 0.4)
                if pl.get("echo"):
                    d = pl["echo"] * beat
                    T.add("music", x, t + d, 0.8, v * 0.32)
                    T.add("music", x, t + 2 * d, -0.8, v * 0.14)

        # ---- chord stabs (punchy)
        if st and sec in ("intro", "groove", "build", "drop", "cadence"):
            for k8 in range(2 * nbt):
                pos = k8 * 0.5
                if k8 % 2 == 0 or (last_build and pos >= 4 - gap - 1e-9):
                    continue
                ch = chord_at(chords, pos)
                n = int(0.5 * SR)
                if sec == "build":
                    bright = np.full(n, (b["pos"] + pos / 4) / b["n"])
                else:
                    bright = np.full(n, 1.0 if in_drop else 0.0)
                env = env_exp(n, st["decay"], 0.003)
                g = st["gain"] * (0.85 if sec == "intro" else 1.0)
                for m in H.voiced(ch, 60):
                    for cents, pan in ((-12, -0.6), (12, 0.6)):
                        x = tone(st["kind"], hz(m + cents / 100), n, st["cut"][0], st["cut"][1], bright, rng.random()) * env
                        T.add("music", x, t0 + pos * beat, pan, jit(g / 2))
                        T.add("send", x, t0 + pos * beat, pan, g / 2 * 0.3)

        # ---- bass
        bass_on = sec in ("groove", "drop", "cadence") or (sec == "intro" and family == "calm-tech" and b["pos"] > 0)
        if bass_on:
            if bs["pattern"] == "half":
                notes = [(0, nbt / 2), (nbt / 2, nbt / 2)]
            else:
                notes = [(k + 0.5, 0.42) for k in range(nbt)]
            for k, (pos, ln) in enumerate(notes):
                if last_build and pos >= 4 - gap - 1e-9:
                    continue
                ch = chord_at(chords, pos)
                m = H.bass(ch)
                if bs["pattern"] == "octave8" and k % 2 == 1:
                    m += 12
                if bs["pattern"] == "offbeat8" and k == nbt - 1 and in_drop:
                    m += 12
                dur = ln * beat
                n = int((dur + 0.08) * SR)
                tt = np.arange(n) / SR
                env = adsr(n, dur, 0.004 if bs["pattern"] != "half" else 0.03, 0.25, 0.7, 0.08)
                x = tone(bs["kind"], hz(m), n, bs["cut"], bs["cut"] * 3, np.exp(-tt / 0.07)) * env
                x += 0.6 * lookup(wavetable("sine", round(hz(m), 3), 2000), hz(m), n) * env   # sub
                g = bs["gain"] * (0.7 if sec in ("intro", "groove") else 1.0)
                T.add("bass", x, t0 + pos * beat, 0, g)

        # ---- drums
        if sec == "intro":
            if family in ("tech-pulse", "punchy") and b["pos"] > 0:
                kick(t0, 0.55)
            if family == "punchy":
                for bb in (1, 3):
                    backbeat(t0 + bb * beat, 0.45)
            hats = family != "calm-tech" or b["pos"] > 0
            for k8 in range(8):
                if hats and k8 % 2 == 1:
                    name = "shaker" if M["shaker"] else "hat_c"
                    T.add("drums", D.pick(name), t0 + k8 * 0.5 * beat + rng.normal(0, 0.0015), 0.3, jit(0.55))
        elif sec in ("groove", "build"):
            lim = 4 - gap
            # groove: kick in; build: quarter kicks only in the first of two build bars, then out
            kicks = (([0, 2] if family == "calm-tech" else M["drop_kicks"]) if sec == "groove" else
                     ([0, 1, 2, 3] if (b["n"] > 1 and b["pos"] == 0 and family != "calm-tech") else []))
            for kb in kicks:
                kick(t0 + kb * beat, 0.8 if sec == "groove" else 0.7)
            sub = 0.25 if (sec == "build" and b["pos"] == b["n"] - 1) else 0.5
            for k16 in range(int(round(lim / 0.25))):
                pos = k16 * 0.25
                name = "shaker" if M["shaker"] else "hat_c"
                if abs(pos % 0.5) < 1e-9 or M["hats16"]:
                    T.add("drums", D.pick(name), t0 + pos * beat + rng.normal(0, 0.0015), 0.3,
                          jit(0.8 * (1.0 if abs(pos % 0.5 - 0.25) < 1e-9 or not M["hats16"] else 0.6)))
            if sec == "build":
                # roll: 8ths then 16ths in the last bar, crescendo to the gap
                for k16 in range(int(round(lim / sub))):
                    pos = k16 * sub
                    u = (b["pos"] + pos / 4) / b["n"]
                    v = 0.12 + 0.55 * u ** 1.5
                    name = {"clap": "snare", "snap": "snap", "clapsnare": "clap"}[M["snare"]]
                    T.add("drums", D.pick(name), t0 + pos * beat, rng.uniform(-0.2, 0.2), jit(v * (0.35 if family == "calm-tech" else 1.0)))
            else:
                for bb in M["backbeat"]:
                    backbeat(t0 + bb * beat, 0.45)
        elif in_drop:
            for kb in (k for k in M["drop_kicks"] if k < nbt):
                kick(t0 + kb * beat, 1.0 if kb in (0, 2) else 0.92)
            for bb in (k for k in M["backbeat"] if k < nbt):
                backbeat(t0 + bb * beat, 0.62)
            for k16 in range(4 * nbt):
                pos = k16 * 0.25
                off = abs(pos % 1 - 0.5) < 1e-9
                if M["openhat"] and off:
                    T.add("drums", D.pick("hat_o"), t0 + pos * beat, 0.25, jit(0.9 if family == "punchy" else 0.7))
                    continue
                if M["hats16"]:
                    acc = (1.0, 0.5, 0.75, 0.5)[k16 % 4]
                    T.add("drums", D.pick("hat_c"), t0 + pos * beat + rng.normal(0, 0.0015), -0.3, jit(0.8 * acc))
                elif M["shaker"]:
                    acc = (0.8, 0.45, 1.0, 0.45)[k16 % 4]
                    T.add("drums", D.pick("shaker"), t0 + pos * beat + rng.normal(0, 0.002), 0.35, jit(0.8 * acc))
            phrase_end = b["rel"] % 4 == 3 or sec == "cadence"
            if phrase_end:
                for k16 in range(4):
                    name = "snap" if family == "calm-tech" else "snare"
                    T.add("drums", D.pick(name), t0 + (nbt - 1 + k16 * 0.25) * beat, rng.uniform(-0.3, 0.3), jit(0.25 + 0.1 * k16))
            if b["rel"] % 4 == 0:
                big = b["rel"] == 0
                T.add("drums", D.crash_hit(), t0, 0, 0.5 if big else 0.32)
                if big and M["impact"]:
                    n = int(1.2 * SR); tt = np.arange(n) / SR
                    boom = np.sin(2 * np.pi * np.cumsum(34 + 40 * np.exp(-tt * 12)) / SR) * env_exp(n, 0.35, 0.002)
                    T.add("fx", boom, t0, 0, M["impact"])
            if M["bell"] and b["rel"] % 2 == 0:
                ch = chords[0][0]
                notes = H.voiced(ch, 72)
                for k, m in enumerate((notes[0], notes[min(2, len(notes) - 1)])[:1 if nbt < 4 else 2]):
                    n = int(1.6 * SR)
                    x = lookup(wavetable("bell", round(hz(m), 3), 4000, -4.0), hz(m), n) * env_exp(n, 0.45, 0.003)
                    T.add("music", x, t0 + k * 1.5 * beat, 0.4 * (-1) ** k, 0.2)
                    T.add("send", x, t0 + k * 1.5 * beat, 0, 0.06)
        elif sec == "final":
            tau = bar / 6.5
            kick(t0, 1.0)
            T.add("drums", D.crash_hit(bar / 5.5), t0, 0, 0.3)
            if M["impact"]:
                n = int(bar * SR); tt = np.arange(n) / SR
                boom = np.sin(2 * np.pi * np.cumsum(34 + 40 * np.exp(-tt * 12)) / SR) * env_exp(n, tau, 0.002)
                T.add("fx", boom, t0, 0, M["impact"] * 0.8)
            ch = chords[0][0]
            n = int(bar * SR); tt = np.arange(n) / SR
            env = env_exp(n, tau, 0.004)
            for m in H.voiced(ch, 53):
                for cents, pan in ((-9, -0.7), (9, 0.7)):
                    x = tone(pad["kind"], hz(m + cents / 100), n, pad["cut"][1], None, None, rng.random()) * env
                    T.add("music", x, t0, pan, pad["gain"] * 0.7)
            mb = H.bass(ch)
            xb = (tone(bs["kind"], hz(mb), n, bs["cut"], bs["cut"] * 3, np.exp(-tt / 0.07)) +
                  0.6 * lookup(wavetable("sine", round(hz(mb), 3), 2000), hz(mb), n)) * env
            T.add("bass", xb, t0, 0, bs["gain"])
            for k, m in enumerate(H.voiced(ch, 60) + [H.voiced(ch, 60)[0] + 12]):
                kind = "bell" if M["bell"] else (pl["kind"] if pl else st["kind"])
                x = tone(kind, hz(m), n, 2200) * env_exp(n, tau * 0.8, 0.002)
                T.add("music", x, t0 + k * 0.018, (-0.5, -0.15, 0.15, 0.5, 0.0)[k % 5], 0.09)

        # ---- build fx: riser to the drop and a reversed crash on the last beat
        if sec == "build" and b["pos"] == 0:
            span = b["n"] * bar - (cut if b["i"] == 0 else 0)
            start = t0 + (cut if b["i"] == 0 else 0)
            n = int(span * SR)
            if n > SR // 4:
                lo, hi, g = M["riser"]
                T.add("fx", riser(rng, n, lo, hi), start, gain=g)
        if last_build:
            rev = D.crash_reversed(beat)
            T.add("fx", rev, t0 + 4 * beat - rev.shape[1] / SR, gain=0.22 if family != "calm-tech" else 0.12)

    # ---- acentos do --hit-at (corte do fecho no carrossel): só amostras já prontas, sem o rng, para
    # que a mesma seed sem acentos continue dando a mesma faixa
    for h in hits:
        kick(h, 1.0)
        T.add("drums", D.crash_hit(), h, 0, 0.42)
        accent = D.snap[0] if M["snare"] == "snap" else D.clap[0]
        T.add("drums", accent, h, 0, 0.6)
        T.add("send", accent, h, 0, 0.2)
        if M["impact"]:
            n = int(0.9 * SR); tt = np.arange(n) / SR
            boom = np.sin(2 * np.pi * np.cumsum(34 + 40 * np.exp(-tt * 12)) / SR) * env_exp(n, 0.3, 0.002)
            T.add("fx", boom, h, 0, M["impact"] * 0.6)

    # ---- mix: sidechain, reverb, master EQ, level, limiter
    depth, rel = M["sidechain"]
    duck = duck_env(T.n, T.kicks, depth, rel)
    duck_b = duck_env(T.n, T.kicks, min(0.85, depth + 0.2), rel * 0.8)
    wet = reverb(T.bus["send"], M["rt60"], rng)
    mix = T.bus["drums"] + T.bus["fx"] + T.bus["bass"] * duck_b + (T.bus["music"] + 0.5 * wet) * duck
    mix = mix[:, :total_n]
    mix = master_eq(mix)
    d0 = int(plan["drop"] * SR)
    body = mix[:, d0:] if total_n - d0 > SR else mix
    rms = np.sqrt(np.mean(body ** 2)) + 1e-12
    target = 10 ** ((-13.5 if family == "calm-tech" else -12.5) / 20)
    mix = limiter(mix * (target / rms))
    tp = true_peak(mix)
    if tp > TRUE_PEAK:
        mix *= TRUE_PEAK / tp
    k = int(0.004 * SR)
    mix[:, :k] *= np.linspace(0, 1, k, endpoint=False)            # de-click only, not a fade:
    k = int(0.01 * SR)                                            # the final hit has decayed by now
    mix[:, -k:] *= np.linspace(1, 0, k)
    by_sec = {b["sec"]: b for b in secs}
    info = {"mood": mood, "bpm": round(plan["bpm"], 3), "key": H.name, "seed": int(seed),
            "bars": int(len(secs)), "barSeconds": round(bar, 6), "partialFirstBar": round(plan["partial"], 6),
            "duration": round(total_n / SR, 6), "dropAt": round(plan["drop"], 6),
            "outroAt": round((by_sec.get("cadence") or by_sec["final"])["t0"], 6),
            "finalAt": round(by_sec["final"]["t0"], 6), "shortCadenceBar": plan["half"],
            "sections": [b["sec"] for b in secs], "progression": prog}
    if asked:
        info["chords"] = chord_text(prog)
    unheard = len(prog) - len({b["rel"] % len(prog) for b in secs if b["sec"] not in ("cadence", "final")})
    if unheard > 0:
        info["chordsNotPlayed"] = unheard
    if hits:
        info["hits"] = [round(h, 6) for h in hits]
    return mix.T.astype(np.float32), info


# ---------------------------------------------------------------- files

def wav_bytes(x: np.ndarray, rng) -> bytes:
    """float (n, 2) -> 24-bit PCM little endian, with TPDF dither (seeded)."""
    q = 2 ** 23 - 1
    d = (rng.random(x.shape) - rng.random(x.shape))
    v = np.clip(np.round(x.astype(np.float64) * q + d), -q, q).astype("<i4")
    return v.view(np.uint8).reshape(-1, 4)[:, :3].tobytes()


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    """(n, ch) float in [-1, 1] for 16/24-bit PCM WAV (used by the tests)."""
    import wave
    with wave.open(str(path)) as w:
        sw, ch, sr, raw = w.getsampwidth(), w.getnchannels(), w.getframerate(), w.readframes(w.getnframes())
    if sw == 2:
        a = np.frombuffer(raw, "<i2").astype(np.float64) / 32768
    elif sw == 3:
        b = np.frombuffer(raw, np.uint8).reshape(-1, 3)
        v = (b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8) | (b[:, 2].astype(np.int32) << 16))
        a = np.where(v >= 2 ** 23, v - 2 ** 24, v).astype(np.float64) / 2 ** 23
    else:
        raise ValueError(f"{path}: unsupported sample width {sw}")
    return a.reshape(-1, ch), sr


def default_id(info: dict) -> str:
    key = re.sub(r"[ ,]", "-", info["key"].replace("#", "s").replace(".", "_")).lower()
    if info.get("chords"):
        key += "-acordes-" + re.sub(r"[^0-9-]", "-", info["chords"])[:40].strip("-")
    return f"musicgen-{info['mood']}-{round(info['bpm'])}bpm-{key}-s{info['seed']}-{round(info['duration'])}s"


def approval_text(derived: dict | None, info: dict) -> str:
    """The "Aprovação:" value of a new note. A reajuste inherits the original's approval only when
    the original was approved and the tempo, refitted to the new length, moved at most INHERIT_TEMPO."""
    if not derived:
        return "pendente (ouça a faixa inteira e troque esta linha por quem aprovou e quando, antes de usar numa entrega)"
    tid, moved = derived["id"], info["bpm"] / derived["bpm"] - 1
    if derived.get("approved") is not True:
        return f"pendente ({tid} também não foi aprovada; ouça a faixa inteira antes de usar)"
    if abs(moved) > INHERIT_TEMPO:
        return (f"pendente (reajuste de {tid}: o andamento mudou {100 * moved:+.1f}%, acima de "
                f"{100 * INHERIT_TEMPO:.0f}%; ouça de novo antes de usar)")
    return INHERIT_TEXT.format(id=tid)


def licence_note(info: dict, track_id: str, command: str, derived: dict | None = None) -> str:
    title = f"{MOODS[info['mood']]['title']} {round(info['bpm'])} BPM (seed {info['seed']})"
    lineage = []
    if derived:
        lineage = [f"Derivada de: {derived['id']} (reajuste: mesmos mood, tom e seed; BPM {derived['bpm']} -> "
                   f"{info['bpm']}; duração {derived['duration']:.3f} -> {info['duration']:.3f} s; "
                   f"virada {derived['dropAt']:.3f} -> {info['dropAt']:.3f} s)"]
    return "\n".join([
        f'Faixa: "{title}", de ClipForge musicgen',
        f"Origem: {ORIGIN_TEXT}",
        f"Plataformas: {', '.join(PLATFORMS)}",
        "Licença: sem material de terceiros; síntese local em numpy (sem samples, loops ou modelos treinados com música)",
        "Content ID: sem registro (faixa gerada localmente, nunca enviada a um catálogo)",
        f"Gerador: {GENERATOR}{OWN_MOOD + info['moodFile'] if info.get('moodFile') else ''}",
        *lineage,
        f"Parâmetros: mood={info['mood']}; bpm={info['bpm']}; tom={info['key']}; seed={info['seed']}; "
        f"{'acordes=' + info['chords'] + '; ' if info.get('chords') else ''}"
        f"compassos={info['bars']}; duração={info['duration']:.3f} s",
        f"BPM: {info['bpm']}",
        f"Virada: {info['dropAt']:.3f} s",
        f"Final: {info['outroAt']:.3f} s (cadência; o arquivo termina no fim do compasso, sem fade)",
        *([f"Âncora da virada: {info['dropOn']} (onde a virada cai no vídeo; o music.py apply usa por padrão)"]
          if info.get("dropOn") else []),
        *([f"Cortes na batida: {', '.join(f'{c:.3f}' for c in info['cuts'])} s (BPM escolhido pelo --cuts)"]
          if info.get("cuts") else []),
        *([f"Acentos: {', '.join(f'{h:.3f}' for h in info['hits'])} s (--hit-at)"] if info.get("hits") else []),
        f"Arquivo: {track_id}.wav (48 kHz, estéreo, 24 bits)",
        f"Gerada em: {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
        f"Comando: {command}",
        f"Aprovação: {approval_text(derived, info)}",
        "",
    ])


def publish_new(path: Path, data: bytes) -> None:
    """Write through a hidden temp file and move it into place only if `path` does not exist."""
    tmp = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    tmp.write_bytes(data)
    try:
        if os.name == "nt":
            os.rename(tmp, path)            # refuses an existing target
        else:
            os.link(tmp, path); tmp.unlink()
    except FileExistsError:
        tmp.unlink()
        raise


def save(x: np.ndarray, info: dict, wav: Path, command: str, derived: dict | None = None) -> Path:
    note = wav.with_name(f"{wav.stem} - licença.txt")
    for p in (wav, note):
        if p.exists():
            raise FileExistsError(p)
    import io
    import wave
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(2); w.setsampwidth(3); w.setframerate(SR)
        w.writeframes(wav_bytes(x, np.random.default_rng(info["seed"] + 1_000_003)))
    publish_new(wav, buf.getvalue())
    try:
        publish_new(note, licence_note(info, wav.stem, command, derived).encode("utf-8"))
    except BaseException:
        wav.unlink()
        raise
    return note


def save_new(x: np.ndarray, info: dict, wav: Path, command: str, derived: dict | None) -> tuple[Path, Path]:
    """save() under wav's stem, or <stem>-2, <stem>-3, ... when that WAV or its note already exists
    (reajuste: the id is suffixed instead of refused; nothing is ever overwritten)."""
    for i in range(1, 100):
        cand = wav if i == 1 else wav.with_name(f"{wav.stem}-{i}{wav.suffix}")
        try:
            return cand, save(x, info, cand, command, derived)
        except FileExistsError:
            continue
    raise FileExistsError(f"{wav.stem}-2 .. -99 all exist")


# ---------------------------------------------------------------- reajuste

INHERIT_TEXT = "herdada de {id}, mesmos parâmetros, só a duração mudou"
INHERIT_TEMPO = 0.03            # the refitted tempo may move this much and the approval still holds


def tempo_keeping_drops(bpm: float, duration: float, near: float) -> list[float]:
    """Up to two drop times closest to `near` that leave whole bars to the end at exactly `bpm`
    (what fit_plan needs to keep the tempo), inside the track."""
    bar = 240.0 / bpm
    drops = [duration - k * bar for k in range(1, int(duration / bar) + 1)]
    return sorted(sorted((d for d in drops if 0 <= d < duration), key=lambda d: abs(d - near))[:2])


def note_params(text: str) -> dict:
    """mood, bpm, key, scale, seed, duration of a musicgen licence note (its "Parâmetros:" line)."""
    m = re.search(r"^\s*Par[âa]metros\s*:\s*(.+)$", text, re.M | re.I)
    if not m:
        raise ValueError("the licence note has no 'Parâmetros:' line (not a musicgen track)")
    kv = {k.strip(): v.strip() for k, v in (x.split("=", 1) for x in m.group(1).split(";") if "=" in x)}
    try:
        key, scale = kv["tom"].rsplit(" ", 1)
        out = {"mood": kv["mood"], "bpm": float(kv["bpm"]), "key": key, "scale": scale, "seed": int(kv["seed"]),
               "duration": float(kv["duração"].split()[0]), **({"chords": kv["acordes"]} if "acordes" in kv else {})}
    except (KeyError, ValueError) as e:
        raise ValueError(f"unreadable 'Parâmetros:' line: {m.group(1)!r}") from e
    if out["mood"] not in MOODS and OWN_MOOD in text:
        raise ValueError(f"the track uses its own mood {out['mood']!r}: pass the same --mood-file (its JSON is in the "
                         "note's 'Gerador:' line)")
    try:
        scale_steps(out["scale"])
        known = out["mood"] in MOODS
    except ValueError:
        known = False
    if not known:
        raise ValueError(f"unknown mood/scale in 'Parâmetros:': {m.group(1)!r}")
    return out


def source_track(spec: str, folder: Path) -> dict:
    """--from-track: a catalog id in `folder` or a WAV path -> {id, path, approved, mood, bpm, key,
    scale, seed, duration, dropAt}. Only musicgen tracks (origin generated, with a note) qualify."""
    import track_catalog
    p = Path(spec)
    entry = None
    if p.suffix.lower() == ".wav" or "/" in spec or "\\" in spec:
        p = p.resolve()
        cpath = p.parent / track_catalog.CATALOG_NAME
        if cpath.exists():
            entry = next((t for t in track_catalog.load_catalog(cpath)["tracks"] if t["file"] == p.name), None)
    else:
        cpath = folder / track_catalog.CATALOG_NAME
        if cpath.exists():
            entry = next((t for t in track_catalog.load_catalog(cpath)["tracks"] if t["id"] == spec), None)
        if entry is None:
            raise ValueError(f"track '{spec}' is not in {cpath}")
        p = folder / entry["file"]
    if not p.is_file():
        raise ValueError(f"track file not found: {p}")
    note = p.parent / entry["licenseNote"] if entry and entry.get("licenseNote") else track_catalog.find_note(p)
    if note is None or not note.is_file():
        raise ValueError(f"{p.name} has no licence note")
    text = note.read_text(encoding="utf-8", errors="replace")
    meta = track_catalog.parse_note(text)
    if meta["origin"] != "generated":
        raise ValueError(f"{p.name} was not generated by musicgen: only generated tracks can be readjusted")
    approved = entry.get("approved") if entry and entry.get("approved") is not None else meta["approved"]
    own = re.search(re.escape(OWN_MOOD) + r"(\{.*\})\s*$", text, re.M)
    return {"id": entry["id"] if entry else p.stem, "path": p, "approved": approved is True,
            "moodFile": own.group(1) if own else None, **note_params(text), "dropAt": meta["dropAt"],
            "dropOn": (entry.get("dropOn") if entry else None) or meta.get("dropOn")}


def edit_fit(edit: str, work: str, drop_on: str | None, inherited: str | None = None) -> tuple[float, float, str]:
    """(duration, drop time, anchor) of a built edit: the track then covers the video exactly.
    Anchor: --drop-on > the edit's music.dropOn > `inherited` (the original's, --from-track) > the
    last take, the same order as music.py apply. An inherited anchor that is not in this edit is an
    error (ValueError): it belongs to another cut."""
    import ad_timing
    import adlib
    ed = adlib.load_edit(edit)
    ad_timing.load_timing(ed, Path(work).resolve())
    spec = drop_on or (ed.data.get("music") or {}).get("dropOn") or inherited or ed.takes[-1].id
    try:
        at = adlib.resolve(ed, spec)
    except (KeyError, IndexError, ValueError) as e:
        if spec != inherited or drop_on or (ed.data.get("music") or {}).get("dropOn"):
            raise
        raise ValueError(f"the original's drop anchor {spec!r} does not resolve in this edit ({e}); pass --drop-on") from None
    return float(ed.total), float(at), spec


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mood", choices=sorted(MOODS), help="required unless --mood-file or --from-track")
    ap.add_argument("--mood-file", metavar="JSON",
                    help="clima próprio: name, base (o clima de fábrica dos campos que faltam), family (opcional: o "
                         "arranjo de um clima de fábrica), cutRange e os campos que mudam, com os nomes de MOODS")
    ap.add_argument("--from-track", help="reajuste: id (in --dir) or WAV of an earlier musicgen track; mood, BPM, "
                                         "key, scale and seed come from its note, only duration and drop are new")
    ap.add_argument("--bpm", type=float, help="target tempo (default per mood; nudged with --duration)")
    ap.add_argument("--key", help="tonic, e.g. A, C#, Eb (default per mood)")
    ap.add_argument("--scale", help=f"{', '.join(sorted(SCALES))}, or your own: semitones from the tonic, like 0,2,3,7,8 (default per mood)")
    ap.add_argument("--chords", help="one chord per bar, as many as you like: scale degrees from 0 (the tonic), or notes in "
                                     "semitones from the tonic joined by +, like 0,3,0+5+8,1 (default per mood)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--duration", type=float, help="seconds (default 30); the end falls on a bar line")
    g.add_argument("--bars", type=int, help="length in bars at the exact --bpm")
    ap.add_argument("--drop-at", type=float, help="second of the drop (default 5)")
    ap.add_argument("--seed", type=int, help="default 1")
    ap.add_argument("--edit", help="edit.json: duration = video total, drop on --drop-on (needs --work)")
    ap.add_argument("--work", help="build folder with timing.js (with --edit)")
    ap.add_argument("--drop-on", help="anchor of the drop in the video, written to the note for music.py apply; with "
                                      "--edit the drop is fitted to it (default music.dropOn, else the original's "
                                      "anchor with --from-track, else the last take)")
    out = ap.add_mutually_exclusive_group(required=True)
    out.add_argument("--out", help="WAV path (the licence note is written beside it)")
    out.add_argument("--register", action="store_true", help="write into the track folder and add it to catalogo.json")
    ap.add_argument("--dir", help="track folder for --register (default Clips/_trilhas)")
    ap.add_argument("--id", help="track id / file stem for --register (default musicgen-<mood>-<bpm>bpm-<key>-s<seed>-<dur>s)")
    ap.add_argument("--json", action="store_true", help="print a JSON summary line")
    ap.add_argument("--hit-at", type=float, action="append", metavar="S",
                    help="acento extra (bumbo, prato, palma e impacto) neste segundo, além da virada; repetível "
                         "(ex.: o corte do fecho de um carrossel)")
    ap.add_argument("--cuts", metavar="S,S,...",
                    help="cortes secos que precisam cair na batida: escolhe o BPM na faixa do mood (CUT_RANGE) e "
                         "imprime a escolha; precisa de --duration; sem --drop-at, a virada é o primeiro corte")
    args = ap.parse_args()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    duration, drop_at = args.duration, args.drop_at
    derived = own_mood = None
    if args.mood_file:
        if args.mood:
            ap.error("--mood-file already names the mood: drop --mood")
        try:
            name, own_mood = load_mood_file(Path(args.mood_file))
        except (OSError, ValueError) as e:
            print(f"error: {args.mood_file}: {e}", file=sys.stderr)
            return 2
        if not args.from_track:
            args.mood = name
    if args.from_track:
        given = [f"--{n}" for n in ("mood", "bpm", "key", "scale", "chords", "seed") if getattr(args, n) is not None]
        if given:
            ap.error(f"--from-track takes the parameters from the original's note: drop {', '.join(given)}")
        if args.bars or (duration is None and not args.edit):
            ap.error("--from-track needs the new length: --duration S or --edit/--work")
        import track_catalog
        try:
            derived = source_track(args.from_track, Path(args.dir).resolve() if args.dir else track_catalog.DEFAULT_DIR)
        except ValueError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
        # a changed mood is another sound: the readjusted track would inherit an approval that is not its own
        if derived["moodFile"] != own_mood:
            print(f"error: --mood-file is not the mood of {derived['id']}; the note's 'Gerador:' line has the JSON it was made with"
                  if derived["moodFile"] else f"error: {derived['id']} uses a factory mood: drop --mood-file", file=sys.stderr)
            return 2
        args.mood, args.bpm, args.key, args.scale, args.seed = (derived[k] for k in ("mood", "bpm", "key", "scale", "seed"))
        args.chords = derived.get("chords")
        if drop_at is None and not args.edit:
            drop_at = derived["dropAt"]
        print(f"reajuste de {derived['id']}: {derived['mood']}, {derived['bpm']} BPM, {derived['key']} {derived['scale']}, "
              f"seed {derived['seed']}; {'aprovada' if derived['approved'] else 'ainda sem aprovação'}", file=sys.stderr)
    elif args.mood is None:
        ap.error("--mood is required (or --mood-file, --from-track)")
    if args.seed is None:
        args.seed = 1
    # the anchor of the drop goes into the note ("Âncora da virada:"), for music.py apply
    anchor = args.drop_on or (derived or {}).get("dropOn")
    if args.edit:
        if not args.work:
            ap.error("--edit needs --work")
        if args.bars or duration is not None or drop_at is not None:
            ap.error("--edit sets duration and drop: do not pass --duration/--bars/--drop-at")
        try:
            duration, drop_at, anchor = edit_fit(args.edit, args.work, args.drop_on, (derived or {}).get("dropOn"))
        except ValueError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
        print(f"edit: {duration:.3f} s, drop on {anchor} at {drop_at:.3f} s", file=sys.stderr)
    if derived and (args.cuts is not None or args.hit_at):
        ap.error("--from-track keeps the original's sound: drop --cuts/--hit-at")
    cuts = None
    if args.cuts is not None:
        if args.edit or args.bars:
            ap.error("--cuts picks the tempo from --duration: do not pass --edit/--bars")
        if duration is None:
            ap.error("--cuts needs --duration")
        try:
            cuts = sorted(float(c) for c in args.cuts.split(",") if c.strip())
        except ValueError:
            ap.error(f"--cuts {args.cuts!r}: use seconds separated by commas, e.g. 19.5,24")
        if not cuts:
            ap.error("--cuts is empty")
        if drop_at is None:
            drop_at = cuts[0]
        lo, hi = CUT_RANGE[args.mood]
        try:
            chosen, fits = bpm_for_cuts(duration, drop_at, cuts, lo, hi, args.bpm or MOODS[args.mood]["bpm"])
        except ValueError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
        others = [f"{b:g}" for b in fits if b != chosen]
        print(f"--cuts {', '.join(f'{c:g}' for c in cuts)} s: BPM {chosen:g} (compasso {240 / chosen:g} s, virada "
              f"{drop_at:g} s, fim {duration:g} s; faixa {lo:g}-{hi:g} do {args.mood}"
              f"{'; também servem ' + ', '.join(others) if others else ''})", file=sys.stderr)
        args.bpm = chosen
    try:
        x, info = render(args.mood, bpm=args.bpm, key=args.key, scale=args.scale, chords=args.chords, seed=args.seed,
                         duration=duration, bars=args.bars, drop_at=5.0 if drop_at is None else drop_at,
                         hits=args.hit_at)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if own_mood:
        info["moodFile"] = own_mood
    if cuts:
        info["cuts"] = [round(c, 6) for c in cuts]
    if not BPM_HEARD[0] <= info["bpm"] <= BPM_HEARD[1]:
        print(f"aviso: {info['bpm']:g} BPM fica fora de {BPM_HEARD[0]} a {BPM_HEARD[1]}, a faixa em que os arranjos foram ouvidos; "
              "ouça com atenção", file=sys.stderr)
    if info.get("chordsNotPlayed"):
        print(f"aviso: a faixa é curta para a sequência: {info['chordsNotPlayed']} dos {len(info['progression'])} acordes não tocam",
              file=sys.stderr)
    for t, dist in off_beat(info.get("hits", []), info):
        print(f"aviso: o acento em {t:g} s fica a {1000 * dist:.0f} ms da batida mais próxima "
              f"(BPM {info['bpm']}, virada {info['dropAt']:g} s); use --cuts para alinhar", file=sys.stderr)
    if derived:
        info["derivedFrom"] = derived["id"]
    if anchor:
        info["dropOn"] = anchor
    command ="musicgen.py " + " ".join(a if " " not in a else f'"{a}"' for a in sys.argv[1:])
    if args.register:
        import music
        import track_catalog
        folder = Path(args.dir).resolve() if args.dir else track_catalog.DEFAULT_DIR
        if not folder.is_dir():
            print(f"error: track folder not found: {folder}", file=sys.stderr)
            return 2
        wav = folder / f"{args.id or default_id(info)}.wav"
    else:
        wav = Path(args.out).resolve()
        if wav.suffix.lower() != ".wav":
            print("error: --out must end in .wav", file=sys.stderr)
            return 2
        wav.parent.mkdir(parents=True, exist_ok=True)
    try:
        if derived:
            wav, note = save_new(x, info, wav, command, derived)
        else:
            note = save(x, info, wav, command)
    except FileExistsError as e:
        print(f"error: {e} already exists; generated tracks never overwrite files (pick --id/--seed)", file=sys.stderr)
        return 2
    peak = float(np.abs(x).max())
    print(f"wrote {wav} ({info['duration']:.3f} s, {info['bpm']} BPM, {info['key']}, drop {info['dropAt']:.3f} s, "
          f"outro {info['outroAt']:.3f} s, peak {20 * np.log10(peak + 1e-12):.2f} dBFS) + {note.name}", file=sys.stderr)
    if args.register:
        music.register(folder, [wav])
    if derived:
        print(f"Aprovação: {approval_text(derived, info)}", file=sys.stderr)
        hint = tempo_keeping_drops(derived["bpm"], info["duration"], info["dropAt"])
        if abs(info["bpm"] / derived["bpm"] - 1) > INHERIT_TEMPO and hint:
            print(f"para manter {derived['bpm']} BPM (e herdar a aprovação) com {info['duration']:.3f} s: "
                  f"--drop-at {' ou '.join(f'{d:.3f}' for d in hint)}", file=sys.stderr)
    if args.json:
        print(json.dumps({"file": str(wav), "licenseNote": str(note), "id": wav.stem, **info}, ensure_ascii=False), flush=True)
    print("ouça a faixa inteira antes de usar: uma faixa gerada só entra numa entrega depois da aprovação do usuário", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

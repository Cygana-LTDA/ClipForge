"""Quality-control measurements for review.py: editing rhythm, colour per take, voice/music gap,
glitch count and the compact text summary (review.py --summary).

The point is that the editor reads one short table instead of looking at frames and waveforms:
every number here is measured from the build's own files (rects.json, base.mp4, voice.wav,
music.wav), never estimated. Thresholds are heuristics from the research of 2026-12-02 and the
approved videos; they raise non-blocking warnings, never problems.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import adcolor  # noqa: E402

# ------------------------------------------------------------------ rhythm

RHYTHM_MIN_MEAN = 1.2      # UI entries closer than this on average (s): too dense, it reads as noise
RHYTHM_MAX_GAP = 4.0       # longer than this (s) without any visual event: the shot goes static
MERGE = 0.25               # events closer than this are one event (a card and its chip together)
STABLE = 0.3               # a change counts as a new event only after the unit was still this long
MOVE_PX = 4                # box change (px) that counts as movement
EVENT_ROLES = ("ui", "cta", "endcard", "backdrop", "decor")
ENTRY_ROLES = ("ui", "cta")
MAX_GLITCHES = 2           # glitch is a rare signature for real turns (problem -> solution, CTA)


def unit_events(doc: dict) -> list[dict]:
    """Visual events of the UI layer from rects.json: a unit appears (kind 'entry'), or a unit that
    was still for STABLE s moves/resizes or changes its text (kind 'change': a panel switching
    views, a phone shrinking into the corner, a counter, typing). The text hash also carries the
    unit's data-beat (Scenes.beat: a message, its typing dots, a check, a step), so a change inside
    a card that adds no text counts too. Captions never count."""
    fps = int(doc.get("fps", 30))
    rects = doc.get("rects") or {}
    stable_frames = max(1, int(round(STABLE * fps)))
    last: dict[str, tuple] = {}            # name -> (box, text hash, frame of its last change)
    out = []
    prev = None
    for f in sorted(rects, key=int):
        fi = int(f)
        contiguous = prev is None or fi == prev + 1     # a gap (sparse frames) resets without events
        seen = set()
        for u in rects[f]:
            name, role = u[0], u[1]
            if role not in EVENT_ROLES:
                continue
            seen.add(name)
            box, th = tuple(u[2:6]), (u[7] if len(u) > 7 else (u[6] if len(u) > 6 else ""))
            if name not in last:
                if contiguous:
                    out.append({"t": round(fi / fps, 3), "kind": "entry", "unit": name, "role": role})
                last[name] = (box, th, fi)
                continue
            pbox, pth, changed = last[name]
            if max(abs(a - b) for a, b in zip(box, pbox)) > MOVE_PX or th != pth:
                if contiguous and fi - changed >= stable_frames:
                    out.append({"t": round(fi / fps, 3), "kind": "change", "unit": name, "role": role})
                last[name] = (box, th, fi)
        for name in [n for n in last if n not in seen]:
            del last[name]                 # gone: its next appearance is a new entry
        prev = fi
    return out


def anchor_events(timing: dict, anchors) -> list[dict]:
    """Fallback without rects.json: the word(...) anchors of timeline.js stand for UI events."""
    words = timing.get("words", {})
    out = []
    for take, text, nth in anchors:
        hits = [w for w in words.get(take, []) if "".join(c for c in w[0].lower() if c.isalnum()) == "".join(c for c in text.lower() if c.isalnum())]
        if len(hits) >= nth:
            out.append({"t": round(hits[nth - 1][1], 3), "kind": "entry", "unit": f"{take}:{text}", "role": "ui"})
    return sorted(out, key=lambda e: e["t"])


def merge_times(ts: list[float], window: float = MERGE) -> list[float]:
    out = []
    for t in sorted(ts):
        if not out or t - out[-1] > window:
            out.append(t)
    return out


def rhythm(timing: dict, events: list[dict], source: str = "rects", limits: dict | str | None = None) -> dict:
    """Rhythm of the edit (research rule: one new visual event every ~1.5-3 s, only with new
    information; caption changes do not count). Events = take cuts (punch-ins happen there), glitch
    windows, the end card and the UI events. Warns when UI entries in the talking part are closer
    than RHYTHM_MIN_MEAN s on average, or when RHYTHM_MAX_GAP s pass without any event before the
    end card. `limits` is `review.rhythm` of the edit ({minGap, maxGap} or "off": measured, no warning)."""
    given = limits if isinstance(limits, dict) else {}
    min_mean, max_gap_allowed = given.get("minGap", RHYTHM_MIN_MEAN), given.get("maxGap", RHYTHM_MAX_GAP)
    end = float(timing["endCard"])
    takes = timing.get("takes") or []
    body0 = float(takes[0]["out"]) if takes else 0.0
    cuts = [float(k["out"]) for k in takes]
    glitches = [float(a) for a, _ in timing.get("glitch", [])]
    all_t = merge_times([e["t"] for e in events] + cuts + glitches + ([end] if end < float(timing["total"]) else []))
    entries = merge_times([e["t"] for e in events if e["kind"] == "entry" and e["role"] in ENTRY_ROLES and body0 <= e["t"] < end])
    gaps_ui = np.diff(entries) if len(entries) > 1 else np.array([])
    mean_ui = round(float(gaps_ui.mean()), 2) if len(gaps_ui) else None
    pts = [0.0] + [t for t in all_t if 0.0 < t < end] + [end]
    long_gaps = [{"start": round(a, 2), "end": round(b, 2), "seconds": round(b - a, 2)}
                 for a, b in zip(pts, pts[1:]) if b - a > max_gap_allowed]
    body_events = [t for t in all_t if body0 <= t < end]
    max_gap = max((b - a for a, b in zip(pts, pts[1:])), default=0.0)
    rep = {"source": source, "events": len([t for t in all_t if t < end]), "uiEntries": len(entries),
           "meanUiGap": mean_ui, "meanEventGap": round((end - body0) / len(body_events), 2) if body_events else None,
           "maxGap": round(max_gap, 2), "longGaps": long_gaps, "warnings": []}
    approx = " (aproximado: âncoras do timeline.js)" if source != "rects" else ""
    if limits == "off":
        return rep
    if mean_ui is not None and len(entries) >= 3 and mean_ui < min_mean:
        rep["warnings"].append(f"ritmo: {len(entries)} elementos de interface entram a cada {mean_ui:.2f} s em média nas falas "
                               f"(< {min_mean} s){approx}; " + ("o limite é o review.rhythm.minGap do edit" if "minGap" in given else
                                                                 "um evento visual a cada ~1,5-3 s, só com informação nova"))
    for g in long_gaps:
        rep["warnings"].append(f"ritmo: {g['seconds']:.1f} s sem evento visual ({g['start']:.2f}-{g['end']:.2f} s){approx}; "
                               "se há informação nova nesse trecho, mostre-a (corte, punch-in ou elemento); frase de impacto pode segurar o plano")
    return rep


def glitch_warning(n: int, limit: int | str | None = None) -> str | None:
    """`limit` is `review.glitchMax` of the edit (a number or "off")."""
    if limit is not None:
        return None if limit == "off" or n <= limit else f"glitch: {n} janelas, acima do review.glitchMax do edit ({limit})"
    if n > MAX_GLITCHES:
        return (f"glitch: {n} janelas; use no máximo {MAX_GLITCHES}, como assinatura rara nas viradas reais "
                "(problema -> solução, entrada do CTA), e corte seco no resto")
    return None


# ------------------------------------------------------------------ colour per take

SAMPLE_EVERY = 6           # frames (5 per second at 30 fps)
EDGE = 2                   # frames skipped at each take edge (cuts, glitch)
SMALL = (180, 320)
LUMA_DEV = 12.0            # |take luma - median| above this (0-255) flags a take
SAT_DEV = 0.20             # relative saturation deviation from the median
BLACK_MAX = 8.0            # % of pixels at Y' <= 3
WHITE_MAX = 2.0            # % of pixels at Y' >= 252
# White balance (2026-12-02, Shiva Labs 0212-v2): the user saw the warm raw as "red/saturated" while
# luma, blacks and saturation all passed. The bright, unclipped pixels of a frame (luma between its
# 70th and 97th percentile, no channel >= 250: wall, ceiling, paper, a white laptop) are assumed to
# be neutral; their mean R-G and B-G (0-255) is the colour cast. Heuristic: a scene whose bright
# areas are really coloured (a red wall) reads as a cast. Measured: 003 +8.7/-24.4 and 005
# +4.1/-17.2 (looked red), the balanced 009 -0.3/-0.4.
WB_BRIGHT = (70.0, 97.0)   # percentiles of the frame's luma that count as "bright"
WB_MAX = 8.0               # |median R-G| or |median B-G| above this: the whole edit has a cast
WB_DEV = 6.0               # |take - median| above this: the cast changes between takes


def white_cast(f: np.ndarray) -> tuple[float, float] | None:
    """(R-G, B-G) of the bright unclipped pixels of float RGB frames (N, H, W, 3), or None."""
    y = 0.2126 * f[..., 0] + 0.7152 * f[..., 1] + 0.0722 * f[..., 2]
    picked = []
    for i in range(f.shape[0]):
        lo, hi = np.percentile(y[i], WB_BRIGHT)
        m = (y[i] >= lo) & (y[i] <= hi) & (f[i].max(axis=-1) < 250)
        if m.any():
            picked.append(f[i][m])
    if not picked:
        return None
    c = np.concatenate(picked).mean(axis=0)
    return round(float(c[0] - c[1]), 1), round(float(c[2] - c[1]), 1)


def frame_stats(rgb: np.ndarray) -> dict:
    """rgb: (N, H, W, 3) uint8 full-range RGB. Mean luma Y' (BT.709 weights on the gamma-encoded
    values, 0-255), % clipped blacks (Y' <= 3) and whites (Y' >= 252), mean HSV saturation and the
    white cast (whiteRG/whiteBG, see white_cast; None when nothing bright is unclipped)."""
    f = rgb.astype(np.float32)
    y = 0.2126 * f[..., 0] + 0.7152 * f[..., 1] + 0.0722 * f[..., 2]
    mx, mn = f.max(axis=-1), f.min(axis=-1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0.0)
    wc = white_cast(f)
    return {"luma": round(float(y.mean()), 1), "blacks": round(float((y <= 3).mean() * 100), 2),
            "whites": round(float((y >= 252).mean() * 100), 2), "saturation": round(float(sat.mean()), 3),
            "whiteRG": wc[0] if wc else None, "whiteBG": wc[1] if wc else None}


def cast_advice(rg: float, bg: float) -> str | None:
    """Direction of a white cast and the `grade` field that corrects it, or None when neutral.
    Blue against green/red decides warm vs cool (temperature); a red AND blue excess over green is
    magenta and a deficit is green (tint: + is magenta, - is green in ad_grade.grade_filter)."""
    if abs(rg) <= WB_MAX and abs(bg) <= WB_MAX:
        return None
    if rg > WB_MAX and bg > WB_MAX:
        hint = "magenta: corrija com grade.tint negativo"
    elif rg < -WB_MAX and bg < -WB_MAX:
        hint = "verde: corrija com grade.tint positivo"
    elif bg < -WB_MAX or (rg > WB_MAX and bg <= 0):
        hint = "quente (amarelo/vermelho): esfrie com grade.temperature negativo"
    elif bg > WB_MAX or (rg < -WB_MAX and bg >= 0):
        hint = "frio (azul/ciano): aqueça com grade.temperature positivo"
    elif rg > WB_MAX:
        hint = "avermelhado: grade.tint negativo ou grade.temperature negativo"
    else:
        hint = "esverdeado: grade.tint positivo"
    return f"branco não neutro (R-G {rg:+.1f}, B-G {bg:+.1f}; 0 = neutro): {hint}"


def take_frames(takes: list[dict], fps: int) -> dict[str, list[int]]:
    """Sampled frame numbers per take ({id, out, end} in output seconds)."""
    out = {}
    for k in takes:
        a, b = int(round(float(k["out"]) * fps)) + EDGE, int(round(float(k["end"]) * fps)) - 1 - EDGE
        fr = [n for n in range(a, b + 1) if n % SAMPLE_EVERY == 0] or ([(a + b) // 2] if b >= a else [])
        out[k["id"]] = fr
    return out


# ffmpeg's expression parser rejects a select with too many "+eq(n,N)" terms (it failed between 100
# and 140 terms, i.e. any video over ~25 s at SAMPLE_EVERY 6: Shiva Labs 0112/0212-v2 had no colour
# QC). The frames are decoded in chunks well under that limit; the result is the same array.
DECODE_CHUNK = 60


def _decode_chunk(video: Path, frames: list[int]) -> np.ndarray:
    w, h = SMALL
    sel = "+".join(f"eq(n\\,{n})" for n in frames)
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"select='{sel}',scale={w}:{h}:flags=area,format=rgb24",
                        "-fps_mode", "vfr", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    if r.returncode != 0:
        # ffmpeg echoes the filter expression: keep the head (the actual error) and the tail
        err = r.stderr.decode("utf-8", "replace").strip()
        raise RuntimeError(f"ffmpeg decode failed: {err if len(err) <= 600 else err[:300] + ' … ' + err[-300:]}")
    a = np.frombuffer(r.stdout, np.uint8)
    if len(a) != len(frames) * w * h * 3:
        raise RuntimeError(f"decoded {len(a) // (w * h * 3)} frames of {video.name}, expected {len(frames)}")
    return a.reshape(len(frames), h, w, 3)


def decode_frames(video: Path, frames: list[int]) -> np.ndarray:
    """The listed frame numbers (sorted, unique) of `video` as small RGB arrays, in order."""
    w, h = SMALL
    if not frames:
        return np.zeros((0, h, w, 3), np.uint8)
    return np.concatenate([_decode_chunk(video, frames[i:i + DECODE_CHUNK]) for i in range(0, len(frames), DECODE_CHUNK)])


SCREEN = "screen"          # stats[].kind of a take that shows a screen (adlib.SCREEN_KINDS)


def flag_takes(stats: list[dict]) -> list[dict]:
    """Adds 'flags' to each take: deviation from the median of all takes (shot matching) and
    absolute clipping. Needs at least 2 takes for the deviation flags.

    Takes with kind "screen" (a site, a panel, a screen capture: sources.<id>.kind) are measured
    but never flagged and stay out of the medians: a dark site has 15-63% clipped blacks by design
    and made the camera takes look "too bright" against it (Cygana 07/12, ~9 false warnings per
    video). The camera takes are matched among themselves."""
    if not stats:
        return stats
    cam = [s for s in stats if s.get("kind") != SCREEN]
    for s in stats:
        if s.get("kind") == SCREEN:
            s["flags"] = []
    if not cam:
        return stats
    ml = float(np.median([s["luma"] for s in cam]))
    ms = float(np.median([s["saturation"] for s in cam]))
    wb = [s for s in cam if s.get("whiteRG") is not None]
    mrg = float(np.median([s["whiteRG"] for s in wb])) if wb else None
    mbg = float(np.median([s["whiteBG"] for s in wb])) if wb else None
    for s in cam:
        fl = []
        if len(cam) > 1 and abs(s["luma"] - ml) > LUMA_DEV:
            fl.append(f"luma {s['luma'] - ml:+.0f} {AGAINST_MEDIAN}")
        if len(cam) > 1 and ms > 0 and abs(s["saturation"] - ms) / ms > SAT_DEV:
            fl.append(f"saturação {100 * (s['saturation'] - ms) / ms:+.0f}% {AGAINST_MEDIAN}")
        if s["blacks"] > BLACK_MAX:
            fl.append(f"pretos estourados {s['blacks']:.1f}%")
        if s["whites"] > WHITE_MAX:
            fl.append(f"brancos estourados {s['whites']:.1f}%")
        if len(wb) > 1 and s.get("whiteRG") is not None:
            d = max(abs(s["whiteRG"] - mrg), abs(s["whiteBG"] - mbg))
            if d > WB_DEV:
                fl.append(f"branco R-G {s['whiteRG'] - mrg:+.0f} / B-G {s['whiteBG'] - mbg:+.0f} {AGAINST_MEDIAN}")
        s["flags"] = fl
    return stats


MATCH_FRAMES = 9           # of a take, for the comparison (ShotMeasure.AdvisedFrames in Core)
AGAINST_MEDIAN = "vs mediana"


def match_takes(video: Path, takes: list[dict], fps: int, stats: list[dict]) -> str | None:
    """Adds `match` to every take whose colour differs from the others: the numbers of an `adjust` layer that would bring it closer to the
    take nearest to the median. A suggestion to read: nothing here is written in the edit. When the machine has no colour program yet, it is not made
    here: nothing is compared, and the answer is the one line that says so."""
    cam = [s for s in stats if s.get("kind") != SCREEN]
    odd = [s for s in cam if any(AGAINST_MEDIAN in f for f in s["flags"])]
    if not odd:
        return None
    if not adcolor.is_made():
        return (f"cor dos trechos {', '.join(s['id'] for s in odd)}: sem sugestão de ajuste, porque o programa de cor ainda não está pronto nesta máquina. "
                f"Para ter a sugestão, prepare-o uma vez com python \"{adcolor.__file__}\" e repita a revisão. Leva cerca de um minuto, não baixa nada e usa o "
                "SDK do .NET 10, o mesmo do ClipForge. Sem isso, a revisão vale igual.")
    ml, ms = (float(np.median([s[key] for s in cam])) for key in ("luma", "saturation"))
    reference = min(cam, key=lambda s: (s in odd, abs(s["luma"] - ml) / LUMA_DEV + abs(s["saturation"] - ms) / max(ms, 1e-6) / SAT_DEV))
    per = take_frames(takes, fps)

    def frames(take_id: str) -> np.ndarray:
        found = per[take_id]
        return decode_frames(video, sorted({found[round(i * (len(found) - 1) / (MATCH_FRAMES - 1))] for i in range(MATCH_FRAMES)}))

    model = None
    for s in odd:
        if s is reference:
            continue
        try:
            model = frames(reference["id"]) if model is None else model
            found = adcolor.match(model, frames(s["id"]))
            s["match"] = {"reference": reference["id"], "comparable": bool(found["comparable"]),
                          "controls": {c["name"]: round(float(c["value"]), 3) for c in found["proposal"]["controls"]},
                          "before": round(float(found["before"]), 1), "after": round(float(found["after"]), 1),
                          "notes": [str(n) for n in found["proposal"]["notes"]]}
        except (OSError, RuntimeError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as e:
            s["match"] = {"reference": reference["id"], "error": str(e).splitlines()[0][:200] if str(e) else type(e).__name__}
    return None


def match_text(found: dict) -> str:
    """One sentence with the suggestion of match_takes, or with why there is none."""
    if "error" in found:
        return f"sem sugestão de ajuste: {found['error']}"
    if not found["controls"]:
        return f"comparado com {found['reference']}: " + (" ".join(found["notes"][-1:]) or "nada a propor")
    numbers = ", ".join(f"{name} {value:g}" for name, value in found["controls"].items())
    return (f"para aproximar de {found['reference']}, uma camada adjust com {numbers} (diferença de {found['before']:g} para {found['after']:g}); "
            "é só sugestão, nada foi mudado. Para usar, ponha a camada no grade deste trecho (takes[].grade) e confira de novo")


def color_report(video: Path, takes: list[dict], fps: int, source: str, kinds: dict[str, str] | None = None) -> dict:
    """Colour per take. `kinds`: take id -> "camera" | "screen" (review.py, from sources.<id>.kind of
    the source the take shows); screen takes get kind "screen" and stay out of medians and flags."""
    kinds = kinds or {}
    per = take_frames(takes, fps)
    allf = sorted({n for fr in per.values() for n in fr})
    if not allf:
        return {"source": source, "takes": []}
    arr = decode_frames(video, allf)
    idx = {n: i for i, n in enumerate(allf)}
    stats = []
    for k in takes:
        fr = per[k["id"]]
        if fr:
            st = {"id": k["id"], **frame_stats(arr[[idx[n] for n in fr]])}
            if kinds.get(k["id"]) == SCREEN:
                st["kind"] = SCREEN        # additive key: camera takes keep the report as it was
            stats.append(st)
    flag_takes(stats)
    cam = [s for s in stats if s.get("kind") != SCREEN]
    rep = {"source": source, "takes": stats,
           "median": {"luma": round(float(np.median([s["luma"] for s in cam])), 1),
                      "saturation": round(float(np.median([s["saturation"] for s in cam])), 3)} if cam else None,
           "white": None, "cast": None}
    if len(cam) != len(stats):
        rep["screenTakes"] = [s["id"] for s in stats if s.get("kind") == SCREEN]
    wb = [s for s in cam if s.get("whiteRG") is not None]
    if wb:
        rg = round(float(np.median([s["whiteRG"] for s in wb])), 1)
        bg = round(float(np.median([s["whiteBG"] for s in wb])), 1)
        rep["white"] = {"rg": rg, "bg": bg}
        rep["cast"] = cast_advice(rg, bg)          # one edit-wide warning, not one per take
    return rep


# ------------------------------------------------------------------ audio

GAP_MIN = 18.0             # dB the music must sit under the voice while the voice is active
VOICE_ACTIVE = -10.0       # voice momentary loudness within this of its p90 counts as "speaking"
_PTS = re.compile(r"pts_time:([0-9.]+)")
_M = re.compile(r"lavfi\.r128\.M=(-?[0-9.]+|-?inf|nan)")


def momentary(path: Path) -> np.ndarray:
    """Momentary loudness (LUFS, 400 ms window, BS.1770) every 100 ms: array of (t, M)."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af",
                        "asetnsamples=n=4800,ebur128=metadata=1,ametadata=mode=print:key=lavfi.r128.M", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"loudness scan failed for {path}: {r.stderr[-600:]}")
    out, t = [], None
    for line in r.stderr.splitlines():
        m = _PTS.search(line)
        if m:
            t = float(m.group(1)); continue
        m = _M.search(line)
        if m and t is not None:
            try:
                v = float(m.group(1))
            except ValueError:
                v = -120.0
            out.append((t, v if np.isfinite(v) else -120.0)); t = None
    return np.array(out, dtype=np.float64).reshape(-1, 2)


def voice_music_gap(voice_m: np.ndarray, music_m: np.ndarray, target: float = GAP_MIN) -> dict:
    """Gap (dB) between the voice bus and the ducked music bus in the 100 ms steps where the voice
    is active (within VOICE_ACTIVE dB of its 90th percentile and above -45 LUFS). Median and 10th
    percentile (the closest moments)."""
    n = min(len(voice_m), len(music_m))
    v, m = voice_m[:n, 1], music_m[:n, 1]
    if not n or m.max() < -70:
        return {"music": False}
    p90 = float(np.percentile(v[v > -70], 90)) if (v > -70).any() else -120.0
    active = (v >= p90 + VOICE_ACTIVE) & (v > -45)
    if not active.any():
        return {"music": True, "activeSteps": 0}
    g = v[active] - np.maximum(m[active], -90.0)
    return {"music": True, "activeSteps": int(active.sum()), "medianDb": round(float(np.median(g)), 1),
            "p10Db": round(float(np.percentile(g, 10)), 1), "minDb": round(float(g.min()), 1),
            "shareUnder": round(float((g < target).mean()), 3), **({} if target == GAP_MIN else {"targetDb": target})}


def render_buses(voice: Path, music: Path, filter_graph: str, out_dir: Path) -> tuple[Path, Path]:
    """voice.wav + music.wav -> the voice bus and the ducked music bus of the mix (before loudnorm).
    `filter_graph` is ad_sound.bus_filter."""
    out_dir.mkdir(parents=True, exist_ok=True)
    vb, mb = out_dir / "bus_voice.wav", out_dir / "bus_music.wav"
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(voice), "-i", str(music), "-filter_complex", filter_graph,
                        "-map", "[voiceBus]", "-c:a", "pcm_s16le", str(vb), "-map", "[musicBus]", "-c:a", "pcm_s16le", str(mb)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"bus render failed: {r.stderr[-600:]}")
    return vb, mb


# ------------------------------------------------------------------ summary

def _fmt(v, f="{:.1f}", none="-"):
    return none if v is None else f.format(v)


def format_summary(rep: dict) -> str:
    """Short text table of review.json for the editor (review.py --summary)."""
    L = []
    probs = rep.get("problems") or []
    warns = rep.get("warnings") or []
    L.append(f"QC {Path(rep.get('video', '')).name}: {'OK' if not probs else str(len(probs)) + ' PROBLEMA(S)'}, "
             f"{len(warns)} aviso(s), escuta pendente {(rep.get('listening') or {}).get('pending', 0)}")
    a = rep.get("audio") or {}
    gap = a.get("voiceMusic") or {}
    gap_txt = ("sem trilha" if gap.get("music") is False else
               f"trilha {_fmt(gap.get('medianDb'))} dB sob a voz (p10 {_fmt(gap.get('p10Db'))}; alvo >= {gap.get('targetDb', GAP_MIN):.0f})"
               if gap.get("medianDb") is not None else "trilha: não medida")
    L.append(f"som: {_fmt(rep.get('lufs'))} LUFS, pico {_fmt(rep.get('truePeak'))} dBTP; {gap_txt}")
    L.append(f"vídeo: {rep.get('frames', '-')} quadros; voz {_fmt(rep.get('voiceSimilarity'), '{:.2f}')}; "
             f"glitch {rep.get('style', {}).get('glitches', '-')}; variante {rep.get('style', {}).get('variant', '-')}")
    r = rep.get("rhythm") or {}
    if r:
        L.append(f"ritmo ({r.get('source')}): {r.get('events')} eventos, entradas de UI a cada {_fmt(r.get('meanUiGap'), '{:.2f}')} s, "
                 f"maior vazio {_fmt(r.get('maxGap'))} s")
    c = rep.get("color") or {}
    if c.get("takes"):
        L.append(f"cor por trecho ({c.get('source')}):  trecho  luma  pretos%  brancos%  sat   branco R-G/B-G  alerta")
        for s in c["takes"]:
            wb = "-" if s.get("whiteRG") is None else f"{s['whiteRG']:+.0f}/{s['whiteBG']:+.0f}"
            alert = "tela (fora da mediana)" if s.get("kind") == SCREEN else ('; '.join(s.get('flags') or []) or 'ok')
            L.append(f"  {s['id']:<8} {s['luma']:5.1f} {s['blacks']:7.2f} {s['whites']:8.2f} {s['saturation']:5.3f}  {wb:>14}  {alert}")
    cc = rep.get("captionContrast") or {}
    if cc.get("checked") and cc.get("groups"):
        bad = [g for g in cc["groups"] if g.get("issue")]
        L.append(f"legenda × fundo: {len(bad)} de {len(cc['groups'])} grupo(s) sobre fundo claro ou carregado")
    z = rep.get("safeZones") or {}
    if z:
        L.append(f"áreas seguras ({', '.join(z.get('destinations', []))}): {len(z.get('violations', []))} saída(s)"
                 + ("" if z.get("checked", True) else f" - não conferidas: {z.get('reason')}"))
    det = (rep.get("captionFace") or {}).get("detector")
    if det:
        who = [f"{label} em {len(det[k])}" for k, label in (("haar", "Haar"), ("edit", "frame.face + pele"), ("skin", "heurística de pele"))
               if det.get(k)]
        L.append("rosto (legenda × rosto): " + (", ".join(who) or "nenhum rosto achado")
                 + (f"; sem rosto em {', '.join(det['none'])} (não conferido)" if det.get("none") and who else "")
                 + ("; confira review/caption-face.png: sem OpenCV, a heurística erra com braço, madeira e luz âmbar"
                    if det.get("available") == "skin" else ""))
    for c in (rep.get("captionFace") or {}).get("confirmed") or []:
        L.append(f"conferido: {c}")          # takes[].caption.faceChecked: who checked and when
    for p in probs:
        L.append(f"PROBLEMA: {p}")
    for w in warns:
        L.append(f"aviso: {w}")
    return "\n".join(L)

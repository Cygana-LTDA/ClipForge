"""A ficha de uma faixa gerada por código (audio/compor/climas.py): o arquivo, a nota de licença com o que é preciso para refazê-la, e o reajuste,
a mesma faixa com outra duração. Nada é sobrescrito: a pasta das faixas só recebe arquivo novo."""
from __future__ import annotations

import io
import os
import re
import wave
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from audio.acervo.catalogo import CATALOG_NAME, find_note, load_catalog, parse_note
from audio.compor.climas import MOODS, OWN_MOOD, SR, scale_steps, wav_bytes

GENERATOR = "musicgen.py v1 (clipforge-vertical-ad)"      # the name in the notes already written: a track is made again from it, and it does not follow the file
PLATFORMS = ["instagram", "facebook", "tiktok", "youtube", "ads"]
ORIGIN_TEXT = "gerada por código (ClipForge musicgen), uso livre em todas as plataformas e anúncios"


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
    p = Path(spec)
    entry = None
    if p.suffix.lower() == ".wav" or "/" in spec or "\\" in spec:
        p = p.resolve()
        cpath = p.parent / CATALOG_NAME
        if cpath.exists():
            entry = next((t for t in load_catalog(cpath)["tracks"] if t["file"] == p.name), None)
    else:
        cpath = folder / CATALOG_NAME
        if cpath.exists():
            entry = next((t for t in load_catalog(cpath)["tracks"] if t["id"] == spec), None)
        if entry is None:
            raise ValueError(f"track '{spec}' is not in {cpath}")
        p = folder / entry["file"]
    if not p.is_file():
        raise ValueError(f"track file not found: {p}")
    note = p.parent / entry["licenseNote"] if entry and entry.get("licenseNote") else find_note(p)
    if note is None or not note.is_file():
        raise ValueError(f"{p.name} has no licence note")
    text = note.read_text(encoding="utf-8", errors="replace")
    meta = parse_note(text)
    if meta["origin"] != "generated":
        raise ValueError(f"{p.name} was not generated by musicgen: only generated tracks can be readjusted")
    approved = entry.get("approved") if entry and entry.get("approved") is not None else meta["approved"]
    own = re.search(re.escape(OWN_MOOD) + r"(\{.*\})\s*$", text, re.M)
    return {"id": entry["id"] if entry else p.stem, "path": p, "approved": approved is True,
            "moodFile": own.group(1) if own else None, **note_params(text), "dropAt": meta["dropAt"],
            "dropOn": (entry.get("dropOn") if entry else None) or meta.get("dropOn")}

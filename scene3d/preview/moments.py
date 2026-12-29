"""What the boards need to see beyond the document: the person's widest gesture and highest head,
measured on her alpha, and the caption's highlighted words and group changes, read from the
captions.json of the ad's build (`clipforge.vertical-ad-captions` v1, scripts/capgroups.py).

Only measuring and reading live here; which of them become a frame is decided in frames.py, with every
other candidate. The grouping rule of the captions is never repeated: without captions.json the boards
simply have no caption candidates.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from scene3d.checks.caption import head_neck
from scene3d.person import adlink, composite, fit
from scene3d.person.footage import cast_footage

SIZE = (180, 320)             # the metrics need the silhouette, not its edge
# A gesture frame that is as wide as any other, or a head that never rises, says nothing new.
GESTURE_RATIO = 1.15          # widest frame over the median width of the take
HEAD_RISE = 0.02              # highest head over its median, as a share of her standing height


def width_of(alpha: np.ndarray) -> int:
    """Columns the silhouette spans (arms included), in alpha pixels."""
    cols = np.nonzero((alpha >= 0.5).sum(axis=0) >= 2)[0]          # one lone pixel is matte noise
    return int(cols[-1] - cols[0] + 1) if cols.size else 0


def person_moments(alphas: dict[int, np.ndarray], body: float | None) -> dict:
    """{"gesture": [frame, times the median width], "head": [frame, output px above the median]},
    each only when it stands out from the rest of the take; the first frame wins a tie."""
    scale = SIZE[0] / 1080
    widths = {k: width_of(a) for k, a in alphas.items()}
    widths = {k: w for k, w in widths.items() if w}
    if not widths:
        return {}
    out = {}
    median = float(np.median(list(widths.values())))
    k = min(widths, key=lambda f: (-widths[f], f))
    if widths[k] >= GESTURE_RATIO * median:
        out["gesture"] = [k, round(widths[k] / median, 2)]
    tops = {f: b.box[1] for f in widths if (b := head_neck(alphas[f], scale, body)) is not None}
    if tops and body:
        k = min(tops, key=lambda f: (tops[f], f))
        rise = float(np.median(list(tops.values()))) - tops[k]
        if rise >= HEAD_RISE * body:
            out["head"] = [k, int(round(rise))]
    return out


def add_person(rooms: list[dict], scene, overrides: dict | None = None, people: list | None = None) -> None:
    """Puts "person" on the rooms whose recording is on this machine (layer mode, first person)."""
    by_id = {r["id"]: r for r in rooms}
    for cf in people if people is not None else cast_footage(scene, overrides):
        room = by_id.get(cf.room)
        if room is None or cf.mode != "layer" or cf.footage is None or "person" in room:
            continue
        alphas = composite.output_alpha(cf.footage, list(range(room["frames"])), SIZE)
        found = person_moments(alphas, fit.body_height(scene.data["camera"], cf))
        if found:
            room["person"] = found


def add_captions(rooms: list[dict], scene, path: Path) -> None:
    """Puts "captions" on the rooms with speech: [{"frame", "text", "keywords": [{"frame", "text"}]}] per
    visible group, in room frames. Raises ValueError when the file is invalid or belongs to another
    revision of the edit (another fps, an unknown take, a word the text does not have, a time outside
    the take): a caption of another cut would point at the wrong frame."""
    doc = adlink.ad().read_captions(Path(path))
    if doc["fps"] != scene.fps:
        raise ValueError(f"captions.json: {doc['fps']} qps, o edit tem {scene.fps}")
    edit = scene.edit
    by_take = {r["take"]: r for r in rooms if r.get("take")}
    for i, g in enumerate(doc["groups"]):
        take = edit.take(g["take"])
        if take is None:
            raise ValueError(f"captions.json: groups[{i}] é do take {g['take']}, que o edit não tem")
        start = int(round(g["start"] * scene.fps)) - take.start_frame
        if not 0 <= start < take.frames or any(w["index"] >= len(take.words) for w in g["words"]):
            raise ValueError(f"captions.json: groups[{i}] não cabe no take {take.id} (edit e captions.json de "
                             "revisões diferentes?)")
        room = by_take.get(g["take"])
        if room is None or g.get("hidden"):
            continue
        end = min(take.frames, int(round(g["end"] * scene.fps)) - take.start_frame)
        keywords = [{"frame": min(max(start, int(round(w["start"] * scene.fps)) - take.start_frame), max(start, end - 1)),
                     "text": w["text"]} for w in g["words"] if w["keyword"]]
        room.setdefault("captions", []).append(
            {"frame": start, "text": " ".join(w["text"] for w in g["words"]), "keywords": keywords})


def captions_beside(words: Path | None) -> Path | None:
    """The captions.json the same build wrote next to words.json, if any."""
    p = Path(words).with_name("captions.json") if words else None
    return p if p is not None and p.is_file() else None


def enrich(rooms: list[dict], scene, *, words: Path | None = None, captions: Path | None = None,
           overrides: dict | None = None, people: list | None = None, log=print) -> None:
    """Both of them. An explicit `captions` that does not fit is an error; one found beside words.json is
    only a convenience, so a stale one is reported and left out."""
    add_person(rooms, scene, overrides, people)
    if captions is not None:
        add_captions(rooms, scene, captions)
        return
    found = captions_beside(words)
    if found is not None:
        kept = [dict(r) for r in rooms]
        try:
            add_captions(kept, scene, found)
        except ValueError as e:
            log(f"aviso: legenda fora da escolha dos quadros: {e}")
            return
        rooms[:] = kept

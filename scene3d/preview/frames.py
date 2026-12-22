"""Deterministic choice of the frames of the preview boards (docs/index.html#cenario-3d-escada).

One board per take (per room; a room without speech gets its own board, named after the room)
and one board of the whole piece. Each chosen frame carries the reason written on the board.

Candidates of a take board, with their priority (0 = most important):
  0  an event, during it (the middle of the event, or its first frame when it has no duration)
  1  the first frame of the take, and its last frame (the frame before the cut)
  2  an event, EVENT_OFFSET_S before it starts and after it ends
  3  the middle of the take
  4  the hook only: one frame per HOOK_STEP_S, because the first seconds hold the viewer
Candidates closer than MERGE_S (about 0.5 s, measured from the first frame of a group) join one
frame: the one of highest priority (the earliest on a tie), and the board lists every reason.
Frames of different takes never join: a cut separates them.

With the lateral dolly (F3, the optional "dolly" of a room):
  0  the pillar covering the cut, in the room before the cut and in the room after it
  1  the dolly's extremes: the first frame of the move and its last frame
  2  the pillar entering the frame (room before the cut) and leaving it (room after)
  2  the peak of the camera speed of the whole move; 3 its slowest frame. Only when the speed
     varies by more than 5% (the "smooth" move, or rooms crossed at different speeds); in a room
     crossed at a constant speed the frame is the room's middle

With the recording on this machine (the optional "person" of a room, preview/moments.py):
  2  the widest gesture and the highest head, when they stand out from the rest of the take
With the captions.json of the ad's build (the optional "captions"):
  3  a highlighted word, KEYWORD_SETTLE_S after it starts (its colour is on by then)
  4  a change of caption group
  At most CAPTION_MAX of these per take, highlighted words first, spread over the take: a caption
  changes about once a second, and a board with a frame per group hides the frames that matter.

Not yet here (later phases add candidate generators to _candidates): the frames of most occlusion
and widest angle of the card (F4).

Input rooms are plain dicts so the fixtures are self-contained:
  {"id", "take" (or null), "startFrame" (scene frame), "frames",
   "events": [{"frame" (from the room start), "frames" (or null), "do", "target" (or null)}],
   "dolly" (only with the lateral dolly): {"start": bool, "end": bool (the move starts or ends in
     this room), "pillarEnd": {"enter", "cover"} or null (the pillar of the cut after the room),
     "pillarStart": {"cover", "exit"} or null (the cut before it), "peak": [frame, m/s],
     "slowest": [frame, m/s] or null},
   "person" (optional): {"gesture": [frame, times the median width], "head": [frame, px]},
   "captions" (optional): [{"frame", "text", "keywords": [{"frame", "text"}]}] per group}
board_rooms() builds them from a resolved scene; a static scene has no "dolly", as in F1.
"""
from __future__ import annotations

MERGE_S = 0.5
EVENT_OFFSET_S = 0.6
HOOK_STEP_S = 1.0
HOOK_MAX_EXTRA = 8
PIECE_PER_TAKE = 2
CAPTION_MAX = 6
KEYWORD_SETTLE_S = 0.1

ACTION_PT = {"flicker": "luz piscando", "off": "luz apagando", "on": "luz acendendo", "blackout": "corte para preto"}


def _event_name(ev: dict) -> str:
    name = ACTION_PT.get(ev["do"], ev["do"])
    return f"{name} ({ev['target']})" if ev.get("target") else name


def _candidates(room: dict, fps: int, is_hook: bool, is_last: bool) -> list[tuple[int, int, str]]:
    n = room["frames"]
    last = n - 1
    off = int(round(EVENT_OFFSET_S * fps))
    out = [(0, 1, "início do take"),
           (last, 1, "último quadro da cena" if is_last else "fim do take (quadro antes do corte)"),
           (n // 2, 3, "meio do take")]
    for ev in room.get("events", []):
        f0 = ev["frame"]
        dur = ev.get("frames")
        f1 = f0 + (dur - 1 if dur else 0)                      # last frame of the event
        during = f0 + (dur // 2 if dur else 0)
        name = _event_name(ev)
        out.append((min(during, last), 0, f"{name}: durante"))
        if f0 - off >= 0:
            out.append((f0 - off, 2, f"{name}: antes"))
        if f1 + off <= last:
            out.append((f1 + off, 2, f"{name}: depois"))
    if is_hook:
        step = int(round(HOOK_STEP_S * fps))
        extra = [f for f in range(step, last, step)][:HOOK_MAX_EXTRA]
        out += [(f, 4, f"gancho: {f / fps:.1f} s do take") for f in extra]
    out += _dolly_candidates(room.get("dolly"), last, fps)
    person = room.get("person") or {}
    if "gesture" in person:
        k, ratio = person["gesture"]
        out.append((k, 2, f"gesto mais aberto ({ratio:.2f}x a largura mediana)"))
    if "head" in person:
        k, px = person["head"]
        out.append((k, 2, f"cabeça mais alta (+{px} px)"))
    out += _caption_candidates(room.get("captions") or [], last, fps)
    return out


def _spread(items: list, n: int) -> list:
    """At most n of the items, evenly spaced, first and last included."""
    if len(items) <= n:
        return items
    return [items[round(i * (len(items) - 1) / (n - 1))] for i in range(n)] if n > 1 else items[:n]


def _caption_candidates(groups: list[dict], last: int, fps: int) -> list[tuple[int, int, str]]:
    def quoted(text: str) -> str:
        return f"«{text if len(text) <= 28 else text[:27] + '…'}»"
    settle = int(round(KEYWORD_SETTLE_S * fps))
    keywords = [(min(last, w["frame"] + settle), 3, f"palavra em destaque {quoted(w['text'])}")
                for g in groups for w in g["keywords"]]
    changes = [(min(last, g["frame"]), 4, f"legenda troca para {quoted(g['text'])}") for g in groups]
    keywords = _spread(keywords, CAPTION_MAX)
    return keywords + (_spread(changes, CAPTION_MAX - len(keywords)) if len(keywords) < CAPTION_MAX else [])


def _dolly_candidates(d: dict | None, last: int, fps: int) -> list[tuple[int, int, str]]:
    """Candidates of the lateral dolly (F3): pillar entering, covering and leaving, the move's
    extremes and its speed peak (module docstring)."""
    if not d:
        return []
    out = []
    if d.get("start"):
        out.append((0, 1, "início do deslize"))
    if d.get("end"):
        out.append((last, 1, "fim do deslize"))
    end = d.get("pillarEnd")
    if end:
        if end.get("enter") is not None:
            out.append((end["enter"], 2, "pilastra entrando"))
        out.append((end["cover"], 0, "pilastra cobrindo o corte"))
    start = d.get("pillarStart")
    if start:
        out.append((start["cover"], 0, "pilastra cobrindo o corte"))
        if start.get("exit") is not None:
            out.append((start["exit"], 2, "pilastra saindo"))
    if d.get("peak"):
        k, v = d["peak"]
        out.append((k, 2, f"pico de velocidade do deslize ({v:.2f} m/s)"))
    if d.get("slowest"):
        k, v = d["slowest"]
        out.append((k, 3, f"deslize mais lento ({v:.2f} m/s)"))
    return out


def _merge(cands: list[tuple[int, int, str]], merge_frames: int) -> list[tuple[int, list[str]]]:
    cands = sorted(set(cands), key=lambda c: (c[0], c[1], c[2]))
    groups: list[list[tuple[int, int, str]]] = []
    for c in cands:
        if groups and c[0] - groups[-1][0][0] < merge_frames:
            groups[-1].append(c)
        else:
            groups.append([c])
    # A group is cut by its first candidate, but it shows its best-priority one: two neighbouring
    # groups can end up showing frames closer than merge_frames (an event inside the hook's grid,
    # F3). Such groups join, until every shown frame keeps the distance.
    def rep_of(g):
        return min(g, key=lambda c: (c[1], c[0]))
    joined: list[list[tuple[int, int, str]]] = []
    for g in groups:
        joined.append(list(g))
        while len(joined) > 1 and rep_of(joined[-1])[0] - rep_of(joined[-2])[0] < merge_frames:
            last = joined.pop()
            joined[-1].extend(last)
    out = []
    for g in joined:
        rep = rep_of(g)
        reasons = [rep[2]]
        for c in sorted(g, key=lambda c: (c[1], c[0], c[2])):
            if c is rep or c[2] in reasons:
                continue
            reasons.append(c[2] if c[0] == rep[0] else f"{c[2]} (junto: quadro {c[0]})")
        out.append((rep[0], reasons))
    return out


def select_board_frames(rooms: list[dict], fps: int, hook_take: str | None = None,
                        output_offset: int = 0) -> list[dict]:
    """Frames of the take boards, in scene order. `output_offset` is the ad output frame of the
    scene start, so the label time is the time of the finished ad."""
    merge_frames = int(round(MERGE_S * fps))
    out = []
    for i, room in enumerate(rooms):
        is_hook = hook_take is not None and room.get("take") == hook_take
        picked = _merge(_candidates(room, fps, is_hook, i == len(rooms) - 1), merge_frames)
        for number, (f, reasons) in enumerate(picked, 1):
            frame = room["startFrame"] + f
            out.append({"board": room.get("take") or room["id"], "room": room["id"], "take": room.get("take"),
                        "number": number, "frame": frame, "takeFrame": f,
                        "time": round((output_offset + frame) / fps, 3), "reason": "; ".join(reasons),
                        "reasons": reasons})
    return out


def select_piece_frames(rooms: list[dict], fps: int, output_offset: int = 0) -> list[dict]:
    """The whole-piece board: per take, the middle frame and, when the take has events, the
    first event while it happens (at most PIECE_PER_TAKE frames)."""
    merge_frames = int(round(MERGE_S * fps))
    out = []
    for room in rooms:
        cands = [(room["frames"] // 2, 1, "meio do take")]
        evs = room.get("events", [])
        if evs:
            ev = min(evs, key=lambda e: e["frame"])
            dur = ev.get("frames")
            cands.append((min(ev["frame"] + (dur // 2 if dur else 0), room["frames"] - 1), 0,
                          f"{_event_name(ev)}: durante"))
        picked = _merge(cands, merge_frames)[:PIECE_PER_TAKE]
        for f, reasons in picked:
            frame = room["startFrame"] + f
            out.append({"board": "peça", "room": room["id"], "take": room.get("take"), "frame": frame,
                        "takeFrame": f, "time": round((output_offset + frame) / fps, 3),
                        "reason": "; ".join(reasons), "reasons": reasons})
    return out


def board_rooms(scene, words: dict | None = None) -> list[dict]:
    """Board input from a resolved scene (scene3d.validate.document.ResolvedScene)."""
    from scene3d.validate.resolve import event_frames
    out = [{"id": r.id, "take": r.take, "startFrame": r.start_frame, "frames": r.frames,
            "events": [{k: e[k] for k in ("frame", "frames", "do", "target")} for e in event_frames(scene, r, words)]}
           for r in scene.rooms]
    for room, d in zip(out, dolly_board(scene)):
        room["dolly"] = d
    return out


# The speed varies enough to show its extremes on the board (the "smooth" move) above this ratio.
SPEED_SPREAD = 1.05


def dolly_board(scene) -> list[dict]:
    """The "dolly" of each room for the boards (module docstring); [] without the dolly. The
    covering frame is the middle of the covered run on that side of the cut."""
    from scene3d.lint import dolly
    paths = dolly.scene_paths(scene)
    if not paths:
        return []
    camera = scene.data["camera"]
    ordered = [paths[r.id] for r in scene.rooms]
    cuts = dolly.cuts(camera, ordered)
    fps = scene.fps
    speeds = [[round(p.speed(k) * fps, 6) for k in range(p.frames)] for p in ordered]
    flat = [v for row in speeds for v in row]
    varies = max(flat) > SPEED_SPREAD * min(flat)

    def pick(best: float) -> tuple[int, int]:
        # the first room that reaches the scene's extreme; inside a constant room, its middle
        i = next(j for j, row in enumerate(speeds) if best in row)
        row = speeds[i]
        ks = [k for k, v in enumerate(row) if v == best]
        return i, (ks[len(ks) // 2] if len(ks) == len(row) else ks[0])
    peak_at = pick(max(flat)) if varies else None
    slow_at = pick(min(flat)) if varies else None
    out = []
    for i, p in enumerate(ordered):
        row = speeds[i]
        before = cuts[i - 1] if i > 0 else None
        after = cuts[i] if i < len(cuts) else None
        out.append({
            "start": i == 0, "end": i == len(ordered) - 1,
            "pillarEnd": ({"enter": after.enter, "cover": p.frames - 1 - (after.cover_before - 1) // 2}
                          if after is not None and after.cover_before else None),
            "pillarStart": ({"cover": (before.cover_after - 1) // 2, "exit": before.exit}
                            if before is not None and before.cover_after else None),
            "peak": [peak_at[1], round(row[peak_at[1]], 3)] if peak_at and peak_at[0] == i else None,
            "slowest": [slow_at[1], round(row[slow_at[1]], 3)] if slow_at and slow_at[0] == i else None,
        })
    return out


def hook_take_of(scene) -> str | None:
    """The hook is the ad's first take; it gets more frames only when the scene covers it."""
    first = scene.edit.takes[0].id
    return first if first in scene.covered_takes else None

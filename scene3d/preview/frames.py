"""Deterministic choice of the frames of the preview boards (docs/modulo-cenario-3d.md, 7.9).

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

Not yet here (later phases add candidate generators to _candidates): the extremes and the peak of
the dolly speed and the pillar (F3), the frames of most occlusion and widest angle of the card and
the gesture frame of widest person alpha (F4), the caption keywords and group changes (they need
the ad's captions.js).

Input rooms are plain dicts so the fixtures are self-contained:
  {"id", "take" (or null), "startFrame" (scene frame), "frames",
   "events": [{"frame" (from the room start), "frames" (or null), "do", "target" (or null)}]}
board_rooms() builds them from a resolved scene.
"""
from __future__ import annotations

MERGE_S = 0.5
EVENT_OFFSET_S = 0.6
HOOK_STEP_S = 1.0
HOOK_MAX_EXTRA = 8
PIECE_PER_TAKE = 2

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
    return out


def _merge(cands: list[tuple[int, int, str]], merge_frames: int) -> list[tuple[int, list[str]]]:
    cands = sorted(set(cands), key=lambda c: (c[0], c[1], c[2]))
    groups: list[list[tuple[int, int, str]]] = []
    for c in cands:
        if groups and c[0] - groups[-1][0][0] < merge_frames:
            groups[-1].append(c)
        else:
            groups.append([c])
    out = []
    for g in groups:
        rep = min(g, key=lambda c: (c[1], c[0]))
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
    return [{"id": r.id, "take": r.take, "startFrame": r.start_frame, "frames": r.frames,
             "events": [{k: e[k] for k in ("frame", "frames", "do", "target")} for e in event_frames(scene, r, words)]}
            for r in scene.rooms]


def hook_take_of(scene) -> str | None:
    """The hook is the ad's first take; it gets more frames only when the scene covers it."""
    first = scene.edit.takes[0].id
    return first if first in scene.covered_takes else None

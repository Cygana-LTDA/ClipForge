"""Key-frame preview of a vertical ad BEFORE the full frames/compose render.

Renders only ~12 chosen frames of the UI layer in one browser session (renderer/frames.js --list),
composites them over the matching frames of <work>/base.mp4 with the same glitch filter compose
uses, and tiles them into <work>/review/preview.png with:
  - the zones covered by the platform interface of every destination of the edit (`destinations`,
    default Reels, Meta Ads, TikTok and Shorts; zones.py) tinted red, darker where more
    destinations cover it (the same mask as review.py's sheet);
  - the action columns of those destinations outlined in yellow;
  - the caption band outlined in cyan: where the probe measured the caption in each take
    (captions.style / takes[].caption / scene.css), or y 1180 of template/overlay.html when no
    rects are available;
  - the estimated head (magenta) and neck (orange) of the take, when base.mp4 exists
    (capface.py: caption over the face or the neck, and the infeasible-position advice);
  - the takes[].redact boxes of the frame outlined in lime (blur) or white (fill), so the plate
    under them can be checked against what had to be hidden;
  - a label with frame number, time, segment and why the frame was picked.
Safe zones are checked on EVERY frame with review.py's rects and rule (safearea.py: the frames
stage's rects.json or a probe-only pass, overflows of 0.2 s or more), so preview and review report
the same captions, cards, CTA and end-card text outside a destination's safe area; a caption
overflow also gets a suggested break (renderer/capfit.js), and any other element the largest box
allowed at its height («em y 860–1240: x 120–760», safearea.free_boxes). All of it goes to
preview.json (`safeZones`, with `freeBoxes`), and so do the caption-over-face/neck warnings
(`captionFace`) and the punch-in check (`punchIn`, capface.punch_in): a takes[].zoom that pushes
the estimated head out of the frame is reported with the largest zoom that keeps it. It only
warns; the render is not changed.
<work>/review/preview.json lists the frames. The full sequence is never rendered here.

Default frames (--sample N, default 12), in priority order: cover frame, start of every take (the cut
frame), the end card shortly after it starts, the end of every scene (the last complete picture of
each card before it leaves, read from the same rects), the last frame and the middle of every glitch
window; then moments anchored with word('R1','...') in the overlay's timeline.js, spread so they are
as far apart as possible. When --sample is too small for the key moments, the preview says which ones
were left out and the smallest --sample that keeps them all (preview.json `leftOut`).

usage: .venv/Scripts/python.exe verticalad/scripts/revisao/preview.py EDIT.json --work DIR
       [--frames 12,40,95 | --sample 12] [--out review/preview.png] [--destinations reels,tiktok]
       [--hook ID]
Needs the overlay folder: build.py EDIT --work DIR --stages words,overlay. --hook previews a hook
version (its folder DIR/hooks/<id>).
When timing.js no longer matches the edit (frame count or takes changed, e.g. after moving a cut)
or timing.js/overlay are missing, the words and overlay stages are run again here, from cached
Whisper words only (words_stage.stage_words cache_only, shared cache of media_cache.py), and the preview
goes on. If a voice take has no cached words, it stops naming those takes and the queued
whisper_lock.py command: the preview never loads Whisper.
"""
import argparse
import json
import math
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import adlib
import capface
import media_tools
import module_home
import safearea
import zones

RENDERER = module_home.MODULE_DIR / "renderer"
W, H = 1080, 1920
ACTION_COLUMN = (940, 1000, 140, 500)          # x, y, w, h: Reels like/comment/share column
CAPTION_BAND = (0, 1120, 1080, 120)            # #cap is centred on y=1180 (template/overlay.html)
MIN_GAP = 4                                    # frames closer than this show the same moment
END_CARD_OFFSET = 10                           # the end card flashes in behind a glitch; ~0.33 s in it is readable
ANCHOR_OFFSET = 0.3                            # UI elements animate in for ~0.25-0.35 s after their anchor word
SCENE_EXIT = 0.35                              # exit of the library's cards (EXIT in template/scenes/core.js)
SCENE_MIN_S = 1.0                              # a unit on screen for less than this is a passing effect, not a scene
SCENE_GAP_S = 1.0                              # a card dimmed under the logo flash (0.95 s) and back is the same scene
THUMB_W = 360
FONTS = ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/segoeui.ttf")

_ANCHOR_RE = re.compile(r"""\bword\(\s*(['"])(.+?)\1\s*,\s*(['"])(.+?)\3\s*(?:,\s*(\d+)\s*)?\)""")


def review_mask() -> str:
    """MASK from review.py, read with ast instead of imported.

    review.py stays the single source of the Reels zones (preview and review sheets must agree),
    but importing it would also import build.py; reading the literal keeps the preview usable and
    testable while those modules are being edited, and fails loudly if MASK stops being a literal.
    """
    import ast
    tree = ast.parse((Path(__file__).with_name("review.py")).read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "MASK" for t in node.targets):
            return ast.literal_eval(node.value)
    raise RuntimeError("review.py has no literal MASK")


def load_timing_js(path: Path) -> dict:
    """window.TIMING = {...}; as written by words_stage.stage_words (module_home.write_js)."""
    return json.loads(path.read_text(encoding="utf-8").split("=", 1)[1].rstrip().rstrip(";"))


def timing_divergence(ed: adlib.Edit, work: Path) -> tuple[str | None, bool]:
    """(why the words/overlay of `work` no longer describe the edit, whether that blocks the
    preview), or (None, False). A different frame count, a missing take or a missing timing.js /
    overlay block it; takes moved with the same frame count only leave the words stale (the
    preview used them silently before, so without cached words this stays a warning)."""
    if not (work / "overlay" / "overlay.html").exists() or not (work / "timing.js").exists():
        return "timing.js ou overlay ausentes", True
    timing = load_timing_js(work / "timing.js")
    if int(timing["frames"]) != ed.total_frames:
        return f"timing.js tem {timing['frames']} quadros e o edit.json dá {ed.total_frames}", True
    missing = [k.id for k in ed.takes if k.id not in timing.get("words", {})]
    if missing:
        return f"timing.js não tem {', '.join(missing)}", True
    saved = [(t["id"], round(t["out"], 3), round(t["src"][0], 4), round(t["src"][1], 4)) for t in timing.get("takes", [])]
    if saved != [(k.id, round(k.out, 3), round(k.start, 4), round(k.end, 4)) for k in ed.takes]:
        return "os trechos do timing.js diferem dos do edit.json", False
    return None, False


def ensure_timing(ed: adlib.Edit, edit_arg: str, root: Path, work: Path, hook: str | None = None) -> dict:
    """timing.js of `work`, regenerated first (words + overlay, cache-only) when it diverges from
    the edit. Frente A, 07/12: after moving cuts timing.js had 1722 frames and the edit 1713, and
    the preview refused until the words stage was run again by hand."""
    why, blocking = timing_divergence(ed, work)
    if why is not None:
        # heavy imports only on this path
        import overlay_folder
        import take_speech
        import words_stage
        from build_cache import workspace_lock
        cache = root / "cache"                        # per-folder legacy cache, as in build.run_build
        missing = take_speech.missing_words(ed, cache)
        if not missing:
            media_tools.log(f"prévia: {why}; regenerando palavras e overlay só do cache, sem Whisper")
            with workspace_lock(root):                # a build of this folder may be writing it
                words_stage.stage_words(ed, work, cache, cache_only=True)
                overlay_folder.stage_overlay(ed, work)
        elif blocking:
            raise SystemExit(f"{why}, e {', '.join(missing)} não têm palavras em cache. Rode a etapa words pela fila do Whisper:\n  "
                             + take_speech.whisper_command(edit_arg, str(root), len(missing)) + (f" --hook {hook}" if hook else ""))
        else:
            media_tools.log(f"! prévia: {why}; {', '.join(missing)} sem palavras em cache: legendas desatualizadas "
                            "até rodar a etapa words pela fila do Whisper")
    return load_timing_js(work / "timing.js")


# ------------------------------------------------------------------ pure helpers (tested without a browser)

def parse_frame_list(text: str) -> list[int]:
    """'12,40 95' -> [12, 40, 95]. Invalid entries are an error, never skipped."""
    out = []
    for s in re.split(r"[\s,]+", text.strip()):
        if not s:
            continue
        if not s.isdigit():
            raise ValueError(f"invalid frame number: {s!r}")
        out.append(int(s))
    if not out:
        raise ValueError("empty frame list")
    return sorted(set(out))


def js_norm(s: str) -> str:
    """Same normalisation as engine.js word(): lower case, letters and digits only."""
    return "".join(c for c in s.lower() if c.isalnum())


def anchors_from_timeline(js: str) -> list[tuple[str, str, int]]:
    """word('R1', 'sumir'[, nth]) calls in a timeline.js, in order of appearance, deduplicated."""
    seen, out = set(), []
    for m in _ANCHOR_RE.finditer(js):
        a = (m.group(2), m.group(4), int(m.group(5) or 1))
        if a not in seen:
            seen.add(a); out.append(a)
    return out


def resolve_anchor(timing: dict, take: str, text: str, nth: int = 1) -> float | None:
    """Start time (output seconds) of the nth matching word, or None (the overlay would throw)."""
    hits = [w for w in timing.get("words", {}).get(take, []) if js_norm(w[0]) == js_norm(text)]
    return hits[nth - 1][1] if len(hits) >= nth else None


def segment_of(timing: dict, frame: int) -> str:
    """'intro', a take id or 'final' for an output frame (compared in frames: timing.js rounds
    times to 4 decimals, so a take starting at frame 529 has out=17.6333 < 529/30)."""
    fps = int(timing["fps"])

    def fr(t):
        return int(round(t * fps))

    if frame < fr(timing["takes"][0]["out"]):
        return "intro"
    for k in timing["takes"]:
        if fr(k["out"]) <= frame < fr(k["end"]):
            return k["id"]
    return "final"


def scene_ends(rects: dict | None, fps: int) -> list[tuple[int, str]]:
    """[(frame, name)]: the last complete picture of every card, from the rects of all frames.

    Read from what the page shows and not from the marks of the scene library, so it also covers the
    cards written by hand in timeline.js and overlays built before this existed. `rects` is
    rects.json's {"<frame>": [[name, role, ...], ...]}. Chips and units that stay under SCENE_MIN_S
    are left out (they would take the budget of the cards); the frame steps back SCENE_EXIT from the
    last visible one, before the exit animation, and never past the scene's first frame."""
    runs: dict[str, list[list[int]]] = {}
    for f in sorted(map(int, rects or {})):
        for unit in rects[str(f)]:
            if unit[1] not in ("ui", "decor") or "chip" in unit[0].lower():
                continue
            seen = runs.setdefault(unit[0], [])
            if seen and f - seen[-1][1] <= SCENE_GAP_S * fps:
                seen[-1][1] = f
            else:
                seen.append([f, f])
    back = int(round(SCENE_EXIT * fps))
    return sorted((max(a, b - back), name) for name, seen in runs.items() for a, b in seen if b - a + 1 >= SCENE_MIN_S * fps)


def key_moments(timing: dict, cover_t: float | None = None, ends=()) -> list[tuple[int, str]]:
    """(frame, reason) of every mandatory moment, most important first, without near duplicates (a
    moment within MIN_GAP of a more important one shows the same picture). `ends`: scene_ends()."""
    fps, total = int(timing["fps"]), int(timing["frames"])

    def fr(t):
        return max(0, min(total - 1, int(round(t * fps))))

    wanted = [(fr(cover_t), "capa")] if cover_t is not None else []
    wanted += [(fr(k["out"]), f"inicio {k['id']}") for k in timing["takes"]]
    wanted.append((min(total - 1, fr(timing["endCard"]) + END_CARD_OFFSET), "tela final"))
    wanted += [(min(total - 1, f), f"fim {name}") for f, name in ends]
    # the end card builds up (tagline, CTA button, link) after its start: the last frame shows the
    # complete CTA, which is the one that must clear the Reels zones
    wanted.append((total - 1, "ultimo quadro"))
    wanted += [(fr((a + b) / 2), "glitch") for a, b in timing.get("glitch", [])]
    out: list[tuple[int, str]] = []
    for f, why in wanted:
        if all(abs(f - p) >= MIN_GAP for p, _ in out):
            out.append((f, why))
    return out


def left_out_line(moments: list[tuple[int, str]], n: int) -> str | None:
    """What a --sample of n leaves out of the key moments, and the one that keeps them all."""
    if len(moments) <= n:
        return None
    out = moments[n:]
    names = ", ".join(f"{why} (#{f})" for f, why in out)
    return (f"{len(out)} de {len(moments)} quadros obrigatórios ficaram de fora com --sample {n}: {names}. "
            f"Use --sample {len(moments)} ou mais para ver todos")


def select_frames(timing: dict, n: int = 12, cover_t: float | None = None, anchors=(), ends=()) -> list[dict]:
    """Pick about n key frames: [{frame, t, reason}] sorted by frame.

    The key moments come first, in the priority of key_moments when n is too small for all of them
    (left_out_line tells what was left out); the rest of the budget goes to timeline anchors chosen
    greedily as far as possible from frames already picked. Frames within MIN_GAP of a picked one
    are dropped as duplicates.
    """
    fps, total = int(timing["fps"]), int(timing["frames"])

    def fr(t):
        return max(0, min(total - 1, int(round(t * fps))))

    picked = key_moments(timing, cover_t, ends)[:n]
    cands = []
    for take, text, nth in anchors:
        t = resolve_anchor(timing, take, text, nth)
        if t is not None:
            cands.append((fr(t + ANCHOR_OFFSET), f"{take} {text}"))
    while len(picked) < n and cands:
        best = max(cands, key=lambda c: min((abs(c[0] - p) for p, _ in picked), default=total))
        cands.remove(best)
        if all(abs(best[0] - p) >= MIN_GAP for p, _ in picked):
            picked.append(best)
    return [{"frame": f, "t": round(f / fps, 3), "reason": why} for f, why in sorted(picked)]


def grid(n: int, max_cols: int = 6) -> tuple[int, int]:
    cols = min(max_cols, max(1, n))
    return cols, math.ceil(n / cols)


def label_text(entry: dict, segment: str) -> str:
    # drawtext would read ':' '%' '\' and quotes as syntax; labels are informative only
    txt = f"#{entry['frame']:04d}  {entry['t']:.2f}s  {segment}  {entry.get('reason', '')}".strip()
    return re.sub(r"[:%\\'\",;\[\]]", " ", txt)


def ff_font(path: str | None) -> str:
    """fontfile= option (with the Windows drive colon escaped) or '' to let fontconfig choose."""
    return f"fontfile='{path.replace(chr(92), '/').replace(':', chr(92) + ':')}':" if path else ""


def action_columns(dests) -> list[tuple]:
    """(x, y, w, h) of the action columns of the selected destinations (Reels and TikTok)."""
    return [(r[0], r[1], r[2] - r[0], r[3] - r[1]) for _, z, r in zones.unsafe_rects(dests) if z == "actions"]


MARK_COLORS = {"caption": "cyan@0.9", "head": "magenta@0.9", "neck": "orange@0.9"}


def frame_marks(entries: list[dict], timing: dict, bands: dict, people: dict) -> list[list[tuple]]:
    """Per key frame: [(kind, (x0, y0, x1, y1))]: the caption band measured in its take
    (capface.caption_bands) and the head and neck estimated on the frame itself
    (capface.frame_boxes, keyed by frame number)."""
    out = []
    for e in entries:
        seg = segment_of(timing, e["frame"])
        marks = []
        if seg in bands:
            y, h = bands[seg]
            marks.append(("caption", (0, y - h // 2 - 10, W, y + h // 2 + 10)))
        p = people.get(e["frame"]) or {}
        for kind in ("head", "neck"):
            if p.get(kind):
                marks.append((kind, tuple(p[kind])))
        out.append(marks)
    return out


REDACT_COLORS = {"blur": "lime@0.95", "fill": "white@0.95"}


def redact_marks(ed: adlib.Edit, entries: list[dict]) -> list[list[tuple]]:
    """Per key frame: [(mode, (x0, y0, x1, y1))] of the takes[].redact regions on it, interpolated like
    the plate (adlib.redact_box_at). A frame of the intro lead belongs to the first take's plate."""
    lead = int(round(ed.lead * ed.fps))
    out = []
    for e in entries:
        marks = []
        for i, k in enumerate(ed.takes):
            f0 = int(round(k.out * ed.fps)) - (lead if i == 0 else 0)
            if k.redact and f0 <= e["frame"] < f0 + k.frames + (lead if i == 0 else 0):
                t = e["frame"] / ed.fps - k.out
                for r in k.redact:
                    x, y, w, h = adlib.redact_box_at(r, t)
                    marks.append((r["mode"], (round(x), round(y), round(x + w), round(y + h))))
        out.append(marks)
    return out


def build_filter(entries: list[dict], fps: int, timing: dict, has_base: bool, font: str | None = None, mask: str | None = None,
                 dests=None, marks: list[list[tuple]] | None = None, redact: list[list[tuple]] | None = None) -> str:
    """filter_complex for: input 0 = base.mp4 (or a grey color source), inputs 1..N = UI PNGs.
    `dests`: destinations whose zones are drawn (default: the four); `mask` overrides the zone fill.
    `marks` (frame_marks, one list per entry): per-frame caption band, head and neck boxes; None
    keeps the fixed band at y 1180 (no rects measured). `redact` (redact_marks, one list per entry):
    the takes[].redact boxes of each frame."""
    dests = zones.destinations_of(dests or zones.DEFAULT_DESTINATIONS)
    mask = mask if mask is not None else zones.mask_filter(dests)
    n = len(entries)
    frames = [e["frame"] for e in entries]
    if frames != sorted(set(frames)):
        raise ValueError("entries must be sorted by frame and unique")
    fo = ff_font(font)
    if has_base:
        sel = "+".join(f"eq(n\\,{f})" for f in frames)
        gl = "+".join(f"between(t,{a},{b})" for a, b in timing.get("glitch", [])) or "0"
        # same glitch as compose_stage.stage_compose, evaluated on the original timestamps (before setpts)
        base = (f"[0]select='{sel}',rgbashift=rh=-14:bh=14:rv=4:enable='{gl}',noise=alls=18:allf=t:enable='{gl}',"
                f"setpts=N/({fps}*TB)[b]")
    else:
        base = f"[0]trim=end_frame={n},setpts=N/({fps}*TB)[b]"
    # frames.js writes fully opaque frames (intro/end card) as rgb24 PNGs: force rgba per input, or
    # concat negotiates rgb24 from the first one and drops the alpha of every frame
    ui = ";".join(f"[{i + 1}]format=rgba[u{i}]" for i in range(n)) + ";" + "".join(f"[u{i}]" for i in range(n)) + \
        f"concat=n={n}:v=1:a=0,setpts=N/({fps}*TB)[o]"
    cx, cy, cw, ch = CAPTION_BAND
    if marks is None:
        band = f"drawbox=x={cx}:y={cy}:w={cw}:h={ch}:color=cyan@0.9:t=5,"
    else:
        band = "".join(f"drawbox=x={b[0]}:y={b[1]}:w={b[2] - b[0]}:h={b[3] - b[1]}:color={MARK_COLORS[kind]}:t=5:enable='eq(n,{i})',"
                       for i, ms in enumerate(marks) for kind, b in ms)
    columns = "".join(f"drawbox=x={ax}:y={ay}:w={aw}:h={ah}:color=yellow@0.95:t=6," for ax, ay, aw, ah in action_columns(dests))
    redact_boxes = "".join(f"drawbox=x={b[0]}:y={b[1]}:w={b[2] - b[0]}:h={b[3] - b[1]}:color={REDACT_COLORS[mode]}:t=4:enable='eq(n,{i})',"
                           for i, ms in enumerate(redact or []) for mode, b in ms)
    labels = ",".join(
        f"drawtext={fo}text='{label_text(e, segment_of(timing, e['frame']))}':x=8:y=8:fontsize=19:fontcolor=white:"
        f"box=1:boxcolor=black@0.7:boxborderw=6:enable='eq(n,{i})'" for i, e in enumerate(entries))
    cols, rows = grid(n)
    names = " ".join(zones.DESTINATIONS[d]["label"] for d in dests)
    lines = [f"vermelho = areas cobertas ({names})", "amarelo = colunas de acoes",
             "ciano = faixa de legenda (y 1180)" if marks is None else "ciano = legenda medida no trecho"]
    if marks is not None and any(kind != "caption" for ms in marks for kind, _ in ms):
        lines.append("magenta = cabeca e laranja = pescoco (estimados)")
    if any(redact or []):
        lines.append("verde-limao = desfoque e branco = tarja (redact)")
    lines += [] if has_base else ["SEM base.mp4 - fundo cinza"]
    if cols < 5:                               # a narrow sheet cannot hold the legend on one line
        legend_h = 14 + 26 * len(lines)
        legend = ",".join(f"drawtext={fo}text='{s}':x=12:y={10 + 26 * i}:fontsize=20:fontcolor=white" for i, s in enumerate(lines))
    else:
        legend_h = 48
        legend = f"drawtext={fo}text='{'    '.join(lines)}':x=12:y=14:fontsize=20:fontcolor=white"
    # overlay keeps the default eof_action (repeat): with shortest/endall the last selected frame
    # was dropped and the sheet came out one thumbnail short
    sheet = (f"[b][o]overlay=format=auto,{mask},"
             f"{columns}"
             f"{band}"
             f"{redact_boxes}"
             f"scale={THUMB_W}:-2,{labels},tile={cols}x{rows}:padding=8:margin=8:color=0x101010,"
             f"pad=iw:ih+{legend_h}:0:{legend_h}:color=0x101010,{legend},format=rgb24[v]")
    return ";".join([base, ui, sheet])


# ------------------------------------------------------------------ main

def find_font() -> str | None:
    return next((f for f in FONTS if Path(f).exists()), None)


def render_ui(html: Path, outdir: Path, fps: int, frames: list[int], rects: Path | None = None,
              browser: list[str] | None = None) -> dict:
    if not module_home.renderer_ready(RENDERER):
        raise SystemExit(module_home.renderer_missing(RENDERER))
    outdir.mkdir(parents=True, exist_ok=True)
    for old in outdir.glob("o_*.png"):        # only our own previous preview frames
        old.unlink()
    r = subprocess.run(["node", str(RENDERER / "frames.js"), str(html), str(outdir), "--fps", str(fps),
                        "--list", ",".join(map(str, frames))] + (["--rects", str(rects)] if rects else []) + (browser or []),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise SystemExit(f"frames.js --list failed ({r.returncode}):\n{r.stdout}\n{r.stderr}")
    summary = json.loads(r.stdout.strip().splitlines()[-1])
    missing = [f for f in frames if not (outdir / f"o_{f:04d}.png").exists()]
    if missing:
        raise SystemExit(f"frames.js did not write frames {missing}")
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("edit", help="edit.json of the video")
    ap.add_argument("--work", required=True, help="work folder of the build (words and overlay done; base is optional)")
    ap.add_argument("--frames", help="explicit frame numbers, e.g. 12,40,95")
    ap.add_argument("--sample", type=int, default=12, help="number of key frames when --frames is not given")
    ap.add_argument("--out", default="review/preview.png", help="relative to --work unless absolute")
    ap.add_argument("--destinations", help="zones to draw and check, e.g. reels,tiktok (default: the edit's destinations)")
    ap.add_argument("--hook", help="preview a hook version (edit.json hooks[]); its folder is WORK/hooks/<id>")
    args = ap.parse_args()
    t_start = time.time()
    ed = adlib.load_edit(args.edit, hook=args.hook)
    dests = zones.parse_destinations(args.destinations) or zones.destinations_of(ed)
    root = Path(args.work).resolve()
    work = root / "hooks" / ed.hook["id"] if ed.hook else root
    html = work / "overlay" / "overlay.html"
    timing = ensure_timing(ed, args.edit, root, work, args.hook)
    for k in ed.takes:                         # adlib.resolve (cover anchor) reads the take words
        k.words = [{"text": w[0], "start": w[1], "end": w[2]} for w in timing["words"][k.id]]
    fps, total = int(timing["fps"]), int(timing["frames"])

    rv = work / "review"; rv.mkdir(exist_ok=True)
    # Safe zones on EVERY frame, with review.py's rects and rule (safearea): the key frames alone
    # missed the full width of caption groups (Pixel 07/12: +9 px here, +86 px in the review). Read
    # before choosing the frames, because the end of each scene comes from the same rects.
    zone_warnings: list[str] = []
    all_rects = safearea.load_rects(ed, work, rv, zone_warnings, RENDERER)
    left_out = None
    if args.frames:
        frames = parse_frame_list(args.frames)
        bad = [f for f in frames if f >= total]
        if bad:
            raise SystemExit(f"frames {bad} are past the last frame ({total - 1})")
        entries = [{"frame": f, "t": round(f / fps, 3), "reason": ""} for f in frames]
    else:
        if args.sample < 1:
            raise SystemExit("--sample must be >= 1")
        cover = ed.data.get("cover")
        cover_t = adlib.resolve(ed, cover["at"]) if cover else None
        tl = work / "overlay" / "timeline.js"
        anchors = anchors_from_timeline(tl.read_text(encoding="utf-8")) if tl.exists() else []
        ends = scene_ends((all_rects or {}).get("rects"), fps)
        entries = select_frames(timing, args.sample, cover_t, anchors, ends)
        left_out = left_out_line(key_moments(timing, cover_t, ends), args.sample)
    frames = [e["frame"] for e in entries]
    media_tools.log(f"preview frames: {frames}")
    if left_out:
        media_tools.log("! prévia: " + left_out)

    ovdir = rv / "preview-frames"
    t0 = time.time()
    rects_path = rv / "preview-rects.json"
    summary = render_ui(html, ovdir, fps, frames, rects_path, adlib.browser_args(ed))
    t_render = time.time() - t0
    violations, zone_lines = safearea.check(ed, all_rects, dests) if all_rects is not None else ([], [])
    caption_fit = safearea.caption_advice(ed, work, dests, violations) if all_rects is not None else []
    # the largest box allowed at the height of each card that leaves the safe area (2026-12-09)
    free = safearea.free_boxes(all_rects, violations, dests, ed.fps) if all_rects is not None else []
    for line in zone_warnings:
        media_tools.log("! " + line)
    for line in zone_lines + caption_fit + safearea.free_box_lines(free):
        media_tools.log("prévia: " + line)
    # caption groups over captions.maxWords (`|` groups are never split by the words stage)
    import capstyle
    group_words, group_lines = capstyle.max_words_report(ed, work)
    for line in group_lines:
        media_tools.log("prévia: " + line)

    # caption over the face or the neck (capface.py), on a few frames of base.mp4 per take
    if all_rects is not None:
        face_report = capface.check(ed, work, all_rects, dests)
    else:
        face_report = {"checked": False, "reason": "sem rects.json", "takes": [], "lines": []}
    if not face_report["checked"]:
        media_tools.log(f"! legenda × rosto não conferida: {face_report['reason']}")
    for line in face_report["lines"] + face_report.get("confirmed", []):
        media_tools.log("prévia: " + line)
    # punch-in × head (capface.punch_in): IRISAC 09/12, zoom 1.12 on R7 cut the top of the head
    punch = capface.punch_in(ed, work)
    if not punch["checked"]:
        media_tools.log(f"! punch-in × cabeça não conferido: {punch['reason']}")
    for line in punch["lines"]:
        media_tools.log("prévia: " + line)
    marks = None
    if all_rects is not None:
        bands = capface.caption_bands(ed, all_rects)
        by_take: dict[str, list[int]] = {}
        for e in entries:
            seg = segment_of(timing, e["frame"])
            if seg in bands:
                by_take.setdefault(seg, []).append(e["frame"])
        # a frame's own boxes are drawn only where the take's check found the person (the wood
        # of a skull close-up passes the skin test in that one frame)
        heads = {e["take"]: e["head"] for e in face_report["takes"] if e["head"]}
        people = {f: p for f, p in capface.frame_boxes(ed, work, {t: fs for t, fs in by_take.items() if t in heads}).items()
                  if capface.gap(p["face"], heads[segment_of(timing, f)]) < 0}
        marks = frame_marks(entries, timing, bands, people)

    base = work / "base.mp4"
    has_base = base.exists()
    if has_base:
        inputs = ["-i", str(base)]
    else:
        media_tools.log(f"! {base} not found: compositing over dark grey (run --stages base for the real plate)")
        inputs = ["-f", "lavfi", "-i", f"color=c=0x2a2a2a:s={W}x{H}:r={fps}"]
    for f in frames:
        inputs += ["-i", str(ovdir / f"o_{f:04d}.png")]
    out = Path(args.out)
    out = out if out.is_absolute() else work / out
    out.parent.mkdir(parents=True, exist_ok=True)
    t1 = time.time()
    redact = redact_marks(ed, entries)
    media_tools.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", build_filter(entries, fps, timing, has_base, find_font(), dests=dests,
                                                                                         marks=marks, redact=redact),
                     "-map", "[v]", "-frames:v", "1", "-update", "1", str(out)])
    t_compose = time.time() - t1

    report = {"edit": str(ed.path), "work": str(work), "fps": fps, "totalFrames": total, "base": str(base) if has_base else None,
              "png": str(out), "frames": [{**e, "segment": segment_of(timing, e["frame"])} for e in entries],
              "leftOut": left_out,
              "seconds": {"render": round(t_render, 2), "compose": round(t_compose, 2), "total": round(time.time() - t_start, 2)},
              "browserSessions": summary.get("sessions"),
              "safeZones": {"destinations": list(dests), "checked": all_rects is not None, "frames": "all",
                            "violations": violations, "captionFit": caption_fit, "freeBoxes": free},
              "captionFace": face_report,
              "punchIn": punch,
              "captionGroups": group_words,
              "redact": [{"frame": e["frame"], "boxes": [{"mode": m, "box": list(b)} for m, b in ms]}
                         for e, ms in zip(entries, redact) if ms]}
    (out.with_suffix(".json")).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    media_tools.log(f"wrote {out} ({len(frames)} frames; UI {t_render:.1f} s, compose {t_compose:.1f} s, total {time.time() - t_start:.1f} s)")


if __name__ == "__main__":
    sys.exit(main())

"""The FFmpeg filters of one take's plate: reframe, colour, sharpening and punch-in, hidden areas (takes[].redact) and
layers (takes[].layers). Only text: take_plates.py runs them.
"""
import dataclasses
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import adcolor
import adlib
import module_home
import scene_mask
from layer_plan import LayerPlan, normalize_filters

FREEZE_LOOP = "loop=loop=-1:size=1:start=0"
PLATE_X264 = ["-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p"]


def take_video_filter(ed: adlib.Edit, k: adlib.Take, tonemap: bool, *, grade=None, colour: adcolor.Colour | None = None) -> str:
    """The -vf of one take's plate. v1 keeps the exact graph it always had (tests compare it byte
    for byte with the approved deliveries); v2 prepends the source normalization and uses the take's
    effective frame (global frame overridden field by field by takes[].frame). `colour`: the choice of
    adcolor.plate, when the caller already made it for other frames of the ad."""
    colour = colour or adcolor.plate(ed, k, tonemap, grade=grade)
    return ",".join(reframe_filters(ed, k, colour) + finish_filters(ed, k, colour))


def reframe_filters(ed: adlib.Edit, k: adlib.Take, colour: adcolor.Colour) -> list[str]:
    """The take's image in ordinary colour, cut to 1080x1920."""
    fr = k.frame
    scale, cx, cy = float(fr["scale"]), int(fr["cropX"]), int(fr["cropY"])
    # v1: the source is decoded with its rotation applied (1080x1920 for the iPhone take) and
    # frame.scale is relative to that decoded size
    return ((normalize_filters(ed.fps) if ed.version >= 2 else []) + ([colour.under] if colour.under else [])
            + [f"scale=iw*{scale}:ih*{scale}:flags=lanczos", f"crop=1080:1920:{cx}:{cy}"])


def finish_filters(ed: adlib.Edit, k: adlib.Take, colour: adcolor.Colour) -> list[str]:
    """What acts on the finished frame, the look first."""
    # a held picture under a colour that moves is repeated before the colour, not after it
    vf = ([FREEZE_LOOP] if colour.moving and k.video_freeze else []) + [colour.look, "unsharp=5:5:0.4"]
    if ed.version < 2:
        vf.append(f"fps={ed.fps}")
    if abs(k.zoom - 1.0) > 1e-3:
        fx, fy = k.frame["face"]
        # punch-in centred on the take's face so the face stays put while the frame changes size
        w, h = int(round(1080 * k.zoom / 2) * 2), int(round(1920 * k.zoom / 2) * 2)
        vf += [f"scale={w}:{h}:flags=lanczos", f"crop=1080:1920:{int(fx * k.zoom - fx)}:{int(fy * k.zoom - fy)}"]
    return vf + ["setsar=1"]


# ------------------------------------------------------------------ takes[].redact

# Strong enough that text and icons of a phone or console screen cannot be read: three box passes
# of radius 40 approximate a Gaussian of sigma ~40 px. The chroma planes of yuv420p are half size,
# hence half the radius (boxblur rejects a chroma radius above half the chroma plane).
REDACT_BLUR = "boxblur=luma_radius=40:luma_power=3:chroma_radius=20:chroma_power=3"
REDACT_FILL_FALLBACK = "#000000"


def redact_fill_color(ed: adlib.Edit) -> str:
    """Default colour of a `fill` region: the kit's dark background (`bg`, after edit `colors`
    overrides), else black. Read here because the plate stage does not otherwise load the kit."""
    try:
        kit = json.loads((module_home.BRANDS_DIR / ed.data["brand"] / "brand.json").read_text(encoding="utf-8"))
        colors = {**kit.get("colors", {}), **(ed.data.get("colors") or {})}
    except (OSError, KeyError, TypeError, ValueError):
        return REDACT_FILL_FALLBACK
    bg = colors.get("bg")
    return bg if isinstance(bg, str) and adlib.HEX_COLOR.match(bg) else REDACT_FILL_FALLBACK


def _keyed_expr(keys: list[dict], value, lead_frames: int, fps: int) -> str:
    """FFmpeg expression of a keyframed value in the plate time `t` (redact_filter restarts it at 0 on
    the plate's first frame, so frame n is at t = n / fps and shows take time t - lead_frames / fps):
    the first key before it, linear between keys, the last key after it, i.e. adlib.redact_box_at.
    A flat sum of gated segments instead of nested if(): it stays shallow for 120 keys, and since the
    function is continuous a frame exactly on a key boundary gets the same value from either side."""
    pts = [(lead_frames / fps + k["at"], value(k["box"])) for k in keys]
    if len(pts) == 1:
        return f"{pts[0][1]:.3f}"
    terms = [f"lt(t,{pts[0][0]:.6f})*{pts[0][1]:.3f}"]
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        terms.append(f"gte(t,{t0:.6f})*lt(t,{t1:.6f})*({v0:.3f}+({v1 - v0:.4f})*(t-{t0:.6f})/{t1 - t0:.6f})")
    terms.append(f"gte(t,{pts[-1][0]:.6f})*{pts[-1][1]:.3f}")
    return "round(" + "+".join(terms) + ")"


def redact_filter(k: adlib.Take, lead_frames: int, fps: int, fill: str = REDACT_FILL_FALLBACK) -> str:
    """Filtergraph appended to a plate's -vf (after its last filter, so it acts on the 1080x1920
    output frame) that hides every takes[].redact region, or "" when the take has none.

    FFmpeg's crop and drawbox evaluate w/h once, so a box that changes size cannot be cut out
    directly. Each region instead builds a grey mask per frame from three overlays whose x/y are
    per-frame expressions (eval=frame): white from (x0, y0) to the bottom-right corner, then black
    from x1 to the right and from y1 down, leaving white exactly on [x0, x1) x [y0, y1). The blurred
    (or filled) copy of the plate gets that mask as alpha and is overlaid on the plate, so pixels
    outside the box are the plate's own (alpha 0) and the box can move and resize freely.

    Timing: overlay's `n` is not a stable frame index (FFmpeg 9.1 evaluates it 1-based behind
    framesync, one frame ahead of the docs), and a plate's own timestamps need not start at 0 (the
    freeze loop, an input seek), so the graph first restamps the plate as setpts=N/(fps*TB) and the
    expressions read `t`. Every branch comes from that one restamped stream, so the overlays and
    alphamerge pair the same frames."""
    if not k.redact:
        return ""
    graph = []
    for i, r in enumerate(k.redact):
        # the first region continues the plate's chain, restamped (see Timing above)
        src = f"setpts=N/({fps}*TB)," if i == 0 else f"[rdp{i}]"
        nxt = "" if i == len(k.redact) - 1 else f"[rdp{i + 1}]"
        keys = r["keys"]
        x0 = _keyed_expr(keys, lambda b: b[0], lead_frames, fps)
        y0 = _keyed_expr(keys, lambda b: b[1], lead_frames, fps)
        x1 = _keyed_expr(keys, lambda b: b[0] + b[2], lead_frames, fps)
        y1 = _keyed_expr(keys, lambda b: b[1] + b[3], lead_frames, fps)
        layer = REDACT_BLUR if r["mode"] == "blur" else \
            f"drawbox=x=0:y=0:w=iw:h=ih:color=0x{r.get('color', fill).lstrip('#')}:t=fill"
        graph += [
            f"{src}split=3[rdb{i}][rdl{i}][rdm{i}]",
            f"[rdl{i}]{layer}[rdL{i}]",
            f"[rdm{i}]format=gray,lut=c0=0,split=4[rdk{i}][rdw{i}][rdx{i}][rdy{i}]",
            f"[rdw{i}]lut=c0=255[rdW{i}]",
            f"[rdk{i}][rdW{i}]overlay=x='{x0}':y='{y0}':eval=frame:format=yuv444[rdma{i}]",
            f"[rdma{i}][rdx{i}]overlay=x='{x1}':y=0:eval=frame:format=yuv444[rdmb{i}]",
            f"[rdmb{i}][rdy{i}]overlay=x=0:y='{y1}':eval=frame:format=yuv444,format=gray[rdM{i}]",
            f"[rdL{i}][rdM{i}]alphamerge[rdA{i}]",
            f"[rdb{i}][rdA{i}]overlay=x=0:y=0{nxt}",
        ]
    return ";".join(graph)


# ------------------------------------------------------------------ takes[].layers

LAYER_PLATE_VERSION = "layers-v1"


def take_filter_parts(ed: adlib.Edit, k: adlib.Take, tonemap: bool, colour: adcolor.Colour | None = None) -> tuple[list[str], list[str]]:
    """take_video_filter of a v2 take split where the layers go: `pre` normalizes, tonemaps, scales
    and crops the take's image to 1080x1920; `post` is the grade, the sharpening and the punch-in.
    The layers are composed between them, so the take's `grade` (vignette included) and zoom act on
    the whole composite, as they did on the hand-made Cygana plates of 07/12."""
    colour = colour or adcolor.plate(ed, k, tonemap, split=True)
    return reframe_filters(ed, k, colour), ",".join(finish_filters(ed, k, colour)).split(",")


def layered_graph(ed: adlib.Edit, k: adlib.Take, tonemap: bool, plans: list[LayerPlan], redact_vf: str,
                  front: "scene_mask.SceneMask | None" = None, colour: adcolor.Colour | None = None) -> str:
    """-filter_complex of a plate with layers: [0:v] through `pre` (and the freeze loop), each layer
    overlaid at its x, y, then `post` and takes[].redact; the result is [v]. `front`: the room's own
    furniture goes back over the last cut-out person, under any plain layer above her; its mask is the input
    after the layers'."""
    colour = colour or adcolor.plate(ed, k, tonemap, split=True)
    held = dataclasses.replace(colour, moving=False)      # the picture is held below, before the layers
    pre, post = take_filter_parts(ed, k, tonemap, held)
    graph = [f"[0:v]{','.join(pre)}{',' + FREEZE_LOOP if k.video_freeze else ''},setpts=PTS-STARTPTS{',split[b0][room]' if front else '[b0]'}"]
    person = max((j for j, p in enumerate(plans) if p.matte), default=None) if front else None
    for j, p in enumerate(plans):
        graph.append(p.chain())
        if p.contact:                     # on the floor of the room, under the person
            graph.append(f"{p.contact_chain()};[b{j}][S{p.i}]overlay=x=0:y=0:format=yuv444[bs{j}]")
        graph.append(f"[b{'s' if p.contact else ''}{j}][L{p.i}]overlay=x={p.at[0]}:y={p.at[1]}:format=yuv444[{'p' if j == person else 'b'}{j + 1}]")
        if j == person:
            graph.append(scene_mask.merge_chain(f"p{j + 1}", "room", 1 + sum(p.inputs.count("-i") for p in plans), f"b{j + 1}"))
    tail = f"[b{len(plans)}]format=yuv420p,{','.join(post)}"
    graph.append(f"{tail},{redact_vf}[v]" if redact_vf else f"{tail}[v]")
    return ";".join(graph)


def plate_join(ed: adlib.Edit) -> str:
    """The filters of a plate on its way into the concat of the base. The black of the opening names no matrix and the plates name BT.709, so
    FFmpeg converts every plate from one to the other there, while the delivery is marked BT.709: the picture loses some levels (measured: 1.6 on
    average). The ads made before keep that, byte by byte. With a clipforge.grade the plate enters unnamed too and its values pass untouched."""
    return "setsar=1,setparams=colorspace=unknown" if adcolor.is_document(ed.data.get("grade")) else "setsar=1"

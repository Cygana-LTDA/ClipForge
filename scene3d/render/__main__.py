"""python -m scene3d.render --document SCENE.json --profile N3 [--frames 0,40 | --range 0:96 | --takes R2]
                           [--edit EDIT.json] [--words WORDS.json] [--out DIR] [--no-audio]
                           [--clean-plate] [--no-queue] [--no-cache] [--timeout S] [--encoder auto|h264_amf|libx264]
python -m scene3d.render compare A.json B.json

Renders one profile of the preview ladder (N1-N7, or the aliases sketch, animatic, look, proof,
segment, draft, delivery) and prints the result manifest's path:

- N1, N3, N4: the chosen frames as PNG in <out>/<scene>-<profile>/, with the SHA-256 of each file
  and of its decoded pixels;
- N2, N5, N6, N7: an MP4 (<out>/<scene>-<profile>[-first-end].mp4), rendered one chunk per take
  (cached by take hash; --takes renders only those takes, consecutive in the scene). The N2 gets
  the takes' sound from the edit.json (--no-audio for a silent animatic).

The document is validated, the builder input written (<out>/<scene>-<profile>.input.json), the
job waits in the machine's render queue (preview = short job; N6/N7 = one turn per take) unless
--no-queue, and the cache (%USERPROFILE%\\.cache\\clipforge\\scene3d-cache) skips frames and
chunks already rendered unless --no-cache. --edit replaces the document's timing.edit; --words is
the ad build's words.json, needed by events anchored to a word.

--clean-plate renders the room without the filmed person's shadow, as <scene>-<profile>-clean-plate,
with `cleanPlate: true` in the manifest: never for the delivery (N7), an approval or the ad.

compare: compares two manifests of the same profile frame by frame (exact pixel hash for the
Workbench profiles, the tolerance of registry.FRAME_TOLERANCE for the others).

Exit: 0 ok; 1 render failed; 2 invalid input; 3 compare found a difference; 130 cancelled.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from scene3d.person import MATTE_HELP
from scene3d.validate.issues import ValidationFailed


def _ints(text: str, sep: str) -> list[int]:
    try:
        return [int(x) for x in text.split(sep) if x.strip() != ""]
    except ValueError:
        raise argparse.ArgumentTypeError(f"números separados por {sep!r}: {text}") from None


def compare_manifests(a: Path, b: Path) -> dict:
    from scene3d.validate import registry as R
    from . import images
    ma, mb = (json.loads(Path(p).read_text(encoding="utf-8")) for p in (a, b))
    pid = ma["profile"]["id"]
    if mb["profile"]["id"] != pid:
        raise ValueError(f"perfis diferentes: {pid} e {mb['profile']['id']}")
    mode = R.PROFILES[pid]["determinism"]
    if "mp4" in ma:
        # range profiles keep only the pixel hashes of each chunk's frames: exact comparison
        ha = [f["pixelSha256"] for c in ma["chunks"] for f in c["frames"]]
        hb = [f["pixelSha256"] for c in mb["chunks"] for f in c["frames"]]
        same = sum(x == y for x, y in zip(ha, hb))
        return {"profile": pid, "mode": "hash", "frames": len(ha), "identical": same,
                "ok": ha == hb if mode == "exact" else None}
    fb = {f["frame"]: f for f in mb["frames"]}
    rows = []
    for f in ma["frames"]:
        other = fb.get(f["frame"])
        if other is None:
            rows.append({"frame": f["frame"], "ok": False, "missing": True})
            continue
        rows.append({"frame": f["frame"], **images.compare(Path(f["file"]), Path(other["file"]), mode)})
    return {"profile": pid, "mode": mode, "frames": rows, "ok": all(r["ok"] for r in rows)}


def cancel_on_signals() -> None:
    """Every way to cancel the render takes the same cleanup path (exit 130). Ctrl+C raises
    KeyboardInterrupt by itself; SIGBREAK (Ctrl+Break, or the CTRL_BREAK_EVENT a parent sends to a
    render it started in its own process group: a parent cannot send Ctrl+C to another group) and
    SIGTERM would end Python at once, skipping the `finally` blocks: Blender left running on the GPU
    outside the queue, the .partial folder left behind and the queue turn dropped only when the dead
    process is noticed. They raise the same KeyboardInterrupt, so pipeline.render kills Blender
    (blender.py), removes the partial folder and gives the queue turn back, while the chunks already
    promoted stay in the cache (docs/index.html#cenario-3d-memoria). A hard kill
    (TerminateProcess) still cannot run any of it."""
    import signal

    def cancel(signum, _frame):
        raise KeyboardInterrupt(f"sinal {signum}")

    for name in ("SIGBREAK", "SIGTERM"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), cancel)


def main(argv=None) -> int:
    from .queue import utf8_stdio
    utf8_stdio()
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["compare"]:
        ap = argparse.ArgumentParser(prog="python -m scene3d.render compare")
        ap.add_argument("a", type=Path)
        ap.add_argument("b", type=Path)
        args = ap.parse_args(argv[1:])
        res = compare_manifests(args.a, args.b)
        print(json.dumps(res, indent=1, ensure_ascii=False, default=str))
        return 0 if res["ok"] in (True, None) else 3
    ap = argparse.ArgumentParser(prog="python -m scene3d.render", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--document", type=Path, required=True)
    ap.add_argument("--profile", required=True)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--frames", type=lambda t: _ints(t, ","))
    g.add_argument("--range", dest="range_", type=lambda t: _ints(t, ":"))
    # F3: only these takes (consecutive; N2, N5, N6, N7) and the N2 animatic without sound
    g.add_argument("--takes", type=lambda t: [x.strip() for x in t.split(",") if x.strip()])
    ap.add_argument("--no-audio", action="store_true")
    ap.add_argument("--edit", type=Path)
    ap.add_argument("--words", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--assets-root", type=Path)
    ap.add_argument("--no-queue", action="store_true")
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--timeout", type=float)
    ap.add_argument("--encoder", choices=("auto", "h264_amf", "libx264"), default="auto")
    # F2: the person's matte when the edit's "auto" has none in the ad's cache, and the approval
    # file the delivery (N7) checks (default <document>.approval.json)
    ap.add_argument("--matte", action="append", metavar="TAKE=PASTA", help=MATTE_HELP)
    ap.add_argument("--approval", type=Path)
    ap.add_argument("--clean-plate", action="store_true")
    args = ap.parse_args(argv)
    from scene3d.person.footage import env_overrides
    from .pipeline import RenderError, Request, render
    try:
        matte = env_overrides(args.matte)
    except ValueError as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    req = Request(document=args.document, profile=args.profile, out_dir=args.out, frames=args.frames,
                  range_=args.range_, words=args.words, edit=args.edit, assets_root=args.assets_root,
                  queue=not args.no_queue, cache=not args.no_cache, timeout=args.timeout, encoder=args.encoder,
                  log=lambda msg: print(msg, flush=True), matte=matte, approval=args.approval,
                  takes=args.takes, audio=not args.no_audio, clean_plate=args.clean_plate)
    try:
        manifest = render(req)
    except KeyboardInterrupt:
        print("cancelado: os arquivos parciais foram apagados", file=sys.stderr)
        return 130
    except ValidationFailed as e:
        print(e, file=sys.stderr)
        return 2
    except ValueError as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    except RenderError as e:
        print(f"erro {e.code}: {e}", file=sys.stderr)
        return 1
    if "mp4" in manifest:
        print(f"MP4: {manifest['mp4']} (sha256 {manifest['sha256']})")
    else:
        for f in manifest["frames"]:
            print(f"quadro {f['frame']}: {f['file']} (pixels {f['pixelSha256'][:16]}…{' cache' if f['cached'] else ''})")
    print(f"{manifest['seconds']:.1f} s")
    return 0


if __name__ == "__main__":
    # only as a command: main() called in-process (tests, the boards) keeps its caller's handlers
    cancel_on_signals()
    sys.exit(main())

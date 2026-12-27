"""How far do two renders of the same interface differ? (docs/index.html#composicoes-verticais)

Chrome is not an exact function of t: antialiased edges and gradients change by a level or two from
one session to another. This renders the same frames twice (one session, then two, as the workers of
frames.js split a video) in up to three browser configurations (renderer/determinism.cjs) and compares
the two renders over a mid grey: PSNR of the worst frame, largest difference of a channel, how many
frames are identical, and the time per frame. It also compares each configuration with the current
one: what a switch would change in the videos already approved. It decides nothing: frames.js keeps its configuration
until a number justifies the change.

usage: .venv/Scripts/python.exe verticalad/scripts/revisao/frame_determinism.py OVERLAY.html --out DIR
Takes one short render turn of the machine queue. Writes DIR/determinism.json and the PNGs.
"""
import argparse
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import module_home
from render_lock import SHORT, BuildTurns

RENDERER = module_home.MODULE_DIR / "renderer"
W, H = 1080, 1920
SHELL_ROOT = Path(os.environ.get("USERPROFILE", str(Path.home()))) / ".cache" / "clipforge" / "chrome-headless-shell"


def shell_path() -> Path | None:
    """The chrome-headless-shell the animation engine installed (browser.json), never downloaded here."""
    try:
        exe = Path(json.loads((SHELL_ROOT / "browser.json").read_text(encoding="utf-8"))["executable"]["path"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return exe if exe.is_file() else None


def over_grey(png: Path) -> np.ndarray:
    """The frame as the viewer would see it over a flat background (float, h x w x 3): a colour
    difference under alpha 0 is invisible and must not count."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(png), "-f", "rawvideo", "-pix_fmt", "rgba", "-"], capture_output=True)
    if r.returncode != 0 or len(r.stdout) != W * H * 4:
        raise RuntimeError(f"{png}: unreadable frame ({r.stderr.decode(errors='replace')[-300:]})")
    px = np.frombuffer(r.stdout, np.uint8).reshape(H, W, 4).astype(np.float32)
    alpha = px[..., 3:] / 255
    return px[..., :3] * alpha + 128 * (1 - alpha)


def difference(a: np.ndarray, b: np.ndarray) -> dict:
    d = np.abs(a - b)
    mse = float((d ** 2).mean())
    return {"psnr": None if mse == 0 else round(10 * math.log10(255 ** 2 / mse), 1), "max": round(float(d.max()), 1),
            "pixels": int((d.max(axis=2) >= 1).sum())}


def compare(a: Path, b: Path, frames: list[int]) -> dict:
    """Two folders with the same frames. psnr None = identical pictures."""
    rows = [{"frame": f, **difference(*(over_grey(d / f"o_{f:04d}.png") for d in (a, b)))} for f in frames]
    changed = [r for r in rows if r["psnr"] is not None]
    return {"identical": len(rows) - len(changed), "frames": len(rows),
            "worstPsnr": min((r["psnr"] for r in changed), default=None),
            "maxDifference": max(r["max"] for r in rows), "perFrame": rows}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("overlay", help="overlay.html of a work folder (build.py --stages words,overlay)")
    ap.add_argument("--out", required=True, help="folder for the PNGs and determinism.json")
    ap.add_argument("--frames", type=int, default=20, help="frames compared, spread over the video (default: %(default)s)")
    ap.add_argument("--configs", default="current,software,shell",
                    help="configurations of renderer/determinism.cjs (default: %(default)s; shell only runs if it is installed)")
    args = ap.parse_args()
    if not module_home.renderer_ready(RENDERER):
        raise SystemExit(module_home.renderer_missing(RENDERER))
    overlay, out = Path(args.overlay).resolve(), Path(args.out).resolve()
    timing = json.loads((overlay.parent / "timing.js").read_text(encoding="utf-8").split("=", 1)[1].rstrip().rstrip(";"))
    total, n = int(timing["frames"]), max(2, args.frames)
    frames = sorted({round(i * (total - 1) / (n - 1)) for i in range(n)})
    out.mkdir(parents=True, exist_ok=True)
    shell = shell_path()
    cmd = ["node", str(RENDERER / "determinism.cjs"), str(overlay), str(out), "--fps", str(timing["fps"]),
           "--list", ",".join(map(str, frames)), "--configs", args.configs, *(["--shell", str(shell)] if shell else [])]
    turns = BuildTurns("determinismo dos quadros", SHORT, render_turns=1, memory_label="determinism")     # other program, a few frames
    with turns:
        turns.begin("frames", render=True)
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        turns.end()
    if r.returncode != 0:
        raise SystemExit(f"determinism.cjs failed ({r.returncode}): {r.stderr[-1500:]}")
    report = {"overlay": str(overlay), "frames": frames, "configs": json.loads(r.stdout.strip().splitlines()[-1])}
    for name, info in report["configs"].items():
        if "skipped" not in info:
            info.update(compare(out / name / "a", out / name / "b", frames))
            if name != "current" and "current" in report["configs"]:
                # what switching to this configuration would change in a video already approved
                info["againstCurrent"] = compare(out / "current" / "a", out / name / "a", frames)
            print(f"{name}: {info['identical']}/{info['frames']} quadros idênticos; pior PSNR "
                  f"{info['worstPsnr'] or 'infinito'} dB; maior diferença {info['maxDifference']:g}; "
                  f"{info['secondsPerFrame']:.2f} s por quadro ({info['browser']})")
            if "againstCurrent" in info:
                c = info["againstCurrent"]
                print(f"  contra a atual: {c['identical']}/{c['frames']} idênticos; pior PSNR {c['worstPsnr'] or 'infinito'} dB; "
                      f"maior diferença {c['maxDifference']:g}")
        else:
            print(f"{name}: não medido ({info['skipped']})")
    (out / "determinism.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

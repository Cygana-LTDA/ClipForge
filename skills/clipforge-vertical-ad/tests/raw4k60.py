"""Synthetic phone raw: 3840x2160 at 60 fps, HEVC Main 10, HLG BT.2020, -90 degree display matrix,
variable frame times and AAC. Everything comes from FFmpeg's lavfi: nothing is downloaded and no user
media is involved.

It stands in for an iPhone 4K60 HDR take (item 15 of the 30/11 batch: the real one is not on this
machine). What it does not imitate: Dolby Vision metadata, real detail and the phone's own HEVC encoder.

usage: python skills/clipforge-vertical-ad/tests/raw4k60.py OUT.mov [--seconds 20]
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

W, H, FPS = 3840, 2160, 60
BITRATE = "50M"             # about what a phone writes at 4K60 HEVC
# Flat patches, 8-bit SDR BT.709 before the conversion to HLG, in the CODED (landscape) picture. The
# phone was upright, so the coded left edge is the top of the displayed picture.
PATCHES = {"red": (0, 0, 640, 2160, (200, 30, 30)),            # -> a band across the top
           "white": (1000, 300, 600, 600, (235, 235, 235)),
           "grey": (1000, 1260, 600, 600, (120, 120, 120)),
           "skin": (2000, 780, 600, 600, (219, 153, 123))}


def shown(name: str) -> tuple[int, int]:
    """Centre of a patch in the displayed 2160x3840 picture: (x, y) -> (H - y, x), a clockwise turn."""
    x, y, w, h, _ = PATCHES[name]
    return H - (y + h // 2), x + w // 2


def make(out: Path, seconds: float = 20.0) -> Path:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    boxes = ",".join(f"drawbox=x={x}:y={y}:w={w}:h={h}:color=0x{r:02x}{g:02x}{b:02x}:t=fill"
                     for x, y, w, h, (r, g, b) in PATCHES.values())
    # A moving stripe, so no two frames are equal. HLG with 203-nit SDR white, as ITU-R BT.2408.
    vf = (f"[0:v]{boxes}[still];[still][1:v]overlay=x='mod(n*16,{W})':y={H - 160}:shortest=1,"
          "scale=in_color_matrix=bt709:out_color_matrix=bt709,format=yuv444p,"
          # sensor noise: a clean picture compresses to nothing and would decode far too fast
          "noise=alls=8:allf=t,format=yuv444p10le,"
          "setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv,"
          "zscale=t=linear:npl=203,format=gbrpf32le,"
          "zscale=p=bt2020:t=arib-std-b67:m=bt2020nc:r=tv:npl=203,format=yuv420p10le,"
          # the phone drops a frame now and then: the time line stays, the frame rate varies
          "select='not(eq(mod(n,97),50))'[v]")
    tmp = out.with_name(out.stem + ".coded.mov")
    run = lambda *cmd: subprocess.run(["ffmpeg", "-v", "error", "-y", *cmd], check=True)
    run("-f", "lavfi", "-i", f"color=0x303840:s={W}x{H}:r={FPS}:d={seconds}",
        "-f", "lavfi", "-i", f"color=0x40a0e0:s=200x80:r={FPS}:d={seconds}",
        "-f", "lavfi", "-i", f"aevalsrc='0.2*sin(2*PI*140*t)*gt(mod(t,2),0.5)':s=48000:d={seconds}",
        "-filter_complex", vf, "-map", "[v]", "-map", "2:a", "-fps_mode", "vfr", "-c:v", "libx265", "-preset", "ultrafast", "-b:v", BITRATE, "-tag:v", "hvc1",
        "-x265-params", "log-level=error:colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc:range=limited",
        "-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc", "-color_range", "tv",
        "-video_track_timescale", "600", "-c:a", "aac", "-b:a", "128k", str(tmp))
    try:
        run("-display_rotation:v:0", "-90", "-i", str(tmp), "-map", "0", "-c", "copy", "-tag:v", "hvc1", str(out))
    finally:
        tmp.unlink(missing_ok=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out")
    ap.add_argument("--seconds", type=float, default=20.0)
    a = ap.parse_args()
    print(make(Path(a.out), a.seconds))

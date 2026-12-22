"""Stand-in for Blender + scene3d/builder/main.py in the render tests: same command tail
(`-- --input <file>`), same protocol (SCENE3D lines, result.json, exit codes), plain PNGs whose
colour depends on the frame and the room's take hash. FAKE_BUILDER_MODE changes the behaviour:

- ok (default);
- fail-after:N  renders N frames then exits 3 with an error in result.json;
- hang          sleeps (the timeout must kill it);
- wrong-frames  reports one frame fewer than asked.
FAKE_BUILDER_COUNT, when set, is a file where every run appends one line (how many sessions ran).
"""
import json
import os
import struct
import sys
import time
import zlib
from pathlib import Path


def png(path: Path, w: int, h: int, rgb) -> None:
    row = b"\x00" + bytes(rgb) * w
    raw = row * h

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw, 1)) + chunk(b"IEND", b""))


def main() -> int:
    args = sys.argv[sys.argv.index("--") + 1:]
    data = json.loads(Path(args[args.index("--input") + 1]).read_text(encoding="utf-8"))
    out = Path(data["output"]["dir"])
    out.mkdir(parents=True, exist_ok=True)
    if os.environ.get("FAKE_BUILDER_COUNT"):
        with open(os.environ["FAKE_BUILDER_COUNT"], "a", encoding="utf-8") as f:
            f.write(json.dumps(data["profile"]) + "\n")
    mode = os.environ.get("FAKE_BUILDER_MODE", "ok")
    if mode == "hang":
        time.sleep(60)
    prof = data["profile"]
    wanted = list(prof["frames"]) if "frames" in prof else list(range(*prof["range"]))
    if mode == "wrong-frames":
        wanted = wanted[:-1]
    limit = int(mode.split(":")[1]) if mode.startswith("fail-after:") else None
    frames = []
    for i, f in enumerate(wanted):
        if limit is not None and i >= limit:
            (out / "result.json").write_text(json.dumps({"ok": False, "frames": frames, "error": {
                "code": "builder.failed", "message": "falha simulada"}}), encoding="utf-8")
            return 3
        room = next(r for r in data["rooms"] if r["startFrame"] <= f < r["startFrame"] + r["frames"])
        shade = int(room["takeHash"][:2], 16)
        png(out / f"f{f:06d}.png", prof["width"], prof["height"], (f % 256, shade, 128))
        frames.append({"frame": f, "room": room["id"], "seconds": 0.01, "file": f"f{f:06d}.png"})
        print("SCENE3D " + json.dumps({"event": "frame", "frame": f, "room": room["id"], "seconds": 0.01}), flush=True)
    for rid in data.get("masks", []):            # a white lower third, like a counter (FAKE_BUILDER_MODE=empty-mask: none)
        w, h = 1080, 1920
        rows = b"".join(b"\x00" + bytes([255 if y >= 1280 and mode != "empty-mask" else 0]) * w for y in range(h))

        def part(kind, body):
            return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
        (out / f"mask-{rid}.png").write_bytes(
            b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0))
            + part(b"IDAT", zlib.compress(rows, 1)) + part(b"IEND", b""))
    # the light measure: dark from the 2nd second to the 3rd (FAKE_BUILDER_MODE=bad-probe: one frame short)
    rooms = [{"room": r["id"], "probe": {"leon": {"light": {}, "gains": [
        [40, 50, 60] if 30 <= k < 60 else [255] * 3 for k in range(r["frames"] - (mode == "bad-probe"))]}}}
        for r in data["rooms"] if r["id"] in data.get("probes", [])]
    (out / "result.json").write_text(json.dumps({"ok": True, "frames": frames, "rooms": rooms, "gpu": {}}),
                                     encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

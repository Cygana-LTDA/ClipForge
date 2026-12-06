"""Local, conservative observations for one shot. Missing bursts stay missing."""
import argparse
import json
import math
from pathlib import Path

import numpy as np

from face import box_mean, components, detect_face, skin_mask


def read_ppm(path):
    with path.open("rb") as stream:
        if stream.readline(16) != b"P6\n":
            raise ValueError("invalid PPM signature")
        width, height = map(int, stream.readline(16).split())
        if not (2 <= width <= 240 and 2 <= height <= 240) or stream.readline(8) != b"255\n":
            raise ValueError("invalid proxy dimensions")
        expected = width * height * 3
        pixels = stream.read(expected + 1)
        if len(pixels) != expected:
            raise ValueError("invalid proxy pixel count")
        return np.frombuffer(pixels, np.uint8).reshape(height, width, 3)


def ambiguous(frame, hit):
    """A second comparable compact area warrants manual selection of the subject."""
    h, w = frame.shape[:2]
    skin = box_mean(skin_mask(frame), 1) > .55
    for part in components(skin):
        low, high = part.min(axis=0), part.max(axis=0)
        bh, bw = high - low + 1
        if not (.25 * hit["size"] ** 2 <= len(part) <= .10 * w * h and
                .8 <= bh / bw <= 2.6 and len(part) / (bh * bw) > .45 and bh >= .72 * hit["size"]):
            continue
        cy, cx = part.mean(axis=0)
        if math.hypot(cx - hit["x"], cy - hit["y"]) > 1.4 * hit["size"]:
            return True
    return False


def observe(frames):
    h, w = frames.shape[1:3]
    if len(frames) < 3:
        return None, None, "short-shot"
    hit = detect_face(frames)
    if hit is None:
        return None, None, "no-face"
    confidence = hit["confidence"]
    if ambiguous(frames[len(frames) // 2], hit):
        return None, confidence, "multiple-candidates"
    # The original heuristic measures a skin blob. Add room for hair and jaw;
    # if that region runs off the native image, report the uncertainty explicitly.
    size = hit["size"]
    x, y = hit["x"] - .55 * size, hit["y"] - .73 * size
    rw, rh = 1.1 * size, 1.42 * size
    if x < 0 or y < 0 or x + rw > w or y + rh > h:
        return None, confidence, "source-edge"
    return dict(x=x / w, y=y / h, width=rw / w, height=rh / h), confidence, None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    bursts = json.loads(args.input.read_text(encoding="utf-8"))
    samples = []
    previous = None
    for burst in bursts:
        frames = np.stack([read_ppm(args.input.parent / f"scan-{index:03d}.ppm") for index in burst])
        region, confidence, gap = observe(frames)
        if region and previous:
            x = region["x"] + region["width"] / 2
            y = region["y"] + region["height"] / 2
            px = previous["x"] + previous["width"] / 2
            py = previous["y"] + previous["height"] / 2
            dx = abs(x - px) * frames.shape[2]
            dy = abs(y - py) * frames.shape[1]
            reference = max(previous["height"], region["height"]) * frames.shape[1]
            if math.hypot(dx, dy) > reference * 1.1:
                gap = "discontinuous-subject"
        previous = region
        samples.append(dict(region=region, confidence=confidence, gap=gap))
    print(json.dumps(samples, allow_nan=False, separators=(",", ":")))


if __name__ == "__main__":
    main()

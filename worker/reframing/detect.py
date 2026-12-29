"""Local, conservative observations for one shot. Missing bursts stay missing."""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))     # here and in the copy of the API, which keeps these folders (ClipForge.Api.csproj)
from media.face import box_mean, components, detect_face, skin_mask  # noqa: E402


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


# Following a chosen person compares pictures, so it needs no face and no single person on screen.
KEEP, FOUND = .70, .78   # likeness (-1..1) that keeps the person, and that finds them again after a loss
REACH = .10              # how far a person moves between two frames of the scan, as a share of the width


def patch(frame, cx, cy, size, shape):
    """The box around a centre, sampled to a fixed grid; past the edge the border pixel repeats."""
    h, w = frame.shape[:2]
    rows = np.clip(np.round(cy + (np.arange(shape[0]) + .5 - shape[0] / 2) * size), 0, h - 1).astype(int)
    columns = np.clip(np.round(cx + (np.arange(shape[1]) + .5 - shape[1] / 2) * size), 0, w - 1).astype(int)
    return frame[rows[:, None], columns].astype(np.float32)


def flat(pixels):
    values = pixels.reshape(-1).astype(np.float32)
    values = values - values.mean()
    return values / max(float(np.linalg.norm(values)), 1e-3)


def best(frame, templates, centres, sizes, shape):
    found = (-1.0, 0.0, 0.0, 1.0)
    for size in sizes:
        for cx, cy in centres:
            candidate = flat(patch(frame, cx, cy, size, shape))
            score = max(float(candidate @ template) for template in templates)
            if score > found[0]:
                found = (score, cx, cy, size)
    return found


def grid(cx, cy, dx, dy, step, w, h):
    return [(x, y) for x in np.arange(cx - dx, cx + dx + .1, step) for y in np.arange(cy - dy, cy + dy + .1, step)
            if 0 <= x < w and 0 <= y < h]


def share(start, end, side):
    """A start and a length in parts of a side. The rounding of the two may pass the edge, and whoever reads the answer refuses the whole of it."""
    first, length = start / side, (end - start) / side
    return first, length if first + length <= 1 else 1 - first


def track(frames, region):
    """One (region, likeness) per frame for the person inside `region` in the first one. A lost person stays
    lost until something looks enough like them: another person is never taken in their place on purpose."""
    h, w = frames[0].shape[:2]
    shape = (max(6, round(region["height"] * h)), max(4, round(region["width"] * w)))
    cx, cy, size = (region["x"] + region["width"] / 2) * w, (region["y"] + region["height"] / 2) * h, 1.0
    first = flat(patch(frames[0], cx, cy, size, shape))
    recent, lost, speed, result = first, 0, (0.0, 0.0), []
    for index, frame in enumerate(frames):
        score = 1.0
        if index:
            # Search wider the longer they are gone, and everywhere after half a second.
            reach = REACH * w * (1 + lost)
            near = grid(cx + speed[0], cy + speed[1], reach, reach * .6, 2, w, h) if lost < 6 else grid(w / 2, h / 2, w / 2, h / 2, 4, w, h)
            score, x, y, _ = best(frame, (first, recent), near, (size,), shape)
            score, x, y, scale = best(frame, (first, recent), grid(x, y, 2, 2, 1, w, h), (size * .95, size, size * 1.05), shape)
            if score < (FOUND if lost else KEEP):
                lost, speed = lost + 1, (0.0, 0.0)
                result.append((None, max(0.0, score)))
                continue
            # Half of the last step carries over: enough for a pan, not enough to overshoot a stop.
            speed = (0.0, 0.0) if lost else ((x - cx) / 2, (y - cy) / 2)
            cx, cy, size, lost = x, y, min(max(scale, .4), 2.5), 0
            if score > FOUND:
                recent = flat(recent * .85 + flat(patch(frame, cx, cy, size, shape)) * .15)
        left, right = max(0.0, cx - shape[1] * size / 2), min(float(w), cx + shape[1] * size / 2)
        top, bottom = max(0.0, cy - shape[0] * size / 2), min(float(h), cy + shape[0] * size / 2)
        (x, width), (y, height) = share(left, right, w), share(top, bottom, h)
        result.append((dict(x=x, y=y, width=width, height=height), min(1.0, score)))
    return result


def follow(bursts, folder, region, start=0, before=None):
    """`region` is the person in the picture `start` of the scan: the ones before it are followed backwards. With `before`, it is the person in that
    other picture, taken before the scan: they may be away when it begins, and what stands in their place is not them."""
    order = sorted({index for burst in bursts for index in burst})
    frames = [read_ppm(folder / f"scan-{index:03d}.ppm") for index in order]
    if before:
        found = track([read_ppm(before), *frames], region)[1:]
    else:
        at = order.index(start)
        found = track(frames[at::-1], region)[:0:-1] + track(frames[at:], region)
    seen = dict(zip(order, found))
    middles = [seen[burst[len(burst) // 2]] for burst in bursts]
    return [dict(region=box, confidence=round(likeness, 4), gap=None if box else "subject-lost") for box, likeness in middles]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--follow", nargs=4, type=float, metavar=("X", "Y", "LARGURA", "ALTURA"),
                        help="the person to follow in the first frame, in fractions of the picture")
    parser.add_argument("--from", dest="start", type=int, default=0, metavar="IMAGEM", help="the picture of the scan where the person was marked")
    parser.add_argument("--before", type=Path, metavar="ARQUIVO", help="the picture, taken before the scan, where the person was marked")
    args = parser.parse_args()
    bursts = json.loads(args.input.read_text(encoding="utf-8"))
    if args.follow:
        region = dict(zip(("x", "y", "width", "height"), args.follow))
        print(json.dumps(follow(bursts, args.input.parent, region, args.start, args.before), allow_nan=False, separators=(",", ":")))
        return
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

"""Run the HTTP and media checks for the pilot and record the measured comparison."""

import argparse
from array import array
from contextlib import contextmanager
from copy import deepcopy
import json
import math
from pathlib import Path
import statistics
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fixture import FPS, PILOT_TONE, RATE, REPO, ROOT, SAMPLES, digest, generate, save_json
from reference import reference_cut, script_marks


API = "/api/vertical-pilot"
PROJECT = REPO / "skills" / "clipforge-vertical-pilot" / "pilot"
W, H = 144, 256
FRAME_BYTES = W * H * 3


def http(base, path, method="GET", body=None, status=200, raw=False):
    payload = body.encode() if isinstance(body, str) else json.dumps(body).encode() if body is not None else None
    request = Request(base + API + path, payload, {"Content-Type": "application/json"}, method=method)
    try:
        with urlopen(request, timeout=45) as response:
            assert response.status == status, (path, response.status, status)
            return response.read() if raw else json.load(response)
    except HTTPError as error:
        assert error.code == status, (path, error.code, status, error.read())


@contextmanager
def host(port):
    base = f"http://127.0.0.1:{port}"
    assembly = PROJECT / "bin" / "Release" / "net10.0" / "ClipForge.VerticalPilot.dll"
    path = ROOT / "host.log"
    with path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(["dotnet", str(assembly), "--workspace", str(ROOT), "--port", str(port)],
                                   stdout=log, stderr=subprocess.STDOUT)
        try:
            for _ in range(80):
                if process.poll() is not None:
                    raise RuntimeError(f"A API do piloto encerrou. Consulte {path}")
                try:
                    http(base, "/fixture")
                    break
                except URLError:
                    time.sleep(0.1)
            else:
                raise RuntimeError(f"A API não iniciou. Consulte {path}")
            yield base
        finally:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=10)


def key(frame, scale, x, y):
    return {"frame": frame, "scale": scale, "x": x, "y": y}


def exercise_api(base):
    fixture = http(base, "/fixture")
    assert all(fixture["broll"][name] for name in ("author", "origin", "license", "recordedOn", "authorization"))
    assert fixture["broll"]["sha256"] == digest(ROOT / "input" / "broll.mp4")
    request = {"transcriptRevisionId": fixture["transcriptRevisionId"], "shots": [
        {"id": "first", "edit": {"firstWordIndex": 0, "lastWordIndex": 1,
          "framing": [key(0, 1, .5, .5), key(24, 1.35, .75, .25)]}},
        {"id": "second", "edit": {"firstWordIndex": 3, "lastWordIndex": 4,
          "framing": [key(0, 1.13, .7, .25), key(25, 1.52, .23, .66)]}}],
        "broll": {"startFrame": 48, "endFrame": 78}, "musicGain": .52,
        "graphic": {"text": "FIELD NOTES - THE LANTERN", "frames": {"startFrame": 8, "endFrame": 42}}}
    save_json(ROOT / "edit-request.json", request)
    invalid = deepcopy(request)
    invalid["transcriptRevisionId"] = "0" * 64
    http(base, "/revisions", "POST", invalid, 400)
    invalid = deepcopy(request)
    invalid["shots"][0]["edit"]["sourceStartSeconds"] = 0.5
    http(base, "/revisions", "POST", invalid, 400)
    invalid = deepcopy(request)
    invalid["shots"][0]["edit"]["framing"][1]["frame"] = 0
    http(base, "/revisions", "POST", invalid, 400)
    invalid = deepcopy(request)
    invalid["musicGain"] = "0.52"
    http(base, "/revisions", "POST", invalid, 400)
    duplicate = json.dumps(request)[:-1] + ',"musicGain":0.6}'
    http(base, "/revisions", "POST", duplicate, 400)

    started = time.perf_counter()
    first = http(base, "/revisions", "POST", request, 201)["revisionId"]
    assert http(base, f"/revisions/{first}")
    create_ms = (time.perf_counter() - started) * 1000
    assert http(base, "/revisions", "POST", request, 201)["revisionId"] == first
    original = http(base, f"/revisions/{first}")
    change = deepcopy(request["shots"][0]["edit"])
    change["framing"][1] = key(24, 1.48, .18, .62)
    http(base, f"/revisions/{first}/shots/unknown", "PUT", change, 400)
    http(base, f"/revisions/{first}/outputs/unlisted.wav", status=404)
    started = time.perf_counter()
    adjusted = http(base, f"/revisions/{first}/shots/first", "PUT", change, 201)["revisionId"]
    updated = http(base, f"/revisions/{adjusted}")
    adjust_ms = (time.perf_counter() - started) * 1000
    assert http(base, f"/revisions/{first}/shots/first", "PUT", change, 201)["revisionId"] == adjusted
    assert adjusted != first and updated["parentId"] == first
    assert http(base, f"/revisions/{first}") == original
    expected = deepcopy(original)
    expected["parentId"] = first
    expected["edit"]["shots"][0]["edit"] = change
    expected["shots"][0]["framing"] = change["framing"]
    assert updated == expected, "A revisão derivada mudou alguma decisão fora do enquadramento selecionado."

    manifests = []
    for revision, document in ((first, original), (adjusted, updated)):
        assert digest(ROOT / "revisions" / f"{revision}.json") == revision
        manifest = http(base, f"/revisions/{revision}/outputs", "POST")
        assert manifest["revisionId"] == revision and manifest["totalFrames"] == document["totalFrames"]
        assert manifest == http(base, f"/revisions/{revision}/outputs/manifest.json")
        assert manifest == http(base, f"/revisions/{revision}/outputs", "POST")
        for kind in ("preview", "final", "contactSheet"):
            item = manifest[kind]
            path = ROOT / "outputs" / revision / item["file"]
            assert http(base, f"/revisions/{revision}/outputs/{item['file']}", raw=True) == path.read_bytes()
            assert item["sha256"] == digest(path) and item["bytes"] == path.stat().st_size
        manifests.append(manifest)
    return original, updated, manifests, {"createAndReadMs": round(create_ms, 2), "adjustAndReadMs": round(adjust_ms, 2)}


def ffmpeg_result(path, *args):
    return subprocess.check_output(["ffmpeg", "-hide_banner", "-loglevel", "error", "-threads", "1", "-i", str(path),
                                    *args, "pipe:1"])


def images(path):
    data = ffmpeg_result(path, "-vf", f"scale={W}:{H}", "-an", "-threads", "1", "-pix_fmt", "rgb24", "-f", "rawvideo")
    assert len(data) % FRAME_BYTES == 0
    view = memoryview(data)
    return [view[i:i + FRAME_BYTES] for i in range(0, len(view), FRAME_BYTES)]


def pcm(path, voice_only=False):
    filters = ["-af", "lowpass=f=3300"] if voice_only else []
    return array("h", ffmpeg_result(path, "-vn", *filters, "-ac", "1", "-ar", str(RATE), "-f", "s16le"))


def box(frame, left, top, right, bottom):
    for y in range(top, bottom):
        for x in range(left, right):
            i = (y * W + x) * 3
            yield x, y, frame[i], frame[i + 1], frame[i + 2]


def spot(frame):
    marker = [(x, y) for x, y, r, g, b in box(frame, 16, 58, 112, 161) if r > 165 and g < 100 and b > 110]
    assert marker, "Marcador de enquadramento ausente."
    return tuple(statistics.mean(pixel) for pixel in zip(*marker))


def pixels_close(a, b):
    return statistics.mean(abs(x - y) for x, y in zip(a, b))


def caption_visible(frame):
    return sum(r > 180 and g > 180 and b > 180 for _, _, r, g, b in box(frame, 24, 217, 119, 235)) > 20


def color_hint(frame, coords):
    return [statistics.mean(pixel) for pixel in zip(*(p[2:] for p in box(frame, *coords)))]


def validate_media(path, frames, cues, revision, cut):
    probe = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)]))
    video = next(stream for stream in probe["streams"] if stream["codec_type"] == "video")
    audio = next(stream for stream in probe["streams"] if stream["codec_type"] == "audio")
    assert (video["width"], video["height"], video["r_frame_rate"]) == (360, 640, "30/1") and audio["sample_rate"] == "48000"
    assert float(video["duration"]) == pytest_frame_duration(len(frames))
    assert abs(float(audio["duration"]) - len(frames) / FPS) <= 1 / FPS
    cue_frames = {i for _, start, end in cues for i in range(start, end)}
    assert {i for i, frame in enumerate(frames) if caption_visible(frame)} == cue_frames, f"Legendas fora de sincronia: {path}"
    for i, frame in enumerate(frames):
        red, _, blue = color_hint(frame, (0, 4, 4, 12))
        assert (red > blue) == (i < cut), f"Ordem de trechos divergente no frame {i} de {path}"
        red, green, blue = color_hint(frame, (88, 96, 90, 101))
        broll = green > 115 and blue > 110 and red < 65
        assert broll == (48 <= i < 78), f"B-roll divergente no frame {i} de {path}"
        red, green, blue = color_hint(frame, (9, 24, 13, 29))
        assert (blue > 48 and red < 38 and green < 52) == (8 <= i < 42), f"Gráfico divergente no frame {i} de {path}"
    for shot in revision["shots"]:
        start, end = (shot["startFrame"], shot["startFrame"] + shot["framing"][-1]["frame"])
        assert math.dist(spot(frames[start]), spot(frames[end])) > 8, f"Enquadramento quase estático em {path}"


def pytest_frame_duration(frames):
    return round(frames / FPS, 6)


def level_db(amplitude):
    return 20 * math.log10(max(1e-7, amplitude))


def review_audio(path, shots, cues):
    source = pcm(ROOT / "input" / "source.mp4", voice_only=True)
    expected = array("h")
    for start, end in shots:
        expected.extend(source[start * SAMPLES:end * SAMPLES])
    output = pcm(path)
    delays = []
    for _, start, end in cues:
        begin, stop = start * SAMPLES, end * SAMPLES
        samples = [(i, expected[i]) for i in range(begin + 512, stop - 512, 12)]
        viable = [delay for delay in range(-480, 481, 8) if begin + 512 + delay >= 0 and stop - 512 + delay < len(output)]
        best = max(viable, key=lambda delay: sum(value * output[i + delay] for i, value in samples))
        delays.append(best / RATE * 1000)
    assert max(map(abs, delays)) < 16, f"Desalinhamento do áudio em {path}: {delays}"

    # Measure energy at the synthetic music probe frequency in the AAC output.
    count = 1200
    sine = [math.sin(2 * math.pi * PILOT_TONE * i / RATE) for i in range(count)]
    cosine = [math.cos(2 * math.pi * PILOT_TONE * i / RATE) for i in range(count)]
    active, quiet = [], []
    for i in range(0, min(len(expected), len(output)) - count, count):
        voice_rms = math.sqrt(sum((s / 32768) ** 2 for s in expected[i:i + count]) / count)
        observed = output[i:i + count]
        amplitude = 2 * math.hypot(sum(x*y for x,y in zip(observed, sine)),
                                   sum(x*y for x,y in zip(observed, cosine))) / (count * 32768)
        if voice_rms > .095:
            active.append(amplitude)
        elif i > RATE * .6 and not any(a / FPS - .05 < i / RATE < b / FPS + .43 for _, a, b in cues):
            quiet.append(amplitude)
    reduction = level_db(statistics.median(quiet)) - level_db(statistics.median(active))
    assert reduction > 5, f"Redução de música insuficiente em {path}: {reduction} dB"
    return {"duckingDb": round(reduction, 2), "peakDbfs": round(level_db(max(map(abs, output)) / 32768), 2),
            "voicedWindows": len(active), "quietWindows": len(quiet), "wordDelayMs": delays}


def compare_media(original, updated, manifests):
    shots, cues = script_marks()
    cut = shots[0][1] - shots[0][0]
    total = sum(end - start for start, end in shots)
    assert [(s["sourceStartFrame"], s["sourceEndFrame"]) for s in original["shots"]] == shots
    assert [(c["text"], c["startFrame"], c["endFrame"]) for s in original["shots"] for c in s["captions"]] == cues
    expected_words = [cue[0] for cue in cues]
    expected_contact = {0, total - 1, 7, 8, 41, 42, 47, 48, 77, 78, 23, 24, cut - 1, cut, cut + 24, cut + 25}
    expected_contact |= {frame for _, a, b in cues for frame in (a - 1, a, b - 1, b) if 0 <= frame < total}
    assert {item["frame"] for item in manifests[0]["contactFrames"]} == expected_contact
    assert {item["frame"] for item in manifests[1]["contactFrames"]} == expected_contact

    baseline, adjusted = [ROOT / "outputs" / manifest["revisionId"] for manifest in manifests]
    reference_path = ROOT / "reference.mp4"
    reference_ms = reference_cut(reference_path)
    files = {"reference": reference_path, "preview": baseline / "preview.mp4", "final": baseline / "final.mp4",
             "adjustedPreview": adjusted / "preview.mp4", "adjustedFinal": adjusted / "final.mp4"}
    video = {name: images(path) for name, path in files.items()}
    for name, frames in video.items():
        assert len(frames) == total, (name, len(frames), total)
        validate_media(files[name], frames, cues, updated if name.startswith("adjusted") else original, cut)
    reference_drift = max(math.dist(spot(video["reference"][i]), spot(video["final"][i])) for i in expected_contact)
    preview_drift = max(math.dist(spot(video["preview"][i]), spot(video["final"][i])) for i in expected_contact)
    assert reference_drift < 3 and preview_drift < 1.5, (reference_drift, preview_drift)
    edit_delta = math.dist(spot(video["final"][24]), spot(video["adjustedFinal"][24]))
    assert edit_delta > 10
    unchanged = max(pixels_close(a, b) for a, b in zip(video["final"][cut:], video["adjustedFinal"][cut:]))
    assert unchanged < 2.5, unchanged
    mix = {name: review_audio(path, shots, cues) for name, path in files.items()}
    assert all(value["peakDbfs"] < -0.8 for value in mix.values())
    return {"resolution": "360x640", "fps": FPS, "frames": total, "durationSeconds": total / FPS,
            "cutFrame": cut, "captionWords": expected_words, "captionFrames": cues, "contactFrames": len(expected_contact),
            "referenceCompositionMs": round(reference_ms, 2), "previewVsFinalMaxMarkerPixels144": round(preview_drift, 3),
            "referenceVsFinalMaxMarkerPixels144": round(reference_drift, 3), "adjustedShotMarkerDeltaPixels144": round(edit_delta, 3),
            "unchangedShotMaxMeanRgbDiff": round(unchanged, 3), "mix": mix}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default=5297, type=int)
    args = parser.parse_args()
    generate()
    with host(args.port) as base:
        original, updated, manifests, request_ms = exercise_api(base)
    with host(args.port) as base:
        assert http(base, f"/revisions/{manifests[0]['revisionId']}") == original
        assert http(base, f"/revisions/{manifests[1]['revisionId']}") == updated
    report = {"status": "passed", "review": {"automated": True, "humanActiveEditingMs": None,
               "automatedManualInterventions": 0, "humanManualInterventions": None, "humanReview": "pending"},
              "requestMs": request_ms, "original": manifests[0], "adjusted": manifests[1],
              "technicalComparison": compare_media(original, updated, manifests)}
    temporary = ROOT / "review.tmp"
    save_json(temporary, report)
    temporary.replace(ROOT / "review.json")
    print(json.dumps({"output": str(ROOT / "review.json"), **report["technicalComparison"]}, indent=2))


if __name__ == "__main__":
    main()

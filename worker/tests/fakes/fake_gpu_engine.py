"""Stand-in for gpu_engine.py in supervisor tests: same protocol, no GPU.

Behavior comes from FAKE_GPU_BEHAVIOR ("ok", "hang-once:<item>",
"hang-always:<item>", "fail-once:<item>", "load-fail", "junk", "crash:<item>")
and FAKE_GPU_STATE, a file that remembers whether the first attempt already
misbehaved.
"""

import json
import math
import os
import sys
import time
import wave
from pathlib import Path

RATE = 48_000  # VoxCPM2's output rate: the supervisor resamples to 24 kHz


def emit(event, **fields):
    sys.stdout.write(json.dumps({"event": event, **fields}) + "\n")
    sys.stdout.flush()


def tone(path, seconds, frequency):
    frames = int(RATE * seconds)
    data = bytearray()
    for index in range(frames):
        value = int(6000 * math.sin(2 * math.pi * frequency * index / RATE))
        data += value.to_bytes(2, "little", signed=True)
    temporary = Path(path).with_suffix(".tmp.wav")
    with wave.open(str(temporary), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(RATE)
        output.writeframes(bytes(data))
    os.replace(temporary, path)
    return frames


def main():
    plan = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    behavior = os.environ.get("FAKE_GPU_BEHAVIOR", "ok")
    state = Path(os.environ.get("FAKE_GPU_STATE", "fake-gpu-state"))
    first = not state.exists()
    state.write_text("seen", encoding="utf-8")
    kind, _, target = behavior.partition(":")
    target = int(target) if target else None
    # The real engine records the environment it was given; the tests check the pinning.
    with open(os.environ.get("FAKE_GPU_ENV_LOG", os.devnull), "a", encoding="utf-8") as log:
        log.write(json.dumps({key: os.environ.get(key) for key in ("HIP_VISIBLE_DEVICES", "PYTORCH_HIP_ALLOC_CONF", "HF_HUB_OFFLINE")}) + "\n")
    if kind == "load-fail":
        emit("load-failed", error="RuntimeError: Device 0 is not the expected GPU")
        return 3
    if kind == "junk":
        print("Some library banner")
        print("{not json")
        print(json.dumps({"event": "item-done", "item": "x"}))
    emit("ready", loadSeconds=0.01, info={"devices": ["fake"]})
    for item in plan["items"]:
        index = item["index"]
        for number, sentence in enumerate(item["sentences"]):
            emit("gen-start", item=index, sentence=number)
            if index == target and kind == "hang-always" or (index == target and kind == "hang-once" and first):
                time.sleep(3600)
            if index == target and kind == "crash":
                os._exit(9)
            if index == target and kind == "fail-once" and first:
                emit("item-failed", item=index, error="ValueError: boom")
                return 4
            emit("gen-done", item=index, sentence=number, seconds=0.01, audioSeconds=0.2)
        frames = tone(item["rawPath"], 0.2 * len(item["sentences"]), 220 + 40 * index)
        emit("item-done", item=index, frames=frames, sampleRate=RATE, generationSeconds=0.02, speechSeconds=0.2,
             peakVramReservedMiB=1.0, peakVramAllocatedMiB=1.0)
    emit("finished")
    return 0


if __name__ == "__main__":
    sys.exit(main())

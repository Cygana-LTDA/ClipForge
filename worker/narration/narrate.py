"""Local narration synthesis and deterministic PCM assembly for ClipForge.

Actions (one JSON command file per call, written by NarrationWorker.cs):
- `render`: one Kokoro paragraph on the CPU (engine absent or "kokoro"); the
  original behavior, unchanged;
- `render-batch`: every paragraph of a job that needs new audio, with a GPU
  engine (Qwen3-TTS or VoxCPM2; gpu_supervisor.py). The second argument is the
  job workspace that must contain every output;
- `assemble`: concatenation with the paragraph pauses and two-pass loudnorm.
  An optional `finishing` object (GPU-engine masters only) adds room tone and the
  optional breath before loudnorm; without it the bytes are those of before.
"""

import argparse
import json
import math
from pathlib import Path
import re
import subprocess
import wave


SAMPLE_RATE = 24_000
CHANNELS = 1
SAMPLE_WIDTH = 2
TARGET_LUFS = -16
TARGET_PEAK = -1.5
TARGET_RANGE = 11


def measure(path):
    with wave.open(str(path), 'rb') as source:
        if (source.getnchannels(), source.getsampwidth(), source.getframerate(), source.getcomptype()) != (
            CHANNELS, SAMPLE_WIDTH, SAMPLE_RATE, 'NONE'
        ):
            raise ValueError('Expected mono PCM16 WAV at 24 kHz')
        frames = source.getnframes()
        if frames < 1:
            raise ValueError('The WAV audio is empty')
        return {'frames': frames, 'sampleRate': SAMPLE_RATE, 'loudnessLufs': None, 'truePeakDb': None}


def render(command, output):
    if command.get('engine', 'kokoro') != 'kokoro':
        raise ValueError('The single-paragraph render action only serves Kokoro')
    from kokoro_onnx import Kokoro
    import numpy as np

    # The repository pins the CPU runtime. Explicit providers avoid changing
    # timing and sound when a machine also has an accelerated ONNX runtime.
    import onnxruntime as ort

    session = ort.InferenceSession(command['model'], providers=['CPUExecutionProvider'])
    model = Kokoro.from_session(session, command['voices'])
    samples, rate = model.create(command['text'], voice=command['voice'], speed=command['speed'], lang=command['language'])
    samples = np.asarray(samples)
    if rate != SAMPLE_RATE or samples.ndim != 1 or not samples.size or not np.isfinite(samples).all() or not np.any(samples):
        raise ValueError('Kokoro returned invalid PCM')
    pcm = np.rint(np.clip(samples, -1.0, 32767 / 32768) * 32768).astype('<i2')
    with wave.open(str(output), 'wb') as destination:
        configure(destination)
        destination.writeframes(pcm.tobytes())
    return measure(output)


def configure(destination):
    destination.setnchannels(CHANNELS)
    destination.setsampwidth(SAMPLE_WIDTH)
    destination.setframerate(SAMPLE_RATE)


def concatenate(parts, path):
    frames = 0
    # Narration files are job-owned. Symmetric fades at clip boundaries avoid
    # audible sample discontinuities while leaving the reusable WAVs untouched.
    fade = SAMPLE_RATE * 4 // 1000
    with wave.open(str(path), 'wb') as merged:
        configure(merged)
        for part in parts:
            expected = measure(part['path'])['frames']
            with wave.open(part['path'], 'rb') as source:
                read = 0
                while pcm := source.readframes(16_384):
                    count = len(pcm) // SAMPLE_WIDTH
                    if read < fade or read + count > expected - fade:
                        pcm = fade_boundaries(pcm, read, expected, fade)
                    merged.writeframesraw(pcm)
                    read += count
                    if read >= expected:
                        break
                if read != expected:
                    raise ValueError('Truncated WAV in narration assembly')
            frames += read
            silence = part['pauseAfterMilliseconds'] * SAMPLE_RATE // 1000
            if not 0 <= silence <= SAMPLE_RATE * 10:
                raise ValueError('Narration pause is out of range')
            merged.writeframesraw(bytes(silence * SAMPLE_WIDTH))
            frames += silence
    return frames


def fade_boundaries(pcm, offset, total, fade):
    samples = bytearray(pcm)
    count = len(pcm) // SAMPLE_WIDTH
    edges = set(range(min(count, max(0, fade - offset))))
    edges.update(range(max(0, total - fade - offset), count))
    for index in edges:
        gain = max(0.0, min((offset + index) / fade, (total - 1 - offset - index) / fade))
        start = index * SAMPLE_WIDTH
        sample = int.from_bytes(samples[start:start + SAMPLE_WIDTH], 'little', signed=True)
        samples[start:start + SAMPLE_WIDTH] = round(sample * gain).to_bytes(SAMPLE_WIDTH, 'little', signed=True)
    return bytes(samples)


def loudnorm_stats(ffmpeg, source):
    options = f'loudnorm=I={TARGET_LUFS}:TP={TARGET_PEAK}:LRA={TARGET_RANGE}:print_format=json'
    result = subprocess.run([ffmpeg, '-nostdin', '-hide_banner', '-i', str(source), '-af', options, '-f', 'null', '-'],
                            capture_output=True, check=True, text=True, encoding='utf-8', errors='replace')
    matches = re.findall(r'\{[^{}]+\}', result.stderr)
    if not matches:
        raise ValueError('FFmpeg loudness measurement is unavailable')
    statistics = json.loads(matches[-1])
    numbers = {key: float(statistics[key]) for key in ('input_i', 'input_tp', 'input_lra', 'input_thresh', 'target_offset')}
    if not all(math.isfinite(value) for value in numbers.values()):
        raise ValueError('Narration is silent or loudness cannot be measured')
    return numbers


def assemble(command, output):
    ffmpeg = command['ffmpeg']
    raw = output.with_suffix('.assembly.pcm.wav')
    finished = output.with_suffix('.assembly.finished.wav')
    try:
        frames = concatenate(command['segments'], raw)
        finishing = command.get('finishing')
        if finishing is not None:
            import audio_post

            parts = command['segments']
            per_part = [measure(part['path'])['frames'] for part in parts]
            if audio_post.finish(raw, finished, parts, per_part, finishing) != frames:
                raise ValueError('Finishing changed the narration duration')
            raw.unlink()
            finished.replace(raw)
        stats = loudnorm_stats(ffmpeg, raw)
        choices = f'loudnorm=I={TARGET_LUFS}:TP={TARGET_PEAK}:LRA={TARGET_RANGE}:linear=true'
        options = (f'{choices}:measured_I={stats["input_i"]}:measured_TP={stats["input_tp"]}'
                   f':measured_LRA={stats["input_lra"]}:measured_thresh={stats["input_thresh"]}:offset={stats["target_offset"]}')
        subprocess.run([ffmpeg, '-nostdin', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(raw), '-af', options,
                        '-ac', str(CHANNELS), '-ar', str(SAMPLE_RATE), '-c:a', 'pcm_s16le', '-f', 'wav', str(output)],
                       check=True, capture_output=True)
        measured = measure(output)
        if abs(measured['frames'] - frames) > 2:
            raise ValueError('Normalization changed the expected narration duration')
        verified = loudnorm_stats(ffmpeg, output)
        if abs(verified['input_i'] - TARGET_LUFS) > 1.5 or verified['input_tp'] > TARGET_PEAK + 0.3:
            raise ValueError('Normalized narration exceeded the loudness or peak limits')
        return {**measured, 'loudnessLufs': verified['input_i'], 'truePeakDb': verified['input_tp']}
    finally:
        raw.unlink(missing_ok=True)
        finished.unlink(missing_ok=True)


def render_batch(command, workspace):
    import gpu_supervisor

    if command.get('engine') not in gpu_supervisor.ENGINES:
        raise ValueError('render-batch only serves the GPU engines')
    return gpu_supervisor.render_batch(command, workspace)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    command = json.loads(args.command.read_text(encoding='utf-8'))
    operations = {'render': render, 'render-batch': render_batch, 'assemble': assemble}
    result = operations[command['action']](command, args.output)
    print(json.dumps(result, allow_nan=False))


if __name__ == '__main__':
    main()

"""Qwen post-processing: sentence joining, filter chain, room tone and master finishing."""

import hashlib
import math
import shutil
import struct
import sys
import wave
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "narration"))
import audio_post  # noqa: E402
import narrate  # noqa: E402

RATE = audio_post.SAMPLE_RATE


def tone_samples(seconds, frequency=440, level=0.3, pad=0.0):
    count = int(RATE * seconds)
    body = level * np.sin(2 * np.pi * frequency * np.arange(count) / RATE)
    silence = np.zeros(int(RATE * pad))
    return np.concatenate([silence, body, silence]).astype(np.float32)


def write_tone(path, seconds, frequency=440, level=9000):
    samples = [round(level * math.sin(index * 2 * math.pi * frequency / RATE)) for index in range(int(RATE * seconds))]
    with wave.open(str(path), "wb") as output:
        narrate.configure(output)
        output.writeframes(struct.pack(f"<{len(samples)}h", *samples))


def test_segment_filter_chain_is_high_pass_then_light_deesser():
    assert audio_post.segment_filter() == "highpass=f=80:poles=2,deesser=i=0.3:m=0.5:f=0.5"
    command = audio_post.segment_command("ffmpeg", Path("in.wav"), Path("out.wav"))
    assert command[command.index("-af") + 1] == audio_post.segment_filter()
    assert command[-9:] == ["-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le", "-f", "wav", "out.wav"]
    assert command[1] == "-nostdin" and command[command.index("-i") + 1] == "in.wav"


def test_trim_keeps_a_short_margin_and_rejects_silence():
    trimmed = audio_post.trim_silence(tone_samples(0.5, pad=0.4))
    margin = RATE * audio_post.TRIM_KEEP_MS // 1000
    assert abs(trimmed.size - (int(RATE * 0.5) + 2 * margin)) <= 2
    with pytest.raises(ValueError):
        audio_post.trim_silence(np.zeros(1000, dtype=np.float32))


def test_join_inserts_exact_pauses_after_each_sentence():
    chunks = [tone_samples(0.3, pad=0.2), tone_samples(0.2, 300, pad=0.1)]
    joined = audio_post.join_sentences(chunks, [250, 0])
    first, second = (audio_post.trim_silence(chunk).size for chunk in chunks)
    assert np.count_nonzero(joined[first:first + RATE // 4]) == 0
    margin = RATE * audio_post.TRIM_KEEP_MS // 1000
    assert np.count_nonzero(joined[first - margin - 200:first - margin]) > 0
    assert joined[0] == 0 and joined.size == first + RATE // 4 + second
    with pytest.raises(ValueError):
        audio_post.join_sentences(chunks, [250])
    with pytest.raises(ValueError):
        audio_post.join_sentences(chunks, [250, 20_000])


def test_room_tone_is_deterministic_low_and_seed_dependent():
    first = audio_post.room_tone(RATE * 2, seed=7)
    assert hashlib.sha256(first.tobytes()).digest() == hashlib.sha256(audio_post.room_tone(RATE * 2, seed=7).tobytes()).digest()
    assert not np.array_equal(first, audio_post.room_tone(RATE * 2, seed=8))
    rms_db = 20 * math.log10(float(np.sqrt(np.mean(first.astype(np.float64) ** 2))))
    assert abs(rms_db - audio_post.ROOM_TONE_DBFS) < 0.1
    # The stream is fixed by the splitmix64 formula (checked here against plain Python integers), never by a numpy
    # generator, so a recorded seed keeps reproducing the same room tone after an upgrade.
    mask, gamma = (1 << 64) - 1, 0x9E3779B97F4A7C15

    def reference(counter, seed):
        z = (counter + seed * gamma + gamma) & mask
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & mask
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & mask
        return z ^ (z >> 31)

    for seed in (0, 1, 2**31 - 1):
        assert audio_post._splitmix64(np.arange(4, dtype=np.uint64), seed).tolist() == [reference(i, seed) for i in range(4)]


def test_breath_goes_into_long_paragraph_cuts_only():
    parts = [{"pauseAfterMilliseconds": 600}, {"pauseAfterMilliseconds": 200}, {"pauseAfterMilliseconds": 700}]
    frames = [RATE, RATE, RATE]
    breath = RATE * 3 // 10
    positions = audio_post.breath_positions(parts, frames, breath)
    gap = RATE * audio_post.BREATH_GAP_MS // 1000
    assert positions == [RATE + RATE * 600 // 1000 - gap - breath]


def test_finishing_adds_seeded_room_tone_without_changing_length(tmp_path):
    first, second = tmp_path / "first.wav", tmp_path / "second.wav"
    write_tone(first, 1.0)
    write_tone(second, 1.0, 330)
    raw = tmp_path / "raw.wav"
    parts = [{"path": str(first), "pauseAfterMilliseconds": 500}, {"path": str(second), "pauseAfterMilliseconds": 0}]
    frames = narrate.concatenate(parts, raw)
    outputs = []
    for name in ("a.wav", "b.wav"):
        destination = tmp_path / name
        assert audio_post.finish(raw, destination, parts, [RATE, RATE], {"seed": 11}) == frames
        outputs.append(destination.read_bytes())
    assert outputs[0] == outputs[1]
    pcm = audio_post.read_wav(tmp_path / "a.wav")
    pause = pcm[RATE + 100:RATE + RATE // 2 - 100]
    assert np.any(pause != 0) and np.max(np.abs(pause)) < 200
    with pytest.raises(ValueError):
        audio_post.finish(raw, tmp_path / "c.wav", parts, [RATE, RATE], {"seed": -1})
    with pytest.raises(ValueError):
        audio_post.finish(raw, tmp_path / "c.wav", parts, [RATE, RATE], {"seed": 1, "roomToneDbfs": -10})


def test_breath_sample_is_mixed_at_the_cut(tmp_path):
    first, second, breath, raw, out = [tmp_path / name for name in ("1.wav", "2.wav", "breath.wav", "raw.wav", "out.wav")]
    write_tone(first, 0.5)
    write_tone(second, 0.5)
    write_tone(breath, 0.2, 2000, level=20000)
    parts = [{"path": str(first), "pauseAfterMilliseconds": 600}, {"path": str(second), "pauseAfterMilliseconds": 0}]
    narrate.concatenate(parts, raw)
    audio_post.finish(raw, out, parts, [RATE // 2, RATE // 2], {"seed": 3, "roomToneDbfs": -90, "breathPath": str(breath)})
    pcm = audio_post.read_wav(out).astype(np.float64)
    start = audio_post.breath_positions(parts, [RATE // 2, RATE // 2], RATE // 5)[0]
    peak_db = 20 * math.log10(np.max(np.abs(pcm[start:start + RATE // 5])) / 32768)
    assert abs(peak_db - audio_post.BREATH_PEAK_DBFS) < 1.0


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="Requires FFmpeg")
def test_segment_filters_keep_duration_and_remove_rumble(tmp_path):
    source, destination = tmp_path / "raw.wav", tmp_path / "out.wav"
    rumble = 0.3 * np.sin(2 * np.pi * 30 * np.arange(RATE) / RATE) + tone_samples(1.0, 1000, 0.2)
    audio_post.write_wav(source, audio_post.to_pcm16(rumble))
    assert audio_post.filter_segment("ffmpeg", source, destination) == RATE
    filtered = audio_post.read_wav(destination).astype(np.float64)
    spectrum = np.abs(np.fft.rfft(filtered))
    original = np.abs(np.fft.rfft(audio_post.read_wav(source).astype(np.float64)))
    assert spectrum[30] < original[30] / 4
    assert spectrum[1000] > original[1000] / 2


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="Requires FFmpeg")
def test_assembly_with_finishing_normalizes_and_cleans_temporaries(tmp_path):
    fragment, output = tmp_path / "fragment.wav", tmp_path / "normalized.wav"
    write_tone(fragment, 1.0, 440, 8000)
    parts = [{"path": str(fragment), "pauseAfterMilliseconds": 500}] * 2
    result = narrate.assemble({"ffmpeg": "ffmpeg", "segments": parts, "finishing": {"seed": 5}}, output)
    assert result["frames"] == RATE * 3
    assert abs(result["loudnessLufs"] - narrate.TARGET_LUFS) <= 1.5
    assert not output.with_suffix(".assembly.pcm.wav").exists()
    assert not output.with_suffix(".assembly.finished.wav").exists()
    pcm = audio_post.read_wav(output)
    assert np.any(pcm[RATE + 200:RATE + RATE // 2 - 200] != 0)

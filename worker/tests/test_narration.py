import hashlib
import math
from pathlib import Path
import shutil
import struct
import sys
import wave

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'narration'))
import narrate


def tone(path, frequency, level):
    samples = [round(level * math.cos(index * 2 * math.pi * frequency / narrate.SAMPLE_RATE))
               for index in range(narrate.SAMPLE_RATE)]
    with wave.open(str(path), 'wb') as output:
        narrate.configure(output)
        output.writeframes(struct.pack(f'<{len(samples)}h', *samples))


def test_assembly_preserves_segments_and_applies_boundary_fades_and_exact_pause(tmp_path):
    first, second, output = [tmp_path / name for name in ['first.wav', 'second.wav', 'output.wav']]
    tone(first, 440, 9000)
    tone(second, 300, 5000)
    original = [hashlib.sha256(path.read_bytes()).hexdigest() for path in (first, second)]
    parts = [{'path': str(first), 'pauseAfterMilliseconds': 100}, {'path': str(second), 'pauseAfterMilliseconds': 0}]
    frames = narrate.concatenate(parts, output)
    expected = narrate.SAMPLE_RATE * 21 // 10
    assert frames == expected == narrate.measure(output)['frames']
    with wave.open(str(output), 'rb') as joined:
        assert joined.readframes(1) == b'\x00\x00'
        joined.setpos(narrate.SAMPLE_RATE - 1)
        assert joined.readframes(narrate.SAMPLE_RATE // 10 + 2) == bytes((narrate.SAMPLE_RATE // 10 + 2) * 2)
    assert [hashlib.sha256(path.read_bytes()).hexdigest() for path in (first, second)] == original


@pytest.mark.skipif(shutil.which('ffmpeg') is None, reason='Requires FFmpeg')
def test_assembly_normalizes_and_validates_audio_with_ffmpeg(tmp_path):
    fragment, output = tmp_path / 'fragment.wav', tmp_path / 'normalized.wav'
    tone(fragment, 440, 8000)
    parts = [{'path': str(fragment), 'pauseAfterMilliseconds': 300}] * 3
    result = narrate.assemble({'ffmpeg': 'ffmpeg', 'segments': parts}, output)
    assert result['frames'] == narrate.SAMPLE_RATE * 39 // 10
    assert abs(result['loudnessLufs'] - narrate.TARGET_LUFS) <= 1.5
    assert result['truePeakDb'] <= narrate.TARGET_PEAK + 0.3
    assert not output.with_suffix('.assembly.pcm.wav').exists()

import json
import sys
from types import SimpleNamespace

import pytest

from transcription import transcribe
from transcription.transcribe import captions_from_words, join_words, report_progress, segments_from_words, srt_time


def test_srt_time():
    assert srt_time(65.123) == "00:01:05,123"


def test_srt_time_never_negative():
    assert srt_time(-2) == "00:00:00,000"


def test_progress_is_machine_readable_and_bounded(capsys):
    report_progress("transcribing", 140, 12)
    event = json.loads(capsys.readouterr().out)
    assert event == {"type": "progress", "stage": "transcribing", "percent": 100.0, "etaSeconds": 12}


def test_word_captions_are_short_and_follow_real_timestamps():
    words = [
        {"start": 0.1, "end": 0.4, "text": "These"},
        {"start": 0.4, "end": 0.8, "text": "words"},
        {"start": 7.0, "end": 7.4, "text": "continue"},
    ]
    captions = captions_from_words(words)
    assert captions == [
        {"start": 0.1, "end": 0.8, "text": "These words"},
        {"start": 7.0, "end": 7.4, "text": "continue"},
    ]


def test_word_joining_repairs_punctuation_spacing():
    assert join_words([{"text": "$100"}, {"text": ",000"}, {"text": "world"}, {"text": "-class"}]) == "$100,000 world-class"


def test_caption_never_starts_with_attached_punctuation():
    words = [{"start": 0, "end": 1, "text": "A" * 38}, {"start": 1, "end": 1.1, "text": "-class"}]
    assert captions_from_words(words)[0]["text"].endswith("-class")


def test_transcript_segments_order_overlapping_batched_words_chronologically():
    words = [
        {"start": 648.74, "end": 649.0, "text": "later", "probability": 0.9},
        {"start": 648.14, "end": 648.5, "text": "earlier", "probability": 0.8},
    ]

    segments = segments_from_words(words)
    flattened = [word for segment in segments for word in segment["words"]]

    assert [word["text"] for word in flattened] == ["earlier", "later"]
    assert [word["start"] for word in flattened] == [648.14, 648.74]


@pytest.mark.parametrize(("options", "engine", "batch"), [([], "batch", 8), (["--sequential", "--local-files-only"], "model", 1)])
def test_the_pass_without_the_batch_and_the_model_that_is_only_local(tmp_path, monkeypatch, capsys, options, engine, batch):
    calls = {}
    word = SimpleNamespace(word=" Pronto.", start=0.0, end=0.5, probability=0.9)

    class Engine:
        name = "model"

        def __init__(self, model=None, **settings):
            calls.setdefault("local", settings.get("local_files_only"))

        def transcribe(self, audio, **settings):
            calls.update(engine=self.name, settings=settings)
            segment = SimpleNamespace(start=0.0, end=0.5, text=" Pronto.", words=[word])
            return iter([segment]), SimpleNamespace(language="pt", language_probability=1.0, duration=0.6)

    class Batch(Engine):
        name = "batch"

    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=Engine, BatchedInferencePipeline=Batch))
    (tmp_path / "fala.wav").write_bytes(b"RIFF")
    monkeypatch.setattr(sys, "argv", ["transcribe.py", "--audio", str(tmp_path / "fala.wav"), "--output-dir", str(tmp_path), "--language", "pt", *options])

    assert transcribe.main() == 0

    assert (calls["engine"], calls["local"]) == (engine, bool(options))
    assert ("batch_size" in calls["settings"]) == (not options)
    assert json.loads((tmp_path / "transcript.json").read_text(encoding="utf-8"))["processing"]["batchSize"] == batch

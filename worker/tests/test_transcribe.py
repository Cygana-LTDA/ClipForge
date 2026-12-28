import json
import sys
from types import SimpleNamespace

import pytest

from transcription import install_model, transcribe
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
            calls.setdefault("model", model)

        def transcribe(self, audio, **settings):
            calls.update(engine=self.name, settings=settings)
            segment = SimpleNamespace(start=0.0, end=0.5, text=" Pronto.", words=[word])
            return iter([segment]), SimpleNamespace(language="pt", language_probability=1.0, duration=0.6)

    class Batch(Engine):
        name = "batch"

    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=Engine, BatchedInferencePipeline=Batch, download_model=lambda name, **_: tmp_path))
    for name in ("model.bin", "config.json", "tokenizer.json"):
        (tmp_path / name).touch()
    (tmp_path / "fala.wav").write_bytes(b"RIFF")
    monkeypatch.setattr(sys, "argv", ["transcribe.py", "--audio", str(tmp_path / "fala.wav"), "--output-dir", str(tmp_path), "--language", "pt", *options])

    assert transcribe.main() == 0

    assert (calls["engine"], calls["local"], calls["model"]) == (engine, bool(options), str(tmp_path) if options else "small")
    assert ("batch_size" in calls["settings"]) == (not options)
    assert json.loads((tmp_path / "transcript.json").read_text(encoding="utf-8"))["processing"]["batchSize"] == batch


@pytest.mark.parametrize("partial", [False, True])
def test_a_model_that_is_not_here_is_never_looked_for_on_the_network(tmp_path, monkeypatch, partial):
    asked = []

    def find(name, **settings):
        asked.append(settings)
        if partial:                                      # an interrupted download leaves the folder without the weights
            return tmp_path
        raise FileNotFoundError("not in the cache")

    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(download_model=find))
    with pytest.raises(transcribe.ModelNotInstalled, match=r"«small» não está instalado; .*install_model\.py small"):
        transcribe.installed_model("small")
    assert asked == [{"local_files_only": True}]


def test_installing_a_model_is_a_command_of_its_own(monkeypatch, capsys):
    asked = []
    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(download_model=lambda name: asked.append(name) or "C:/cache"))
    assert (install_model.main([]), install_model.main(["small"]), asked) == (2, 0, ["small"])
    assert "instalado em C:/cache" in capsys.readouterr().out


def test_the_stretches_of_a_long_script_fit_in_one_window():
    parts = [{"text": name, "start": start, "end": end} for name, start, end in (("a", 0, 10), ("b", 10, 27), ("c", 27, 40), ("d", 40, 75), ("e", 75, 80))]
    assert ["".join(item["text"] for item in group) for group in transcribe.hint_groups(parts)] == ["ab", "c", "d", "e"]


@pytest.mark.parametrize(("words", "groups"), [(100, 1), (120, 2)])
def test_the_script_comes_from_its_file_and_is_split_when_the_hint_does_not_hold_it(tmp_path, monkeypatch, words, groups):
    parts = [{"text": "um " * words, "start": 0.0, "end": 20.0}, {"text": "dois " * words, "start": 20.0, "end": 40.0}]
    (tmp_path / "hints.json").write_text(json.dumps(parts), encoding="utf-8")
    (tmp_path / "fala.wav").write_bytes(b"RIFF")
    model = SimpleNamespace(hf_tokenizer=SimpleNamespace(encode=lambda text: SimpleNamespace(ids=text.split())))
    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=lambda *_, **__: model, BatchedInferencePipeline=None))
    asked = []

    def in_stretches(model, audio, groups, hotwords, options):
        asked.append((len(groups), hotwords))
        return iter([]), SimpleNamespace(language="pt", language_probability=1.0, duration=40.0)

    monkeypatch.setattr(transcribe, "in_stretches", in_stretches)
    monkeypatch.setattr(sys, "argv", ["transcribe.py", "--audio", str(tmp_path / "fala.wav"), "--output-dir", str(tmp_path), "--language", "pt",
                                      "--hotwords", "Lotus", "--sequential", "--hint-stretches", str(tmp_path / "hints.json")])

    assert transcribe.main() == 0
    assert asked == [(groups, "Lotus")]


def test_each_stretch_gets_its_own_text_and_one_unlike_it_is_heard_again_in_halves(monkeypatch):
    monkeypatch.setitem(sys.modules, "faster_whisper.audio", SimpleNamespace(decode_audio=lambda audio, sampling_rate: [0] * 40 * sampling_rate))
    said = {"Lotus, Um, dois tres.": "um dois tres", "Lotus, quatro cinco seis sete": "sete", "Lotus": "quatro sinco", "Lotus, quatro cinco": "quatro cinco",
            "Lotus, seis sete": "seis sete"}
    asked = []

    class Model:
        def transcribe(self, part, hotwords, **options):
            asked.append((len(part) // 16_000, hotwords))
            return iter([SimpleNamespace(start=0.0, end=3.0, text="", words=[
                SimpleNamespace(word=word, start=float(i), end=i + 0.5, probability=1) for i, word in enumerate(said[hotwords].split())])]), None

    parts = [{"text": "Um, dois tres.", "start": 0.0, "end": 24.0}, {"text": "quatro cinco", "start": 25.0, "end": 31.0}, {"text": "seis sete", "start": 32.0, "end": 39.9}]
    segments, info = transcribe.in_stretches(Model(), "fala.wav", [parts[:1], parts[1:]], "Lotus", {"language": "pt", "hotwords": "x"})

    assert [(word.word, word.start) for segment in segments for word in segment.words] == [
        ("um", 0), ("dois", 1), ("tres", 2), ("quatro", 25), ("cinco", 26), ("seis", 32), ("sete", 33)]
    assert asked == [(25, "Lotus, Um, dois tres."), (15, "Lotus, quatro cinco seis sete"), (15, "Lotus"), (7, "Lotus, quatro cinco"), (8, "Lotus, seis sete")]
    assert (info.duration, info.language) == (40, "pt")

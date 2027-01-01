import json
import sys
import wave
from types import SimpleNamespace

import pytest

from transcription import install_model, spoken_words, transcribe
from transcription.transcribe import captions_from_words, join_words, report_progress, segments_from_words, srt_time


def silence(path, seconds):
    with wave.open(str(path), "wb") as file:
        file.setparams((1, 2, transcribe.SAMPLE_RATE, 0, "NONE", ""))
        file.writeframes(bytes(round(seconds * transcribe.SAMPLE_RATE) * 2))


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
    # In a recording the pieces of a number are one word, from the start of the first to the end of the last; nothing else is joined.
    pieces = [" $100", ",000", ".", " 24", "-hour", " 7", " ,5", " up", ",3"]
    segment = SimpleNamespace(words=[SimpleNamespace(word=text, start=at / 10, end=at / 10 + 0.1, probability=1 - at / 10) for at, text in enumerate(pieces)])
    joined = transcribe.words_of(segment, True)
    assert [word["text"] for word in joined] == ["$100,000", ".", "24", "-hour", "7", ",5", "up", ",3"]
    assert joined[0] == {"start": 0.0, "end": 0.2, "text": "$100,000", "probability": 0.9}
    assert [word["text"] for word in transcribe.words_of(segment, False)] == [text.strip() for text in pieces]      # a narration keeps them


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


@pytest.mark.parametrize(("options", "engine", "batch"), [
    ([], "batch", 8), (["--sequential", "--local-files-only"], "model", 1), (["--recording", "--names", "Zorba"], "batch", 8)])
def test_the_pass_without_the_batch_and_the_model_that_is_only_local(tmp_path, monkeypatch, capsys, options, engine, batch):
    calls = {}
    recording = "--recording" in options

    def said(settings):
        texts = [" $5", ",000", " Zorba" if settings["hotwords"] else " zurba"]
        return [SimpleNamespace(word=text, start=at * 0.5, end=(at + 1) * 0.5, probability=0.9) for at, text in enumerate(texts)]

    class Engine:
        name = "model"

        def __init__(self, model=None, **settings):
            calls.setdefault("local", settings.get("local_files_only"))
            calls.setdefault("model", model)

        def transcribe(self, audio, **settings):
            calls.update(engine=self.name, settings=settings)
            segment = SimpleNamespace(start=0.0, end=1.5, text=" Pronto.", words=said(settings))
            return iter([segment]), SimpleNamespace(language="pt", language_probability=1.0, duration=1.5)

    class Batch(Engine):
        name = "batch"

    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=Engine, BatchedInferencePipeline=Batch, download_model=lambda name, **_: tmp_path))
    for name in ("model.bin", "config.json", "tokenizer.json"):
        (tmp_path / name).touch()
    silence(tmp_path / "fala.wav", 1.5)
    monkeypatch.setattr(transcribe, "voice_in", lambda read, first, last: [0.05 if 1.0 <= at * 0.032 < 1.28 else 0.9 for at in range(len(read(first, last)) // 512)])
    monkeypatch.setattr(sys, "argv", ["transcribe.py", "--audio", str(tmp_path / "fala.wav"), "--output-dir", str(tmp_path), "--language", "pt", *options])

    assert transcribe.main() == 0

    assert (calls["engine"], calls["local"], calls["model"]) == (engine, engine == "model", str(tmp_path) if engine == "model" else "small")
    assert ("batch_size" in calls["settings"]) == (engine == "batch")
    document = json.loads((tmp_path / "transcript.json").read_text(encoding="utf-8"))
    assert document["processing"]["batchSize"] == batch
    # Only a recording has its numbers joined, its names written right and its words moved to the voice.
    assert [(word["text"], word["start"]) for segment in document["segments"] for word in segment["words"]] == (
        [("$5,000", 0.0), ("Zorba", 1.28)] if recording else [("$5", 0.0), (",000", 0.5), ("zurba", 1.0)])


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


@pytest.mark.parametrize(("name", "words", "voice", "expected"), [
    # Each frame of `voice` is 32 ms: s silence, v voice, d doubt.
    ("the pause is at the start of the word", [(0.0, 0.64)], "s" * 10 + "v" * 10, [(0.32, 0.64)]),
    ("the word before still sounds", [(0.0, 0.64)], "vvvv" + "s" * 8 + "v" * 8, [(0.384, 0.64)]),
    ("a consonant closes the mouth", [(0.0, 0.64)], "v" * 6 + "s" * 5 + "v" * 9, [(0.0, 0.64)]),
    ("the detector only doubts", [(0.0, 0.64)], "d" * 10 + "v" * 10, [(0.0, 0.64)]),
    ("the voice is of the next word", [(0.0, 0.3), (0.5, 0.8)], "s" * 16 + "v" * 10, [(0.0, 0.3), (0.5, 0.8)]),
    ("a few hundredths", [(0.0, 0.1), (0.26, 0.64)], "v" + "s" * 9 + "v" * 10, [(0.0, 0.1), (0.26, 0.64)]),
    ("a whole word in the pause goes to right before the voice", [(0.3, 0.8), (0.8, 1.28)], "s" * 30 + "v" * 10, [(0.76, 0.96), (0.96, 1.28)]),
    ("the voice never comes", [(0.0, 0.64)], "s" * 20, [(0.0, 0.64)]),
])
def test_a_word_starts_when_the_voice_comes_back_and_never_after_its_end(name, words, voice, expected):
    chances = [{"s": 0.05, "d": 0.4, "v": 0.9}[frame] for frame in voice]
    for offset in (0.0, 100.0):                          # a piece of the video has its own sound, and the times of the whole
        spoken = [{"start": start + offset, "end": end + offset, "text": "x", "probability": 1} for start, end in words]
        fixed = spoken_words.starts_at_the_voice(spoken, chances, offset)
        assert [(round(word["start"] - offset, 3), round(word["end"] - offset, 3)) for word in fixed] == expected, name


def test_hearing_a_piece_again_changes_only_its_words(tmp_path, monkeypatch):
    silence(tmp_path / "fala.wav", 10)
    monkeypatch.setattr(transcribe, "voice_in", lambda read, first, last: [0.9] * ((last - first) // 512))
    old = [{"start": float(at), "end": at + 1.0, "text": text, "probability": 1} for at, text in enumerate(["um", "dois", "treis", "quatro", "cinco"])]
    (tmp_path / "old.json").write_text(json.dumps({"language": "pt", "duration": 10, "processing": {"model": "small"}, "segments": [{"words": old}]}), encoding="utf-8")
    said = [SimpleNamespace(word=" três,", start=0.1, end=0.9, probability=1), SimpleNamespace(word=" quatro", start=0.9, end=2.4, probability=1)]
    heard = []

    def hear(part, **options):
        heard.append(len(part) / transcribe.SAMPLE_RATE)
        return iter([SimpleNamespace(start=0.0, end=2.4, text="", words=said)]), None

    retake = {"transcript": str(tmp_path / "old.json"), "pieces": [{"start": 2.5, "end": 3.5}]}
    document = transcribe.heard_again(SimpleNamespace(transcribe=hear), str(tmp_path / "fala.wav"), retake, "medium", {"hotwords": None}, "Zorba")

    assert heard == [2.0, 2.0]                                # the two words the piece touches, whole, and again for the names
    words = [word for segment in document["segments"] for word in segment["words"]]
    assert [words[0], words[1], words[4]] == [old[0], old[1], old[4]]
    assert [(word["text"], word["start"], word["end"]) for word in words[2:4]] == [("três,", 2.1, 2.9), ("quatro", 2.9, 4.0)]
    assert document["processing"] == {"model": "small", "retakes": [
        {"start": 2.5, "end": 3.5, "model": "medium", "wordsBefore": 2, "wordsAfter": 2, "names": "Zorba"}]}
    said.clear()
    with pytest.raises(ValueError, match="não ouviu fala"):
        transcribe.heard_again(SimpleNamespace(transcribe=hear), str(tmp_path / "fala.wav"), retake, "medium", {"hotwords": None})


@pytest.mark.parametrize(("plain", "told", "expected"), [
    ("eu vi a zurba, ontem", "eu vi a Zorba. ontem", "eu vi a Zorba, ontem"),                                         # only the letters
    ("um dois tres quatro zorbba cinco", "Zorba cinco", "um dois tres quatro Zorba cinco"),                    # the pass that skipped speech
    ("eu acho que era isso", "eu Zorba isso", "eu acho que era isso"),                                            # a name nobody said
    ("ele disse sim agora", "ele falou sim agora mesmo Zorba", "ele disse sim agora"),                            # what is not a name stays
    ("no beko azul", "no Beco Azul", "no Beco Azul"),
    ("then he said", "then the said", "then he said"),                                                          # a common word of «The Rock»
    ("uma koka -kola e uma cocacola", "uma Coca -Cola e uma Coca -Cola", "uma Coca -Cola e uma Coca-Cola"),     # Whisper cuts at the hyphen
])
def test_the_names_correct_the_spelling_and_never_take_or_add_a_word(plain, told, expected):
    def words(text, late=0.0):
        return [{"start": at + late, "end": at + late + 0.9, "text": word, "probability": 0.5} for at, word in enumerate(text.split())]

    fixed = spoken_words.with_names(words(plain), words(told, 0.3), ["Zorba", " Beco Azul", "The Rock", "Coca-Cola"])
    assert fixed == words(expected)                      # the times are those of the plain pass

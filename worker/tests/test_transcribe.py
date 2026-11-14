import json

from transcription.transcribe import captions_from_words, join_words, report_progress, srt_time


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

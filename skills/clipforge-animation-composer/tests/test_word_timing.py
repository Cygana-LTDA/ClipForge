"""Script against transcript: numbers in words and in digits, the pause Whisper hides, and what came out wrong."""
import json
import math
import struct
import wave

import pytest

import audio
import composer
from spoken_numbers import comparable
from word_timing import add_pauses, align_scenes, check_speech, speech_lines

RATE = 8000


def words(*rows):
    return [{"index": i, "text": text, "start": start, "end": end} for i, (text, start, end) in enumerate(rows)]


def even(text, step=0.4):
    return words(*((t, i * step, (i + 1) * step) for i, t in enumerate(text.split())))


def narrative(*texts, language="pt-BR"):
    return {"title": "T", "language": language, "scenes": [
        {"name": f"C{i + 1}", "narration": t} if isinstance(t, str) else {"name": f"C{i + 1}", "narration": "", "durationSeconds": t}
        for i, t in enumerate(texts)]}


def write_wav(path, *stretches):
    """(seconds, amplitude) in a row."""
    samples = [int(level * math.sin(i * 0.4)) for seconds, level in stretches for i in range(round(seconds * RATE))]
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return path


@pytest.mark.parametrize("language, script, heard", [
    ("pt-BR", "em dois mil e vinte e seis chegou", "em 2026 chegou"), ("pt-BR", "mil e duzentos reais", "R$1.200"),
    ("pt-BR", "vinte por cento", "20%"), ("pt-BR", "dois e três", "2 e 3"), ("pt-BR", "três vírgula cinco", "3,5"),
    ("pt-BR", "cento e vinte e cinco mil", "125 mil"), ("pt-BR", "dois milhões", "2.000.000"), ("pt-BR", "a primeira vez", "a 1ª vez"),
    ("pt-BR", "vinte, trinta", "20, 30"), ("pt-BR", "mil novecentos e noventa e nove", "1999"), ("en", "twenty twenty-six", "2026"),
    ("en", "one hundred and five", "105"), ("en", "nineteen eighty-four", "1984"), ("en", "three thousand two hundred", "3,200"),
    ("en", "five dollars", "$5")])
def test_a_number_is_the_same_in_words_and_in_digits(language, script, heard):
    assert [i.text for i in comparable(script.split(), language)] == [i.text for i in comparable(heard.split(), language)]


def test_text_without_numbers_keeps_one_token_per_word():
    items = comparable("O guarda-chuva não abriu, e o sol saiu.".split(), "pt-BR")
    assert [i.text for i in items] == ["o", "guardachuva", "nao", "abriu", "e", "o", "sol", "saiu"]
    assert [(i.first, i.last) for i in items] == [(k, k) for k in range(8)]


def test_a_year_at_the_end_of_a_scene_stays_in_it():
    result = align_scenes(narrative("Isso foi em dois mil e vinte e seis.", "Depois mudou."), even("Isso foi em 2026. Depois mudou."))
    assert [(r["wordStart"], r["wordEnd"], r["note"]) for r in result] == [(0, 3, ""), (4, 5, "")]
    assert (result[0]["matched"], result[0]["expected"]) == (9, 9)
    back = align_scenes(narrative("Isso foi em 2026.", "Depois mudou."), even("Isso foi em dois mil e vinte e seis. Depois mudou."))
    assert [(r["wordStart"], r["wordEnd"]) for r in back] == [(0, 8), (9, 10)]


def test_the_pause_hidden_by_the_transcript_is_measured_in_the_audio(tmp_path):
    # Whisper says «tudo.» goes until 2.0 s; the voice stops at 1.2 s and a click at 1.6 s is not a word.
    wav = write_wav(tmp_path / "narration.wav", (1.2, 9000), (0.4, 12), (0.01, 9000), (0.39, 12), (1.0, 9000))
    heard = words(("Parou", 0, 0.6), ("tudo.", 0.6, 1.9), ("Voltou.", 2.0, 3.0))
    result = align_scenes(narrative("Parou tudo.", "Voltou."), heard)
    add_pauses(result, heard, audio.speech_windows(audio.loudness_windows(wav)))
    assert (result[0]["speechEndSeconds"], result[0]["speechEndFrame"], result[0]["pauseSeconds"]) == (1.2, 36, 0.8)
    assert result[0]["tailFrames"] == 60 - 57
    assert "tailFrames" not in result[1] and result[1]["pauseSeconds"] == 0


def test_a_silent_scene_takes_its_frames_of_the_pause_first(tmp_path):
    wav = write_wav(tmp_path / "n.wav", (1.0, 9000), (2.0, 0), (1.0, 9000))
    heard = words(("Um.", 0, 1.0), ("Dois.", 3.0, 4.0))
    voiced = audio.speech_windows(audio.loudness_windows(wav))
    for seconds, tail, note in ((1.5, 15, ""), (3, 0, "faltam 30 quadros")):
        result = align_scenes(narrative("Um.", seconds, "Dois."), heard)
        add_pauses(result, heard, voiced)
        assert result[1] == {"name": "C2", "durationFrames": round(seconds * 30)}
        assert result[0]["tailFrames"] == tail and note in result[0]["note"]


def test_align_reads_the_audio_beside_the_transcript(tmp_path, capsys):
    write_wav(tmp_path / "narration.wav", (1.0, 9000), (1.0, 0), (1.0, 9000))
    (tmp_path / "t.json").write_text(json.dumps({"durationMilliseconds": 3000, "words": [
        {"index": 0, "text": "Um.", "startSeconds": 0, "endSeconds": 1.5}, {"index": 1, "text": "Dois.", "startSeconds": 2, "endSeconds": 3}]}))
    data = narrative("Um.", "Dois.")
    for scene in data["scenes"]:
        scene.update(beat="b", visual="v")
    (tmp_path / "n.json").write_text(json.dumps(data))
    assert composer.main(["align", str(tmp_path / "n.json"), str(tmp_path / "t.json")]) == 0
    assert "a voz para em 1.00 s (quadro 30), pausa de 1.00 s; tailFrames até 15 segura a cena na pausa" in capsys.readouterr().out


def test_what_was_not_said_as_written_is_shown():
    data = {**narrative("x", "y"), "scenes": [
        {"name": "A", "paragraphs": ["Parou tudo.", "O disco morreu."], "narration": ""}, {"name": "B", "narration": "Tem vinte e uma cópias."}]}
    rows = check_speech(data, even("Parou tudo. Odisco moveu. Tem 21 cópias."))
    assert [row["ok"] for row in rows] == [True, False, True]
    assert rows[1]["heard"] == "" or "moveu" in rows[1]["heard"]
    lines = speech_lines(rows)
    assert "1 de 3 trechos" in lines[0] and "A: roteiro «O disco morreu.»" in lines[1]
    assert speech_lines(rows[:1]) == ["fala conferida: os 1 trechos saíram como no roteiro"]


def test_words_that_are_not_in_the_script_are_a_warning_too():
    # A real take (28/12/2026): every word but one is there, after six that nobody wrote.
    data = {**narrative("x"), "scenes": [{"name": "A", "narration": "", "paragraphs": [
        "Você confia no backup da sua empresa?", "Backup que ninguém testou é só esperança."]}]}
    rows = check_speech(data, even("Você confia no backup da sua empresa? Claro que eu não quero ver que ninguém testou, é só esperança."))
    assert [(row["ok"], row.get("extra")) for row in rows] == [(True, None), (False, 5)]
    assert "5 a mais" in speech_lines(rows)[1]
    # One loose word that Whisper puts in a breath is not one.
    rows = check_speech(data, even("Você confia no backup da sua empresa? É, backup que ninguém testou é só esperança."))
    assert [row["ok"] for row in rows] == [True, True]

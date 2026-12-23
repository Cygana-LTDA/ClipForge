"""Preparo da base de voz com WAV sintético: conferências, cópias novas, revisão do texto."""
import hashlib
import json
import shutil

import numpy as np
import pytest

from voicebase_audio import RATE, analysis, breath, silence, speech, take, write
from worker.narration.voicebase import manifest, prepare

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg não está no PATH")

# 0,5 s de silêncio, 2 s de fala, 0,2 s de silêncio, 0,3 s de inspiração, 0,4 s de silêncio.
LAYOUT = (0.5, 2.0, 0.2, 0.3, 0.4)


def recording():
    head, body, gap, inhale, tail = LAYOUT
    return take(silence(head), speech(body), silence(gap), breath(inhale), silence(tail))


def base_with(tmp_path, relative="referencias/neutro-v1.wav", samples=None, text="Uma frase de teste."):
    path = write(tmp_path / relative, recording() if samples is None else samples)
    if text:
        path.with_suffix(".txt").write_text(text + "\n", encoding="utf-8")
    return path


def entry(tmp_path, relative="referencias/neutro-v1.wav"):
    return manifest.load(tmp_path)["files"][relative]


def copy_samples(tmp_path, copy):
    return analysis.read_recording(tmp_path / copy["path"])


def test_analysis_finds_speech_and_the_final_breath():
    found = analysis.analyze(recording(), RATE)
    assert found.start == pytest.approx(0.5, abs=0.03)
    assert found.end == pytest.approx(2.5, abs=0.06)
    assert found.breath_before is None
    assert found.breath_after.start == pytest.approx(2.7, abs=0.05)
    assert found.breath_after.level_dbfs == pytest.approx(-43, abs=2)


def test_copy_is_24k_mono_ends_with_silence_and_drops_the_final_breath(tmp_path):
    original = base_with(tmp_path)
    before = hashlib.sha256(original.read_bytes()).hexdigest()

    summary = prepare.prepare(tmp_path)

    assert summary["copied"] == 1 and summary["errors"] == [] and summary["pendingReview"] == 1
    assert hashlib.sha256(original.read_bytes()).hexdigest() == before
    saved = entry(tmp_path)
    assert saved["textStatus"] == "para-revisar" and saved["breathAfter"]
    assert any(issue["code"] == "inspiracao-no-fim" for issue in saved["issues"])
    copy = saved["copies"][0]
    result = copy_samples(tmp_path, copy)
    assert (result.rate, result.bits, result.channels) == (24_000, 16, 1)
    # 100 ms antes da fala, a fala e 300 ms de silêncio digital: a inspiração ficou de fora.
    assert result.seconds == pytest.approx(0.1 + 2.0 + 0.3, abs=0.08)
    assert not np.any(result.samples[-int(0.29 * 24_000):])
    assert (tmp_path / copy["path"]).with_suffix(".txt").read_text(encoding="utf-8") == "Uma frase de teste.\n"


def test_tail_variants(tmp_path):
    base_with(tmp_path)
    prepare.prepare(tmp_path, tail_mode="seco")
    prepare.prepare(tmp_path, tail_mode="silencio", tail_ms=1000)
    prepare.prepare(tmp_path, keep_final_breath=True)

    seconds = {copy["variant"]: copy["durationSeconds"] for copy in entry(tmp_path)["copies"]}

    assert seconds["seco-0"] == pytest.approx(2.1, abs=0.08)
    assert seconds["silencio-1000"] == pytest.approx(3.1, abs=0.08)
    assert seconds["silencio-300-com-inspiracao"] == pytest.approx(0.1 + 2.5 + 0.3, abs=0.1)


def test_dry_cut_margin_never_reaches_the_breath(tmp_path):
    base_with(tmp_path)
    prepare.prepare(tmp_path, tail_mode="seco", tail_ms=2000)
    assert entry(tmp_path)["copies"][0]["durationSeconds"] == pytest.approx(0.1 + 2.2, abs=0.08)


def test_rerun_reuses_and_a_new_take_gets_a_new_name_and_loses_the_review(tmp_path):
    original = base_with(tmp_path)
    prepare.prepare(tmp_path)
    prepare.review(tmp_path, ["referencias/neutro-v1.wav"], "conferi, está igual")
    again = prepare.prepare(tmp_path)
    assert (again["reused"], again["copied"], again["pendingReview"]) == (1, 0, 0)
    first = entry(tmp_path)["copies"][0]

    write(original, take(silence(0.3), speech(1.5, seed=3), silence(0.3)))
    prepare.prepare(tmp_path)

    saved = entry(tmp_path)
    assert saved["textStatus"] == "para-revisar" and saved["review"] is None
    assert saved["copies"][0]["path"] != first["path"]
    assert (tmp_path / first["path"]).is_file()


def test_review_needs_the_users_words_and_dies_with_a_text_change(tmp_path):
    original = base_with(tmp_path)
    prepare.prepare(tmp_path)
    with pytest.raises(ValueError):
        prepare.review(tmp_path, ["referencias/neutro-v1.wav"], "  ")

    prepare.review(tmp_path, ["referencias/neutro-v1.wav"], "li tudo, está certo")
    saved = entry(tmp_path)
    assert saved["textStatus"] == "revisado" and saved["review"]["userWords"] == "li tudo, está certo"

    original.with_suffix(".txt").write_text("Outra frase.\n", encoding="utf-8")
    prepare.prepare(tmp_path)
    assert entry(tmp_path)["textStatus"] == "para-revisar"


def test_text_comes_from_the_recording_script_and_whisper_only_checks(tmp_path):
    base_with(tmp_path, text=None)
    base_with(tmp_path, "amostras/neutro/01.wav", text=None)
    roteiro = {"sentences": [{"id": "neutro-01", "style": "neutro", "text": "Frase do roteiro."}],
               "references": [{"style": "neutro", "text": "Texto contínuo de referência."}], "anchor": "Âncora."}
    (tmp_path / "roteiro").mkdir()
    (tmp_path / "roteiro" / "roteiro.json").write_text(json.dumps(roteiro), encoding="utf-8")
    heard = []

    def whisper(paths):
        heard.extend(path.name for path in paths)
        return {str(path): {"words": [{"text": word} for word in "texto continuo de outra coisa".split()]} for path in paths}

    prepare.prepare(tmp_path, transcriber=whisper)

    reference = entry(tmp_path)
    assert reference["text"] == "Texto contínuo de referência." and reference["textStatus"] == "para-revisar"
    assert any(issue["code"] == "whisper-discorda" for issue in reference["issues"])
    assert entry(tmp_path, "amostras/neutro/01.wav")["text"] == "Frase do roteiro."
    assert heard == ["neutro-v1.wav"]


def test_a_missing_last_word_blocks_the_copy_until_the_user_confirms_the_text(tmp_path):
    base_with(tmp_path, text="Guarde o cabo no rack.")
    summary = prepare.prepare(tmp_path, transcriber=lambda paths: {
        str(path): {"words": [{"text": word} for word in "Guarde o cabo no".split()]} for path in paths})
    blocked = entry(tmp_path)
    issue = next(issue for issue in blocked["issues"] if issue["code"] == "ultima-palavra")
    assert issue["level"] == "erro" and "«rack»" in issue["message"] and "revisão" in issue["message"]
    assert blocked["copies"] == [] and summary["errors"]
    # O que já foi ouvido fica no manifesto: rodar sem Whisper não libera a cópia.
    assert prepare.prepare(tmp_path)["errors"]
    # O usuário ouviu e a palavra está lá: a revisão dele vale mais que o Whisper.
    prepare.review(tmp_path, ["referencias/neutro-v1.wav"], "ouvi até o fim, está completo")
    assert not prepare.prepare(tmp_path)["errors"]
    assert entry(tmp_path)["copies"]


def test_whisper_hears_every_pending_file_in_one_batch_and_only_once(tmp_path):
    base_with(tmp_path, text="Uma frase de teste.")
    base_with(tmp_path, "amostras/neutro/01.wav", text=None)
    base_with(tmp_path, "amostras/neutro/02.wav", text="Já tem texto.")
    batches = []

    def whisper(paths):
        batches.append(sorted(path.name for path in paths))
        return {str(path): {"error": "arquivo ilegível"} if path.name == "01.wav"
                else {"words": [{"text": word} for word in "Uma frase de teste".split()]} for path in paths}

    prepare.prepare(tmp_path, transcriber=whisper)
    assert batches == [["01.wav", "neutro-v1.wav"]]
    # Um arquivo que o Whisper não lê não derruba os outros, e é o único ouvido de novo.
    assert any(issue["code"] == "whisper-falhou" for issue in entry(tmp_path, "amostras/neutro/01.wav")["issues"])
    assert entry(tmp_path)["whisperDraft"] == "Uma frase de teste"
    prepare.prepare(tmp_path, transcriber=whisper)
    assert batches[1:] == [["01.wav"]]


def test_wrong_format_and_clipping_are_errors_without_a_copy(tmp_path):
    base_with(tmp_path)
    write(tmp_path / "amostras/neutro/01.wav", recording(), bits=16)
    (tmp_path / "amostras/neutro/01.txt").write_text("a", encoding="utf-8")
    loud = take(silence(0.3), np.clip(speech(1.0) * 20, -1, 1), silence(0.3))
    base_with(tmp_path, "amostras/neutro/02.wav", samples=loud)

    summary = prepare.prepare(tmp_path)

    codes = {relative: {issue["code"] for issue in item["issues"]} for relative, item in manifest.load(tmp_path)["files"].items()}
    assert "formato" in codes["amostras/neutro/01.wav"] and "clipping" in codes["amostras/neutro/02.wav"]
    assert len(summary["errors"]) == 2 and summary["copied"] == 1


def test_room_tone_sets_the_noise_floor_and_flags_a_noisy_room(tmp_path):
    write(tmp_path / "ruido-de-sala/sessao-1.wav", silence(1.0, dbfs=-45))
    base_with(tmp_path)

    summary = prepare.prepare(tmp_path)

    assert manifest.load(tmp_path)["roomNoiseDbfs"] == pytest.approx(-45, abs=1)
    assert any("ruído da sala" in warning for warning in summary["warnings"])

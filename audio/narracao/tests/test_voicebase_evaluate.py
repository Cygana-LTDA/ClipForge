"""Métricas e avaliação da voz: WER, inspiração, começos copiados (casos do piloto N6 em áudio sintético),
identidade da voz e o fluxo pela API, com uma API falsa. O motor não roda aqui."""
import io
import json
import wave

import numpy as np
import pytest

from voicebase_audio import analysis, breath, silence, speech, take, write
from audio.narracao.voicebase import evaluate, manifest, metrics
from audio.narracao.voicebase.__main__ import main

RATE = 24_000


def clip(*parts):
    return take(*parts)


def test_wer_accepts_equivalent_spellings_and_reports_the_wrong_words():
    same = metrics.word_errors("São nove cabos para o Wi-Fi.", "são 9 cabos pra o wifi")
    assert same["wer"] == 0 and same["referenceWords"] == 6
    wrong = metrics.word_errors("O rack fica no fim.", "O rec fica no fim agora")
    assert wrong["errors"] == [["rack", "rec"], [None, "agora"]]
    assert metrics.word_errors("o rack", "o hack", {"hack": "rack"})["wer"] == 0


def test_equivalences_accept_the_spelling_whisper_writes(tmp_path):
    expected, heard = "Chegue às nove e meia.", "chegue às 9h30"
    assert metrics.word_errors(expected, heard)["wordErrors"] > 0
    assert metrics.word_errors(expected, heard, {"9h30": "nove e meia"})["wordErrors"] == 0
    path = tmp_path / "grafias.json"
    path.write_text('{"9h30": "nove e meia"}', encoding="utf-8")
    assert metrics.load_equivalences(path) == {"9h30": "nove e meia"}
    for wrong in ('["9h30"]', '{"9h30": 9}', '{"...": "nove"}'):
        path.write_text(wrong, encoding="utf-8")
        with pytest.raises(ValueError, match="grafia"):
            metrics.load_equivalences(path)


def test_breath_before_speech_and_pace_come_from_the_signal():
    with_breath = clip(breath(0.3, RATE), silence(0.05, RATE), speech(2.0, RATE))
    clean = clip(silence(0.05, RATE), speech(2.0, RATE))

    found = metrics.speech_measures(with_breath, RATE, 5)
    assert found["breathBefore"]["levelDbfs"] == pytest.approx(-43, abs=2)
    assert found["secondsPerWord"] == pytest.approx(0.4, abs=0.03) and not found["paceOutOfRange"]
    assert metrics.speech_measures(clean, RATE, 5)["breathBefore"] is None
    assert metrics.speech_measures(clean, RATE, 20)["paceOutOfRange"]


@pytest.mark.parametrize("heard, missing", [
    ("guarde o cabo no", "rack"), ("guarde", "rack"), ("", "rack"),
    ("guarde o cabo no rack", None), ("guarde o cabo no rec", None), ("o cabo no rack", None)])
def test_the_last_word_is_missing_only_when_nothing_was_heard_in_its_place(heard, missing):
    assert metrics.last_word_missing("Guarde o cabo no rack.", heard) == missing


def test_a_copied_breath_is_found_across_paragraphs():
    # Piloto N6: dois parágrafos diferentes começavam com a mesma inspiração (correlação 0,98).
    copied = breath(0.5, RATE, seed=11)
    first = clip(copied, speech(1.0, RATE, seed=1))
    second = clip(silence(0.1, RATE, dbfs=-90), copied, speech(1.0, RATE, pitch=190, seed=2))
    third = clip(breath(0.5, RATE, seed=12), speech(1.0, RATE, pitch=110, seed=3))

    found = metrics.copied_onsets([("a", first), ("b", second), ("c", third)], RATE)

    assert found["maxOnsetCorrelation"] > 0.95
    assert [(pair["a"], pair["b"]) for pair in found["copiedOnsets"]] == [("a", "b")]
    assert metrics.onset_correlation(first, third, RATE) < 0.5


def test_similarity_is_never_invented_without_the_model():
    assert metrics.speaker_similarity(["a"], ["b"], [("b", "c")]) == \
        {"status": "modelo não autorizado", "value": None, "ceiling": None}
    vectors = {"gen": [1.0, 0.0], "real1": [1.0, 0.0], "real2": [0.6, 0.8]}
    found = metrics.speaker_similarity(["gen"], ["real1", "real2"], [("real1", "real2")], vectors.__getitem__)
    assert found["value"] == pytest.approx(0.8) and found["ceiling"] == pytest.approx(0.6)


def test_voice_identity_matches_what_the_api_hashes():
    # Saída do System.Text.Json (JsonSerializerDefaults.Web, .NET 10) para o mesmo objeto.
    text = "Olá, \"mundo\" <a&b> 'x' + ` \\ / \n\t\u007f é — «ç» 😀 $ % = ?"
    assert evaluate.voice_identity_json("ab", text, "2.0", 10) == (
        '{"engine":"voxcpm2","mode":"clone","settings":{"cfgValue":2.0,"inferenceTimesteps":10},"referenceSha256":"ab",'
        '"referenceText":"Ol\\u00E1, \\u0022mundo\\u0022 \\u003Ca\\u0026b\\u003E \\u0027x\\u0027 \\u002B \\u0060 \\\\ / '
        '\\n\\t\\u007F \\u00E9 \\u2014 \\u00AB\\u00E7\\u00BB \\uD83D\\uDE00 $ % = ?"}')


def test_only_the_local_api_is_accepted():
    with pytest.raises(ValueError):
        evaluate.Api("https://example.com/api")
    evaluate.Api("http://[::1]:5187/api")


def test_segment_words_follow_durations_and_pauses():
    segments = [{"number": 1, "durationMilliseconds": 1000, "pauseAfterMilliseconds": 500},
                {"number": 2, "durationMilliseconds": 1000, "pauseAfterMilliseconds": 0}]
    words = [{"text": "um", "startSeconds": 0.2, "endSeconds": 0.6}, {"text": "dois", "startSeconds": 1.6, "endSeconds": 2.0},
             {"text": "três", "startSeconds": 2.4, "endSeconds": 2.9}]
    assert [[w["text"] for w in part] for part in evaluate.segment_words(segments, words)] == [["um"], ["dois", "três"]]


SENTENCES = [{"id": "neutro-05", "style": "neutro", "text": "A casa é azul."},
             {"id": "serio-02", "style": "serio", "text": "O cabo está solto."}]


def wav_bytes(samples):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as target:
        target.setnchannels(1)
        target.setsampwidth(2)
        target.setframerate(RATE)
        target.writeframes(np.rint(np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return buffer.getvalue()


class FakeApi:
    """Só o que a avaliação usa, com os nomes de campo de NarrationContracts.cs."""

    def __init__(self, voices_sha):
        self.voices_sha, self.posts, self.revisions, self.profiles, self.jobs = voices_sha, [], [], {}, {}
        self.fail_jobs_reads = 0
        self.tests, self.test_voices_sha = {}, voices_sha

    def __call__(self, method, url, body, headers):
        path = url.split("/api", 1)[1]
        data = json.loads(body) if body else None
        if method == "POST":
            key = headers["Idempotency-Key"]
            self.posts.append((path.rsplit("/", 1)[1], key, data))
            if path == "/narration-tests":
                self.tests.setdefault(key, {"id": f"test-{len(self.tests) + 1}", "texts": data["texts"]})
                return 202, json.dumps({"id": self.tests[key]["id"]}).encode()
            if path.endswith("/profiles"):
                self.profiles.setdefault(key, f"profile-{len(self.profiles) + 1}")
                return 200, json.dumps({"id": self.profiles[key]}).encode()
            if key not in self.jobs:
                number = len(self.revisions) + 1
                self.revisions.append(f"revision-{number}")
                self.jobs[key] = {"id": f"job-{number}", "status": "completed", "resultRevisionId": f"revision-{number}"}
            return 202, json.dumps({"id": self.jobs[key]["id"]}).encode()
        if path == "/narration-models":
            return 200, json.dumps([{"id": "voxcpm2-clone", "version": "v/pipeline-1", "voicesSha256": self.voices_sha}]).encode()
        if path.endswith("/narration"):
            if self.fail_jobs_reads and self.jobs:
                self.fail_jobs_reads -= 1
                return 500, b"interrompido"
            return 200, json.dumps({"scriptRevisionId": "script-1", "jobs": list(self.jobs.values()),
                                    "currentRevisionId": self.revisions[-1] if self.revisions else None,
                                    "currentRevision": {"number": len(self.revisions)} if self.revisions else None}).encode()
        if path.endswith("/audio"):
            return 200, wav_bytes(clip(silence(0.1, RATE), speech(1.6, RATE, seed=len(path)), silence(0.1, RATE)))
        if path.endswith("/transcript"):
            words = "a casa é azul o cabo está solto".split()
            starts = [0.2, 0.5, 0.8, 1.1, 2.5, 2.8, 3.1, 3.4]
            return 200, json.dumps({"model": "small", "language": "pt", "words": [
                {"text": w, "startSeconds": s, "endSeconds": s + 0.2} for w, s in zip(words, starts)]}).encode()
        if path.startswith("/narration-tests/"):
            if self.fail_jobs_reads:
                self.fail_jobs_reads -= 1
                return 500, b"interrompido"
            test = next(entry for entry in self.tests.values() if path.endswith(entry["id"]))
            return 200, json.dumps({
                "id": test["id"], "document": {"profile": {"voicesSha256": self.test_voices_sha}},
                "job": {"status": "completed"}, "transcript": {"status": "completed"},
                "audio": {"segments": [{"number": i, "text": text, "durationMilliseconds": 1800, "pauseAfterMilliseconds": 500}
                                       for i, text in enumerate(test["texts"], 1)]}}).encode()
        segments = [{"id": f"s{i}", "number": i, "text": sentence["text"], "durationMilliseconds": 1800,
                     "pauseAfterMilliseconds": 500} for i, sentence in enumerate(SENTENCES, 1)]
        return 200, json.dumps({"segments": segments, "transcript": {"status": "completed"}}).encode()


def candidate_in(tmp_path, **options):
    path = write(tmp_path / "ref.wav", clip(silence(0.1), speech(2.0), silence(0.3)))
    path.with_suffix(".txt").write_text("Uma referência qualquer.\n", encoding="utf-8")
    return evaluate.candidate("atual", path, None, tmp_path, [s["text"] for s in SENTENCES], **options)


AGENT = {"agentRunId": "run-1", "skillVersion": "9.9.9"}


def run(api, tmp_path, item, project="p1", **options):
    return evaluate.evaluate(evaluate.Api(transport=api), project, item, SENTENCES, tmp_path / "run",
                             sleep=lambda _: None, **options)


def test_evaluation_goes_through_the_api_with_the_same_take_seeds(tmp_path):
    item = candidate_in(tmp_path)
    api = FakeApi(item["voicesSha256"])

    report = run(api, tmp_path, item, agent=AGENT)

    profiles = [body for kind, _, body in api.posts if kind == "profiles"]
    # A revisão N usa seed + N - 1: o perfil desconta as revisões anteriores e a tomada fica 1000, 2000, 3000.
    assert [body["seed"] for body in profiles] == [1000, 1999, 2998]
    assert all(body["actor"] == {"requestId": key, "skill": "clipforge-narration-producer", **AGENT} for _, key, body in api.posts)
    assert [body["expectedRevisionId"] for kind, _, body in api.posts if kind == "jobs"] == [None, "revision-1", "revision-2"]
    assert report["summary"]["takes"] == 6 and report["summary"]["wer"] == 0
    assert report["summary"]["similarity"]["status"] == "modelo não autorizado"
    assert report["transcription"] == {"model": "small", "language": "pt"}
    assert (tmp_path / "run" / "relatorio.md").read_text(encoding="utf-8").count("atual") == 1


def test_an_agent_is_named_with_the_version_of_its_skill(tmp_path, capsys):
    """A narração não lê a versão no SKILL.md: quem opera diz, e a API recusaria um agente sem ela."""
    assert main(["evaluate", "--reference", str(tmp_path / "x.wav"), "--label", "x", "--agent-run-id", "run-1"]) == 1
    assert "--skill-version" in capsys.readouterr().err


def test_resume_reuses_the_keys_and_spends_no_new_job(tmp_path):
    item = candidate_in(tmp_path)
    api = FakeApi(item["voicesSha256"])
    api.fail_jobs_reads = 1
    with pytest.raises(ValueError):
        run(api, tmp_path, item)
    assert len(api.jobs) == 1

    run(api, tmp_path, item)

    assert len(api.jobs) == 3 and len(api.profiles) == 3


def test_without_a_production_the_voice_test_measures_the_same_way(tmp_path):
    item = candidate_in(tmp_path)
    api = FakeApi(item["voicesSha256"])
    api.fail_jobs_reads = 1
    with pytest.raises(ValueError):
        run(api, tmp_path, item, project=None, agent=AGENT)

    report = run(api, tmp_path, item, project=None, agent=AGENT)       # retoma: nenhum teste a mais

    assert {kind for kind, _, _ in api.posts} == {"narration-tests"} and len(api.tests) == 3
    bodies = [body for _, _, body in api.posts]
    assert [body["seed"] for body in bodies] == [1000, 2000, 3000]
    assert all(body["transcribe"] and (body["modelId"], body["voice"]) == ("voxcpm2-clone", "voxcpm2:clone-user") for body in bodies)
    assert report["summary"]["takes"] == 6 and report["summary"]["wer"] == 0

    api.test_voices_sha = "0" * 64      # a API foi reiniciada com outra referência no meio
    with pytest.raises(ValueError, match="outra referência"):
        evaluate.evaluate(evaluate.Api(transport=api), None, item, SENTENCES, tmp_path / "outra", sleep=lambda _: None)


def test_wrong_reference_in_the_api_stops_before_any_write(tmp_path):
    item = candidate_in(tmp_path)
    api = FakeApi("0" * 64)
    with pytest.raises(ValueError, match="CloneReferenceWav"):
        run(api, tmp_path, item)
    assert api.posts == []


def test_test_sentences_and_unreviewed_copies_are_refused(tmp_path):
    path = write(tmp_path / "teste/neutro-05.wav", clip(silence(0.1), speech(2.0), silence(0.3)))
    path.with_suffix(".txt").write_text("A casa é azul.\n", encoding="utf-8")
    texts = [s["text"] for s in SENTENCES]
    with pytest.raises(ValueError, match="teste"):
        evaluate.candidate("x", path, None, tmp_path, texts)

    path.with_suffix(".txt").write_text("Outro texto.\n", encoding="utf-8")
    document = manifest.load(tmp_path)
    document["files"]["teste/neutro-05.wav"] = {"sha256": manifest.sha256_file(path), "role": "teste", "copies": []}
    manifest.save(tmp_path, document)
    with pytest.raises(ValueError, match="teste"):
        evaluate.candidate("x", path, None, tmp_path, texts)

    document["files"] = {"referencias/neutro-v1.wav": {"sha256": manifest.sha256_file(path), "role": "referencia", "copies": []}}
    manifest.save(tmp_path, document)
    with pytest.raises(ValueError, match="revisado"):
        evaluate.candidate("x", path, None, tmp_path, texts)
    assert evaluate.candidate("x", path, None, tmp_path, texts, experimental=True)["experimental"]
    # Apontar outra base não dispensa a revisão: o manifesto que contém o arquivo continua valendo.
    with pytest.raises(ValueError, match="revisado"):
        evaluate.candidate("x", path, None, tmp_path / "outra-base", texts)


def test_reports_with_different_rules_do_not_share_a_table(tmp_path):
    item = candidate_in(tmp_path)
    report = run(FakeApi(item["voicesSha256"]), tmp_path, item)
    other = {**report, "metricsVersion": report["metricsVersion"] + 1}
    with pytest.raises(ValueError):
        evaluate.compare([report, other])

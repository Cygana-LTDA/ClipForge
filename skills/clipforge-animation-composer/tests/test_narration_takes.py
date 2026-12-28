"""The spelling of the script in the caption, the takes of a stretch and the voice tests, against a fake API."""
import json

import pytest

import composer
import narrate_fake
import narration_takes
import word_timing

SCENE = {"name": "Abertura", "beat": "gancho", "visual": "sala", "paragraphs": ["Respire fundo.", {"text": "Durma cedo.", "seed": 7}]}
NARRATIVE = {"title": "Rotina", "language": "pt-BR", "brand": "pixel", "voice": narrate_fake.VOICE, "scenes": [SCENE],
             "sources": [{"id": "s", "title": "Conta", "origin": "calculation", "note": "conta", "accessedAt": "2026-12-28"}],
             "claims": [{"id": "c", "text": "x", "evidence": [{"source": "s", "excerpt": "x"}]}]}


def take(segment, audio, current=False, seed=1, revision=1, review=None):
    return {"segmentId": segment, "revisionId": f"narration-{revision}", "revisionNumber": revision, "seed": seed,
            "durationMilliseconds": 1200, "audioSha256": audio, "current": current, "review": review}


def paragraph(number, text, *takes):
    return {"paragraphId": f"p{number}", "number": number, "text": text, "takes": list(takes)}


TWO = [paragraph(1, "Respire fundo.", take("s1", "a", current=True), take("s0", "z", seed=4, review={"decision": "rejected"})),
       paragraph(2, "Durma cedo.", take("s2", "b", current=True, seed=7))]


@pytest.fixture
def work(tmp_path, fake):
    """A folder as `narrate` leaves it, whose project already has a document and an image."""
    (tmp_path / "n.json").write_text(json.dumps(NARRATIVE), encoding="utf-8")
    (tmp_path / "ids.json").write_text(json.dumps({"productionProjectId": narrate_fake.PROJECT, "narrationRevisionId": "narration-1"}), encoding="utf-8")
    (tmp_path / "speech-check.json").write_text(json.dumps([{"ok": False, "heard": "Espar fundo"}, {"ok": True, "heard": "Durma cedo."}]), encoding="utf-8")
    (tmp_path / "composer-state.json").write_text(json.dumps({"api": fake.base, "projectId": "animation-1", "revisionId": "rev-9",
                                                              "assets": {"sala": "asset-1"}, "narration": {}}), encoding="utf-8")
    return tmp_path


def retake(work, *more):
    return composer.main(["retake", str(work / "n.json"), "--out", str(work), "--poll", "0", *more])


def narrate(fake, tmp_path, **answers):
    path = tmp_path / "n.json"
    path.write_text(json.dumps(NARRATIVE), encoding="utf-8")
    narrate_fake.answer(fake, **answers)
    return composer.main(["narrate", str(path), "--out", str(tmp_path / "o"), "--api", fake.base, "--scratch-approve", "--poll", "0"])


def test_the_caption_gets_the_spelling_of_the_script_and_the_check_stays_on_what_was_heard(tmp_path, fake, capsys):
    fixes = [{"word": 0, "text": "Respire"}, {"word": 3, "hide": True}]
    spelling = {"captionFixes": fixes, "left": [{"script": "Durma cedo.", "heard": "que bacana"}], "scriptWords": 4, "differentBefore": 3, "differentAfter": 2, "checked": True}
    refused = [{"model": "medium", "reason": "Transcrição tem timestamp de segmento inválido."}]
    assert narrate(fake, tmp_path, words=("Espar", "fundo.", "que", "bacana"), spelling=spelling, refused=refused) == 0
    block = json.loads((tmp_path / "o" / "audio-narration.json").read_text(encoding="utf-8"))
    assert block["captionFixes"] == fixes and len(block) == 4
    shown = capsys.readouterr().out
    assert "das 4 palavras, 3 saíram escritas diferente do roteiro e 2 continuam depois da correção" in shown and "roteiro «Durma cedo.» · ouvido «que bacana»" in shown
    assert "saída do modelo medium foi recusada (Transcrição tem timestamp" in shown
    assert "ATENÇÃO: 2 de 2 trechos" in shown


def test_what_the_voice_said_comes_from_the_pass_without_the_script(tmp_path, fake, capsys):
    """The transcript has the hint and writes the script; the voice said something else."""
    assert narrate(fake, tmp_path, words=("Respire", "fundo.", "Durma", "cedo."), spoken=("Spair", "fundo.", "que", "bacana")) == 0
    shown = capsys.readouterr().out
    assert "ATENÇÃO: 2 de 2 trechos" in shown and "roteiro «Durma cedo.» · ouvido «(nada parecido)»" in shown and "saíram como no roteiro" not in shown
    assert [row["ok"] for row in json.loads((tmp_path / "o" / "speech-check.json").read_text(encoding="utf-8"))] == [False, False]


def test_a_single_word_said_otherwise_is_not_called_like_the_script(tmp_path, fake, capsys):
    spelling = {**narrate_fake.NOTHING_TO_FIX, "left": [{"script": "sete", "heard": "seis"}]}
    assert narrate(fake, tmp_path, words=("Respire", "fundo.", "Durma", "cedo."), spelling=spelling) == 0
    shown = capsys.readouterr().out
    assert "ouça, sem correção proposta: roteiro «sete» · ouvido «seis»" in shown and "ouça os 1 pontos listados acima" in shown
    assert "saíram como no roteiro" not in shown


@pytest.mark.parametrize("answers", [{"unchecked": "A passada sem pista falhou: medium: sem memória"}, None])
def test_without_that_pass_the_speech_is_not_checked(tmp_path, fake, capsys, monkeypatch, answers):
    if answers is None:                                  # an API of before the second pass
        old = narrate_fake.heard
        monkeypatch.setattr(narrate_fake, "heard", lambda *a: {k: v for k, v in old(*a).items() if k != "speechCheck"})
    assert narrate(fake, tmp_path, words=("Respire", "fundo.", "Durma", "cedo."), **(answers or {})) == 0
    shown = capsys.readouterr().out
    assert "fala NÃO conferida nos 2 trechos" in shown and "fala conferida" not in shown
    assert not answers or "sem memória" in shown
    assert [row["ok"] for row in json.loads((tmp_path / "o" / "speech-check.json").read_text(encoding="utf-8"))] == [None, None]
    assert narration_takes.take_lines(TWO, word_timing.unchecked_speech(NARRATIVE))[0] == "1. «Respire fundo.»  fala não conferida"


def test_without_a_fix_the_block_has_the_three_fields_of_before(tmp_path, fake):
    assert narrate(fake, tmp_path) == 0
    assert list(json.loads((tmp_path / "o" / "audio-narration.json").read_text(encoding="utf-8"))) == [
        "narrationRevisionId", "transcriptRevisionId", "transcriptContentHash"]


def test_the_seed_of_a_paragraph_reaches_the_first_narration(tmp_path, fake):
    assert narrate(fake, tmp_path) == 0
    script = narrate_fake.body(fake, "/script/imports/apply")["document"]["sections"][0]["paragraphs"]
    assert narrate_fake.body(fake, "/narration/jobs")["seeds"] == [{"paragraphId": script[1]["id"], "seed": 7}]
    assert all("seed" not in item for item in script)


def test_the_list_marks_the_take_in_use_and_the_stretch_that_came_out_wrong(work, fake, capsys):
    narrate_fake.answer_retake(fake, TWO, TWO)
    assert retake(work) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "1. «Respire fundo.»  ATENÇÃO, ouvido «Espar fundo»"
    assert lines[1].startswith("   * tomada 1: seed 1") and lines[2].endswith("seed 4, 1.2 s, revisão 1, rejeitada")
    assert not narrate_fake.sent(fake)


def test_a_new_take_keeps_the_project_the_images_and_the_other_stretches(work, fake, capsys):
    after = [paragraph(1, "Respire fundo.", take("s3", "c", current=True, revision=2)), TWO[1]]
    narrate_fake.answer_retake(fake, TWO, after)
    assert retake(work, "--again", "1:42") == 0
    assert narrate_fake.body(fake, "/narration/jobs") == {"scriptRevisionId": "script-1", "profileId": "profile-1", "expectedRevisionId": "narration-1",
                                                           "seeds": [{"paragraphId": "p1", "seed": 42}]}
    assert not any(route == "/api/animation/projects" for route, _ in narrate_fake.sent(fake))
    state = json.loads((work / "composer-state.json").read_text(encoding="utf-8"))
    assert (state["projectId"], state["revisionId"], state["assets"]) == ("animation-1", "rev-9", {"sala": "asset-1"})
    assert state["narration"]["narrationRevisionId"] == "narration-2"
    assert (work / "narration.wav").read_bytes() == b"RIFF2"
    assert "1 trecho(s) com outro som; 1 com o mesmo, byte a byte" in capsys.readouterr().out


def test_going_back_names_the_segment_of_the_take(work, fake):
    narrate_fake.answer_retake(fake, TWO, TWO)
    assert retake(work, "--use", "1:2", "--again", "2") == 0
    body = narrate_fake.body(fake, "/narration/jobs")
    assert body["takes"] == [{"paragraphId": "p1", "segmentId": "s0"}] and body["regenerateParagraphIds"] == ["p2"] and "seeds" not in body


@pytest.mark.parametrize("options, why", [
    (["--use", "1:3"], "o trecho 1 tem 2 tomada(s), e não a 3"), (["--again", "9"], "não há trecho 9"), (["--again", "1:abc"], "seed: esperado um número")])
def test_a_choice_that_does_not_exist_is_refused_before_the_voice(work, fake, capsys, options, why):
    narrate_fake.answer_retake(fake, TWO, TWO)
    assert retake(work, *options) == 2
    assert why in capsys.readouterr().err and not narrate_fake.sent(fake)


def test_a_retake_that_failed_says_why_and_changes_nothing_on_disk(work, fake, capsys):
    narrate_fake.answer_retake(fake, TWO, TWO, job="failed")
    before = (work / "composer-state.json").read_bytes()
    assert retake(work, "--again", "1") == 2
    assert "voz failed: sem memória" in capsys.readouterr().err
    assert (work / "composer-state.json").read_bytes() == before and not (work / "narration.wav").exists()


def test_voice_tests_compare_the_seeds(tmp_path, fake, capsys):
    ids = iter(("t1", "t2"))
    fake.routes[("POST", "/api/narration-tests")] = lambda p, b: (202, {"id": next(ids)})
    done = {"job": {"id": "j", "status": "completed"}, "audio": {"durationMilliseconds": 900}, "transcript": {"status": "completed"}}
    for name, words in (("t1", ["Parou."]), ("t2", ["Barro."])):
        fake.routes[("GET", f"/api/narration-tests/{name}")] = lambda p, b: (200, done)
        fake.routes[("GET", f"/api/narration-tests/{name}/audio")] = lambda p, b, name=name: (200, name.encode())
        fake.routes[("GET", f"/api/narration-tests/{name}/transcript")] = lambda p, b, words=words: (200, narrate_fake.heard(words))
    assert composer.main(["voice-test", "Parou.", "--voice", "voxcpm2-design/voxcpm2:designed-ptbr", "--seed", "1", "--seed", "2",
                          "--out", str(tmp_path), "--api", fake.base, "--poll", "0"]) == 0
    assert [json.loads(body)["seed"] for route, body in narrate_fake.sent(fake)] == [1, 2]
    shown = capsys.readouterr().out
    assert "seed 1: 1 de 1 falas" in shown and "seed 2: 0 de 1 falas" in shown and "diferente: «Parou.»; ouvido: «Barro.»" in shown
    assert (tmp_path / "teste-seed-2.wav").read_bytes() == b"t2"


def test_the_voice_of_the_user_needs_their_words_in_a_test_too(tmp_path, fake, capsys):
    assert composer.main(["voice-test", "Oi.", "--voice", "voxcpm2/voxcpm2:clone-user", "--out", str(tmp_path), "--api", fake.base]) == 2
    assert "voz do próprio usuário" in capsys.readouterr().err and not fake.calls


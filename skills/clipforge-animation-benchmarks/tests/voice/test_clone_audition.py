"""Audição direta: o plano sem modelo e o caminho inteiro com gerador e Whisper falsos."""
import json
import wave
from pathlib import Path

import numpy as np
import pytest

import bench_common as common
import clone_audition
import corpus as corpus_module
from worker.narration.voicebase import manifest

SCRIPT = {"sentences": [
    {"id": "neutro-04", "style": "neutro", "test": True, "text": "Minha avó guardava os documentos numa caixa."},
    {"id": "neutro-13", "style": "neutro", "test": True, "text": "A cidade ainda dormia quando ele saiu."},
    {"id": "anuncio-04", "style": "anuncio", "test": True, "text": "Organize seus cabos antes do prejuízo."},
    {"id": "neutro-01", "style": "neutro", "text": "Frase que não é de teste."},
]}


def write_wav(path: Path, words: int, seed: int = 1, rate: int = 24000) -> Path:
    """Fala sintética: silêncio, ruído com o ritmo de `words` palavras, silêncio."""
    noise = np.random.default_rng(seed).normal(0, 0.1, int(words * 0.35 * rate))
    samples = np.concatenate([np.zeros(rate // 5), noise, np.zeros(rate // 5)])
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(np.rint(np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return path


@pytest.fixture
def audition(tmp_path):
    script = tmp_path / "roteiro.json"
    script.write_text(json.dumps(SCRIPT, ensure_ascii=False), encoding="utf-8")
    references = {}
    for seed, name in enumerate(("atual", "neutro", "anuncio"), 1):
        references[name] = write_wav(tmp_path / "refs" / f"{name}.wav", 20, seed)
        references[name].with_suffix(".txt").write_text(f"Referência {name} com texto próprio.", encoding="utf-8")
    return tmp_path, script, references


def plan(audition, output="saida", equivalences=None):
    tmp_path, script, references = audition
    return clone_audition.plan(tmp_path / output, script, tmp_path / "base", str(references["atual"]),
                               {"neutro": str(references["neutro"]), "anuncio": str(references["anuncio"])}, equivalences)


def test_plan_writes_a_loadable_subset_without_loading_any_model(audition):
    result = plan(audition)
    assert result["sentences"] == 3 and result["seeds"] == len(common.SEEDS)
    assert result["pendingTakes"] == {"atual": 9, "nova-neutro": 9, "nova-anuncio": 9}
    output = audition[0] / "saida"
    loaded = corpus_module.load(output / "atual" / "corpus.json")
    assert [item["source"] for item in loaded["sentences"]] == ["neutro-04", "neutro-13", "anuncio-04"]
    reference = common.load_clone_reference(output / "nova-neutro" / "clone-reference" / "reference.json")
    # Sem cópia da voz: a referência aponta para o arquivo original.
    assert Path(reference["wav"]) == audition[2]["neutro"].resolve()
    # Um corpus completo continua obrigado à composição por idioma.
    with pytest.raises(ValueError, match="composition"):
        corpus_module.validate_sentences(loaded["sentences"])


def test_plan_keeps_the_review_gate_and_the_first_request(audition):
    tmp_path, script, references = audition
    base = tmp_path / "base"
    manifest.save(base, {**manifest.load(base), "files": {"referencias/neutro-v1.wav": {
        "role": "referencia", "sha256": manifest.sha256_file(references["neutro"]), "copies": [], "review": None}}})
    with pytest.raises(ValueError, match="revisado"):
        plan(audition)
    manifest.save(base, {**manifest.load(base), "files": {}})
    plan(audition)
    references["atual"].with_suffix(".txt").write_text("Outro texto da voz atual.", encoding="utf-8")
    with pytest.raises(ValueError, match="outro pedido"):
        plan(audition)


def fakes(spelling=lambda text: text):
    """Gerador e Whisper falsos: o que se ouve é o texto esperado, na grafia de `spelling`."""
    spoken, generated, heard = {}, [], []

    def generate(root, _output, _bench):
        generated.append(root.name)
        corpus = corpus_module.load(root / "corpus.json")
        reference = common.load_clone_reference(root / "clone-reference" / "reference.json")
        for number, job in enumerate(clone_audition._pending(root, corpus, reference)):
            words = len(next(i for i in corpus["sentences"] if i["id"] == job["sentence"])["text"].split())
            wav = write_wav(Path(job["rawPath"]), words, seed=number + 10 * len(generated), rate=48000)
            spoken[str(wav)] = next(i for i in corpus["sentences"] if i["id"] == job["sentence"])["raw"]
            common.append_jsonl(Path(job["manifest"]), {
                "key": job["key"], "voice": job["voice"], "sentence": job["sentence"], "seed": job["seed"],
                "configHash": job["configHash"], "corpusSha256": corpus["sha256"], "status": "ok", "rawFile": wav.name})

    def transcriber(paths):
        heard.append(len(paths))
        return {str(path): {"words": [{"text": word} for word in spelling(spoken[str(path)]).split()]} for path in paths}

    return generate, transcriber, generated, heard


def test_equivalent_spellings_do_not_discard_a_good_take(audition):
    script = json.loads(json.dumps(SCRIPT))
    script["sentences"][0]["text"] = "Minha avó chegou às nove e meia."
    audition[1].write_text(json.dumps(script, ensure_ascii=False), encoding="utf-8")
    plan(audition)
    output = audition[0] / "saida"
    assert "equivalences" not in json.loads((output / "pedido.json").read_text(encoding="utf-8"))
    generate, transcriber, generated, heard = fakes(lambda text: text.replace("nove e meia", "9h30"))

    def apply(equivalences=None):
        return clone_audition.run(output, generate=generate, transcriber=transcriber, weights=lambda _: None,
                                  equivalences=equivalences)

    before = apply()
    assert before["pairs"] == 2 and before["discarded"]["atual"]["palavra"] == before["discarded"]["nova-neutro"]["palavra"] == 3
    # A lista chega depois da transcrição: remede sem gerar nem transcrever de novo.
    after = apply({"9h30": "nove e meia"})
    assert after["pairs"] == 3 and all(count["palavra"] == 0 for count in after["discarded"].values())
    assert len(generated) == 3 and heard == [27]
    for label in ("atual", "nova-neutro", "nova-anuncio"):
        report = json.loads((output / label / "relatorio.json").read_text(encoding="utf-8"))
        assert report["equivalences"] == {"9h30": "nove e meia"}


def test_the_plan_can_carry_the_spellings(audition):
    plan(audition, equivalences={"9h30": "nove e meia"})
    request = json.loads((audition[0] / "saida" / "pedido.json").read_text(encoding="utf-8"))
    assert request["equivalences"] == {"9h30": "nove e meia"}


def test_apply_generates_once_transcribes_once_and_builds_the_pairs(audition):
    plan(audition)
    output = audition[0] / "saida"
    generate, transcriber, generated, heard = fakes()

    def apply():
        return clone_audition.run(output, generate=generate, transcriber=transcriber, weights=lambda _: None)

    result = apply()
    assert result["pairs"] == 3 and result["discarded"]["atual"] == {"palavra": 0, "artefato": 0}
    assert result["wer"] == {"atual": 0.0, "nova-neutro": 0.0, "nova-anuncio": 0.0}
    page = Path(result["page"]).read_text(encoding="utf-8")
    assert page.count("<audio") == 6 and "data:audio/wav;base64," in page
    assert generated == ["atual", "nova-neutro", "nova-anuncio"] and heard == [27]
    apply()
    assert len(generated) == 3 and heard == [27]


def test_apply_stops_when_a_take_failed_or_the_reference_changed(audition):
    plan(audition)
    output = audition[0] / "saida"
    with pytest.raises(ValueError, match="não gerada"):
        clone_audition.run(output, generate=lambda *_: None, transcriber=lambda _: {}, weights=lambda _: None)
    write_wav(audition[2]["neutro"], 20, seed=99)
    with pytest.raises(ValueError, match="mudou desde o plano"):
        clone_audition.run(output, generate=lambda *_: None, transcriber=lambda _: {}, weights=lambda _: None)


def test_a_failed_take_is_tried_again_only_on_the_next_command(audition):
    plan(audition)
    output = audition[0] / "saida"
    attempts = []

    def generate(root, _output, _bench):
        corpus = corpus_module.load(root / "corpus.json")
        reference = common.load_clone_reference(root / "clone-reference" / "reference.json")
        for job in clone_audition._pending(root, corpus, reference):
            attempts.append(job["key"])
            common.append_jsonl(Path(job["manifest"]), {
                "key": job["key"], "configHash": job["configHash"], "corpusSha256": corpus["sha256"],
                "status": "hang", "error": "hang after 120s"})

    for expected in (27, 54):
        with pytest.raises(ValueError, match="hang after 120s"):
            clone_audition.run(output, generate=generate, transcriber=lambda _: {}, weights=lambda _: None)
        assert len(attempts) == expected


def test_weights_must_match_the_pinned_hash(tmp_path):
    folder = tmp_path / "voxcpm2"
    folder.mkdir()
    (folder / "model.safetensors").write_bytes(b"pesos")
    record = {"files": [{"model": "voxcpm2", "path": "model.safetensors",
                         "sha256": common.sha256_file(folder / "model.safetensors")}]}
    (tmp_path / "provenance.json").write_text(json.dumps(record), encoding="utf-8")
    clone_audition.check_weights(tmp_path)
    (folder / "model.safetensors").write_bytes(b"outros")
    with pytest.raises(ValueError, match="diferente do fixado"):
        clone_audition.check_weights(tmp_path)

"""Audição às cegas: nomes aleatórios, chave à parte, junção das notas e regra de escolha."""
import base64
import csv
import io
import json
import re
import wave
from pathlib import Path

import numpy as np
import pytest

from voicebase_audio import analysis, silence, speech, take, write
from worker.narration.voicebase import blind, manifest

STYLES = {"neutro-05": "neutro", "serio-02": "serio"}


def report(tmp_path, label, *, wer=0, breath=False):
    takes = []
    for sentence, style in STYLES.items():
        for seed in (1000, 2000, 3000):
            wav = write(tmp_path / "falas" / label / f"{sentence}-{seed}.wav",
                        take(silence(0.05), speech(0.3, seed=seed % 7), silence(0.05)))
            takes.append({"sentenceId": sentence, "style": style, "seed": seed, "expected": f"Frase {sentence}.",
                          "wav": str(wav), "wordErrors": wer, "referenceWords": 10,
                          "breathBefore": {"levelDbfs": -43} if breath else None})
    return {"candidate": {"label": label, "cfgValue": "2.0", "inferenceTimesteps": 10}, "metricsVersion": 1,
            "transcription": {"model": "small"}, "seeds": [1000, 2000, 3000], "takes": takes,
            "summary": {"copiedOnsets": [], "similarity": {"status": "modelo não autorizado", "value": None, "ceiling": None},
                        "wer": wer / 10, "secondsPerWordMedian": 0.4, "paceOutOfRangeRate": 0, "breathBeforeRate": 0,
                        "maxOnsetCorrelation": 0.1}}


def panel(tmp_path, *reports):
    made = blind.make(list(reports), tmp_path / "cegas")
    key = json.loads((tmp_path / "cegas" / made["panel"] / "chave" / "chave.json").read_text(encoding="utf-8"))
    return made, key


def scores(path, key, by_label, listener, native="sim"):
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow(blind.COLUMNS)
        writer.writerows([name, by_label[(clip["label"], clip["style"])], listener, native, ""]
                         for name, clip in key["clips"].items())
    return path


def test_panel_hides_the_candidates_and_keeps_the_key_apart(tmp_path):
    made, key = panel(tmp_path, report(tmp_path, "atual"), report(tmp_path, "neutro-v1"))
    listen = tmp_path / "cegas" / made["panel"] / "ouvir"

    assert made["clips"] == 4 and len(list((listen / "audio").glob("*.wav"))) == 4
    delivered = "".join(path.read_text(encoding="utf-8-sig") for path in listen.iterdir() if path.is_file())
    assert "atual" not in delivered and "neutro-v1" not in delivered
    assert not list(listen.rglob("chave.json"))
    # A mesma semente para as candidatas de uma frase: a diferença ouvida é da referência.
    seeds = {}
    for clip in key["clips"].values():
        seeds.setdefault(clip["sentenceId"], set()).add(clip["seed"])
    assert all(len(found) == 1 for found in seeds.values())


def test_recommends_per_style_only_what_does_not_get_worse(tmp_path):
    reports = [report(tmp_path, "atual", wer=1), report(tmp_path, "boa", wer=1),
               report(tmp_path, "bonita-mas-erra", wer=3), report(tmp_path, "ofegante", wer=1, breath=True)]
    _, key = panel(tmp_path, *reports)
    by_label = {("atual", "neutro"): 3, ("atual", "serio"): 4, ("boa", "neutro"): 4, ("boa", "serio"): 4,
                ("bonita-mas-erra", "neutro"): 5, ("bonita-mas-erra", "serio"): 5,
                ("ofegante", "neutro"): 5, ("ofegante", "serio"): 5}
    files = [scores(tmp_path / "a.csv", key, by_label, "Ana"), scores(tmp_path / "b.csv", key, by_label, "Bia", "nao")]
    key_path = next((tmp_path / "cegas").rglob("chave.json"))

    result = blind.join(key_path, files)

    assert result["styles"]["neutro"]["recommended"] == "boa"
    # Empate com a voz de hoje mantém a de hoje.
    assert result["styles"]["serio"] == {**result["styles"]["serio"], "recommended": "atual", "tied": ["boa"]}
    rejected = result["styles"]["neutro"]["candidates"]
    assert rejected["bonita-mas-erra"]["rejectedBecause"] == ["WER pior"]
    assert rejected["ofegante"]["rejectedBecause"] == ["mais inspiração antes da fala"]
    assert (result["listeners"], result["nativeListeners"], result["enoughNativeListeners"]) == (2, 1, False)
    assert result["approval"] is None
    assert "Recomendação, não aprovação" in open(result["path"], encoding="utf-8").read()


def test_similarity_below_the_real_ceiling_rejects_when_measured():
    measured = lambda value: {"status": "medido", "value": value, "ceiling": 0.8}
    base = {"wer": 0, "breathBeforeRate": 0, "copiedOnsetRate": 0}
    candidates = {"atual": {**base, "score": 3, "similarity": measured(0.6)},
                  "longe": {**base, "score": 5, "similarity": measured(0.7)},
                  "perto": {**base, "score": 4, "similarity": measured(0.77)}}
    assert blind.choose(candidates, "atual")["recommended"] == "perto"


def test_scores_from_another_panel_or_out_of_range_are_refused(tmp_path):
    _, key = panel(tmp_path, report(tmp_path, "atual"), report(tmp_path, "nova"))
    path = tmp_path / "x.csv"
    path.write_text("clipe;nota\nffffffff;4\n", encoding="utf-8")
    with pytest.raises(ValueError, match="deste painel"):
        blind.read_scores(path, key["clips"])
    path.write_text(f"clipe;nota\n{next(iter(key['clips']))};9\n", encoding="utf-8")
    with pytest.raises(ValueError, match="fora de 1 a 5"):
        blind.read_scores(path, key["clips"])
    key_path = next((tmp_path / "cegas").rglob("chave.json"))
    with pytest.raises(ValueError, match="linha de base"):
        blind.join(key_path, [path], baseline="ausente")


def test_one_candidate_is_not_a_blind_test(tmp_path):
    with pytest.raises(ValueError):
        blind.make([report(tmp_path, "atual")], tmp_path / "cegas")


def pair_report(tmp_path, label, level, *, wrong=()):
    takes = []
    for index, sentence in enumerate(["neutro-05", "neutro-11", "neutro-22", "neutro-24", "anuncio-04", "anuncio-13",
                                      "anuncio-23"]):
        for seed in (1000, 2000, 3000):
            wav = write(tmp_path / "pares" / label / f"{sentence}-{seed}.wav",
                        take(silence(0.05), speech(0.4, dbfs=level, seed=index + seed % 7), silence(0.05)))
            takes.append({"sentenceId": sentence, "style": sentence.split("-")[0], "seed": seed,
                          "expected": f"Frase {sentence}.", "wav": str(wav),
                          "wordErrors": 1 if (sentence, seed) in wrong or (sentence, None) in wrong else 0})
    return {**report(tmp_path, label), "takes": takes}


def test_short_listening_pairs_are_level_matched_hidden_and_skip_bad_takes(tmp_path):
    current = pair_report(tmp_path, "atual", -14.0, wrong={("anuncio-23", None)})
    neutral = pair_report(tmp_path, "nova-neutro", -26.0, wrong={("neutro-05", 1000)})
    ad = pair_report(tmp_path, "nova-anuncio", -23.0)
    made = blind.pairs(current, {"neutro": neutral, "anuncio": ad}, tmp_path / "curta")
    assert made["pairs"] == 6  # 4 neutras e 2 de anúncio: a 3ª ficou sem fala boa na voz atual
    assert made["discarded"]["atual"]["palavra"] == 3 and made["discarded"]["nova-neutro"]["palavra"] == 1
    page = Path(made["page"]).read_text(encoding="utf-8")
    assert "nova-neutro" not in page and "atual" not in page and str(tmp_path) not in page
    levels = []
    for uri in re.findall(r'src="data:audio/wav;base64,([^"]+)"', page):
        with wave.open(io.BytesIO(base64.b64decode(uri))) as audio:
            samples = np.frombuffer(audio.readframes(audio.getnframes()), "<i2").astype(np.float32) / 32767
        levels.append(analysis.speech_level_dbfs(samples, 48_000))
    assert len(levels) == 12
    assert all(abs(levels[i] - levels[i + 1]) < 0.3 for i in range(0, 12, 2))
    key = json.loads(Path(made["key"]).read_text(encoding="utf-8"))
    assert {pair["A"] for pair in key["pairs"]} <= {"atual", "nova-neutro", "nova-anuncio"}
    assert all("atual" in (pair["A"], pair["B"]) for pair in key["pairs"])
    assert Path(made["key"]).parent != Path(made["page"]).parent


def test_short_listening_respects_the_limit_and_keeps_both_styles(tmp_path):
    reports = [pair_report(tmp_path, name, -20.0) for name in ("atual", "nova-neutro", "nova-anuncio")]
    made = blind.pairs(reports[0], {"neutro": reports[1], "anuncio": reports[2]}, tmp_path / "curta", limit=4)
    key = json.loads(Path(made["key"]).read_text(encoding="utf-8"))
    assert made["pairs"] == 4 and sorted(pair["style"] for pair in key["pairs"]) == ["anuncio"] * 2 + ["neutro"] * 2

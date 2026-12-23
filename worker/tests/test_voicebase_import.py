"""Importação de gravações comuns: casamento pelo que se ouve, ganho linear e veredito. Só áudio sintético."""
import hashlib
import json
import shutil
import subprocess

import numpy as np
import pytest

import voicebase_fixtures as fixtures
from voicebase_audio import RATE, analysis, silence, speech, take, write
from worker.narration.voicebase import evaluate, importer, manifest, prepare

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
                                reason="FFmpeg não está no PATH")

SCRIPT = fixtures.script()
TEXT = dict(fixtures.script_gen.recordings(SCRIPT))
ANCHOR = TEXT["ancoras/sessao-1.wav"]
NEUTRAL = TEXT["referencias/neutro-v1.wav"]
AD = TEXT["referencias/anuncio-v1.wav"]
FIRST = TEXT["amostras/neutro/01.wav"]
SECOND = TEXT["amostras/neutro/02.wav"]
THIRD = TEXT["amostras/neutro/03.wav"]


def quiet(seconds=2.0, lead=0.5, tail=0.5, seed=1):
    return take(silence(lead), speech(seconds, dbfs=-31.0, seed=seed), silence(tail))


def cut_at_end():
    return take(silence(0.5), speech(2.0, dbfs=-31.0))


def folder_with(tmp_path, recordings):
    """`recordings`: (amostras, o que o «Whisper» ouve). Os nomes seguem o Gravador do Windows."""
    source = tmp_path / "gravacoes"
    heard = {}
    for number, (samples, text) in enumerate(recordings, 1):
        name = "Gravando.wav" if number == 1 else f"Gravando ({number}).wav"
        write(source / name, samples, bits=16)
        heard[name] = text
    script = tmp_path / "roteiro.json"
    script.write_text(json.dumps(SCRIPT, ensure_ascii=False), encoding="utf-8")
    calls = []

    def transcriber(paths):
        calls.append([path.name for path in paths])
        return {str(path): {"words": [{"text": word} for word in heard[path.name].split()]} for path in paths}

    return source, script, transcriber, calls


def run(tmp_path, recordings, **extra):
    source, script, transcriber, calls = folder_with(tmp_path, recordings)
    report = importer.import_recordings(source, tmp_path / "saida", script, transcriber=transcriber, **extra)
    return report, {row["path"]: row for row in report["recordings"]}, calls


def digest(folder):
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in folder.iterdir()}


def test_recorder_names_sort_by_number(tmp_path):
    for name in ("Gravando (10).m4a", "Gravando (2).m4a", "Gravando.m4a", "notas.txt"):
        (tmp_path / name).write_bytes(b"x")
    assert [path.name for path in importer.sources(tmp_path)] == ["Gravando.m4a", "Gravando (2).m4a",
                                                                  "Gravando (10).m4a"]


def test_import_matches_by_text_and_tolerates_repeat_skip_extra_and_swap(tmp_path):
    report, rows, calls = run(tmp_path, [
        (silence(12.0), ""),                       # ruído de sala
        (quiet(), ANCHOR),
        (quiet(14.0), NEUTRAL),
        (quiet(14.0, seed=7), AD),
        (quiet(seed=2), FIRST),
        (quiet(seed=3), FIRST),                    # repetida: vale a última boa
        (quiet(seed=6), "isto não está no roteiro de jeito nenhum"),
        (quiet(seed=4), THIRD),                    # a 02 veio depois da 03
        (quiet(seed=5), SECOND),
    ])
    assert rows["amostras/neutro/01.wav"]["file"] == "Gravando (6).wav"
    assert rows["amostras/neutro/01.wav"]["unusedTakes"] == ["Gravando (5).wav"]
    assert rows["ancoras/sessao-1.wav"]["file"] == "Gravando (2).wav"
    assert rows["ruido-de-sala/sessao-1.wav"]["file"] == "Gravando.wav"
    assert [item["file"] for item in report["unmatched"]] == ["Gravando (7).wav"]
    # Trocadas de lugar: as duas entram, uma delas marcada como fora de ordem.
    swapped = [rows["amostras/neutro/02.wav"], rows["amostras/neutro/03.wav"]]
    assert [row["file"] for row in swapped] == ["Gravando (9).wav", "Gravando (8).wav"]
    assert sum("gravada fora da ordem do roteiro" in row["reasons"] for row in swapped) == 1
    assert report["skipped"] == []
    # Uma chamada só, e o ruído de sala não vai ao Whisper.
    assert len(calls) == 1 and "Gravando.wav" not in calls[0]


def test_copies_get_linear_gain_and_edge_silence_and_originals_stay(tmp_path):
    source, script, transcriber, calls = folder_with(tmp_path, [(quiet(lead=0.02, tail=0.02), FIRST)])
    before = digest(source)
    output = tmp_path / "saida"
    report = importer.import_recordings(source, output, script, transcriber=transcriber)
    row = report["recordings"][0]
    copy = analysis.read_recording(output / row["path"])
    original = analysis.read_recording(source / "Gravando.wav")
    assert (copy.rate, copy.bits, copy.channels) == (RATE, 24, 1)
    assert digest(source) == before
    assert analysis.speech_level_dbfs(copy.samples, RATE) == pytest.approx(-21.0, abs=1.0)
    assert np.max(np.abs(copy.samples)) <= 10 ** (importer.PEAK_CEILING_DBFS / 20) + 1e-4
    # Linear: fora das rampas, a cópia é o original vezes uma constante.
    added = round(RATE * (copy.samples.size - original.samples.size) / RATE / 2)
    middle = slice(RATE // 2, RATE)
    assert added > 0
    offset = next(k for k in range(int(0.27 * RATE), int(0.31 * RATE))
                  if np.allclose(copy.samples[k:][middle], original.samples[middle] * 10 ** (row["gainDb"] / 20),
                                 atol=2e-4))
    assert np.all(copy.samples[: offset] == 0)
    entry = manifest.load(output)["files"][row["path"]]
    assert entry["source"]["file"] == "Gravando.wav" and entry["source"]["lossy"] is False
    assert entry["import"]["gainDb"] == row["gainDb"]
    assert (output / row["path"]).with_suffix(".txt").read_text(encoding="utf-8").strip() == FIRST

    # Segunda rodada: sem Whisper de novo, e um `.txt` corrigido pelo usuário fica.
    (output / row["path"]).with_suffix(".txt").write_text("corrigido\n", encoding="utf-8")
    importer.import_recordings(source, output, script, transcriber=transcriber)
    assert len(calls) == 1
    assert (output / row["path"]).with_suffix(".txt").read_text(encoding="utf-8") == "corrigido\n"

    # Cópia alterada por fora não é sobrescrita.
    write(output / row["path"], quiet(seed=8))
    again = importer.import_recordings(source, output, script, transcriber=transcriber)
    assert again["refused"] == [row["path"]]


def test_import_output_is_a_base_that_prepare_reads(tmp_path):
    run(tmp_path, [(quiet(14.0), NEUTRAL)])
    summary = prepare.prepare(tmp_path / "saida")
    assert not any("formato" in line or "pico" in line for line in summary["errors"] + summary["warnings"])
    assert list((tmp_path / "saida" / "preparado").rglob("neutro-v1.wav"))


def test_lossy_origin_is_recorded(tmp_path):
    source, script, _, _ = folder_with(tmp_path, [(quiet(), FIRST)])
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(source / "Gravando.wav"), "-c:a", "aac", "-b:a", "192k",
                    str(tmp_path / "Gravando.m4a")], check=True)
    (source / "Gravando.wav").unlink()
    shutil.move(tmp_path / "Gravando.m4a", source / "Gravando.m4a")
    report = importer.import_recordings(source, tmp_path / "saida", script,
                                        transcriber=lambda paths: {str(p): {"words": [{"text": w} for w in
                                                                                      FIRST.split()]} for p in paths})
    path = report["recordings"][0]["path"]
    origin = manifest.load(tmp_path / "saida")["files"][path]["source"]
    assert origin["codec"] == "aac" and origin["lossy"] is True


def test_only_a_cut_waveform_asks_to_record_again(tmp_path):
    report, rows, _ = run(tmp_path, [
        (quiet(14.0), NEUTRAL.replace("lenha", "linha")),     # transcrição diferente não é prova de erro
        (cut_at_end(), FIRST),
    ])
    assert rows["referencias/neutro-v1.wav"]["verdict"] == "ressalva"
    assert "«lenha» soou como «linha»" in rows["referencias/neutro-v1.wav"]["reasons"][0]
    assert rows["amostras/neutro/01.wav"]["verdict"] == "regravar"
    assert "quando o arquivo acabou" in rows["amostras/neutro/01.wav"]["reasons"][0]
    assert "## Regravar" in importer.markdown(report)


def test_a_missing_last_word_asks_again_and_loses_to_a_whole_take(tmp_path):
    whole, partial = NEUTRAL, NEUTRAL.rsplit(" ", 1)[0]
    _, rows, _ = run(tmp_path / "so-ela", [(quiet(14.0), partial)])
    row = rows["referencias/neutro-v1.wav"]
    assert row["verdict"] == "regravar" and "última palavra" in row["reasons"][0]
    _, rows, _ = run(tmp_path / "duas", [(quiet(14.0), whole), (quiet(14.0, seed=2), partial)])
    assert rows["referencias/neutro-v1.wav"]["file"] == "Gravando.wav"


def test_the_recorder_click_at_the_end_is_not_a_cut(tmp_path):
    click = take(silence(0.5), speech(2.0, dbfs=-31.0), silence(0.4), speech(0.02, dbfs=-35.0))
    _, rows, _ = run(tmp_path, [(click, FIRST)])
    assert rows["amostras/neutro/01.wav"]["verdict"] == "serve"


def test_a_start_cut_asks_again_only_when_the_first_word_is_gone(tmp_path):
    abrupt = take(silence(0.03), speech(14.0, dbfs=-31.0), silence(0.5))
    _, rows, _ = run(tmp_path / "inteira", [(abrupt, NEUTRAL)])
    kept = rows["referencias/neutro-v1.wav"]
    assert kept["verdict"] == "ressalva" and "no meio do som" in kept["reasons"][0]
    _, rows, _ = run(tmp_path / "cortada", [(abrupt, NEUTRAL.split(" ", 1)[1])])
    lost = rows["referencias/neutro-v1.wav"]
    assert lost["verdict"] == "regravar" and "«referência»" in lost["reasons"][0]


def test_other_words_are_not_accepted_as_the_sentence(tmp_path):
    report, rows, _ = run(tmp_path, [(quiet(), "um texto completamente diferente do que foi pedido")])
    assert rows == {} and len(report["unmatched"]) == 1


def test_gate_measure_sees_digital_silence_inside_speech():
    gated = take(silence(0.3), speech(1.0, dbfs=-25), np.zeros(RATE // 4), speech(1.0, dbfs=-25), silence(0.3))
    natural = take(silence(0.3), speech(1.0, dbfs=-25), silence(0.25, dbfs=-65), speech(1.0, dbfs=-25), silence(0.3))
    hard, soft = importer.gate_stats(gated, RATE), importer.gate_stats(natural, RATE)
    assert hard["digitalSilenceShare"] > soft["digitalSilenceShare"]
    assert hard["abruptCutsPerSecond"] > soft["abruptCutsPerSecond"] == 0


def test_a_skipped_sentence_is_listed_as_missing(tmp_path):
    report, _, _ = run(tmp_path, [(quiet(), FIRST), (quiet(seed=4), THIRD)])
    assert "amostras/neutro/02.wav" in report["skipped"]
    assert "amostras/neutro/04.wav" not in report["skipped"]


# No roteiro sintético, as frases 09 e 10 de cada estilo são as que se leem também mais forte.
AD_PHRASE = TEXT["amostras/anuncio/09.wav"]
AD_NEXT = TEXT["amostras/anuncio/10.wav"]


def next_round(tmp_path, number, recordings, **extra):
    """Arquivos novos na mesma pasta de origem, numerados a partir de `number`, na mesma saída."""
    source, heard, names = tmp_path / "gravacoes", {}, []
    for offset, (samples, text) in enumerate(recordings):
        name = f"Gravando ({number + offset}).wav"
        write(source / name, samples, bits=16)
        heard[name] = text
        names.append(name)

    def transcriber(paths):
        return {str(path): {"words": [{"text": word} for word in heard[path.name].split()]} for path in paths}

    report = importer.import_recordings(source, tmp_path / "saida", tmp_path / "roteiro.json", files=names,
                                        transcriber=transcriber, **extra)
    return report, {row["path"]: row for row in report["recordings"]}


def test_a_new_round_adds_to_the_output_and_keeps_the_replaced_take(tmp_path):
    run(tmp_path, [(quiet(14.0), NEUTRAL), (quiet(seed=2), FIRST)])
    output = tmp_path / "saida"
    old = (output / "referencias/neutro-v1.wav").read_bytes()
    kept = (output / "amostras/neutro/01.wav").read_bytes()
    report, rows = next_round(tmp_path, 3, [(quiet(seed=3), AD_PHRASE), (quiet(14.0, seed=4), NEUTRAL)],
                              assignments={"Gravando (4).wav": "referencias/neutro-v1.wav"})
    assert (output / "amostras/neutro/01.wav").read_bytes() == kept
    assert set(rows) == {"referencias/neutro-v1.wav", "amostras/neutro/01.wav", "amostras/anuncio/09.wav"}
    reference = rows["referencias/neutro-v1.wav"]
    assert reference["file"] == "Gravando (4).wav" and reference["explicit"]
    retired = reference["previousTakes"][0]
    assert retired["file"] == "Gravando.wav" and (output / retired["path"]).read_bytes() == old
    assert len(report["files"]) == 4 and report["unmatched"] == []
    assert "guardada em" in importer.markdown(report)
    # A guardada não entra no preparo.
    assert not any("anteriores" in path for path, _ in prepare.originals(output))

    # Repetir a rodada antiga não desfaz a indicação nem duplica a tentativa anterior.
    _, rows = next_round(tmp_path, 1, [(quiet(14.0), NEUTRAL)])
    assert rows["referencias/neutro-v1.wav"]["file"] == "Gravando (4).wav"
    assert len(manifest.load(output)["files"]["referencias/neutro-v1.wav"]["previous"]) == 1


def test_replacing_a_take_takes_its_prepared_copies_along(tmp_path):
    run(tmp_path, [(quiet(14.0), NEUTRAL)])
    output = tmp_path / "saida"
    prepare.prepare(output)
    canonical = output / "preparado/silencio-300/referencias/neutro-v1.wav"
    old_copy = canonical.read_bytes()
    next_round(tmp_path, 2, [(quiet(14.0, seed=4), NEUTRAL)])
    assert not canonical.exists()
    prepare.prepare(output)
    assert canonical.is_file() and canonical.read_bytes() != old_copy
    moved = manifest.load(output)["files"]["referencias/neutro-v1.wav"]["previous"][0]["copies"][0]["path"]
    assert moved.startswith("anteriores/") and (output / moved).read_bytes() == old_copy
    for wav, message in ((output / moved, "substituída"), (canonical, "revisado")):
        with pytest.raises(ValueError, match=message):
            evaluate.candidate("x", wav, None, tmp_path / "qualquer", ["outra frase"])
    # Cópia que o manifesto não conhece também não é medida.
    stray = write(output / "preparado/silencio-300/referencias/neutro-v1~2.wav", quiet(seed=9), bits=16)
    stray.with_suffix(".txt").write_text(NEUTRAL, encoding="utf-8")
    with pytest.raises(ValueError, match="manifesto"):
        evaluate.candidate("x", stray, None, output, ["outra frase"])


def test_an_unnamed_new_take_replaces_only_when_it_is_usable(tmp_path):
    run(tmp_path, [(quiet(seed=2), FIRST)])
    _, rows = next_round(tmp_path, 2, [(cut_at_end(), FIRST)])
    assert rows["amostras/neutro/01.wav"]["file"] == "Gravando.wav"
    assert rows["amostras/neutro/01.wav"]["unusedTakes"] == ["Gravando (2).wav"]
    _, rows = next_round(tmp_path, 3, [(quiet(seed=7), FIRST)])
    assert rows["amostras/neutro/01.wav"]["file"] == "Gravando (3).wav"


def loud(level, seed):
    return take(silence(0.5), speech(2.0, dbfs=level, seed=seed), silence(0.5))


@pytest.mark.parametrize("second, doubt", [(-25.0, None), (-31.0, "mesma força"), (-37.0, "trocadas")])
def test_normal_and_strong_readings_split_by_order_and_checked_by_energy(tmp_path, second, doubt):
    _, rows, _ = run(tmp_path, [(loud(-31.0, 2), AD_PHRASE), (loud(second, 3), AD_PHRASE), (loud(-31.0, 4), AD_NEXT)])
    normal, strong = rows["amostras/anuncio/09.wav"], rows["amostras/anuncio/09-forte.wav"]
    assert (normal["file"], strong["file"]) == ("Gravando.wav", "Gravando (2).wav")
    assert "amostras/anuncio/10-forte.wav" not in rows
    if doubt is None:
        assert normal["strengthDoubt"] is None and strong["verdict"] == "serve"
    else:
        assert doubt in normal["strengthDoubt"] and strong["verdict"] == "ressalva"

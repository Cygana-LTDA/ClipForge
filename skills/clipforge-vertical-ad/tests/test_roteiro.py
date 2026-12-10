"""ingest.py --script (roteiro.py, 2026-12-10): the shoot against its script. IRISAC «O desconto
das duas» (09/12): the script asked for the panel's screen recording, the folder had only camera
takes, and «Toda vez isso!» was recorded outside the script and cut by length when it was the hook."""
import json

import pytest

import ingest
import roteiro

SCRIPT = """# 09/12 — Irisac | O desconto das duas
Vídeo vertical 9:16 · ~30 s · humor
Gravação — Balcão de restaurante com notebook. Gravação da tela do painel com a conversa, em ambiente de teste.
Capa sugerida — O desconto das duas
## 0–5 s
Fala — (João, lendo o cliente) «Quanto é a marmita?»
Direção — Ele lê a mensagem no painel. Close das mãos no teclado.
Tela — Quanto é a marmita?
## 5–12 s
Fala — «E se eu pegar duas? Então me manda uma só com o desconto das duas.»
Direção — Corte seco para ele fazendo a conta. A folha com a conta em detalhe.
Tela — A conta
## 12–20 s
Fala — «Uma marmita é 22, mais 22, 45, menos o desconto do cliente, vai dar 30.»
Direção — Ele mostra a folha para a lente. Sem print da conversa: o painel é recriado.
## 20–24 s
Fala — Sem fala.
Direção — Cadeira vazia.
## 24–30 s
Fala — «Se isso acontece com você no seu restaurante, conta pra gente aqui nos comentários!»
Direção — Plano médio olhando para a lente.
Tela final
Tela final — Logotipo do IRISAC, nenhuma tela gravada aqui.
Notas da revisão
B-roll — O notebook em plano aberto; O dedo na tecla Enter em detalhe; A marmita no balcão
Lote · Gravação — Toda tela, chat ou painel criado na edição usa dados fictícios. Grave a tela só em ambiente de teste.
Pendências — Print do pedido real [pendente].
"""


def take(name, text=None, w=1080, h=1920, audio=True):
    t = {"name": name, "file": name, "width": w, "height": h, "audio": audio, "duration": 3.0}
    if text is None:
        t.update(speech=False, words=[])
    else:
        t.update(speech=True, words=[{"text": x} for x in text.split()])
    return t


DOC = {"schema": ingest.SCHEMA, "version": 1, "root": "", "takes": [
    take("IMG_0329.MOV", "Toda vez isso!"),
    take("IMG_0330.MOV", "Quanto é a marmita?"),
    take("IMG_0331.MOV", "E se eu pegar duas?"),
    take("IMG_0333.MOV", "Então me manda uma só com o desconto das duas"),
    take("IMG_0334.MOV", "uma marmita é 22, mais 22, 45, menos o desconto do cliente, vai dar 30"),
    take("IMG_0335.MOV"),
    take("IMG_0338.MOV", "Se isso acontece com você no seu restaurante, conta pra gente aqui nos comentários!"),
]}


def test_parse_reads_spoken_lines_without_directions_and_skips_sem_fala():
    p = roteiro.parse(SCRIPT)
    assert [f["text"] for f in p["falas"]] == [
        "Quanto é a marmita?", "E se eu pegar duas? Então me manda uma só com o desconto das duas.",
        "Uma marmita é 22, mais 22, 45, menos o desconto do cliente, vai dar 30.",
        "Se isso acontece com você no seu restaurante, conta pra gente aqui nos comentários!"]
    assert p["falas"][0]["section"] == "0–5 s"


def test_parse_finds_requests_only_in_direction_fields():
    reqs = roteiro.parse(SCRIPT)["requires"]
    got = [(r["kind"], r["section"]) for r in reqs]
    # the screen recording (Gravação), the closes (Direção), the B-roll list item by item
    assert ("tela", "") in got
    assert got.count(("close", "0–5 s")) == 1 and ("close", "5–12 s") in got
    broll = [r for r in reqs if r["section"] == "Notas da revisão"]
    assert [(r["kind"], r["text"]) for r in broll] == [
        ("broll", "O notebook em plano aberto"), ("close", "O dedo na tecla Enter em detalhe"), ("broll", "A marmita no balcão")]
    texts = " ".join(r["text"] for r in reqs)
    # "Tela —" is on-screen text; "Sem print", "nenhuma tela gravada", Lote and Pendências are not requests
    assert "print" not in [r["kind"] for r in reqs]
    assert "Logotipo" not in texts and "ambiente de teste. Grave" not in texts and "pedido real" not in texts
    assert next(r for r in reqs if r["kind"] == "tela")["text"].startswith("Gravação da tela do painel")


@pytest.mark.parametrize("text, kinds", [
    ("Grave o fluxo real de transferência e destaque a fila.", ["tela"]),
    ("Capture o chat fictício e corte para a lista de filas.", ["tela"]),
    ("Faça uma captura de tela do pedido.", ["print"]),
    ("Gravação no celular, na vertical.", []),
    ("Nenhuma tela é necessária.", []),
    ("Ele mostra o pendrive em detalhe.", ["close"]),
    ("Não precisa de close.", []),
    ("Insira um B-roll da cozinha.", ["broll"]),
])
def test_find_requests(text, kinds):
    assert [k for k, _ in roteiro.find_requests(text)] == kinds


def test_check_reports_the_missing_screen_recording_and_the_takes_outside_the_script(tmp_path):
    script = tmp_path / "roteiro.md"
    script.write_text(SCRIPT, encoding="utf-8")
    sc = roteiro.check(DOC, script, tmp_path, tmp_path)
    assert [m["kind"] for m in sc["missing"]] == ["tela"]
    assert [u["take"] for u in sc["unscripted"]] == ["IMG_0329.MOV"]                # «Toda vez isso!»
    assert sc["notRecorded"] == []
    by = {f["text"][:12]: f for f in sc["falas"]}
    assert by["E se eu pega"]["takes"] == ["IMG_0331.MOV", "IMG_0333.MOV"] and by["E se eu pega"]["coverage"] == 1.0
    assert sc["material"]["silent"] == ["IMG_0335.MOV"]
    lines = roteiro.report_lines(sc)
    assert any(line.startswith("! falta gravação de tela") for line in lines)
    assert any("IMG_0329.MOV «Toda vez isso!»" in line and "gancho" in line for line in lines)
    assert any(line.startswith("! close/B-roll: o roteiro pede 5") and "IMG_0335.MOV" in line for line in lines)


def test_screen_recordings_and_prints_in_the_folder_are_candidates(tmp_path):
    script = tmp_path / "r.txt"
    script.write_text("Direção — Gravação da tela do painel. Print do pedido.\nFala — «Toda vez isso!»\n", encoding="utf-8")
    (tmp_path / "telas").mkdir()
    (tmp_path / "telas" / "pedido.PNG").write_bytes(b"x")
    (tmp_path / "sheets").mkdir()
    (tmp_path / "sheets" / "all.jpg").write_bytes(b"x")                           # the ingest's own sheets
    doc = {**DOC, "takes": DOC["takes"] + [take("RPReplay_Final1702.MP4", w=886, h=1920, audio=False),
                                           take("painel.mov", w=1170, h=2532)]}
    sc = roteiro.check(doc, script, tmp_path, tmp_path)
    assert sc["missing"] == [] and "IMG_0329.MOV" not in [u["take"] for u in sc["unscripted"]]
    assert [s["take"] for s in sc["material"]["screen"]] == ["RPReplay_Final1702.MP4", "painel.mov"]
    assert sc["material"]["images"] == ["telas/pedido.PNG"]
    assert {r["kind"]: r["status"] for r in sc["requires"]} == {"tela": "ok?", "print": "ok?"}


def test_a_scripted_line_never_recorded_is_listed(tmp_path):
    script = tmp_path / "r.md"
    script.write_text("## 0–3 s\nFala — «Quanto é a marmita?»\n## 3–6 s\nFala — «Fica trinta reais pra você, meu querido.»\n",
                      encoding="utf-8")
    sc = roteiro.check(DOC, script)
    assert [f["text"] for f in sc["notRecorded"]] == ["Fica trinta reais pra você, meu querido."]
    assert any(line.startswith("! fala do roteiro sem tomada: «Fica trinta") for line in roteiro.report_lines(sc))


def test_markdown_export_with_bold_labels_and_escapes():
    md = "**Fala —** «Oi\\, tudo bem?»\n\n- **Direção:** Grave a tela do aplicativo\\.\n"
    p = roteiro.parse(md)
    assert [f["text"] for f in p["falas"]] == ["Oi, tudo bem?"]
    assert [r["kind"] for r in p["requires"]] == ["tela"]


def test_without_transcription_the_speech_is_not_compared(tmp_path):
    script = tmp_path / "r.md"
    script.write_text(SCRIPT, encoding="utf-8")
    doc = {**DOC, "takes": [{k: v for k, v in t.items() if k not in ("speech", "words")} for t in DOC["takes"]]}
    sc = roteiro.check(doc, script)
    assert "unscripted" not in sc and sc["falas"][0]["coverage"] is None
    assert "falas não comparadas: o ingest foi sem transcrição" in roteiro.report_lines(sc)


def test_cli_script_on_an_existing_ingest_json(tmp_path, capsys):
    work = tmp_path / "work"
    work.mkdir()
    (work / "ingest.json").write_text(json.dumps({**DOC, "root": str(tmp_path)}), encoding="utf-8")
    script = tmp_path / "roteiro.md"
    script.write_text(SCRIPT, encoding="utf-8")
    assert ingest.main(["--work", str(work), "--script", str(script)]) == 0
    d = json.loads((work / "ingest.json").read_text(encoding="utf-8"))
    assert d["script"]["missing"][0]["kind"] == "tela" and d["takes"] == DOC["takes"]     # additive block only
    assert "! falta gravação de tela" in capsys.readouterr().out
    with pytest.raises(SystemExit):                                                   # checked before any work
        ingest.main([str(tmp_path), "--work", str(work), "--script", str(tmp_path / "nao-existe.md")])

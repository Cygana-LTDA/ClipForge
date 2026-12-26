"""O vídeo final só desenha com a vez da máquina, pedida depois da trava do estúdio; a prévia não entra na fila."""
import json
import os
import sys
import types
from concurrent import futures
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
import estudio  # noqa: E402, F401  abre motor/ e gente/
import render_  # noqa: E402


class Parou(Exception):
    pass


def test_desenhos_do_cache_nao_ensinam_que_o_final_cabe_em_menos_memoria(tmp_path, monkeypatch):
    class Fila(futures.Executor):       # os processos que desenham, sem abrir nenhum
        def __init__(self, *_, **__): pass

        def submit(self, _, lote):
            feito = futures.Future()
            feito.set_result((lote[0],))
            return feito

    avisos, prontos = [], set()
    monkeypatch.setitem(sys.modules, "scheduler", types.SimpleNamespace(note_reused=lambda: avisos.append(1)))
    monkeypatch.setattr(futures, "ProcessPoolExecutor", Fila)
    monkeypatch.setattr(render_, "chaves", lambda v: None)
    monkeypatch.setattr(render_, "_arq", lambda v, K, n: n)
    monkeypatch.setattr(render_, "_inteiro", prontos.__contains__)
    plano = object()
    v = types.SimpleNamespace(em=lambda t: plano, arquivo="", _linhas={})

    def avisa(faltam):
        prontos.clear()
        prontos.update(range(faltam, 60))
        avisos.clear()
        render_.desenhos(v, list(range(60)), 3, mudo=True)
        return bool(avisos)

    assert [avisa(n) for n in (60, 45, 15, 0)] == [False, False, True, True]     # seis lotes, cinco, dois e nenhum, para três processos


def test_o_final_pede_a_vez_e_a_previa_nao(tmp_path, monkeypatch):
    fila = tmp_path / "agendador"
    fila.mkdir()
    for nome, valor in (("DIR", fila), ("USAGE", "off")):
        monkeypatch.setenv(f"CLIPFORGE_SCHEDULER_{nome}", str(valor))
    monkeypatch.setenv("CLIPFORGE_RENDER_LOCK_DIR", str(tmp_path / "render"))
    monkeypatch.setenv("CLIPFORGE_HEAVY_MEASURE_LOCK", str(tmp_path / "sem.lock"))
    monkeypatch.delenv("CLIPFORGE_SCHEDULER_HELD", raising=False)
    monkeypatch.setattr(render_, "TRAVA", str(tmp_path / "estudio.lock"))
    historia, visto = fila / "history.jsonl", []

    def desenhos(*_):       # o lugar em que o desenho começaria
        eventos = [json.loads(x) for x in historia.read_text("utf-8").splitlines()] if historia.exists() else []
        visto.append((os.path.exists(render_.TRAVA), [(e["event"], e["kind"]) for e in eventos]))
        raise Parou

    monkeypatch.setattr(render_, "desenhos", desenhos)
    f = tmp_path / "video.py"
    f.write_text("from estudio import *\nv=Video('cafe',falas=[],nome='mini')\nv.plano(dur=1.,close=Close('zelador'))\n", "utf-8")
    v, caminho = render_.carrega(str(f)), list(sys.path)
    with pytest.raises(Parou):
        render_.main(v, ["previa"])
    with pytest.raises(Parou):
        render_.main(v, ["final"])
    assert visto == [(False, []), (True, [("start", "pixelstudio-final")])]
    fim = [json.loads(x) for x in historia.read_text("utf-8").splitlines()][-1]
    assert fim["event"] == "end" and not os.path.exists(render_.TRAVA)       # soltou as duas
    assert sys.path == caminho

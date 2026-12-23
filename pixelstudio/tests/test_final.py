"""comandos/final.py: o vídeo final só começa com a vez da máquina, e devolve o que o vídeo devolver."""
import json
import os
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]


def _final(tmp_path, *args):
    fila = tmp_path / "agendador"
    fila.mkdir(exist_ok=True)
    ambiente = {**os.environ, "PYTHONUTF8": "1", "CLIPFORGE_SCHEDULER_DIR": str(fila), "CLIPFORGE_SCHEDULER_USAGE": "off",
                "CLIPFORGE_RENDER_LOCK_DIR": str(tmp_path / "render"), "CLIPFORGE_HEAVY_MEASURE_LOCK": str(tmp_path / "sem.lock")}
    ambiente.pop("CLIPFORGE_SCHEDULER_HELD", None)
    r = subprocess.run([sys.executable, str(BASE / "comandos" / "final.py"), *args], env=ambiente, capture_output=True, text=True,
                       encoding="utf8", stdin=subprocess.DEVNULL)
    historia = fila / "history.jsonl"
    return r, [json.loads(x) for x in historia.read_text(encoding="utf8").splitlines()] if historia.exists() else []


def test_o_final_roda_dentro_da_vez_e_passa_as_opcoes(tmp_path):
    video = tmp_path / "video.py"
    video.write_text("import os,sys; print(sys.argv[1:], bool(os.environ.get('CLIPFORGE_SCHEDULER_HELD'))); sys.exit(4)", encoding="utf8")
    r, historia = _final(tmp_path, str(video), "procs=3")
    assert r.returncode == 4 and "['final', 'procs=3'] True" in r.stdout, r.stderr
    assert [(h["event"], h["kind"]) for h in historia] == [("start", "pixelstudio-final"), ("end", "pixelstudio-final")]
    assert historia[0]["need"]["wholeMachine"] is False


def test_video_que_nao_existe_nao_entra_na_fila(tmp_path):
    r, historia = _final(tmp_path, str(tmp_path / "nada.py"))
    assert r.returncode == 2 and "não achei" in r.stderr and not historia

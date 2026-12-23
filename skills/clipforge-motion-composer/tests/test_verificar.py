"""verificar.py: conferência genérica pela pasta de entrega, com vídeos sintéticos pequenos (ffmpeg)."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

import motion_base as mb
import verificar

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
                                reason="ffmpeg/ffprobe fora do PATH")
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "verificar.py"
W, H = 64, 96
ZONAS = {"9x16": [[8, 8, 56, 88]], "4x5": [[8, 8, 56, 72]]}
N = 15                                                              # quadros por cena: 1 s no total


def video(dest: Path, quadros: list[np.ndarray], tmp: Path, audio_db: float | None = None) -> Path:
    pasta = tmp / f"q-{dest.stem}"
    pasta.mkdir()
    for i, q in enumerate(quadros):
        mb.salvar_png(pasta / f"{i:03d}.png", q)
    cmd = ["ffmpeg", "-y", "-v", "error", "-framerate", "30", "-i", str(pasta / "%03d.png")]
    if audio_db is not None:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={len(quadros) / 30}:sample_rate=48000",
                "-af", f"volume={audio_db}dB", "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv444p", str(dest)]
    subprocess.run(cmd, check=True)
    return dest


def montar(tmp_path, fora_no_9x16=False, card_sem_tinta=False) -> mb.Pastas:
    p = mb.Pastas.de("Cygana", "Conferência sintética")
    fundo = np.full((H, W, 3), 10, np.uint8)
    for fmt, h in (("9x16", H), ("4x5", 80)):
        mb.salvar_png(p.fundo(fmt), fundo[:h])
    p.formatos.write_text(json.dumps({"9x16": {"W": W, "H": H, "safe": ZONAS["9x16"], "audio": True},
                                      "4x5": {"W": W, "H": 80, "safe": ZONAS["4x5"], "audio": False}}),
                          encoding="utf-8")
    cenas = [{"durationFrames": N, "transition": "cut", "transitionFrames": 0},
             {"durationFrames": N, "transition": "slide", "transitionFrames": 3}]
    for fmt, h in (("9x16", H), ("4x5", 80)):
        p.documento(fmt).write_text(json.dumps({"durationFrames": 2 * N, "width": W, "height": h, "scenes": cenas}),
                                    encoding="utf-8")
    quadros = []
    for i in range(2 * N):
        q = fundo.copy()
        q[20:30, 12:40] = 230
        if N <= i < N + 3:
            q[40:50, 0:6] = 230                                     # deslize do card 2: fora de propósito
        if fora_no_9x16 and i == N + 5:
            q[90:94, 20:30] = 230
        quadros.append(q)
    video(p.mp4(1), quadros, tmp_path, audio_db=-6)
    p.feed().mkdir(exist_ok=True)
    for c in (1, 2):
        qs = [quadros[0][:80].copy() for _ in range(N)]
        if card_sem_tinta and c == 2:
            qs = [fundo[:80].copy() for _ in range(N)]
        video(p.card("4x5", c, 1), qs, tmp_path)
    return p


def test_tudo_dentro_da_area_e_som_largo_passa(tmp_path):
    p = montar(tmp_path)
    linhas, falhas = verificar.verificar(p.raiz, tol=100, max_tp=0)
    assert falhas == [], linhas
    assert any("30 quadros" in l and "pior quadro fora da área segura = 0 px" in l for l in linhas)
    assert any("card-02-v1.mp4: 15 quadros (cena 15)" in l for l in linhas)
    assert linhas[0].endswith("(versão 1)")


@pytest.mark.parametrize("cor", [None, "bt709"])
def test_a_leitura_da_cor_vale_com_e_sem_marca_no_mp4(tmp_path, cor):
    """A conferência compara o MP4 com o PNG do fundo: sem marca (BT.601) e marcado BT.709, a cor lida é a do PNG."""
    pedida = np.full((H, W, 3), (190, 22, 34), np.uint8)
    png, mp4 = mb.salvar_png(tmp_path / "fundo.png", pedida), tmp_path / "v.mp4"
    conversao = ["-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
                        "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv"] if cor else []
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(png), *conversao, "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p",
                    str(mp4)], check=True)
    assert np.abs(next(mb.quadros_do_video(mp4, W, H)) - pedida).max() <= 3
    assert mb.varrer_video(mp4, png, [], limiar=6) == {"quadros": 1, "pior": (0, -1), "quadro0": None}


def test_falhas_de_area_quadro0_e_loudness(tmp_path):
    p = montar(tmp_path, fora_no_9x16=True, card_sem_tinta=True)
    linhas, falhas = verificar.verificar(p.raiz)
    texto = "\n".join(falhas)
    assert "9x16: 40 px fora da área segura no quadro 20" in texto
    assert "4x5 card 2: quadro 0 sem tinta" in texto
    assert "loudness" in texto                                      # seno a −6 dB não está em −14 LUFS


def test_cli_grava_relatorio_e_sai_com_1(tmp_path):
    p = montar(tmp_path, fora_no_9x16=True)
    r = subprocess.run([sys.executable, str(SCRIPT), str(p.raiz)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    assert r.returncode == 1 and "FALHOU" in r.stdout
    rel = p.conferencia / "verificacao-v1.txt"
    assert rel.exists() and "FALHOU" in rel.read_text(encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPT), str(p.raiz), "--tolerancia-lufs", "100", "--max-dbtp", "0",
                        "--zonas", "9x16=0,0,64,96"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "PASSOU" in r.stdout


def test_versao_por_formato_e_versao_aposentada(tmp_path):
    """9:16 renderizado de novo (v2) e feed ainda em v1: cada formato usa a sua última versão; a v1 do
    9:16, movida para trabalho\\anteriores pelo render seguinte, ainda pode ser conferida com --versao 1."""
    p = montar(tmp_path)
    p.anteriores.mkdir()
    shutil.copyfile(p.mp4(1), p.mp4(2))
    shutil.move(str(p.mp4(1)), str(p.anteriores / p.mp4(1).name))
    linhas, falhas = verificar.verificar(p.raiz, tol=100, max_tp=0)
    assert falhas == [] and linhas[0].endswith("(versão 2)")
    assert any("(v2).mp4" in l for l in linhas) and any("card-01-v1.mp4" in l for l in linhas)
    linhas, falhas = verificar.verificar(p.raiz, versao=1, tol=100, max_tp=0)
    assert falhas == [] and any("(v1).mp4" in l for l in linhas)


def test_sem_render(tmp_path):
    p = mb.Pastas.de("Pixel", "Sem render")
    p.formatos.write_text(json.dumps({"9x16": {"W": W, "H": H, "safe": ZONAS["9x16"], "audio": True}}), encoding="utf-8")
    _, falhas = verificar.verificar(p.raiz)
    assert falhas and "nenhum MP4" in falhas[0]


def test_parse_zonas():
    assert verificar.parse_zonas(["4x5=80,80,1000,1270"]) == {"4x5": [(80, 80, 1000, 1270)]}
    assert verificar.parse_zonas(["9x16=120,288,960,840;120,840,780,1248"])["9x16"][1] == (120, 840, 780, 1248)
    with pytest.raises(SystemExit):
        verificar.parse_zonas(["9x16=1,2,3"])

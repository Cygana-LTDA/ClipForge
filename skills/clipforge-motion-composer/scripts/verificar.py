"""Conferência quadro a quadro dos arquivos finais de um carrossel em motion (qualquer braço).

    python verificar.py <pasta de entrega> [--versao N] [--limiar 24] [--alvo-lufs -14]
                        [--tolerancia-lufs 1] [--max-dbtp -1] [--zonas FMT=x0,y0,x1,y1;...]

Lê da pasta de entrega (`motion_base.Pastas`): `trabalho\\formatos.json` (tamanho, zonas seguras e áudio
de cada formato, gravado pelo `executar()`; sem ele, as zonas do padrão), `trabalho\\document-<fmt>.json`
(cenas e transições), `scripts\\fundo-<fmt>.png`, o MP4 do topo e os cards de `feed-<fmt>\\`.

- Todo quadro do MP4 com áudio e de cada card: pixels que diferem do fundo (texto, pílula, card,
  logotipo) fora das zonas seguras. Os quadros de transição (slide/fade) do vídeo único ficam de fora:
  neles o card entra de fora de propósito. Os cards começam já na cena e são conferidos inteiros.
- Quadro 0 do vídeo e de cada card: precisa ter tinta (o título já está na tela).
- Duração de cada card igual à da cena.
- Loudness integrada e pico real do vídeo com áudio (alvo −14 LUFS ± 1, no máximo −1 dBTP).

Grava `trabalho\\conferencia\\verificacao-v<N>.txt` e sai com 1 se algo falhar (0 se tudo passar).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motion_base as mb  # noqa: E402


def ler_formatos(pastas: mb.Pastas, zonas_cli: dict) -> dict:
    if pastas.formatos.exists():
        fmts = json.loads(pastas.formatos.read_text(encoding="utf-8"))
    else:
        fmts = {}
        for doc in sorted(pastas.trabalho.glob("document-*.json")):
            nome = doc.stem.removeprefix("document-")
            d = json.loads(doc.read_text(encoding="utf-8"))
            fmts[nome] = {"W": d.get("width", 1080), "H": d.get("height", 1920), "safe": mb.ZONAS_PADRAO.get(nome),
                          "audio": "audio" in d}
    for nome, z in zonas_cli.items():
        fmts.setdefault(nome, {})["safe"] = z
    for nome, f in fmts.items():
        if not f.get("safe"):
            raise SystemExit(f"erro: sem zonas seguras para {nome} (passe --zonas {nome}=x0,y0,x1,y1)")
    return fmts


def parse_zonas(valores: list[str]) -> dict:
    out = {}
    for v in valores or []:
        nome, _, resto = v.partition("=")
        out[nome] = [tuple(int(n) for n in z.split(",")) for z in resto.split(";") if z.strip()]
        if not out[nome] or any(len(z) != 4 for z in out[nome]):
            raise SystemExit(f"erro: --zonas {v!r}: use FMT=x0,y0,x1,y1;x0,y0,x1,y1")
    return out


def ultima_versao(pastas: mb.Pastas, nome: str, f: dict) -> int | None:
    """Última versão renderizada do formato: MP4 do topo (com áudio) ou cards do feed (sem áudio)."""
    if f.get("audio"):
        pat = re.compile(re.escape(f"{pastas.slug} - {nome} (v") + r"(\d+)\)\.mp4$")
        vs = [int(m.group(1)) for p in pastas.raiz.glob("*.mp4") if (m := pat.match(p.name))]
    else:
        vs = [int(m.group(1)) for p in pastas.feed(nome).glob("card-*-v*.mp4")
              if (m := re.search(r"-v(\d+)\.mp4$", p.name))]
    return max(vs) if vs else None


def verificar(pasta: Path, versao: int | None = None, limiar: int = 24, alvo: float = mb.ALVO_LUFS,
              tol: float = mb.TOLERANCIA_LUFS, max_tp: float = mb.MAX_DBTP,
              zonas: dict | None = None) -> tuple[list[str], list[str]]:
    """-> (linhas do relatório, falhas). Sem falhas = tudo passou."""
    pastas = mb.Pastas(Path(pasta).resolve())
    fmts = ler_formatos(pastas, zonas or {})
    versoes = {nome: versao or ultima_versao(pastas, nome, f) for nome, f in fmts.items()}
    if all(v is None for v in versoes.values()):
        return [], [f"nenhum MP4 renderizado em {pastas.raiz}"]
    linhas, falhas = [f"pasta {pastas.raiz} (versão {max(v for v in versoes.values() if v)})"], []
    for nome, f in fmts.items():
        v = versoes[nome]
        if v is None:
            falhas.append(f"{nome}: nenhum render")
            continue
        fundo = pastas.fundo(nome)
        doc_p = pastas.documento(nome)
        if not fundo.exists() or not doc_p.exists():
            falhas.append(f"{nome}: falta {fundo.name if not fundo.exists() else doc_p.name}")
            continue
        doc = json.loads(doc_p.read_text(encoding="utf-8"))
        if f.get("audio"):
            mp4 = pastas.mp4(v, nome)
            if not mp4.exists() and (pastas.anteriores / mp4.name).exists():
                mp4 = pastas.anteriores / mp4.name          # versão antiga, aposentada pelo render seguinte
            if not mp4.exists():
                falhas.append(f"{nome}: falta {mp4.name}")
                continue
            r = mb.varrer_video(mp4, fundo, f["safe"], mb.quadros_de_transicao(doc), limiar)
            linhas.append(f"{nome} {mp4.name}: {r['quadros']} quadros (documento {doc['durationFrames']}); pior quadro "
                          f"fora da área segura = {r['pior'][0]} px (q{r['pior'][1]}); tinta no quadro 0 = {r['quadro0']}")
            if r["pior"][0]:
                falhas.append(f"{nome}: {r['pior'][0]} px fora da área segura no quadro {r['pior'][1]}")
            if r["quadro0"] is None:
                falhas.append(f"{nome}: quadro 0 sem tinta (o gancho precisa estar na tela)")
            if r["quadros"] != doc["durationFrames"]:
                falhas.append(f"{nome}: {r['quadros']} quadros, documento com {doc['durationFrames']}")
            try:
                lufs, tp = mb.loudness(mp4)
            except RuntimeError as e:
                falhas.append(f"{nome}: {e}")
            else:
                linhas.append(f"{nome} loudness integrada {lufs:g} LUFS, pico real {tp:g} dBTP "
                              f"(alvo {alvo:g} ± {tol:g} LUFS, até {max_tp:g} dBTP)")
                falhas += [f"{nome}: {p}" for p in mb.avaliar_som(lufs, tp, alvo, tol, max_tp)]
            probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                    "stream=codec_type,codec_name,width,height,r_frame_rate,duration",
                                    "-of", "compact", str(mp4)], capture_output=True, text=True).stdout.strip()
            linhas.append(probe)
        else:
            for i, scene in enumerate(doc["scenes"], start=1):
                card = pastas.card(nome, i, v)
                if not card.exists():
                    falhas.append(f"{nome}: falta {card.relative_to(pastas.raiz)}")
                    continue
                r = mb.varrer_video(card, fundo, f["safe"], (), limiar)
                linhas.append(f"{nome} {card.name}: {r['quadros']} quadros (cena {scene['durationFrames']}); pior fora "
                              f"da área = {r['pior'][0]} px (q{r['pior'][1]}); tinta no quadro 0 = {r['quadro0']}")
                if r["pior"][0]:
                    falhas.append(f"{nome} card {i}: {r['pior'][0]} px fora da área segura no quadro {r['pior'][1]}")
                if r["quadro0"] is None:
                    falhas.append(f"{nome} card {i}: quadro 0 sem tinta")
                if r["quadros"] != scene["durationFrames"]:
                    falhas.append(f"{nome} card {i}: {r['quadros']} quadros, cena com {scene['durationFrames']}")
    return linhas, falhas


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pasta", help="pasta de entrega do carrossel (Clips\\Prontos\\<braço>\\... (carrossel motion))")
    ap.add_argument("--versao", type=int, help="versão do render (padrão: a mais recente)")
    ap.add_argument("--limiar", type=int, default=24, help="diferença mínima de um canal para contar como tinta")
    ap.add_argument("--alvo-lufs", type=float, default=mb.ALVO_LUFS)
    ap.add_argument("--tolerancia-lufs", type=float, default=mb.TOLERANCIA_LUFS)
    ap.add_argument("--max-dbtp", type=float, default=mb.MAX_DBTP)
    ap.add_argument("--zonas", action="append", help="FMT=x0,y0,x1,y1;... (substitui as zonas do formato)")
    a = ap.parse_args(argv)
    pasta = Path(a.pasta)
    if not pasta.is_dir():
        print(f"erro: pasta não encontrada: {pasta}", file=sys.stderr)
        return 2
    linhas, falhas = verificar(pasta, a.versao, a.limiar, a.alvo_lufs, a.tolerancia_lufs, a.max_dbtp,
                               parse_zonas(a.zonas))
    texto = linhas + ([f"FALHOU: {x}" for x in falhas] if falhas else ["PASSOU: área segura, quadro 0, durações e som"])
    pastas = mb.Pastas(pasta.resolve())
    m = re.search(r"versão (\d+)", linhas[0]) if linhas else None
    if m:
        pastas.conferencia.mkdir(parents=True, exist_ok=True)
        out = pastas.conferencia / f"verificacao-v{m.group(1)}.txt"
        out.write_text("\n".join(texto) + "\n", encoding="utf-8")
        texto.append(f"relatório: {out}")
    print("\n".join(texto))
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())

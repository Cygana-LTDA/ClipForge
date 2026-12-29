"""Sincronia multicâmera pelo áudio: em que ponto da referência cada pedaço de cada tomada entra.

Uso (da raiz do repositório):
    python verticalad/scripts/material/sync.py <referência> <tomada> [<tomada>...]
        [--ref <outra referência>...] [--out sync.json] [--md sync.md] [--cuts auto|none] [--cut-threshold 8] [--min-corr 0.6]

Saída: uma tabela por tomada, pedaço a pedaço, com o deslocamento (`tempo na referência = tempo na
tomada + deslocamento`), o intervalo na referência e a correlação. O Markdown vai direto para o
LEIA-ME do material; o JSON (`clipforge.vertical-ad-sync` v1) serve ao edit: com a tomada como fonte
do trecho (a voz) e a referência como imagem, `picture.start = start + deslocamento`; com a
referência como fonte do trecho e a tomada como camada, `layers[].start = start − deslocamento`.

Por que assim (Cygana, react «site feito por IA», 07/12): sem claquete nem roteiro, o ponto da tela em
que cada fala do iPhone entrava saiu do cruzamento do áudio do iPhone com o microfone do PC gravado
pelo OBS, baixo e com eco. Um script avulso de NCC por FFT em saltos de 10 ms deu correlação de 0,89 a
0,98, com um bug de índice no fim do vetor. A IMG_0252 foi gravada com pausas: o iPhone (iOS 18+) junta
os pedaços num arquivo só, e a correlação do arquivo inteiro deu 0,22, que parecia «narração fora de
sincronia». Cada pedaço tem o próprio deslocamento (13 pedaços, de −62,77 a +194,07 s).

Como:
- envelope em dB de 10 ms (RMS), com piso em −70 dB: o log tira a diferença de ganho entre os
  microfones;
- NCC normalizada por janela com somas acumuladas, pelo FFT, com o pico refinado por parábola
  (precisão abaixo de 10 ms);
- pausas pelo `scdet` da imagem (o salto entre os pedaços; limiar 8) e pela quebra da correlação:
  janelas de 4 s a cada 1 s, e onde o deslocamento muda entre duas sequências coerentes o pedaço é
  dividido no ponto que melhor separa os dois deslocamentos pela correlação local (±0,25 s; numa
  pausa de silêncio o ponto cai em qualquer lugar dela, e o corte de imagem dá o quadro exato);
- fala no começo ou no fim de um pedaço que não está na referência vira um pedaço próprio, sem
  deslocamento, marcado «conferir»;
- várias referências (`--ref`, uma tela por arquivo do OBS) entram como um sinal só, com 30 s de
  silêncio entre elas, e cada pedaço vai para a que casar melhor;
- «conferir» com o motivo: «sem par», «correlação baixa» (abaixo de --min-corr), «curto» (menos de
  4 s: pouca fala para posicionar; na IMG_0252, os pedaços de 0,7 a 3,6 s do bastidor «Eu vou ter
  que ir falando também?» casaram com pontos aleatórios da tela a 0,87–0,93) e «passa da referência».

Conferido na IMG_0252 contra as Telas 2 e 3: os 11 deslocamentos do LEIA-ME saíram iguais (±0,01 s),
o corte de 135,77 s, que o `scdet` só achou com limiar 3, saiu pela correlação, e o bastidor e o
trecho sem fala ficaram marcados.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import audio  # noqa: E402
from media import media_tools  # noqa: E402

SYNC_SCHEMA = "clipforge.vertical-ad-sync"


def has_video(path: str | Path) -> bool:
    return any(s.get("codec_type") == "video" and not (s.get("disposition") or {}).get("attached_pic")
               for s in media_tools.ffprobe_json(str(path)).get("streams", []))


def sync(refs: str | Path | list, takes: list[str | Path], cuts: str = "auto", cut_threshold: float = 8.0,
         min_corr: float = audio.SYNC_MIN_CORR, log=media_tools.log) -> dict:
    refs = [refs] if isinstance(refs, (str, Path)) else list(refs)

    def picture_cuts(take, seconds):
        if cuts != "auto" or not has_video(take):
            return []
        from media import matte
        return matte.detect_cuts(take, 0.0, seconds + 1.0, cut_threshold)
    return {"schema": SYNC_SCHEMA, "version": 1, "refs": [str(Path(r).resolve()) for r in refs], "step": audio.SYNC_STEP,
            "takes": audio.align_takes(refs, takes, min_corr, picture_cuts, log)}


def _num(v: float) -> str:
    return f"{v:+.2f}".replace(".", ",") if v else "0,00"


def markdown(doc: dict) -> str:
    names = [Path(r).name for r in doc["refs"]]
    many = len(names) > 1
    head = (f"Referências: {', '.join(f'{i + 1} = `{n}`' for i, n in enumerate(names))}." if many
            else f"Referência: `{names[0]}`.")
    lines = [f"{head} Tempo na referência = tempo na tomada + deslocamento.", ""]
    f = lambda v: f"{v:.2f}".replace(".", ",")
    for t in doc["takes"]:
        lines += [f"### {Path(t['file']).name}", "",
                  "| Pedaço | Na tomada (s) |" + (" Referência |" if many else "") +
                  " Na referência (s) | Deslocamento (s) | Correlação | Início por |",
                  "| --- | --- |" + (" --- |" if many else "") + " --- | --- | --- | --- |"]
        for i, p in enumerate(t["pieces"], 1):
            none = p["offset"] is None
            where = "não está na referência" if none else f"{f(p['refStart'])}–{f(p['refEnd'])}"
            ref = (" — |" if none else f" {p['ref'] + 1} |") if many else ""
            off = "—" if none else _num(p["offset"])
            check = f" (conferir: {p['check']})" if p["check"] else ""
            lines.append(f"| {i} | {f(p['start'])}–{f(p['end'])} |{ref} {where} | {off} "
                         f"| {f(p['corr'])}{check} | {p['split']} |")
        lines.append("")
    lines.append("No edit: tomada como fonte do trecho e referência como imagem, `picture.start = start + deslocamento`; "
                 "referência como fonte do trecho e tomada como camada, `layers[].start = start − deslocamento`. "
                 "O aquecimento do recorte (`matte.py`) não atravessa o início de um pedaço.")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("ref", help="gravação de referência (o tempo de todas é medido nela)")
    ap.add_argument("takes", nargs="+", help="tomadas a sincronizar")
    ap.add_argument("--ref", dest="more_refs", action="append", default=[],
                    help="outra referência (repetível): cada pedaço vai para a que casar melhor")
    ap.add_argument("--out", help="JSON clipforge.vertical-ad-sync")
    ap.add_argument("--md", help="tabela em Markdown para o LEIA-ME")
    ap.add_argument("--cuts", choices=("auto", "none"), default="auto", help="auto: scdet na imagem das tomadas")
    ap.add_argument("--cut-threshold", type=float, default=8.0,
                    help="limiar do scdet para achar cortes na imagem (padrão 8; menor acha mais)")
    ap.add_argument("--min-corr", type=float, default=audio.SYNC_MIN_CORR,
                    help="correlação mínima; abaixo dela o pedaço sai marcado «conferir» (padrão 0.6)")
    a = ap.parse_args(argv)
    for p in (a.out, a.md):
        if p and Path(p).exists():
            print(f"sync: {p} existe; não sobrescrevo", file=sys.stderr)
            return 2
    doc = sync([a.ref, *a.more_refs], a.takes, a.cuts, a.cut_threshold, a.min_corr)
    md = markdown(doc)
    if a.out:
        Path(a.out).write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.md:
        Path(a.md).write_text(md, encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # «−» and accents on a cp1252 console
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

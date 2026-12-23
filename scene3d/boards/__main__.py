"""python -m scene3d.boards --document SCENE.json --profile N3 --out PASTA [--words WORDS.json]
                          [--edit EDIT.json] [--matte R1=PASTA] [--before PASTA/boards-N3.json]
                          [--captions CAPTIONS.json] [--video] [--no-cache] [--no-queue]
python -m scene3d.boards card --document SCENE.json --profile N3 --out PASTA [--words ...] [--matte ...]
                          [--frames 0,40,95]
python -m scene3d.boards text-chart --out PASTA [--render] [--no-queue]
python -m scene3d.boards text-chart --out PASTA --read LEITURA.json

Pranchas: renderiza o nível pelo comando de render (fila, cache, hashes), compõe a
pessoa em camada por cima (aproximado), aplica a cor do anúncio (o `grade` do edit.json; o N1 e o N2,
em argila cinza, ficam sem ela), desenha as guias (áreas seguras, faixa da legenda, cabeça e pescoço
pelo alfa) e roda as checagens do primeiro portão. Grava PASTA/boards/<take>-<nível>.png,
PASTA/boards/peca-<nível>.png, PASTA/boards/cor-<nível>.png (sem e com a cor, lado a lado) e
PASTA/boards-<nível>.json; com
--video (N2, N5, N6), o MP4 com as guias e o limpo, com a pessoa sobre a sala
(boards/pessoa-<nível>-composicao-aproximada.mp4); com --before, o antes e depois nos mesmos quadros.
Veja docs/index.html#cenario-3d-pranchas.

card: o teste descartável de cartão parado da F2, lado a lado com a camada, na mesma sala e com o
mesmo recorte (PASTA/cartao-x-camada-<nível>.png).

text-chart: o cartaz que calibra o limite de texto legível (TEXT_MAX_GLYPH_PX): linhas de letras de
4 a 24 px, em dois contrastes, numa sala própria. Grava a sala, o gabarito.json e o leitura.json
vazio; --render faz o quadro N4 pela fila; --read compara uma leitura com o gabarito e diz a partir
de que altura cada contraste foi lido.

Saída: 0 ok; 1 falha de render; 2 entrada inválida.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from scene3d.person import MATTE_HELP
from scene3d.validate.issues import ValidationFailed


def _ints(text: str) -> list[int]:
    return [int(x) for x in text.split(",") if x.strip()]


def text_chart(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="python -m scene3d.boards text-chart", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True, help="pasta do cartaz, fora do Git")
    ap.add_argument("--render", action="store_true", help="renderiza o quadro N4 (Blender, pela fila da máquina)")
    ap.add_argument("--no-queue", action="store_true", help="com --render, sem esperar a fila")
    ap.add_argument("--read", type=Path, metavar="LEITURA.json",
                    help="compara a leitura ({linha: letras}) com o gabarito.json da pasta e não gera nada")
    a = ap.parse_args(argv)
    from scene3d.render.pipeline import RenderError

    from . import textchart
    try:
        if a.read:
            key, reading = (json.loads(p.read_text(encoding="utf-8")) for p in (a.out / "gabarito.json", a.read))
            res = textchart.score(key, reading)
            for r in res["rows"]:
                print(f"{r['row']:>4} contraste {r['contrast']}: {r['px']:g} px, {r['right']} de {r['of']}")
            for contrast, px in res["readableFromPx"].items():
                print(f"contraste {contrast}: " + ("nenhuma linha lida" if px is None else f"lido a partir de {px:g} px"))
            print(f"limite em uso (TEXT_MAX_GLYPH_PX): {key['limitPx']:g} px")
            return 0
        chart = textchart.make_chart(a.out)
        print(f"sala: {chart['document']}\ngabarito: {chart['key']}\nleitura em branco: {chart['reading']}")
        if a.render:
            print(f"quadro: {textchart.render_chart(chart, a.out, queue=not a.no_queue)}")
    except (OSError, ValueError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    except RenderError as e:
        print(f"erro {e.code}: {e}", file=sys.stderr)
        return 1
    return 0


def main(argv=None) -> int:
    from scene3d.render.queue import utf8_stdio
    utf8_stdio()
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["text-chart"]:
        return text_chart(argv[1:])
    card = argv[:1] == ["card"]
    if card:
        argv = argv[1:]
    ap = argparse.ArgumentParser(prog="python -m scene3d.boards" + (" card" if card else ""), description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--document", type=Path, required=True, metavar="SCENE.json", help="documento de cena")
    ap.add_argument("--profile", required=True, metavar="N3", help="nível da escada, N1 a N6")
    ap.add_argument("--out", type=Path, required=True, metavar="PASTA", help="pasta das pranchas, fora do Git")
    ap.add_argument("--words", type=Path, metavar="WORDS.json", help="tempos das palavras (eventos presos à palavra)")
    ap.add_argument("--matte", action="append", metavar="TAKE=PASTA", help=MATTE_HELP)
    ap.add_argument("--no-cache", action="store_true", help="renderiza de novo, sem usar o cache")
    ap.add_argument("--no-queue", action="store_true", help="sem esperar a fila da máquina")
    if card:
        ap.add_argument("--frames", type=_ints, metavar="0,40,95", help="quadros a comparar")
    else:
        ap.add_argument("--edit", type=Path, metavar="EDIT.json", help="edit.json no lugar do timing.edit da cena")
        ap.add_argument("--captions", type=Path, metavar="CAPTIONS.json",
                        help="grupos da legenda do build do anúncio (padrão: o captions.json ao lado do --words)")
        ap.add_argument("--before", type=Path, metavar="BOARDS.json", help="boards-<nível>.json da rodada anterior")
        ap.add_argument("--video", action="store_true", help="grava também os vídeos com guias e limpo (N2, N5, N6)")
    a = ap.parse_args(argv)
    from scene3d.person.footage import env_overrides
    from scene3d.render.pipeline import RenderError
    try:
        matte = env_overrides(a.matte)
        if card:
            from .cardtest import card_test
            rep = card_test(a.document, a.profile, a.out, words=a.words, matte=matte, frames=a.frames,
                            cache=not a.no_cache, queue=not a.no_queue)
            print(f"camada × cartão: {rep['board']}")
            return 0
        from .run import make_boards
        rep = make_boards(a.document, a.profile, a.out, words=a.words, edit=a.edit, matte=matte, before=a.before,
                          captions=a.captions, video=a.video, cache=not a.no_cache, queue=not a.no_queue)
    except (ValidationFailed, ValueError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    except RenderError as e:
        print(f"erro {e.code}: {e}", file=sys.stderr)
        return 1
    for take, path in rep["boards"].items():
        print(f"prancha {take}: {path}")
    print(f"prancha da peça: {rep['piece']}")
    if rep.get("colour"):
        print(f"sem × com a cor do anúncio: {rep['colour']}")
    for rid, t in rep["takes"].items():
        cf = t.get("captionFace")
        if cf and cf["runs"]:
            print(f"aviso {rid}: legenda × cabeça/pescoço em {len(cf['runs'])} trecho(s): "
                  + ", ".join(f"quadros {a}-{b} (+{px} px)" for a, b, px in cf["runs"]))
        if t.get("captionContrast") and t["captionContrast"]["issue"]:
            print(f"aviso {rid}: fundo da legenda {t['captionContrast']['issue']} ({json.dumps(t['captionContrast']['stats'])})")
        for flag in (t.get("feetShadow") or {}).get("flags", []):
            print(f"aviso {rid}: pés × sombra: {flag}")
        for flag in (t.get("matteEdge") or {}).get("flags", []):
            print(f"aviso {rid}: recorte: {flag}")
        if t.get("personMissing"):
            print(f"aviso {rid}: sem a pessoa ({t['personMissing']})")
    for f in rep["frames"]:
        if f["flags"]:
            print(f"aviso quadro {f['frame']}: {'; '.join(f['flags'])}")
    if "motion" in rep:
        print(f"flashes (máx. por segundo): {rep['motion']['flash']['worst']}; trechos parados: {len(rep['motion']['static'])}")
    if rep.get("video"):
        print(f"vídeo com guias: {rep['video']}")
    if rep.get("cleanVideo"):
        print(f"vídeo limpo com a pessoa (composição aproximada): {rep['cleanVideo']}")
    print(f"{rep['seconds']} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())

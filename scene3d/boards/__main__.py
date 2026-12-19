"""python -m scene3d.boards --document SCENE.json --profile N3 --out PASTA [--words WORDS.json]
                          [--edit EDIT.json] [--matte R1=PASTA] [--before PASTA/boards-N3.json]
                          [--video] [--no-cache] [--no-queue]
python -m scene3d.boards card --document SCENE.json --profile N3 --out PASTA [--words ...] [--matte ...]
                          [--frames 0,40,95]

Pranchas: renderiza o nível pelo comando de render (fila, cache, hashes), compõe a
pessoa em camada por cima (aproximado, sem a cor do anúncio), desenha as guias (áreas seguras,
faixa da legenda, cabeça e pescoço pelo alfa) e roda as checagens do primeiro portão. Grava
PASTA/boards/<take>-<nível>.png, PASTA/boards/peca-<nível>.png e PASTA/boards-<nível>.json; com
--video (N2, N5, N6), o MP4 com as guias; com --before, o antes e depois nos mesmos quadros.
Veja docs/index.html#cenario-3d-pranchas.

card: o teste descartável de cartão parado da F2, lado a lado com a camada, na mesma sala e com o
mesmo recorte (PASTA/cartao-x-camada-<nível>.png).

Saída: 0 ok; 1 falha de render; 2 entrada inválida.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from scene3d.validate.issues import ValidationFailed


def _ints(text: str) -> list[int]:
    return [int(x) for x in text.split(",") if x.strip()]


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    card = argv[:1] == ["card"]
    if card:
        argv = argv[1:]
    ap = argparse.ArgumentParser(prog="python -m scene3d.boards" + (" card" if card else ""), description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--document", type=Path, required=True)
    ap.add_argument("--profile", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--words", type=Path)
    ap.add_argument("--matte", action="append", metavar="TAKE=PASTA")
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--no-queue", action="store_true")
    if card:
        ap.add_argument("--frames", type=_ints)
    else:
        ap.add_argument("--edit", type=Path)
        ap.add_argument("--before", type=Path)
        ap.add_argument("--video", action="store_true")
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
                          video=a.video, cache=not a.no_cache, queue=not a.no_queue)
    except (ValidationFailed, ValueError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    except RenderError as e:
        print(f"erro {e.code}: {e}", file=sys.stderr)
        return 1
    for take, path in rep["boards"].items():
        print(f"prancha {take}: {path}")
    print(f"prancha da peça: {rep['piece']}")
    for rid, t in rep["takes"].items():
        cf = t.get("captionFace")
        if cf and cf["runs"]:
            print(f"aviso {rid}: legenda × cabeça/pescoço em {len(cf['runs'])} trecho(s): "
                  + ", ".join(f"quadros {a}-{b} (+{px} px)" for a, b, px in cf["runs"]))
        if t.get("captionContrast") and t["captionContrast"]["issue"]:
            print(f"aviso {rid}: fundo da legenda {t['captionContrast']['issue']} ({json.dumps(t['captionContrast']['stats'])})")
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
    print(f"{rep['seconds']} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())

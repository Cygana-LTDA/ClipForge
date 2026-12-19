"""python -m scene3d.library fetch [--download] [--asset ID ...] [--root DIR] [--catalog FILE]
python -m scene3d.library estimate --asset ID [--root DIR] [--catalog FILE]
python -m scene3d.library credits DOCUMENTO [--edit EDIT] [--out creditos.txt] [--catalog FILE]

fetch     confere presença, tamanho e SHA-256 de cada arquivo do catálogo na pasta local
          (%USERPROFILE%\\.cache\\clipforge\\scene3d-assets ou CLIPFORGE_SCENE3D_ASSETS).
          Com --download, baixa só o que falta, confere o SHA-256 e recusa se divergir.
          Arquivo presente com hash diferente nunca é sobrescrito: apague-o à mão.
          Arquivo «manual» (Sketchfab, que exige login) nunca é baixado: o comando diz em
          que página baixá-lo e onde pô-lo, e depois confere o SHA-256 dele.
estimate  calcula, pelos arquivos locais, o `budget` (equivalentes 2k e triângulos) e, nos
          modelos, o tamanho depois do `scale` do catálogo, para conferir ou preencher o catálogo.
credits   valida o documento de cena e mostra os créditos dos assets CC BY que ele usa, prontos
          para a descrição do post; com --out, grava o arquivo (creditos.txt). Sem asset CC BY,
          diz que nenhum crédito é exigido e não grava nada.

Saída: 0 tudo certo; 1 arquivo ausente, divergente ou download que falhou; 2 catálogo ou
documento inválido.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .catalog import LibraryError, default_assets_root, load_library
from .fetch import fetch
from .gltfinfo import catalog_size, gltf_info
from .imagesize import estimate

LABEL = {"ok": "ok", "missing": "AUSENTE", "mismatch": "DIVERGE", "downloaded": "baixado", "failed": "FALHOU",
         "manual": "À MÃO"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scene3d.library", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    cr = sub.add_parser("credits")
    cr.add_argument("document", type=Path, help="documento de cena (clipforge.scene3d-document)")
    cr.add_argument("--edit", type=Path, default=None, help="edit.json (padrão: o timing.edit do documento)")
    cr.add_argument("--out", type=Path, default=None, help="grava o texto neste arquivo")
    cr.add_argument("--catalog", type=Path, default=None, help="library.json (padrão: o do repositório)")
    for name in ("fetch", "estimate"):
        s = sub.add_parser(name)
        s.add_argument("--root", type=Path, default=None, help="pasta local dos assets")
        s.add_argument("--catalog", type=Path, default=None, help="library.json (padrão: o do repositório)")
        s.add_argument("--asset", action="append", default=[], help="só este asset (repetível)")
        if name == "fetch":
            s.add_argument("--download", action="store_true", help="baixa o que falta (download explícito)")
    a = ap.parse_args(argv)
    try:
        lib = load_library(a.catalog)
    except LibraryError as e:
        print(e, file=sys.stderr)
        return 2
    if a.cmd == "credits":
        return _credits(a, lib)
    root = a.root or default_assets_root()
    unknown = [x for x in a.asset if x not in lib.assets]
    if unknown:
        print(f"asset fora do catálogo: {', '.join(unknown)}", file=sys.stderr)
        return 2
    if a.cmd == "estimate":
        for aid in a.asset or list(lib.assets):
            asset = lib.assets[aid]
            files = [(f.role, root / Path(*f.path.split("/"))) for f in asset.files]
            got = estimate(files, asset.nodes, asset.exclude)
            same = got == asset.budget
            line = f"{aid}: {json.dumps(got)}{'' if same else '  (difere do catálogo)'}"
            if asset.kind == "model":
                gltf = next(p for role, p in files if role == "gltf")
                size = [round(x, 3) for x in catalog_size(gltf_info(gltf, asset.nodes, asset.exclude)["extent"], asset.scale)]
                line += f"  tamanho {size} m com escala {asset.scale}" + ("" if list(asset.size) == size else "  (difere do catálogo)")
            print(line)
        return 0
    res = fetch(lib, root, download=a.download, only=set(a.asset) or None, log=print)
    bad = 0
    for st in res:
        if st.status not in ("ok", "downloaded"):
            bad += 1
        print(f"{LABEL[st.status]:8} {st.asset}: {st.file.path}" + (f"  ({st.detail})" if st.detail else ""))
    print(f"{len(res)} arquivo(s) em {root}; {bad} com problema")
    if any(st.status == "missing" for st in res) and not a.download:
        print("Para baixar o que falta: python -m scene3d.library fetch --download")
    if any(st.status == "manual" for st in res):
        print("Os arquivos «À MÃO» não são baixados pelo comando: siga a instrução de cada um e rode o fetch de novo.")
    return 1 if bad else 0


def _credits(a, lib) -> int:
    # the scene is validated against the same catalog, so an asset outside it or with a licence the
    # user has not accepted never reaches the credits (it would never reach the render either)
    from scene3d.validate.document import validate_file
    from scene3d.validate.edit import EditError, load_edit
    from .credits import credit_entries, credits_text, scene_asset_ids, write_credits
    try:
        edit = load_edit(a.edit.resolve()) if a.edit else None
    except EditError as e:
        print(f"edit.json inválido: {e}", file=sys.stderr)
        return 2
    res = validate_file(a.document, edit=edit, library=lib)
    if not res.valid:
        for i in res.issues:
            if i.severity == "error":
                print(i.line(), file=sys.stderr)
        return 2
    entries = credit_entries(lib, scene_asset_ids(res.resolved))
    if not entries:
        print("Nenhum asset CC BY na cena: nenhum crédito é exigido.")
        return 0
    print(credits_text(entries), end="")
    if a.out:
        print(f"gravado em {write_credits(a.out, entries)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

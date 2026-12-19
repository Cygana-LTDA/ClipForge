"""python -m scene3d.library fetch [--download] [--asset ID ...] [--root DIR] [--catalog FILE]
python -m scene3d.library estimate --asset ID [--root DIR] [--catalog FILE]

fetch     confere presença, tamanho e SHA-256 de cada arquivo do catálogo na pasta local
          (%USERPROFILE%\\.cache\\clipforge\\scene3d-assets ou CLIPFORGE_SCENE3D_ASSETS).
          Com --download, baixa só o que falta, confere o SHA-256 e recusa se divergir.
          Arquivo presente com hash diferente nunca é sobrescrito: apague-o à mão.
estimate  calcula, pelos arquivos locais, o `budget` (equivalentes 2k e triângulos) e, nos
          modelos, o tamanho depois do `scale` do catálogo, para conferir ou preencher o catálogo.

Saída: 0 tudo certo; 1 arquivo ausente, divergente ou download que falhou; 2 catálogo inválido.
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

LABEL = {"ok": "ok", "missing": "AUSENTE", "mismatch": "DIVERGE", "downloaded": "baixado", "failed": "FALHOU"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scene3d.library", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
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
    root = a.root or default_assets_root()
    unknown = [x for x in a.asset if x not in lib.assets]
    if unknown:
        print(f"asset fora do catálogo: {', '.join(unknown)}", file=sys.stderr)
        return 2
    if a.cmd == "estimate":
        for aid in a.asset or list(lib.assets):
            asset = lib.assets[aid]
            files = [(f.role, root / Path(*f.path.split("/"))) for f in asset.files]
            got = estimate(files, asset.nodes)
            same = got == asset.budget
            line = f"{aid}: {json.dumps(got)}{'' if same else '  (difere do catálogo)'}"
            if asset.kind == "model":
                gltf = next(p for role, p in files if role == "gltf")
                size = [round(x, 3) for x in catalog_size(gltf_info(gltf, asset.nodes)["extent"], asset.scale)]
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
    if bad and not a.download:
        print("Para baixar o que falta: python -m scene3d.library fetch --download")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

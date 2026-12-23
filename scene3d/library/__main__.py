"""python -m scene3d.library fetch [--download] [--asset ID ...] [--root DIR] [--catalog FILE]
python -m scene3d.library estimate --asset ID [--ruler NOME=[MODELO:]METROS ...] [--root DIR] [--catalog FILE]
python -m scene3d.library inspect ID [ID ...] --out PASTA [--pixels N] [--no-queue] [--root DIR] [--catalog FILE]
python -m scene3d.library sheet --out PASTA [--asset ID ...] [--no-queue] [--root DIR] [--catalog FILE]
python -m scene3d.library credits DOCUMENTO [--edit EDIT] [--out creditos.txt] [--catalog FILE]

fetch     confere presença, tamanho e SHA-256 de cada arquivo do catálogo na pasta local
          (%USERPROFILE%\\.cache\\clipforge\\scene3d-assets ou CLIPFORGE_SCENE3D_ASSETS).
          Com --download, baixa só o que falta, confere o SHA-256 e recusa se divergir.
          Arquivo presente com hash diferente nunca é sobrescrito: apague-o à mão.
          Arquivo «manual» (Sketchfab, que exige login) nunca é baixado: o comando diz em
          que página baixá-lo e onde pô-lo, e depois confere o SHA-256 dele.
estimate  calcula, pelos arquivos locais, o `budget` (equivalentes 2k e triângulos) e, nos
          modelos, o tamanho depois do `scale` do catálogo, para conferir ou preencher o catálogo.
          --ruler dá a escala por uma medida real conhecida: altura=1.10 (ou largura, profundidade)
          compara com a caixa do modelo; porta=82.5:2.10 diz a medida no modelo e a real. Use duas
          réguas: acima de 15% de diferença entre elas, ou delas para o catálogo, o comando avisa.
inspect   renderiza frente, fundo, lado e vista de cima de cada modelo (Blender, pela fila) e lista as
          alturas das superfícies horizontais e os nós raiz com o tamanho de cada peça. De um
          material, faz a amostra: a parede com uma pessoa de 1,75 m, 50 cm de perto e o chão.
          --pixels acima de 640 grava também cada vista em tamanho cheio, para ver marca e texto.
sheet     folhas do catálogo: cada modelo e material ao lado da mesma pessoa de 1,75 m, na mesma
          escala, para achar tamanho errado (catalogo-NN.png; sem --asset, o catálogo inteiro).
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
from .gltfinfo import catalog_size, gltf_info, ruler_scales
from .imagesize import estimate

LABEL = {"ok": "ok", "missing": "AUSENTE", "mismatch": "DIVERGE", "downloaded": "baixado", "failed": "FALHOU",
         "manual": "À MÃO"}


# Two rulers of the same object this far apart mean that one of them is wrong, or that the model is
# not in proportion: a single ruler (a counter's top) cannot show it.
RULER_TOLERANCE = 0.15


def _ruler(text: str) -> tuple[str, float | None, float]:
    name, eq, value = text.partition("=")
    model, colon, metres = value.rpartition(":")
    try:
        if not name or not eq:
            raise ValueError
        return name, float(model) if colon else None, float(metres)
    except ValueError:
        raise argparse.ArgumentTypeError(f"régua NOME=METROS ou NOME=MODELO:METROS: {text}") from None


def _rulers(asset, extent: list, rulers: list) -> list[str]:
    scales = ruler_scales(extent, rulers)
    lines = [f"  régua {n}: escala {s:.5g}" for n, s in scales.items()]
    pairs = [(a, b) for i, a in enumerate(scales) for b in list(scales)[i + 1:]]
    for a, b, x, y in [(a, b, scales[a], scales[b]) for a, b in pairs] + \
            [(n, "o catálogo", s, asset.scale) for n, s in scales.items()]:
        off = max(x, y) / min(x, y) - 1
        if off > RULER_TOLERANCE:
            lines.append(f"  ! {a} e {b} divergem {off:.0%}: confira as medidas ou a proporção do modelo")
    if len(scales) == 1:
        lines.append("  ! uma régua só não mostra modelo fora de proporção: dê uma segunda")
    return lines


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scene3d.library", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    cr = sub.add_parser("credits")
    cr.add_argument("document", type=Path, help="documento de cena (clipforge.scene3d-document)")
    cr.add_argument("--edit", type=Path, default=None, help="edit.json (padrão: o timing.edit do documento)")
    cr.add_argument("--out", type=Path, default=None, help="grava o texto neste arquivo")
    cr.add_argument("--catalog", type=Path, default=None, help="library.json (padrão: o do repositório)")
    ins = sub.add_parser("inspect")
    ins.add_argument("asset", nargs="+", help="modelos ou materiais do catálogo")
    ins.add_argument("--out", type=Path, required=True, help="pasta das pranchas e do inspecao.json")
    ins.add_argument("--pixels", type=int, default=640, metavar="N", help="lado de cada vista, de 640 a 2048 (padrão 640)")
    sh = sub.add_parser("sheet")
    sh.add_argument("--out", type=Path, required=True, help="pasta das folhas e do catalogo.json")
    sh.add_argument("--asset", action="append", default=[], help="só este asset (repetível)")
    for s in (ins, sh):
        s.add_argument("--no-queue", action="store_true")
        s.add_argument("--root", type=Path, default=None, help="pasta local dos assets")
        s.add_argument("--catalog", type=Path, default=None, help="library.json (padrão: o do repositório)")
    for name in ("fetch", "estimate"):
        s = sub.add_parser(name)
        s.add_argument("--root", type=Path, default=None, help="pasta local dos assets")
        s.add_argument("--catalog", type=Path, default=None, help="library.json (padrão: o do repositório)")
        s.add_argument("--asset", action="append", default=[], help="só este asset (repetível)")
        if name == "fetch":
            s.add_argument("--download", action="store_true", help="baixa o que falta (download explícito)")
        else:
            s.add_argument("--ruler", action="append", type=_ruler, default=[], metavar="NOME=[MODELO:]METROS",
                           help="medida real conhecida, para conferir a escala (repetível; com um só --asset)")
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
    if a.cmd in ("inspect", "sheet"):
        if a.cmd == "inspect" and not 640 <= a.pixels <= 2048:
            print("--pixels: de 640 a 2048", file=sys.stderr)
            return 2
        return _inspect(a, lib, root)
    if a.cmd == "estimate":
        if a.ruler and (len(a.asset) != 1 or lib.assets[a.asset[0]].kind != "model"):
            print("--ruler pede um só --asset, de um modelo", file=sys.stderr)
            return 2
        for aid in a.asset or list(lib.assets):
            asset = lib.assets[aid]
            files = [(f.role, root / Path(*f.path.split("/"))) for f in asset.files]
            got = estimate(files, asset.nodes, asset.exclude)
            same = got == asset.budget
            line = f"{aid}: {json.dumps(got)}{'' if same else '  (difere do catálogo)'}"
            if asset.kind == "model":
                gltf = next(p for role, p in files if role == "gltf")
                extent = gltf_info(gltf, asset.nodes, asset.exclude)["extent"]
                size = [round(x, 3) for x in catalog_size(extent, asset.scale)]
                line += f"  tamanho {size} m com escala {asset.scale}" + ("" if list(asset.size) == size else "  (difere do catálogo)")
            print(line)
            if a.ruler:
                try:
                    print("\n".join(_rulers(asset, extent, a.ruler)))
                except ValueError as e:
                    print(e, file=sys.stderr)
                    return 2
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


def _inspect(a, lib, root) -> int:
    from scene3d.render.blender import BlenderError
    from scene3d.render.tools import ToolMissing
    from .inspection import InspectionError, inspect, scale_sheet
    ids = list(dict.fromkeys(a.asset))
    try:
        if a.cmd == "sheet":
            ids = ids or [x.id for kind in ("model", "material") for x in lib.assets.values() if x.kind == kind]
            return 1 if scale_sheet(lib, ids, a.out, root=root, use_queue=not a.no_queue)["errors"] else 0
        report = inspect(lib, ids, a.out, root=root, use_queue=not a.no_queue, pixels=a.pixels)
    except (InspectionError, BlenderError, ToolMissing) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    for r in report["assets"]:
        for p in r.get("pieces", []):
            print(f"  {r['asset']} nó {p['node']!r}: {p['size']} m, {p['triangles']} triângulos")
    return 1 if any("error" in r for r in report["assets"]) else 0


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

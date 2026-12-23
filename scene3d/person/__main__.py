"""python -m scene3d.person fit --document SCENE.json --take R1 [--slot leon] [--edit EDIT.json]
                                 [--matte PASTA] [--scale F] [--dry-run]

Encaixa a pessoa gravada na marca do chão: mede o recorte ao longo do take (mediana do topo, dos pés
e do centro) e grava no edit.json a escala e a posição da camada em que a altura dela bate com a do
cast[] (ou 1,75 m) e os pés caem na marca. O edit anterior fica em revisoes/ e o validador do anúncio confere
o resultado antes de gravar. A largura real da gravação vai para o cast[] do documento (recordedWidth), e o
aviso person.enlarged do N0 a usa; a sala e a aprovação dela não mudam por isso.

Com os pés fora do quadro da gravação não há altura para medir: diga a escala com --scale, e o topo da
cabeça vai para o lugar previsto.

python -m scene3d.person words --edit EDIT.json --out WORDS.json

Palavras sintéticas: espaça as palavras do texto de cada take pela duração dele e grava com synthetic: true.
Servem para ver uma sala com luz presa à palavra antes de a voz existir; a aprovação e a entrega (N7) as
recusam. O piloto é outro comando: python -m scene3d.person.pilot --help.

Saída: 0 ok; 2 entrada inválida ou sem medida (nada gravado).
"""
from __future__ import annotations

import argparse
import copy
import sys
from pathlib import Path

from scene3d.author import AuthorError, check_edit, checked, read_json, set_layer
from scene3d.author.revisions import diff, format_diff, write_revision
from scene3d.lint.geometry import recording_growth
from scene3d.validate.document import validate_file
from scene3d.validate.edit import EditError, load_edit, synthetic_words
from scene3d.validate.issues import ValidationFailed

from .fit import fit_take
from .recording import write_synthetic_words


def _with_width(document: dict, found: dict) -> dict:
    """A copy of the scene document with the recording's width on the person fitted. A card has no layer to
    enlarge, and the field is not accepted there."""
    out = copy.deepcopy(document)
    if found["mode"] == "layer":
        room = next(r for r in out["rooms"] if r["id"] == found["room"])
        next(p for p in room["cast"] if p["slot"] == found["slot"])["recordedWidth"] = found["recordedWidth"]
    return out


def _fit(a) -> None:
    ed = load_edit(a.edit.resolve()) if a.edit else None
    res = validate_file(a.document, edit=ed)
    if not res.valid:
        raise ValidationFailed("documento de cena", res.issues)
    scene = res.resolved
    if a.matte and not (a.matte / "matte.json").is_file():
        raise ValueError(f"--matte: {a.matte} não tem matte.json (é a pasta de um matte.py --out)")
    found = fit_take(scene, a.take, slot=a.slot, matte=a.matte, scale=a.scale)
    m, changes = found["measure"], found["changes"]
    print(f"{a.take}, {found['slot']}: topo {m.top:.0f}, pés {m.feet:.0f}{' (fora do quadro)' if m.feet_out else ''}, "
          f"centro {m.center:.0f} px na gravação ({m.frames} quadros)")
    path = Path(scene.edit.path)
    before = read_json(path)
    after = set_layer(before, a.take, changes, index=found["layer"])
    check_edit(after, path)
    lines = format_diff(diff(before, after))
    print("\n".join(lines) if lines else "a camada já está no lugar")
    # both files are checked before either is written
    doc_before = read_json(a.document)
    doc_after = _with_width(doc_before, found)
    if doc_after != doc_before:
        checked(doc_after, a.document)
        print("\n".join(format_diff(diff(doc_before, doc_after))))
    shown = changes["scale"] * found["grows"] * recording_growth(found["recordedWidth"])
    if shown > 1.0:
        print(f"nota: a gravação aparece ampliada {(shown - 1) * 100:.0f}%"
              + (", já com a aproximação da câmera" if found["grows"] > 1.0 else ""))
    changed = [(p, new) for p, old, new in ((path, before, after), (a.document, doc_before, doc_after)) if new != old]
    if a.dry_run or not changed:
        print("nada gravado")
        return
    for p, new in changed:
        kept = write_revision(p, new)
        print(f"gravado: {p}" + (f" (anterior em {kept})" if kept else ""))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scene3d.person", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="comando")
    f = sub.add_parser("fit", help="encaixa a pessoa gravada na marca do chão", description=__doc__,
                       formatter_class=argparse.RawDescriptionHelpFormatter)
    f.add_argument("--document", type=Path, required=True, metavar="SCENE.json", help="documento de cena")
    f.add_argument("--take", required=True, metavar="TAKE", help="id do take da pessoa")
    f.add_argument("--slot", metavar="LUGAR", help="qual pessoa, quando a sala tem mais de uma")
    f.add_argument("--edit", type=Path, metavar="EDIT.json", help="edit.json a ler e gravar (padrão: o timing.edit da cena)")
    f.add_argument("--matte", type=Path, metavar="PASTA",
                   help="mede neste recorte (pasta de um matte.py --out) em vez do que a camada aponta")
    f.add_argument("--scale", type=float, metavar="F", help="escala da camada, quando os pés não aparecem na gravação")
    f.add_argument("--dry-run", action="store_true", help="mostra o resultado e não grava")
    w = sub.add_parser("words", help="grava um words.json sintético, com as palavras espaçadas pelo texto",
                       description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    w.add_argument("--edit", type=Path, required=True, metavar="EDIT.json", help="edit.json do anúncio (só lido)")
    w.add_argument("--out", type=Path, required=True, metavar="WORDS.json", help="arquivo novo")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "words":
            if a.out.exists() and not synthetic_words(a.out):
                raise ValueError(f"{a.out} tem os tempos da fala ouvida; grave o sintético em outro arquivo")
            print(f"gravado: {write_synthetic_words(a.edit, a.out)}")
        else:
            _fit(a)
    except (AuthorError, EditError, ValidationFailed, ValueError, OSError, RuntimeError) as e:
        print(f"erro: {e}\nnada foi gravado", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

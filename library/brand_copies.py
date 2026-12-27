"""Each brand is written in four places: the kit of the vertical ad (`brand.json`), the animation engine, the carousel
(`motion_base.py`) and the pixel-art studio. They diverged once. Here the kit is the reference, every other place is
compared with it, and a value that differs passes only when it is in DECLARED, with the reason. A declared difference
that no longer exists fails too, so the list never grows old.

Changing a value in one place: change the others, or declare it here. Colours of approved pieces stay as published.

The tests are two, because only a Skill reads its own scripts: `library/tests/test_brands.py` (engine, studio, fonts) and
`skills/clipforge-motion-composer/tests/test_marcas.py` (carousel)."""
import json
import subprocess

from library.paths import ROOT

KITS = ROOT / "skills/clipforge-vertical-ad/brands"
PUBLISHED = "valor antigo do kit, mantido porque documentos e peças aprovadas podem citar o token; peça nova usa facet, accentHi e problemInk"
ROOMS = "a cor dominante da marca nas cenas, em docs/planos/identidade-animacao-lotus.md, e não o vermelho comum da família"

# {(place, brand, field): (value there, reason)}
DECLARED = {
    **{("engine", brand, token): (value, PUBLISHED) for brand in ("pixel", "lotus")
       for token, value in (("accentDeep", "#A2131D"), ("accentLight", "#F1A3AC"), ("problem", "#0078D7"))},
    ("studio", "lotus", "cor"): ("#C9303A", "vermelho próprio do estúdio, mais claro que o do manual; o motivo não está escrito em lugar nenhum"),
    ("studio", "atomx", "cor"): ("#494949", ROOMS),
    ("studio", "atomx", "bloco"): ("#F3F0E4", "branco da paleta do estúdio: o cinza #494949 da AtomX tem pouco contraste sobre a placa escura"),
    ("studio", "shiva-labs", "cor"): ("#DDDDDD", ROOMS),
    ("studio", "shiva-labs", "bloco"): ("#DDDDDD", ROOMS),
    ("studio", "lotus", "bloco"): ("#EB7B88", "a palavra da Lotus fica no Rosa Destaque do manual, com letra escura"),
}
# The holding has no kit of its own: the manual gives it Pixel's palette (animation/src/brand/lotus.ts).
KIT_OF = {"lotus": "pixel"}


def kit(brand: str) -> dict:
    return json.loads((KITS / KIT_OF.get(brand, brand) / "brand.json").read_text(encoding="utf-8"))


def engine_brands() -> dict:
    """The source of the engine's brands, not the manifest of the last build."""
    code = "const {brands} = await import('./src/brand/index.ts'); console.log(JSON.stringify(brands.map(({id, colors, fonts}) => ({id, colors, fonts}))))"
    out = subprocess.run(["node", "--input-type=module", "-e", code], cwd=ROOT / "animation", check=True, capture_output=True, encoding="utf-8",
                         stdin=subprocess.DEVNULL, timeout=60).stdout
    return {b["id"]: b for b in json.loads(out)}


def differences(place: str, brand: str, pairs: dict[str, tuple[str, str]]) -> dict:
    """{(place, brand, field): value} of the fields that differ from the reference."""
    return {(place, brand, field): value for field, (value, reference) in pairs.items() if value.upper() != reference.upper()}


def declared(place: str) -> dict:
    return {key: value for key, (value, _) in DECLARED.items() if key[0] == place}

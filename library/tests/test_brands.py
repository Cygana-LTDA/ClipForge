"""Each brand is written in four places: the kit of the vertical ad (`brand.json`), the animation engine, the carousel
(`motion_base.py`) and the pixel-art studio. They diverged once. Here the kit is the reference, every other place is
compared with it, and a value that differs passes only when it is in DECLARED, with the reason. A declared difference
that no longer exists fails too, so the list never grows old.

Changing a value in one place: change the others, or declare it here. Colours of approved pieces stay as published."""
import ast
import hashlib
import importlib.util
import json
import subprocess
import sys

import pytest

from library.paths import ROOT

KITS = ROOT / "skills/clipforge-vertical-ad/brands"
PUBLISHED = "valor antigo do kit, mantido porque documentos e peças aprovadas podem citar o token; peça nova usa facet, accentHi e problemInk"
ROOMS = "a cor dominante da marca nas cenas, em docs/identidade-animacao-lotus.md, e não o vermelho comum da família"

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


@pytest.fixture(scope="module")
def engine() -> dict:
    """The source of the engine's brands, not the manifest of the last build."""
    code = "const {brands} = await import('./src/brand/index.ts'); console.log(JSON.stringify(brands.map(({id, colors, fonts}) => ({id, colors, fonts}))))"
    out = subprocess.run(["node", "--input-type=module", "-e", code], cwd=ROOT / "animation", check=True, capture_output=True, encoding="utf-8",
                         stdin=subprocess.DEVNULL, timeout=60).stdout
    return {b["id"]: b for b in json.loads(out)}


@pytest.fixture(scope="module")
def carousel():
    spec = importlib.util.spec_from_file_location("motion_base_brands", ROOT / "skills/clipforge-motion-composer/scripts/motion_base.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module                     # its dataclasses look their own module up
    spec.loader.exec_module(module)
    return module


def studio() -> dict:
    """MARCA of estudio.py, read without importing the studio, which loads every drawing."""
    tree = ast.parse((ROOT / "pixelstudio/estudio.py").read_text(encoding="utf-8"))
    table = next(n.value for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "MARCA")
    found = {ast.literal_eval(k): {w.arg: ast.literal_eval(w.value) for w in v.keywords} for k, v in zip(table.keys, table.values)}
    return {"shiva-labs" if name == "shiva" else name: colours for name, colours in found.items()}


def differences(place: str, brand: str, pairs: dict[str, tuple[str, str]]) -> dict:
    """{(place, brand, field): value} of the fields that differ from the reference."""
    return {(place, brand, field): value for field, (value, reference) in pairs.items() if value.upper() != reference.upper()}


def declared(place: str) -> dict:
    return {key: value for key, (value, _) in DECLARED.items() if key[0] == place}


def test_the_engine_has_the_colours_and_the_font_of_each_kit(engine):
    found = {}
    assert set(engine) >= {"atomx", "cygana", "irisac", "lotus", "pixel", "shiva-labs"}      # a client's kit may exist only for the ad
    for brand, data in engine.items():
        reference = kit(brand)
        assert set(reference["colors"]) <= set(data["colors"]), brand
        found |= differences("engine", brand, {t: (data["colors"][t], v) for t, v in reference["colors"].items()})
        for font in (f for f in data["fonts"] if f["token"] in ("display", "body")):
            assert font["family"] == reference["font"]["family"], brand
            assert ROOT / font["file"] == KITS / KIT_OF.get(brand, brand) / reference["font"]["file"], brand
            assert font["sha256"] == hashlib.sha256((ROOT / font["file"]).read_bytes()).hexdigest(), brand
    assert found == declared("engine")


def test_the_carousel_has_the_colours_and_the_font_of_each_kit(carousel, engine):
    names = {"Shiva": "shiva-labs"}
    found, seen = {}, set()
    for folder, theme in carousel.TEMAS.items():
        brand = names.get(folder, folder.lower())
        seen.add(brand)
        colours, neutral = kit(brand)["colors"], engine[brand]["colors"]          # the kit does not write the greys: the engine does
        assert theme.fonte == kit(brand)["font"]["family"], brand
        found |= differences("carousel", brand, {
            "fundo": (theme.fundo, colours["bg"]), "destaque": (theme.destaque, colours["accentHi"]), "acao": (theme.acao, colours["accent"]),
            "brilho": (theme.brilho, colours["accent"]), "tinta": (theme.tinta, colours["problemInk"]), "branco": (theme.branco, neutral["fg"]),
            "texto": (theme.texto, neutral["lightGray"]), "cinza": (theme.cinza, neutral["muted"]), "grafite": (theme.grafite, neutral["graphite"])})
    assert seen == {"atomx", "cygana", "irisac", "pixel", "shiva-labs"}
    assert found == declared("carousel")


def test_the_pixel_studio_has_the_accent_of_each_kit():
    """The plate and the letter are the ink and the paper of the studio's own palette, the same in every channel."""
    found = {}
    for brand, colours in studio().items():
        accent = kit(brand)["colors"]["accent"]
        found |= differences("studio", brand, {"cor": (colours["cor"], accent), "bloco": (colours["bloco"], accent)})
    assert found == declared("studio")


def test_every_copy_of_a_brand_font_is_the_same_file():
    copies = [*KITS.glob("*/fonts/Exo2-VF.ttf"), ROOT / "frontend/src/assets/fonts/Exo2-VF.ttf"]
    assert len(copies) >= 2 and len({hashlib.sha256(p.read_bytes()).hexdigest() for p in copies}) == 1


def test_every_declared_difference_says_why():
    assert all(len(reason) > 30 for _, reason in DECLARED.values())

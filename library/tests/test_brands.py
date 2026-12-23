"""The engine, the pixel-art studio and the font copies against the brand kits (`library/brand_copies.py`)."""
import ast
import hashlib

from library.brand_copies import DECLARED, KIT_OF, KITS, declared, differences, engine_brands, kit
from library.paths import ROOT


def studio() -> dict:
    """MARCA of estudio.py, read without importing the studio, which loads every drawing."""
    tree = ast.parse((ROOT / "pixelstudio/estudio.py").read_text(encoding="utf-8"))
    table = next(n.value for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "MARCA")
    found = {ast.literal_eval(k): {w.arg: ast.literal_eval(w.value) for w in v.keywords} for k, v in zip(table.keys, table.values)}
    return {"shiva-labs" if name == "shiva" else name: colours for name, colours in found.items()}


def test_the_engine_has_the_colours_and_the_font_of_each_kit():
    engine, found = engine_brands(), {}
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

"""Os temas do carrossel contra os kits de marca. A regra e as diferenças aceitas estão em `library/brand_copies.py`."""
import sys
from pathlib import Path

import motion_base

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from library.brand_copies import declared, differences, engine_brands, kit  # noqa: E402


def test_cada_tema_tem_as_cores_e_a_fonte_do_kit_da_marca():
    names, engine = {"Shiva": "shiva-labs"}, engine_brands()
    found, seen = {}, set()
    for folder, theme in motion_base.TEMAS.items():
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

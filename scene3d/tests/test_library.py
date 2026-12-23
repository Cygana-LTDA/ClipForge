"""The repository catalog (scene3d/library/library.json) and its validation."""
import copy
import json

import pytest

from scene3d.library.catalog import (ACCEPTED_LICENSES, LIBRARY_PATH, LibraryError, default_assets_root,
                                     load_library, parse_library)
from scene3d.library.fetch import fetch
from scene3d.library.gltfinfo import catalog_size, gltf_info
from scene3d.library.imagesize import estimate

# The F0 catalog (16/12/2026): the assets of the test room and the first pilots.
AUTHORS = {
    "metal_office_desk": ("Ulan Cabanilla",),
    "mounted_fluorescent_lights": ("Ulan Cabanilla",),
    "steel_frame_shelves_01": ("James Ray Cock",),
    "power_box_01": ("Rico Cilliers", "Yann Kervran"),
    "concrete_floor_worn_001": ("Dimitrios Savva", "Rico Cilliers"),
    "painted_plaster_wall": ("Amal Kumar",),
    "storeroom": ("Greg Zaal",),
}
F0 = set(AUTHORS)
# The 68 CC0 assets the user chose on 18/12/2026 (64 from Poly Haven, 4 from ambientCG).
AMBIENTCG = {"carpet016", "metal027", "officeceiling001", "paintedplaster017"}
# Models with a printed third-party brand (the validator refuses it legible) and with other text.
BRANDS = {"cashregister_01", "vintage_microwave", "fire_alarm", "electric_stove", "plastic_container",
          "wall_clock", "korean_fire_extinguisher_01", "vintage_microwave_65", "wooden_crate_02"}
OTHER_TEXT = {"hanging_picture_frame_02", "power_box_01", "cardboard_box_01", "stationery_supplies", "wetfloorsign_01", "serivce_counter"}
# The 12 counters the user chose on 19/12/2026: 11 CC BY 4.0 from Sketchfab (put in place by hand,
# docs/pendencias.md item 16) and one CC0 from Poly Haven. Author's Sketchfab user in parentheses.
COUNTERS_CC_BY = {
    "reception_desk_01": "Koho Woo", "modern_reception_desk_marble_wood_metal_tri": "CG Lads",
    "small_modern_reception_counter": "DZigner", "renal_reception_counter_001": "ebenvanrensburg",
    "serivce_counter": "Abideen", "counter_desk_with_cabinets_low_poly": "Boycher", "bar_counter_mrbreads": "Adam",
    "pub_counter": "chris_models", "island_counter": "SillyPyxL", "cabinet_base_four_drawers": "Oliver Apin",
    "cash_counter_checkout": "Umar",
}
COUNTERS = set(COUNTERS_CC_BY) | {"painted_wooden_cabinet"}


def test_accepted_licenses_follow_the_user():
    # decisions of the user: CC0 (16/12/2026) and CC BY with the credit in the post (19/12/2026);
    # CC BY-SA is still open, NC and ND never
    assert ACCEPTED_LICENSES == frozenset({"CC0-1.0", "CC-BY-4.0", "CC-BY-3.0"})
    assert not {"CC-BY-SA-4.0", "CC-BY-NC-4.0", "CC-BY-ND-4.0"} & ACCEPTED_LICENSES


def test_repository_catalog():
    lib = load_library()
    assert F0 | COUNTERS <= set(lib.assets) and len(lib.assets) == len(F0) + 69 + len(COUNTERS)
    for aid, asset in lib.assets.items():
        if aid in COUNTERS_CC_BY:
            # CC BY 4.0 with the credit; the GLB comes by hand from the model page (never fetched)
            assert asset.license_id == "CC-BY-4.0" and asset.license_accepted and asset.needs_credit
            assert asset.credit_author == COUNTERS_CC_BY[aid] == asset.authors[0]
            assert asset.credit_author_page.startswith("https://sketchfab.com/")
            assert asset.source_page.startswith("https://sketchfab.com/3d-models/")
            assert len(asset.files) == 1 and asset.files[0].manual and asset.files[0].url == asset.source_page
            assert asset.files[0].path.startswith(f"sketchfab/{aid}/") and asset.files[0].path.endswith(".glb")
            # the counter's top (tampo) between 0.9 and 1.1 m after the scale (the user's brief)
            assert asset.kind == "model" and 0.9 <= round(asset.size[2], 2) <= 1.1 or aid == "cash_counter_checkout"
            continue
        if aid in AUTHORS:
            assert asset.authors == AUTHORS[aid]
            assert all(f.path.startswith(f"polyhaven/{aid}/2k/") for f in asset.files)
        assert asset.license_id == "CC0-1.0" and asset.license_accepted
        assert not any(f.manual for f in asset.files)
        if aid in AMBIENTCG:
            assert asset.license_url == "https://docs.ambientcg.com/license/"
            assert asset.authors == ("Lennart Demes",)
            # built from its maps: no .blend, the zip recorded on every file
            assert asset.kind == "material" and "color" in asset.maps and "normal" in asset.maps
            assert all(f.role == "texture" and f.archive is not None and f.url.startswith("https://ambientcg.com/get?file=")
                       for f in asset.files)
        else:
            assert asset.license_url == "https://polyhaven.com/license"
            assert all(f.path.lower().startswith(f"polyhaven/{asset.rescales or aid}/") for f in asset.files)
            assert all(f.archive is None and f.map is None for f in asset.files)
        assert asset.texture_2k > 0
    kinds = {a.id: a.kind for a in lib.assets.values()}
    assert kinds["storeroom"] == "hdri"
    assert kinds["concrete_floor_worn_001"] == kinds["painted_plaster_wall"] == "material"
    # the glTF buffers come from gltf/8k, where the Poly Haven API points even for 2k
    for aid in ("metal_office_desk", "steel_frame_shelves_01", "power_box_01", "mounted_fluorescent_lights"):
        geo = [f for f in lib.assets[aid].files if f.role == "geometry"]
        assert len(geo) == 1 and "/Models/gltf/8k/" in geo[0].url
    assert {a for a in lib.assets if lib.get(a).has_text and lib.get(a).text_brand} == BRANDS
    assert {a for a in lib.assets if lib.get(a).has_text and not lib.get(a).text_brand} == OTHER_TEXT
    # every catalog text says where it points: without it the rotation of the prop would be ignored
    assert not [a for a in BRANDS | OTHER_TEXT if not lib.get(a).text_facing]
    # the graffiti variant of the door is third-party text: only the plain door enters
    assert lib.get("rollershutter_door").nodes == ("rollershutter_door",)


def _raw():
    return json.loads(LIBRARY_PATH.read_text(encoding="utf-8"))


@pytest.mark.parametrize("mutate, code, path", [
    (lambda d: d["assets"][0].update(color="red"), "field.unknown", "/assets/0/color"),
    (lambda d: d["assets"][0]["files"][0].update(url="http://dl.polyhaven.org/x"), "value.invalid", "/assets/0/files/0/url"),
    (lambda d: d["assets"][0]["files"][0].update(url="https://example.com/x"), "value.invalid", "/assets/0/files/0/url"),
    (lambda d: d["assets"][0]["files"][0].update(sha256="ABC"), "value.invalid", "/assets/0/files/0/sha256"),
    (lambda d: d["assets"][0]["files"][0].update(path="../x.gltf"), "value.invalid", "/assets/0/files/0/path"),
    (lambda d: d["assets"][1].update(id=d["assets"][0]["id"]), "id.duplicate", "/assets/1/id"),
    (lambda d: d["assets"][0].pop("license"), "field.required", "/assets/0/license"),
    (lambda d: d.update(version=2), "version.unsupported", "/version"),
    # a model ten times too large (the raw steel_frame_shelves_01) is refused, not rendered
    (lambda d: d["assets"][1].update(size=[10.97, 5.02, 21.4]), "asset.size_implausible", "/assets/1/size"),
    (lambda d: d["assets"][1].pop("scale"), "field.required", "/assets/1/scale"),
    (lambda d: d["assets"][4].update(scale=1.0), "field.unknown", "/assets/4/scale"),
    (lambda d: d["assets"][4].pop("tile"), "field.required", "/assets/4/tile"),
    (lambda d: d["assets"][0].update(slots={"count": 0, "first": [0, 0, 0], "step": [0, 0.04, 0]}),
     "value.invalid", "/assets/0/slots/count"),
    (lambda d: d["assets"][0]["budget"].update(triangles=-1), "value.invalid", "/assets/0/budget/triangles"),
    # visible text and parts are model fields; text needs brand, glyph and note
    (lambda d: _asset(d, "cashregister_01")["text"].update(glyph=0.0), "value.invalid", "/text/glyph"),
    (lambda d: _asset(d, "cashregister_01")["text"].pop("brand"), "field.required", "/text/brand"),
    # facing: known axes, and its largest glyph is the text's glyph
    (lambda d: _asset(d, "wall_clock")["text"].update(facing={"z": 0.015}), "value.invalid", "/text/facing/z"),
    (lambda d: _asset(d, "wall_clock")["text"].update(facing={"+z": 0}), "value.invalid", "/text/facing/+z"),
    (lambda d: _asset(d, "wall_clock")["text"].update(facing={}), "type.invalid", "/text/facing"),
    (lambda d: _asset(d, "wall_clock")["text"].update(facing={"+z": 0.01}), "text.facing_mismatch", "/text/facing"),
    (lambda d: _asset(d, "carpet016").update(text={"brand": True, "glyph": 0.02, "note": "x"}), "field.unknown", "/text"),
    (lambda d: _asset(d, "rollershutter_door").update(nodes=[]), "value.invalid", "/nodes"),
    # a material is its .blend or its maps, never both; maps need color and do not repeat
    (lambda d: _asset(d, "carpet016")["files"][1].update(map="color"), "id.duplicate", "/files/1/map"),
    (lambda d: _asset(d, "carpet016")["files"][0].update(map="roughness") or
     _asset(d, "carpet016")["files"][2].update(map="normal"), "field.required", "/files"),
    (lambda d: _asset(d, "carpet016")["files"][0].pop("map"), "field.required", "/files/0/map"),
    (lambda d: d["assets"][4]["files"][1].update(map="color"), "value.invalid", "/assets/4/files"),
    (lambda d: d["assets"][0]["files"][2].update(map="color"), "value.invalid", "/assets/0/files"),
    (lambda d: _asset(d, "carpet016")["files"][0].update(map="height"), "value.invalid", "/files/0/map"),
    # an archive member is a bare file name: the extraction never writes outside the folder
    (lambda d: _asset(d, "carpet016")["files"][0]["archive"].update(member="../x.jpg"), "value.invalid",
     "/files/0/archive/member"),
    (lambda d: _asset(d, "carpet016")["files"][0]["archive"].update(member="a/../../x.jpg"), "value.invalid",
     "/files/0/archive/member"),
    (lambda d: _asset(d, "carpet016")["files"][0]["archive"].update(member="C:x.jpg"), "value.invalid",
     "/files/0/archive/member"),
    # a manual file points at a model page of MANUAL_HOSTS; a download host is not one, nor the other way round
    (lambda d: _asset(d, "reception_desk_01")["files"][0].update(url="https://dl.polyhaven.org/x.glb"),
     "value.invalid", "/files/0/url"),
    (lambda d: _asset(d, "reception_desk_01")["files"][0].pop("manual"), "value.invalid", "/files/0/url"),
    (lambda d: _asset(d, "reception_desk_01")["files"][0].update(manual=False), "value.invalid", "/files/0/manual"),
    (lambda d: d["assets"][0]["files"][0].update(manual=True), "value.invalid", "/assets/0/files/0/url"),
    # exclude: a model field, non-empty names without repetition
    (lambda d: _asset(d, "pub_counter").update(exclude=[]), "value.invalid", "/exclude"),
    (lambda d: _asset(d, "pub_counter").update(exclude=["a", "a"]), "value.invalid", "/exclude"),
    (lambda d: _asset(d, "carpet016").update(exclude=["a"]), "field.unknown", "/exclude"),
    # a counter may be 6 m wide (the widest room is 8 m), never taller than the tallest room
    (lambda d: _asset(d, "serivce_counter").update(size=[8.5, 0.775, 1.099]), "asset.size_implausible", "/size"),
    (lambda d: _asset(d, "serivce_counter").update(size=[6.0, 0.775, 3.7]), "asset.size_implausible", "/size"),
    (lambda d: _asset(d, "carpet016")["files"][0]["archive"].pop("sha256"), "field.required",
     "/files/0/archive/sha256"),
])
def test_catalog_errors(mutate, code, path):
    d = copy.deepcopy(_raw())
    mutate(d)
    with pytest.raises(LibraryError) as e:
        parse_library(d)
    got = {(i.code, i.path) for i in e.value.issues}
    # paths starting at the asset ("/text/glyph") are relative to the asset _asset() picked
    assert (code, path) in got or any(c == code and p.endswith(path) for c, p in got), got


def _cc_by(d, **attribution):
    """The first asset turned into a CC BY 4.0 one with a valid credit, then overridden."""
    a = d["assets"][0]
    a["license"] = {"id": "CC-BY-4.0", "url": "https://creativecommons.org/licenses/by/4.0/"}
    a["attribution"] = {"title": "Office Chair", "author": "Autor", **attribution}
    return a


def test_cc_by_asset_carries_its_credit():
    d = copy.deepcopy(_raw())
    _cc_by(d, authorPage="https://sketchfab.com/autor", notice="© 2024 Autor")
    a = parse_library(d).get(d["assets"][0]["id"])
    assert a.license_accepted and a.needs_credit
    assert (a.credit_title, a.credit_author, a.credit_author_page, a.credit_notice) == \
        ("Office Chair", "Autor", "https://sketchfab.com/autor", "© 2024 Autor")
    assert a.source_page == d["assets"][0]["source"]["page"]
    cc0 = parse_library(_raw()).get(d["assets"][1]["id"])
    assert not cc0.needs_credit and cc0.credit_title is None


@pytest.mark.parametrize("mutate, code, path", [
    # CC BY without the credit, with an empty one, or pointing at another deed
    (lambda d: _cc_by(d).pop("attribution"), "field.required", "/assets/0/attribution"),
    (lambda d: _cc_by(d)["attribution"].pop("author"), "field.required", "/assets/0/attribution/author"),
    (lambda d: _cc_by(d, title=" "), "type.invalid", "/assets/0/attribution/title"),
    (lambda d: _cc_by(d, authorPage="http://x"), "value.invalid", "/assets/0/attribution/authorPage"),
    (lambda d: _cc_by(d, extra="x"), "field.unknown", "/assets/0/attribution/extra"),
    (lambda d: _cc_by(d)["license"].update(url="https://creativecommons.org/licenses/by-sa/4.0/"),
     "value.invalid", "/assets/0/license/url"),
    # a credit on a licence that asks for none (CC0) or that is not accepted (CC BY-SA) is refused
    (lambda d: d["assets"][0].update(attribution={"title": "x", "author": "y"}), "field.unknown",
     "/assets/0/attribution"),
    (lambda d: _cc_by(d)["license"].update(id="CC-BY-SA-4.0"), "field.unknown", "/assets/0/attribution"),
])
def test_cc_by_credit_errors(mutate, code, path):
    d = copy.deepcopy(_raw())
    mutate(d)
    with pytest.raises(LibraryError) as e:
        parse_library(d)
    assert (code, path) in {(i.code, i.path) for i in e.value.issues}


def _asset(d, aid):
    return next(a for a in d["assets"] if a["id"] == aid)


def test_gltf_nodes_subset(tmp_path):
    """`nodes` keeps some root nodes: size and triangles are theirs; a missing name is an error."""
    from scene3d.library.gltfinfo import GltfError
    g = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0, 1]}],
         "nodes": [{"name": "lisa", "mesh": 0}, {"name": "grafite", "mesh": 0, "translation": [2.0, 0, 0]}],
         "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
         "accessors": [{"count": 3, "min": [0, 0, 0], "max": [1, 2, 0.3]}, {"count": 6}]}
    path = tmp_path / "porta.gltf"
    path.write_text(json.dumps(g), encoding="utf-8")
    whole = gltf_info(path)
    assert whole["triangles"] == 4 and round(whole["extent"][0], 6) == 3.0
    part = gltf_info(path, ["lisa"])
    assert part["triangles"] == 2 and [round(x, 6) for x in part["extent"]] == [1.0, 2.0, 0.3]
    with pytest.raises(GltfError):
        gltf_info(path, ["outra"])


def _glb(g: dict, binary: bytes) -> bytes:
    import struct
    js = json.dumps(g).encode()
    js += b" " * (-len(js) % 4)
    binary += b"\0" * (-len(binary) % 4)
    body = struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(binary), 0x004E4942) + binary
    return struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body


# a 3 x 2 PNG header is all imagesize reads
_PNG = b"\x89PNG\r\n\x1a\n" + b"\0\0\0\rIHDR" + (1024).to_bytes(4, "big") + (512).to_bytes(4, "big") + b"\x08\x06\0\0\0" + b"\0" * 16


def test_glb_triangles_size_and_embedded_textures(tmp_path):
    """Sketchfab GLB: the JSON chunk gives triangles and size like a .gltf; the images inside the
    binary chunk count in the budget; LINES (SketchUp edges) count in the box only; `exclude`
    drops a node and its children."""
    from scene3d.library.gltfinfo import GltfError
    g = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
         "nodes": [{"name": "Sketchfab_model", "children": [1, 2, 3], "scale": [0.01, 0.01, 0.01]},
                   {"name": "balcao", "mesh": 0}, {"name": "banqueta", "mesh": 0, "translation": [0, 0, 300]},
                   {"name": "arestas", "mesh": 1}],
         "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]},
                    {"primitives": [{"attributes": {"POSITION": 2}, "mode": 1}]}],
         "accessors": [{"count": 3, "min": [0, 0, 0], "max": [200, 110, 60]}, {"count": 12},
                       {"count": 2, "min": [-10, 0, 0], "max": [200, 110, 60]}],
         "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(_PNG)}],
         "buffers": [{"byteLength": len(_PNG)}],
         "images": [{"mimeType": "image/png", "bufferView": 0}]}
    path = tmp_path / "balcao.glb"
    path.write_bytes(_glb(g, _PNG))
    whole = gltf_info(path)
    assert whole["triangles"] == 8
    assert [round(x, 6) for x in whole["extent"]] == [2.1, 1.1, 3.6]
    kept = gltf_info(path, exclude=["banqueta"])
    assert kept["triangles"] == 4 and [round(x, 6) for x in kept["extent"]] == [2.1, 1.1, 0.6]
    assert estimate([("gltf", path)], exclude=["banqueta"]) == {"texture2k": 0.125, "triangles": 4}
    with pytest.raises(GltfError):
        gltf_info(path, exclude=["outro"])
    path.write_bytes(_glb(g, _PNG)[:-8])             # truncated: an error, never a wrong slice
    with pytest.raises(GltfError):
        gltf_info(path)


def test_assets_root_env(monkeypatch, tmp_path):
    monkeypatch.setenv("CLIPFORGE_SCENE3D_ASSETS", str(tmp_path))
    assert default_assets_root() == tmp_path


def _local_root():
    root = default_assets_root()
    lib = load_library()
    first = next(iter(lib.assets.values())).files[0]
    if not (root / first.path).is_file():
        pytest.skip(f"assets locais ausentes em {root}")
    return root, lib


def test_local_files_match_catalog():
    """On a machine with the assets (the desktop), every file is present with the catalog's hash.
    Only reads: no download."""
    root, lib = _local_root()
    res = fetch(lib, root)
    assert [s for s in res if s.status != "ok"] == []


def test_budget_matches_local_headers():
    root, lib = _local_root()
    for a in lib.assets.values():
        got = estimate([(f.role, root / f.path) for f in a.files], a.nodes, a.exclude)
        assert got == a.budget, a.id


def test_sizes_match_local_gltf():
    """The catalog size of every model is the glTF's authored extent times the catalog scale (the
    builder checks the same after the import); F0's test room adds up to 38 2k equivalents."""
    root, lib = _local_root()
    for a in lib.assets.values():
        if a.kind != "model":
            continue
        gltf = next(f for f in a.files if f.role == "gltf")
        size = catalog_size(gltf_info(root / gltf.path, a.nodes, a.exclude)["extent"], a.scale)
        assert [round(x, 3) for x in size] == list(a.size), a.id
    assert lib.get("steel_frame_shelves_01").scale == 0.1
    assert sum(a.texture_2k for aid, a in lib.assets.items() if aid in F0) == 38.0


def test_take_hash_reads_the_catalog_fields_that_draw():
    """The take hash carries what the entry decides of every asset (builder 0.4.0): a corrected scale
    or tile re-renders the rooms that show it."""
    from scene3d.validate.resolve import _asset_draw
    lib = load_library()
    desk = lib.get("metal_office_desk")
    assert _asset_draw(desk) == {"scale": desk.scale, "size": list(desk.size)}
    assert _asset_draw(lib.get("concrete_floor_worn_001")) == {"tile": 2.0}
    assert _asset_draw(lib.get("rollershutter_door"))["nodes"] == ["rollershutter_door"]
    assert _asset_draw(lib.get("pub_counter"))["exclude"] == list(lib.get("pub_counter").exclude)
    assert _asset_draw(lib.get("cashregister_01"))["text"] == {"brand": True, "glyph": lib.get("cashregister_01").text_glyph}
    carpet = _asset_draw(lib.get("carpet016"))
    assert set(carpet["maps"]) == {"color", "normal", "roughness"} and carpet["tile"] == 1.7


def test_every_catalog_field_is_hashed_or_listed_as_not_drawn():
    """A new field of the catalog must enter the take hash or be declared as one that draws nothing:
    otherwise a change of it would leave stale frames in the cache."""
    import dataclasses

    from scene3d.library.catalog import Asset, AssetFile
    from scene3d.validate.resolve import ASSET_FIELDS_NOT_DRAWN, _asset_draw
    fields = {f.name for f in dataclasses.fields(Asset)}
    assert ASSET_FIELDS_NOT_DRAWN <= fields
    base = dict(id="x", kind="model", title="t", license_id="CC0-1.0", license_url="u", authors=("a",),
                files=(AssetFile("a.jpg", "texture", "u", 1, "0" * 64, "color"),), texture_2k=1.0, triangles=1,
                scale=1.0, size=(1.0, 1.0, 1.0), tile=1.0, slots=1, slot_first=(0.0, 0.0, 0.0),
                slot_step=(0.0, 1.0, 0.0), nodes=("a",), exclude=("b",), text_brand=False, text_glyph=0.1)
    other = dict(scale=2.0, size=(1.0, 2.0, 1.0), tile=2.0, slots=2, slot_first=(1.0, 0.0, 0.0),
                 slot_step=(0.0, 2.0, 0.0), nodes=("c",), exclude=("d",), text_brand=True, text_glyph=0.2)
    assert set(other) == fields - ASSET_FIELDS_NOT_DRAWN, "campo novo do catálogo: hash do take ou lista de exceções"
    draw = _asset_draw(Asset(**base))
    for k, v in other.items():
        assert _asset_draw(Asset(**{**base, k: v})) != draw, k


def _pieces():
    """The catalog with the steel shelf's file split into two entries by node."""
    d = _raw()
    a = _asset(d, "steel_frame_shelves_01")
    a["nodes"] = ["estante"]
    b = copy.deepcopy(a)
    b.update(id="steel_frame_shelves_01_b", nodes=["caixa"])
    d["assets"].append(b)
    return d, a, b


def test_pieces_of_one_gltf_share_the_file(tmp_path):
    d, a, b = _pieces()
    lib = parse_library(d)
    assert lib.get(a["id"]).sha256s == lib.get(b["id"]).sha256s and lib.get(b["id"]).nodes == ("caixa",)
    # fetch checks (and would download) the shared file under both ids, always at the same place
    res = fetch(lib, tmp_path, only={a["id"], b["id"]})
    assert len({s.path for s in res}) == len(a["files"]) and len(res) == 2 * len(a["files"])


@pytest.mark.parametrize("mutate, code", [
    (lambda a, b: b.pop("nodes"), "id.duplicate"),                          # the whole model and one of its pieces
    (lambda a, b: b.update(nodes=["caixa", "estante"]), "asset.node_repeated"),
    (lambda a, b: b["files"][0].update(sha256="0" * 64), "asset.shared_file_mismatch"),
    (lambda a, b: b["files"][0].update(bytes=1), "asset.shared_file_mismatch"),
    (lambda a, b: b.update(license={"id": "CC0-1.0", "url": "https://example.com/"}), "asset.shared_file_mismatch"),
    (lambda a, b: b["files"].append(copy.deepcopy(b["files"][0])), "id.duplicate"),    # twice in one entry
])
def test_shared_file_errors(mutate, code):
    d, a, b = _pieces()
    mutate(a, b)
    with pytest.raises(LibraryError) as e:
        parse_library(d)
    assert code in {i.code for i in e.value.issues}, [i.line() for i in e.value.issues]


def test_a_corrected_size_is_another_entry_of_the_same_files():
    lib = load_library()
    old, new = lib.get("vintage_microwave"), lib.get("vintage_microwave_65")
    assert new.rescales == old.id and old.rescales is None
    assert old.scale == 1.0 and old.sha256s == new.sha256s, "a entrada antiga não muda: salas prontas a usam"
    assert all(abs(n - o * new.scale) < 0.002 for o, n in zip(old.size, new.size))
    assert abs(new.text_glyph - old.text_glyph * new.scale) < 0.001
    for change in ({"rescales": "nenhum"}, {"rescales": "vintage_microwave_65"}, {"scale": 1.0}):
        d = _raw()
        _asset(d, "vintage_microwave_65").update(change)
        with pytest.raises(LibraryError) as e:
            parse_library(d)
        assert "/rescales" in " ".join(i.path for i in e.value.issues)
    d = _raw()
    del _asset(d, "vintage_microwave_65")["rescales"]
    with pytest.raises(LibraryError) as e:
        parse_library(d)
    assert {i.code for i in e.value.issues} == {"id.duplicate"}


def test_license_message_is_the_one_everywhere():
    from scene3d.library.catalog import license_message
    text = license_message("x", "CC-BY-SA-4.0")
    assert "CC-BY-SA-4.0" in text and "CC0" in text and "CC BY" in text


def test_imported_objects_are_checked_against_the_gltf():
    from types import SimpleNamespace

    from scene3d.builder.assets import AssetError, check_imported
    asset = SimpleNamespace(id="x", nodes=("a",), exclude=("Cylinder.001",))
    names = ["a", "Cylinder", "Cylinder.001"]
    check_imported(asset, list(names), names)
    for imported, gltf, text in (
            (["a", "Cylinder"], names, "3 nós e o Blender criou 2"),
            (["a.001", "Cylinder", "Cylinder.001"], names, "único nó 'a'"),       # the name was taken
            # the second Cylinder may take the name of the real Cylinder.001
            (["a", "Cylinder", "Cylinder.001", "Cylinder.002"], ["a", "Cylinder", "Cylinder", "Cylinder.001"], "se confunde")):
        with pytest.raises(AssetError, match=text):
            check_imported(asset, imported, gltf)


def test_scene_nodes_and_rulers(tmp_path):
    from scene3d.library.gltfinfo import GltfError, root_nodes, ruler_scales, scene_nodes
    g = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
         "nodes": [{"name": "raiz", "children": [1]}, {"name": "filho"}, {"name": "solto"}]}
    p = tmp_path / "a.gltf"
    p.write_text(json.dumps(g), encoding="utf-8")
    assert sorted(scene_nodes(p)) == ["filho", "raiz"] and root_nodes(p) == ["raiz"]
    p.write_text(json.dumps({**g, "skins": [{"joints": [1]}]}), encoding="utf-8")
    with pytest.raises(GltfError):
        scene_nodes(p)
    # x, y, z of the glTF: width, height, depth
    assert ruler_scales([200.0, 110.0, 60.0], [("altura", None, 1.1), ("profundidade", None, 0.6), ("porta", 80.0, 0.8)]) == \
        pytest.approx({"altura": 0.01, "profundidade": 0.01, "porta": 0.01})
    for bad in (("porta", None, 2.0), ("altura", None, 0.0)):
        with pytest.raises(ValueError):
            ruler_scales([1.0, 1.0, 1.0], [bad])


def test_estimate_warns_when_the_rulers_diverge(capsys):
    from scene3d.library.__main__ import main
    _local_root()
    args = ["estimate", "--asset", "painted_wooden_cabinet", "--ruler", "altura=1.06"]
    assert main([*args, "--ruler", "profundidade=0.55"]) == 0
    assert "!" not in capsys.readouterr().out
    assert main([*args, "--ruler", "profundidade=0.80"]) == 0
    assert "altura e profundidade divergem" in capsys.readouterr().out
    assert main(args) == 0 and "uma régua só" in capsys.readouterr().out
    assert main(["estimate", "--asset", "carpet016", "--ruler", "altura=1"]) == 2


def test_inspection_groups_surfaces():
    from scene3d.library.inspection import surfaces
    # a bevelled top (two bins 5 mm apart), a shelf, and a bolt too small to name
    got = surfaces({"180": 0.3, "181": 0.5, "60": 0.4, "100": 0.001}, 0.005, 1.0)
    assert [(s["height"], s["share"]) for s in got] == [(0.3, 0.4), (0.903, 0.8)]


class _FakeInspector:
    """A stand-in for the Blender session of inspect_main.py: flat images of the views the job asks."""
    answer = None

    def run(self, job, threads, timeout, log_path, on_event=None, script=None):
        from scene3d.library.inspection import SAMPLE_LABELS

        from .fake_builder import png
        self.job = json.loads(job.read_text(encoding="utf-8"))
        assert script == "inspect_main.py"
        log_path.write_text("", encoding="utf-8")
        out = job.parent
        assets = []
        for a in self.job["assets"]:
            for v in a["views"] or SAMPLE_LABELS:
                png(out / f"{a['id']}-{v}.png", 64, 64, (90, 120, 90))
            assets.append({"id": a["id"], "bin": 0.005, "horizontal": {"212": 0.5}})
        (out / "result.json").write_text(json.dumps(self.answer or {"ok": True, "assets": assets}), encoding="utf-8")
        return 0


def test_inspect_command(tmp_path, monkeypatch):
    """The inspection with a stand-in for Blender: the job names hashed files, the output is checked,
    the partial folder goes away and each model or material gets its board."""
    import shutil
    if shutil.which("ffmpeg") is None:
        pytest.skip("FFmpeg no PATH")
    from scene3d.library.inspection import InspectionError, inspect
    root, lib = _local_root()
    fake = _FakeInspector()
    out = tmp_path / "out"
    report = inspect(lib, ["painted_wooden_cabinet"], out, root=root, use_queue=False, blender=fake, log=lambda m: None)
    assert (out / "inspecao-painted_wooden_cabinet.png").is_file() and (out / "inspecao.json").is_file()
    assert not (out / ".partial").exists()
    entry = report["assets"][0]
    assert entry["surfaces"][0]["height"] == 1.06 and len(entry["pieces"]) == 5
    assert fake.job["assets"][0]["views"] == ["frente", "fundo", "lado", "cima"]
    assert all(len(f["sha256"]) == 64 for f in fake.job["assets"][0]["files"])
    entry = inspect(lib, ["carpet016"], out, root=root, use_queue=False, blender=fake, log=lambda m: None)["assets"][0]
    assert entry["tile"] == lib.get("carpet016").tile and (out / "inspecao-carpet016.png").is_file()
    assert not (out / "carpet016-perto.png").exists()
    inspect(lib, ["carpet016"], out, root=root, use_queue=False, blender=fake, log=lambda m: None, pixels=1600)
    assert fake.job["pixels"] == 1600 and (out / "carpet016-perto.png").is_file()
    fake.answer = {"ok": True, "assets": []}
    with pytest.raises(InspectionError):
        inspect(lib, ["painted_wooden_cabinet"], out, root=root, use_queue=False, blender=fake, log=lambda m: None)
    hdri = next(a.id for a in lib.assets.values() if a.kind == "hdri")
    with pytest.raises(InspectionError, match="não é um modelo nem um material"):
        inspect(lib, [hdri], out, root=root, use_queue=False, blender=fake, log=lambda m: None)


def test_every_model_stands_at_its_size_next_to_the_person():
    """The sheet's picture: the person and the model share one scale and one floor."""
    import numpy as np

    from scene3d.boards import draw
    from scene3d.library import inspection
    grey, green = (158, 163, 168), (20, 160, 30)
    for size, view in (((0.8, 0.5, 1.75), "frente"), ((0.5, 3.0, 0.9), "lado"), ((0.12, 0.12, 0.1), "frente")):
        n, across = 400, size[1] if view == "lado" else size[0]
        px = n / inspection.view_span(size, view)
        img = np.full((n, n, 3), grey, np.uint8)
        y0, x0 = int(n / 2 - size[2] * px / 2), int(n / 2 - across * px / 2)
        img[y0:n - y0, x0:n - x0] = green
        tile, note = inspection._next_to_person(img, size, view)
        assert tile.shape == (draw.TILE_H, draw.TILE_W, 3)
        floor = draw.TILE_H - 24
        low = (tile[floor - 12:floor] == green).all(axis=2)              # the model on the floor, not the enlarged copy
        rows = (tile[:, np.nonzero(low.any(axis=0))[0]] == green).all(axis=2).any(axis=1)
        hair = np.nonzero((tile[:, :, 0] < 60) & (tile[:, :, 1] < 50))[0].min()
        scale = (floor - hair) / inspection.PERSON_M
        assert low.any() and abs(low.any(axis=0).sum() / scale - across) < 0.06 * max(1, across)
        assert (note != "") == (size[0] == 0.12)
        if not note:
            assert abs((floor - np.nonzero(rows)[0].min()) / scale - size[2]) < 0.05


def test_scale_sheet(tmp_path):
    import shutil
    if shutil.which("ffmpeg") is None:
        pytest.skip("FFmpeg no PATH")
    from scene3d.library.inspection import scale_sheet
    root, lib = _local_root()
    fake = _FakeInspector()
    ids = ["painted_wooden_cabinet", "modern_reception_desk_marble_wood_metal_tri", "carpet016"]
    report = scale_sheet(lib, ids, tmp_path, root=root, use_queue=False, blender=fake, log=lambda m: None)
    assert [a["views"] for a in fake.job["assets"]] == [["frente"], ["lado"], []], "o lado comprido fica à vista"
    assert report["errors"] == {} and [p["assets"] for p in report["pages"]] == [ids]
    assert (tmp_path / "catalogo-01.png").is_file() and not (tmp_path / ".partial").exists()
    fake.answer = {"ok": True, "assets": [{"id": ids[0]}, {"id": ids[1], "error": "tamanho"}, {"id": ids[2]}]}
    report = scale_sheet(lib, ids, tmp_path, root=root, use_queue=False, blender=fake, log=lambda m: None)
    assert report["errors"] == {ids[1]: "tamanho"}, "um asset que não abre não derruba a folha"

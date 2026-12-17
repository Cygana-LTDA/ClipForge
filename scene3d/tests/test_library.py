"""The repository catalog (scene3d/library/library.json) and its validation."""
import copy
import json

import pytest

from scene3d.library.catalog import (ACCEPTED_LICENSES, LIBRARY_PATH, LibraryError, default_assets_root,
                                     load_library, parse_library)
from scene3d.library.fetch import fetch
from scene3d.library.gltfinfo import catalog_size, gltf_info
from scene3d.library.imagesize import estimate

AUTHORS = {
    "metal_office_desk": ("Ulan Cabanilla",),
    "mounted_fluorescent_lights": ("Ulan Cabanilla",),
    "steel_frame_shelves_01": ("James Ray Cock",),
    "power_box_01": ("Rico Cilliers", "Yann Kervran"),
    "concrete_floor_worn_001": ("Dimitrios Savva", "Rico Cilliers"),
    "painted_plaster_wall": ("Amal Kumar",),
    "storeroom": ("Greg Zaal",),
}


def test_only_cc0_is_accepted():
    # decision of the user (16/12/2026): only CC0 for now
    assert ACCEPTED_LICENSES == frozenset({"CC0-1.0"})


def test_repository_catalog():
    lib = load_library()
    assert set(lib.assets) == set(AUTHORS)
    for aid, asset in lib.assets.items():
        assert asset.authors == AUTHORS[aid]
        assert asset.license_id == "CC0-1.0" and asset.license_url == "https://polyhaven.com/license"
        assert asset.license_accepted
        assert all(f.path.startswith(f"polyhaven/{aid}/2k/") for f in asset.files)
        assert asset.texture_2k > 0
    kinds = {a.id: a.kind for a in lib.assets.values()}
    assert kinds["storeroom"] == "hdri"
    assert kinds["concrete_floor_worn_001"] == kinds["painted_plaster_wall"] == "material"
    # the glTF buffers come from gltf/8k, where the Poly Haven API points even for 2k
    for aid in ("metal_office_desk", "steel_frame_shelves_01", "power_box_01", "mounted_fluorescent_lights"):
        geo = [f for f in lib.assets[aid].files if f.role == "geometry"]
        assert len(geo) == 1 and "/Models/gltf/8k/" in geo[0].url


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
])
def test_catalog_errors(mutate, code, path):
    d = copy.deepcopy(_raw())
    mutate(d)
    with pytest.raises(LibraryError) as e:
        parse_library(d)
    assert (code, path) in {(i.code, i.path) for i in e.value.issues}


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
        got = estimate([(f.role, root / f.path) for f in a.files])
        assert got == a.budget, a.id


def test_sizes_match_local_gltf():
    """The catalog size of every model is the glTF's authored extent times the catalog scale (the
    builder checks the same after the import); F0's test room adds up to 38 2k equivalents."""
    root, lib = _local_root()
    for a in lib.assets.values():
        if a.kind != "model":
            continue
        gltf = next(f for f in a.files if f.role == "gltf")
        size = catalog_size(gltf_info(root / gltf.path)["extent"], a.scale)
        assert [round(x, 3) for x in size] == list(a.size), a.id
    assert lib.get("steel_frame_shelves_01").scale == 0.1
    assert sum(a.texture_2k for a in lib.assets.values()) == 38.0

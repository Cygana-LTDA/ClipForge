"""Asset catalog of the Cenário 3D: `scene3d/library/library.json` (`clipforge.scene3d-library` v1).

The catalog is in Git; the files live outside the repository (it is in OneDrive), under
%USERPROFILE%\\.cache\\clipforge\\scene3d-assets (or CLIPFORGE_SCENE3D_ASSETS), and are fetched
only by the explicit command `python -m scene3d.library fetch --download`, never by validation,
build or render (docs/index.html#cenario-3d-regras).

Size: glTF has no unit discipline in practice (steel_frame_shelves_01 is authored ten times too
large, benchmarks.md, "Sala de teste"), so every model records the `scale` the builder applies and
the `size` [width, depth, height] in metres it must have after it. The catalog refuses a size no
room prop can have (MODEL_SIZE_RANGE_M) and the builder refuses a model whose imported size
differs from the recorded one (scene3d/builder/assets.py), so a wrong unit fails loudly instead of
filling the room. A material records `tile`, the metres one texture repeat covers.

Budget: `texture2k` (2k equivalents) and `triangles` of the asset, the units of the per-room video
memory budget measured in F0 (imagesize.py; validate/registry.py ROOM_BUDGET).

Materials come in two shapes. A Poly Haven material is its `.blend` (one `blend` file: the
builder appends its single material). A material without `.blend` (ambientCG, whose own .blend
carries two materials and a preview mesh) is built by the builder from its maps: every `texture`
file then names its `map` (MATERIAL_MAPS; `color` is required), and `tile` is the metres one
repeat covers along the image WIDTH (a 2:1 image covers tile x tile/2).

Archives: ambientCG serves a material only as a zip. A file extracted from one records the zip in
`archive` (`member`, the zip's `bytes` and `sha256`) and the zip's URL in `url`; `bytes` and
`sha256` stay those of the extracted file, the one Blender reads (fetch.py extracts it).

Visible text (`text`, models only): a model whose texture carries text or a mark (a brand on an
appliance, a printed warning) records whether it is a third-party brand (`brand`), the height in
metres of its largest glyph (`glyph`, estimated from the texture) and where it is (`note`). The
module forbids a legible third-party brand in the piece: scene3d.lint.text projects that glyph
on every frame; the validator refuses a brand above registry.TEXT_MAX_GLYPH_PX and the N0 lint
warns about other text (docs/index.html#cenario-3d-catalogo). `facing` (optional) says which sides
of the box carry the text: {local axis of the glTF the text points to: its largest glyph there}. A
side seen from behind or at a grazing angle does not count; without `facing` the prop's rotation is
ignored, the safe reading. The largest value is `glyph`. On a brand model the glyphs are the
brand's: a generic word on it (an extinguisher's «소화기») is told in the note.

Parts (`nodes`, models only): some glTFs carry several variants or kit pieces side by side (the
rollershutter door with and without graffiti, a modular duct of 18 pieces 7.7 m long). `nodes`
names the root nodes of the default scene the prop keeps; size and triangles are those of the
kept nodes, and the builder deletes the others after the import. `exclude` (since 19/12/2026,
additive in v1) is the other way round, for an export that nests everything under one root
(Sketchfab's `Sketchfab_model`): it names nodes anywhere in the default scene that the prop drops
with their children (the bar stools in front of a pub counter, pots on a desk). Names must be
unique in the glTF, so the builder and gltfinfo drop the same part.

Corrected size (`rescales`, models only, additive in v1): a model whose source size is wrong keeps its
entry, because a new `scale` there would redraw every room that already shows it. The right size is another
entry of the same files with another `scale`, and `rescales` names the first one. New rooms use it.

Manual files (`manual`, since 19/12/2026, additive in v1): Sketchfab serves a download only to a
logged-in account and through a temporary link, so its files cannot be fetched by the command. A
manual file records as `url` the model's page (a host of MANUAL_HOSTS, never a download host);
the user downloads it there by hand and puts it at its `path`, and `fetch` checks its size and
SHA-256 like any other file but never downloads it (fetch.py). A manual file that came inside a
zip records the zip in `archive` too, so the instructions can say what to extract.

Licences: the catalog records the licence of the asset's official licence field, never the one
in its title (section 8). Which licences a scene may USE is a decision of the user, kept in
ACCEPTED_LICENSES below; the catalog may list other assets, but the scene validator refuses them.

Attribution (`attribution`, since 19/12/2026, additive in v1): a CC BY asset (ATTRIBUTION_LICENSES)
must carry the credit its licence asks for, as the source shows it: the work's `title`, the
`author` credit, optionally the author's page (`authorPage`) and a copyright `notice` the source
supplies. With the source page (`source.page`) and the licence deed (`license.url`, which must be
the canonical deed of that version), that is the TASL credit CC BY 4.0 section 3(a) requires.
scene3d.library.credits turns it into the text the user pastes in the post's description. The field
is refused on other licences, so a CC0 asset never shows up as "needs credit" by mistake.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse

from scene3d.validate import registry as R
from scene3d.validate.issues import Issues, StrictJsonError, loads_strict, pointer, read_text

LIBRARY_SCHEMA = "clipforge.scene3d-library"
LIBRARY_VERSION = 1
LIBRARY_PATH = Path(__file__).resolve().parent / "library.json"
ASSETS_ENV = "CLIPFORGE_SCENE3D_ASSETS"

# Decisions of the user (docs/index.html#cenario-3d-catalogo): CC0 since 16/12/2026; CC BY since
# 19/12/2026, with the credit in the post's description («a gente poderia colocar a descrição no
# post»), so a CC BY asset needs `attribution`. CC BY-SA is still an open question and NC, ND or
# "editorial use" never enter. Widening this set is the user's call, not an agent's.
# Licence id -> the canonical deed its `license.url` must point to.
ATTRIBUTION_LICENSES = {
    "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
    "CC-BY-3.0": "https://creativecommons.org/licenses/by/3.0/",
}
ACCEPTED_LICENSES = frozenset({"CC0-1.0", *ATTRIBUTION_LICENSES})


def license_message(asset_id, license_id) -> str:
    """The refusal of an asset whose licence the user has not accepted: one text for every place that
    refuses one (document validator, render input), so widening the set changes a single line."""
    return (f"{asset_id!r} tem licença {license_id}; por decisão do usuário, só CC0 e CC BY "
            "(com o crédito na descrição do post)")


ASSET_KINDS = ("model", "material", "hdri")
FILE_ROLES = ("gltf", "geometry", "texture", "blend", "environment")
# Hosts the catalog may point downloads at. A new host is a reviewed change of this list.
DOWNLOAD_HOSTS = ("dl.polyhaven.org", "ambientcg.com")
# Hosts whose files the user downloads by hand (login, temporary links): a manual file's `url` is
# the model page there, and fetch never downloads it. Also a reviewed list.
MANUAL_HOSTS = ("sketchfab.com",)
SHA256 = re.compile(r"^[0-9a-f]{64}$")
ASSET_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")

_ASSET_FIELDS = {"id", "kind", "title", "license", "source", "authors", "resolution", "files",
                 "budget", "scale", "size", "tile", "slots", "notes", "nodes", "exclude", "text",
                 "attribution", "rescales"}
_ASSET_REQUIRED = {"id", "kind", "title", "license", "source", "authors", "files", "budget"}
_FILE_FIELDS = {"path", "role", "url", "bytes", "sha256"}
_FILE_OPTIONAL = {"map", "archive", "manual"}
_ARCHIVE_FIELDS = {"member", "bytes", "sha256"}
_TEXT_REQUIRED = {"brand", "glyph", "note"}
_TEXT_FIELDS = _TEXT_REQUIRED | {"facing"}
# Sides of a model's box (document axes, before the prop's rotation) a text can point to.
TEXT_AXES = {"+x": (1.0, 0.0, 0.0), "-x": (-1.0, 0.0, 0.0), "+y": (0.0, 1.0, 0.0), "-y": (0.0, -1.0, 0.0),
             "+z": (0.0, 0.0, 1.0), "-z": (0.0, 0.0, -1.0)}
_ATTRIBUTION_REQUIRED = {"title", "author"}
_ATTRIBUTION_FIELDS = _ATTRIBUTION_REQUIRED | {"authorPage", "notice"}
# Maps a material without .blend may name (builder/assets.pbr_material wires each one).
MATERIAL_MAPS = ("color", "normal", "roughness", "metalness")
# Height of the largest glyph of a model's text, in metres: from a 1 mm print to a 0.5 m sign.
TEXT_GLYPH_RANGE_M = (0.001, 0.5)
_LICENSE_FIELDS = {"id", "url"}
_SOURCE_FIELDS = {"name", "page"}
_BUDGET_FIELDS = {"texture2k", "triangles"}
_SLOTS_FIELDS = {"count", "first", "step"}
# What a room prop can measure, in metres per side after `scale`: from the smallest thing worth a
# catalog entry up to the largest room of registry.KITS on that axis (width, depth, height). A
# value outside is a unit error. Until 19/12/2026 every side stopped at the tallest room (3.6 m),
# which refused real service counters 4-6 m long (no room is that tall, but several are that wide).
MODEL_SIZE_MIN_M = 0.01
MODEL_SIZE_MAX_M = tuple(max(k["size"]["max"][i] for k in R.KITS.values()) for i in range(3))
MODEL_SCALE_RANGE = (0.001, 1000.0)
MATERIAL_TILE_RANGE_M = (0.1, 10.0)
# Fields that only make sense for one kind of asset.
_KIND_FIELDS = {"model": ({"scale", "size"}, {"slots", "nodes", "exclude", "text", "rescales"}), "material": ({"tile"}, set()),
                "hdri": (set(), set())}


def default_assets_root() -> Path:
    override = os.environ.get(ASSETS_ENV)
    if override:
        return Path(override)
    return Path.home() / ".cache" / "clipforge" / "scene3d-assets"


@dataclass(frozen=True)
class Archive:
    member: str        # file name inside the zip at the file's `url`
    bytes: int         # of the zip
    sha256: str        # of the zip


@dataclass(frozen=True)
class AssetFile:
    path: str          # relative to the assets root, forward slashes
    role: str
    url: str
    bytes: int
    sha256: str
    map: str | None = None             # material without .blend: which map (MATERIAL_MAPS)
    archive: Archive | None = None     # extracted from a zip (ambientCG; a manual Sketchfab zip)
    manual: bool = False               # downloaded by the user at `url` (a model page), never by fetch


@dataclass(frozen=True)
class Asset:
    """One catalog entry. A new field enters the take hash (scene3d/validate/resolve._asset_draw) or the
    list of fields that do not change pixels (resolve.ASSET_FIELDS_NOT_DRAWN): a test fails otherwise."""
    id: str
    kind: str
    title: str
    license_id: str
    license_url: str
    authors: tuple[str, ...]
    files: tuple[AssetFile, ...]
    texture_2k: float
    triangles: int
    scale: float | None = None                 # model: applied to the glTF at import
    size: tuple[float, float, float] | None = None   # model: [width, depth, height] in metres after scale
    tile: float | None = None                  # material: metres covered by one texture repeat
    slots: int | None = None                   # model with slots (rack units, shelves): how many
    slot_first: tuple[float, float, float] | None = None   # local offset of slot 1 (document axes, m)
    slot_step: tuple[float, float, float] | None = None    # offset from one slot to the next
    nodes: tuple[str, ...] | None = None       # model: root nodes kept (None = the whole glTF)
    exclude: tuple[str, ...] | None = None     # model: nodes dropped with their children
    text_brand: bool | None = None             # model with visible text: is it a third-party brand
    text_glyph: float | None = None            # its largest glyph, metres
    text_note: str | None = None
    # ((axis of TEXT_AXES, largest glyph on that side), ...); None = not recorded, rotation ignored
    text_facing: tuple[tuple[str, float], ...] | None = None
    # CC BY: the credit as the source shows it (None on CC0)
    credit_title: str | None = None
    credit_author: str | None = None
    credit_author_page: str | None = None
    credit_notice: str | None = None
    source_page: str | None = None
    rescales: str | None = None                # model: the entry this one is the corrected size of
    resolution: str | None = None              # texture resolution of the files ("1k", "2k")

    @property
    def license_accepted(self) -> bool:
        return self.license_id in ACCEPTED_LICENSES

    @property
    def needs_credit(self) -> bool:
        """CC BY: the piece that shows it must credit it (scene3d/library/credits.py)."""
        return self.license_id in ATTRIBUTION_LICENSES

    @property
    def has_text(self) -> bool:
        return self.text_glyph is not None

    @property
    def maps(self) -> dict[str, AssetFile]:
        """Material without .blend: {map: file}."""
        return {f.map: f for f in self.files if f.map}

    @property
    def budget(self) -> dict:
        return {"texture2k": self.texture_2k, "triangles": self.triangles}

    @property
    def sha256s(self) -> list[str]:
        """Hashes of the asset's files in catalog order (they enter the cache keys)."""
        return [f.sha256 for f in self.files]


@dataclass
class Library:
    assets: dict[str, Asset] = field(default_factory=dict)
    path: Path | None = None

    def get(self, asset_id: str) -> Asset | None:
        return self.assets.get(asset_id)


class LibraryError(ValueError):
    def __init__(self, issues: list):
        self.issues = issues
        super().__init__("catálogo inválido:\n" + "\n".join("  " + i.line() for i in issues))


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _vec3(v) -> bool:
    return isinstance(v, list) and len(v) == 3 and all(_is_num(x) for x in v)


def _check_fields(obj, allowed, required, path, iss: Issues) -> bool:
    if not isinstance(obj, dict):
        iss.error("type.invalid", path, "precisa ser objeto")
        return False
    for k in obj:
        if k not in allowed:
            iss.error("field.unknown", pointer(*_split(path), k), f"campo desconhecido {k!r}")
    for k in sorted(required):
        if k not in obj:
            iss.error("field.required", pointer(*_split(path), k), f"campo obrigatório {k!r}")
    return True


def _split(path: str) -> list[str]:
    return [p for p in path.split("/") if p] if path else []


def _check_file(f, path: str, iss: Issues) -> AssetFile | None:
    if not _check_fields(f, _FILE_FIELDS | _FILE_OPTIONAL, _FILE_FIELDS, path, iss):
        return None
    ok = True
    if "map" in f and (f.get("role") != "texture" or f.get("map") not in MATERIAL_MAPS):
        iss.error("value.invalid", path + "/map", f"mapa de uma textura: um de {', '.join(MATERIAL_MAPS)}")
        ok = False
    archive = None
    if "archive" in f:
        arc = f["archive"]
        if _check_fields(arc, _ARCHIVE_FIELDS, _ARCHIVE_FIELDS, path + "/archive", iss):
            member = arc.get("member")
            # the name inside the zip, folders with '/' (Sketchfab zips keep source/ and textures/).
            # fetch reads only this member and writes it to the catalog `path`, never to a path
            # built from the member, so a folder here cannot write outside the target folder
            if not isinstance(member, str) or not member or "\\" in member or ":" in member \
                    or member.startswith("/") or member.endswith("/") \
                    or any(part in ("", ".", "..") for part in member.split("/")):
                iss.error("value.invalid", path + "/archive/member", "caminho relativo dentro do zip, com '/', sem '..'")
                ok = False
            if not _is_int(arc.get("bytes")) or arc.get("bytes") <= 0:
                iss.error("value.invalid", path + "/archive/bytes", "tamanho do zip em bytes, inteiro positivo")
                ok = False
            if not isinstance(arc.get("sha256"), str) or not SHA256.match(arc.get("sha256")):
                iss.error("value.invalid", path + "/archive/sha256", "SHA-256 do zip em 64 dígitos hexadecimais minúsculos")
                ok = False
            if ok:
                archive = Archive(member, arc["bytes"], arc["sha256"])
        else:
            ok = False
    rel = f.get("path")
    if not isinstance(rel, str) or not rel or "\\" in rel or rel.startswith("/") or ":" in rel \
            or ".." in PurePosixPath(rel).parts:
        iss.error("value.invalid", path + "/path", "caminho relativo à raiz dos assets, com '/', sem '..'")
        ok = False
    if f.get("role") not in FILE_ROLES:
        iss.error("value.invalid", path + "/role", f"papel precisa ser um de {', '.join(FILE_ROLES)}")
        ok = False
    manual = f.get("manual", False)
    if "manual" in f and manual is not True:
        iss.error("value.invalid", path + "/manual", "true para o arquivo baixado à mão; sem o campo nos outros")
        ok = False
    url = f.get("url")
    parsed = urlparse(url) if isinstance(url, str) else None
    hosts = MANUAL_HOSTS if manual is True else DOWNLOAD_HOSTS
    if not parsed or parsed.scheme != "https" or parsed.hostname not in hosts:
        what = "a página do modelo, num destes hosts" if manual is True else "URL https de um destes hosts"
        iss.error("value.invalid", path + "/url", f"{what}: {', '.join(hosts)}")
        ok = False
    if not _is_int(f.get("bytes")) or f.get("bytes") <= 0:
        iss.error("value.invalid", path + "/bytes", "tamanho em bytes, inteiro positivo")
        ok = False
    if not isinstance(f.get("sha256"), str) or not SHA256.match(f.get("sha256")):
        iss.error("value.invalid", path + "/sha256", "SHA-256 em 64 dígitos hexadecimais minúsculos")
        ok = False
    return AssetFile(rel, f["role"], url, f["bytes"], f["sha256"], f.get("map"), archive, manual is True) if ok else None


def parse_library(data, path: Path | None = None) -> Library:
    iss = Issues()
    if not _check_fields(data, {"schema", "version", "assets"}, {"schema", "version", "assets"}, "", iss):
        raise LibraryError(iss.items)
    if data.get("schema") != LIBRARY_SCHEMA:
        iss.error("schema.mismatch", "/schema", f"precisa ser {LIBRARY_SCHEMA!r}")
    if data.get("version") != LIBRARY_VERSION or isinstance(data.get("version"), bool):
        iss.error("version.unsupported", "/version", f"versão suportada: {LIBRARY_VERSION}")
    lib = Library(path=path)
    assets = data.get("assets")
    if not isinstance(assets, list):
        iss.error("type.invalid", "/assets", "precisa ser lista")
        raise LibraryError(iss.items)
    seen_paths: dict[str, list] = {}         # path -> [(file, raw asset)] of the entries that use it
    for i, a in enumerate(assets):
        p = pointer("assets", i)
        if not _check_fields(a, _ASSET_FIELDS, _ASSET_REQUIRED, p, iss):
            continue
        aid = a.get("id")
        if not isinstance(aid, str) or not ASSET_ID.match(aid):
            iss.error("id.invalid", p + "/id", "id de asset inválido")
            continue
        if aid in lib.assets:
            iss.error("id.duplicate", p + "/id", f"id repetido {aid!r}")
            continue
        if a.get("kind") not in ASSET_KINDS:
            iss.error("value.invalid", p + "/kind", f"tipo precisa ser um de {', '.join(ASSET_KINDS)}")
        if not isinstance(a.get("title"), str) or not a.get("title"):
            iss.error("type.invalid", p + "/title", "título é texto não vazio")
        lic = a.get("license")
        if _check_fields(lic, _LICENSE_FIELDS, _LICENSE_FIELDS, p + "/license", iss):
            if not isinstance(lic.get("id"), str) or not lic.get("id"):
                iss.error("type.invalid", p + "/license/id", "identificador SPDX da licença")
            if not isinstance(lic.get("url"), str) or not lic["url"].startswith("https://"):
                iss.error("value.invalid", p + "/license/url", "URL https da licença")
        src = a.get("source")
        if _check_fields(src, _SOURCE_FIELDS, _SOURCE_FIELDS, p + "/source", iss):
            if not isinstance(src.get("name"), str) or not isinstance(src.get("page"), str) \
                    or not src["page"].startswith("https://"):
                iss.error("value.invalid", p + "/source", "name e page (URL https) da origem")
        credit = _check_attribution(a, lic, p, iss)
        authors = a.get("authors")
        if not isinstance(authors, list) or not authors or not all(isinstance(x, str) and x for x in authors):
            iss.error("type.invalid", p + "/authors", "lista não vazia de nomes")
            authors = []
        if "resolution" in a and not isinstance(a["resolution"], str):
            iss.error("type.invalid", p + "/resolution", "texto, por exemplo '2k'")
        if "notes" in a and not isinstance(a["notes"], str):
            iss.error("type.invalid", p + "/notes", "texto")
        kind = a.get("kind")
        required, optional = _KIND_FIELDS.get(kind, (set(), set()))
        for k in ("scale", "size", "tile", "slots", "nodes", "exclude", "text", "rescales"):
            if k in a and k not in required | optional:
                iss.error("field.unknown", p + "/" + k, f"{k!r} não vale para um asset {kind!r}")
            elif k in required and k not in a:
                iss.error("field.required", p + "/" + k, f"um asset {kind!r} precisa de {k!r}")
        if "rescales" in a:
            first = next((b for b in assets if isinstance(b, dict) and b.get("id") == a["rescales"]), None)
            if first is None or first is a or "rescales" in first or first.get("scale") == a.get("scale"):
                iss.error("value.invalid", p + "/rescales", "id de outra entrada do mesmo modelo, com outro 'scale'")
        scale, size, tile = a.get("scale"), a.get("size"), a.get("tile")
        if "scale" in a and (not _is_num(scale) or not MODEL_SCALE_RANGE[0] <= scale <= MODEL_SCALE_RANGE[1]):
            iss.error("value.invalid", p + "/scale", f"escala de {MODEL_SCALE_RANGE[0]} a {MODEL_SCALE_RANGE[1]}")
        if "size" in a:
            if not _vec3(size) or any(x <= 0 for x in size):
                iss.error("value.invalid", p + "/size", "[largura, profundidade, altura] em metros")
            elif any(not MODEL_SIZE_MIN_M <= x <= hi for x, hi in zip(size, MODEL_SIZE_MAX_M)):
                iss.error("asset.size_implausible", p + "/size",
                          f"{size} m depois da escala: um objeto de sala mede de {MODEL_SIZE_MIN_M} m até "
                          f"{list(MODEL_SIZE_MAX_M)} m [largura, profundidade, altura], a maior sala; "
                          f"confira a unidade do modelo e o 'scale'")
        if "tile" in a and (not _is_num(tile) or not MATERIAL_TILE_RANGE_M[0] <= tile <= MATERIAL_TILE_RANGE_M[1]):
            iss.error("value.invalid", p + "/tile", f"metros por repetição, de {MATERIAL_TILE_RANGE_M[0]} a {MATERIAL_TILE_RANGE_M[1]}")
        nodes = a.get("nodes")
        if "nodes" in a and (not isinstance(nodes, list) or not nodes or len(set(map(str, nodes))) != len(nodes)
                             or not all(isinstance(n, str) and n for n in nodes)):
            iss.error("value.invalid", p + "/nodes", "lista não vazia de nomes de nós raiz do glTF, sem repetição")
        exclude = a.get("exclude")
        if "exclude" in a and (not isinstance(exclude, list) or not exclude
                               or not all(isinstance(n, str) and n for n in exclude)
                               or len(set(exclude)) != len(exclude)):
            iss.error("value.invalid", p + "/exclude", "lista não vazia de nomes de nós do glTF a tirar, sem repetição")
        text = a.get("text")
        if "text" in a and _check_fields(text, _TEXT_FIELDS, _TEXT_REQUIRED, p + "/text", iss):
            if not isinstance(text.get("brand"), bool):
                iss.error("type.invalid", p + "/text/brand", "true quando o texto é marca de terceiros")
            g = text.get("glyph")
            if not _is_num(g) or not TEXT_GLYPH_RANGE_M[0] <= g <= TEXT_GLYPH_RANGE_M[1]:
                iss.error("value.invalid", p + "/text/glyph",
                          f"altura da maior letra em metros, de {TEXT_GLYPH_RANGE_M[0]} a {TEXT_GLYPH_RANGE_M[1]}")
            if not isinstance(text.get("note"), str) or not text.get("note"):
                iss.error("type.invalid", p + "/text/note", "onde fica o texto e o que diz")
            if "facing" in text:
                _check_text_facing(text["facing"], g, p + "/text/facing", iss)
        slots = a.get("slots")
        if "slots" in a and _check_fields(slots, _SLOTS_FIELDS, _SLOTS_FIELDS, p + "/slots", iss):
            if not _is_int(slots.get("count")) or slots["count"] < 1:
                iss.error("value.invalid", p + "/slots/count", "número de encaixes, inteiro positivo")
            for k in ("first", "step"):
                if k in slots and not _vec3(slots[k]):
                    iss.error("value.invalid", p + f"/slots/{k}", "[x, y, z] em metros, nos eixos do documento")
        budget = a.get("budget")
        if _check_fields(budget, _BUDGET_FIELDS, _BUDGET_FIELDS, p + "/budget", iss):
            if "texture2k" in budget and (not _is_num(budget["texture2k"]) or budget["texture2k"] < 0):
                iss.error("value.invalid", p + "/budget/texture2k", "equivalentes 2k, número não negativo")
            if "triangles" in budget and (not _is_int(budget["triangles"]) or budget["triangles"] < 0):
                iss.error("value.invalid", p + "/budget/triangles", "triângulos, inteiro não negativo")
        files_raw = a.get("files")
        files = []
        if not isinstance(files_raw, list) or not files_raw:
            iss.error("type.invalid", p + "/files", "lista não vazia de arquivos")
        else:
            for j, f in enumerate(files_raw):
                af = _check_file(f, p + f"/files/{j}", iss)
                if af:
                    _check_shared_file(af, a, seen_paths.get(af.path, []), p, j, iss)
                    seen_paths.setdefault(af.path, []).append((af, a))
                    files.append(af)
        if kind == "material" and isinstance(files_raw, list) and len(files) == len(files_raw):
            _check_material_files(files, p, iss)
        elif any(f.map for f in files):
            iss.error("value.invalid", p + "/files", "'map' só vale nas texturas de um material")
        if iss.errors:
            continue
        lib.assets[aid] = Asset(id=aid, kind=a["kind"], title=a["title"], license_id=lic["id"],
                                license_url=lic["url"], authors=tuple(authors), files=tuple(files),
                                texture_2k=float(budget["texture2k"]), triangles=budget["triangles"],
                                scale=float(scale) if "scale" in a else None,
                                size=tuple(float(x) for x in size) if "size" in a else None,
                                tile=float(tile) if "tile" in a else None,
                                slots=slots["count"] if "slots" in a else None,
                                slot_first=tuple(float(x) for x in slots["first"]) if "slots" in a else None,
                                slot_step=tuple(float(x) for x in slots["step"]) if "slots" in a else None,
                                nodes=tuple(nodes) if "nodes" in a else None,
                                exclude=tuple(exclude) if "exclude" in a else None,
                                text_brand=text["brand"] if "text" in a else None,
                                text_glyph=float(text["glyph"]) if "text" in a else None,
                                text_note=text["note"] if "text" in a else None,
                                text_facing=(tuple((k, float(text["facing"][k])) for k in TEXT_AXES if k in text["facing"])
                                             if "text" in a and "facing" in text else None),
                                credit_title=credit.get("title"), credit_author=credit.get("author"),
                                credit_author_page=credit.get("authorPage"), credit_notice=credit.get("notice"), rescales=a.get("rescales"),
                                source_page=src["page"], resolution=a.get("resolution"))
    if iss.errors:
        raise LibraryError(iss.errors)
    return lib


def _check_shared_file(f: AssetFile, a: dict, others: list, p: str, j: int, iss: Issues) -> None:
    """Pieces of one kit: several model entries may share the files of a glTF when each names its own
    root `nodes`. The bytes, the licence and the credit must be the same ones (it is one download and
    one author), and no node may be in two entries, or the same piece would have two names, sizes and
    budgets. An entry that `rescales` another one is the same model at another size. Any other repeated path
    is an error."""
    where = p + f"/files/{j}/path"
    for other, b in others:
        resized = a is not b and (a.get("rescales") == b.get("id") or b.get("rescales") == a.get("id")
                                  or ("rescales" in a and a["rescales"] == b.get("rescales")))
        if other is None or a is b or not resized and (a.get("kind") != "model" or b.get("kind") != "model" \
                or not isinstance(a.get("nodes"), list) or not isinstance(b.get("nodes"), list)):
            iss.error("id.duplicate", where, f"arquivo repetido {f.path}: só as peças de um mesmo modelo dividem o "
                                             "arquivo, cada uma com os seus 'nodes'")
            return
        if (f.sha256, f.bytes, f.role) != (other.sha256, other.bytes, other.role):
            iss.error("asset.shared_file_mismatch", where, f"{f.path} tem outro SHA-256, tamanho ou papel em {b.get('id')!r}")
        if a.get("license") != b.get("license") or a.get("attribution") != b.get("attribution"):
            iss.error("asset.shared_file_mismatch", p + "/license",
                      f"o mesmo arquivo tem outra licença ou outro crédito em {b.get('id')!r}")
        repeated = [] if resized else [n for n in a["nodes"] if n in b["nodes"]]
        if repeated and f.role == "gltf":
            iss.error("asset.node_repeated", p + "/nodes", f"{', '.join(map(str, repeated))} já está em {b.get('id')!r}")


def _check_text_facing(facing, glyph, p: str, iss: Issues) -> None:
    """{axis: glyph in metres}. The largest one must be `glyph`, or the same text would have two sizes."""
    if not isinstance(facing, dict) or not facing:
        iss.error("type.invalid", p, "objeto não vazio: {eixo: altura da maior letra daquele lado, em metros}")
        return
    ok = True
    for axis, g in facing.items():
        if axis not in TEXT_AXES:
            iss.error("value.invalid", p + pointer(axis), f"eixo local do modelo: um de {', '.join(TEXT_AXES)}")
            ok = False
        elif not _is_num(g) or not TEXT_GLYPH_RANGE_M[0] <= g <= TEXT_GLYPH_RANGE_M[1]:
            iss.error("value.invalid", p + pointer(axis),
                      f"altura da maior letra em metros, de {TEXT_GLYPH_RANGE_M[0]} a {TEXT_GLYPH_RANGE_M[1]}")
            ok = False
    if ok and _is_num(glyph) and max(facing.values()) != glyph:
        iss.error("text.facing_mismatch", p, f"a maior letra dos lados ({max(facing.values()):g}) precisa ser o glyph ({glyph:g})")


def _check_attribution(a: dict, lic, p: str, iss: Issues) -> dict:
    """CC BY needs the credit (title, author) and the canonical deed as `license.url`; any other
    licence must not carry `attribution` (credits.py lists exactly the assets that need it).
    Returns the attribution object when it is valid, else {}."""
    lid = lic.get("id") if isinstance(lic, dict) else None
    deed = ATTRIBUTION_LICENSES.get(lid)
    att = a.get("attribution")
    if deed is None:
        if "attribution" in a:
            iss.error("field.unknown", p + "/attribution",
                      f"'attribution' só vale para as licenças que pedem crédito: {', '.join(ATTRIBUTION_LICENSES)}")
        return {}
    if lic.get("url") != deed:
        iss.error("value.invalid", p + "/license/url", f"{lid}: o link da licença é {deed}")
    if "attribution" not in a:
        iss.error("field.required", p + "/attribution",
                  f"{lid} pede crédito: 'attribution' com título e autor como a fonte mostra")
        return {}
    if not _check_fields(att, _ATTRIBUTION_FIELDS, _ATTRIBUTION_REQUIRED, p + "/attribution", iss):
        return {}
    ok = True
    for k in ("title", "author", "notice"):
        if k in att and (not isinstance(att[k], str) or not att[k].strip()):
            iss.error("type.invalid", p + f"/attribution/{k}", "texto não vazio, como a fonte mostra")
            ok = False
    if "authorPage" in att and (not isinstance(att["authorPage"], str) or not att["authorPage"].startswith("https://")):
        iss.error("value.invalid", p + "/attribution/authorPage", "URL https da página do autor")
        ok = False
    return att if ok and _ATTRIBUTION_REQUIRED <= set(att) else {}


def _check_material_files(files: list[AssetFile], p: str, iss: Issues) -> None:
    """A material is either its single .blend (Poly Haven) or maps the builder wires (ambientCG):
    never both, so the builder has one way to read each material."""
    blends = [f for f in files if f.role == "blend"]
    textures = [f for f in files if f.role == "texture"]
    if blends:
        if len(blends) > 1:
            iss.error("value.invalid", p + "/files", "um material tem um único .blend")
        if any(f.map for f in files):
            iss.error("value.invalid", p + "/files", "material com .blend não declara 'map': o .blend já liga as imagens")
        return
    seen = set()
    for j, f in enumerate(files):
        if f.role != "texture" or not f.map:
            iss.error("field.required", p + f"/files/{j}/map",
                      "material sem .blend: cada arquivo é uma textura com o seu 'map'")
        elif f.map in seen:
            iss.error("id.duplicate", p + f"/files/{j}/map", f"mapa repetido {f.map!r}")
        seen.add(f.map)
    if textures and "color" not in seen:
        iss.error("field.required", p + "/files", "material sem .blend precisa do mapa 'color'")


def load_library(path: Path | None = None) -> Library:
    path = Path(path) if path else LIBRARY_PATH
    try:
        data = loads_strict(read_text(path))
    except StrictJsonError as e:
        from scene3d.validate.issues import Issue, ERROR
        raise LibraryError([Issue(ERROR, e.code, "", str(e))]) from None
    return parse_library(data, path)

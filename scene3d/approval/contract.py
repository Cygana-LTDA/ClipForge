"""`clipforge.scene3d-approval` v1: a small local file next to the scene document (default
`<scene>.approval.json`), outside Git, with every approval the user gave to a preview.

    {"schema": "clipforge.scene3d-approval", "version": 1,
     "document": "scene.json",                 file name of the scene document (informative)
     "authorizesPublication": false,           always false: approving never authorizes publishing
     "approvals": [
       {"scope": "take", "room": "rack", "take": "R1", "level": "N4",
        "takeHash": "<sha256>", "editTake": "<sha256>",
        "phrase": "<what the user said, literally>", "at": "2026-12-16T18:03:00-03:00"},
       {"scope": "piece", "level": "N6",
        "takes": [{"room": "rack", "take": "R1", "takeHash": "...", "editTake": "..."}],
        "phrase": "...", "at": "..."}]}

- `takeHash`: the room's take hash (scene3d/validate/resolve.py), with the recorded person when
  there is one (F2). `editTake`: SHA-256 of the canonical JSON of the take object of the edit.json
  as written (times, text, caption, picture, layers): what the ad shows over the room. Both must
  still match for the approval to hold: a change of either drops it by itself
  (docs/index.html#cenario-3d-aprovacao).
- `scope` "take": one room, at a preview level (N0 to N6). "piece": every room of the scene, at
  N6 (the full draft assembled in the ad); this is what the delivery (N7) requires.
- `phrase` is stored literally (1 to 2000 characters, never edited); `at` is an ISO 8601 date and
  time with its UTC offset. Approvals are appended in time order; a later one never removes an
  earlier one.
- `room` follows the scene's room ids; `take` is the edit's take id, or null for a room without
  speech (only in a piece approval).

Closed schema: an unknown field, a duplicated key or a value out of the rules is an error; the
validator reports, it never repairs (AGENTS.md).
"""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from scene3d.validate.issues import Issues, StrictJsonError, loads_strict, pointer, read_text

SCHEMA = "clipforge.scene3d-approval"
VERSION = 1
TAKE_LEVELS = ("N0", "N1", "N2", "N3", "N4", "N5", "N6")
PIECE_LEVELS = ("N6",)
SHA256 = re.compile(r"^[0-9a-f]{64}$")
ROOM_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
TAKE_ID = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
# ISO 8601 with seconds and an explicit offset (Z or ±HH:MM): the date of an approval is evidence.
AT = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?(Z|[+-]\d{2}:\d{2})$")
PHRASE_MAX = 2000

_TOP = {"schema", "version", "document", "authorizesPublication", "approvals"}
_TAKE = {"scope", "room", "take", "level", "takeHash", "editTake", "phrase", "at"}
_PIECE = {"scope", "level", "takes", "phrase", "at"}
_PIECE_TAKE = {"room", "take", "takeHash", "editTake"}


def parse_at(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def validate_approval(source) -> list:
    """Every issue of an approval file given as JSON text, bytes or a parsed object."""
    iss = Issues()
    if isinstance(source, (bytes, bytearray)):
        source = bytes(source).decode("utf-8-sig")
    if isinstance(source, str):
        try:
            data = loads_strict(source)
        except StrictJsonError as e:
            iss.error(e.code, "", str(e))
            return iss.items
    else:
        data = source

    def fields(obj, allowed, path) -> bool:
        if not isinstance(obj, dict):
            iss.error("type.invalid", path, "precisa ser objeto")
            return False
        for k in obj:
            if k not in allowed:
                iss.error("field.unknown", path + pointer(k), f"campo desconhecido {k!r}")
        for k in sorted(allowed):
            if k not in obj:
                iss.error("field.required", path + pointer(k), f"campo obrigatório {k!r}")
        return True

    def hashes(obj, path):
        for k in ("takeHash", "editTake"):
            if k in obj and (not isinstance(obj[k], str) or not SHA256.match(obj[k])):
                iss.error("value.invalid", path + "/" + k, "SHA-256 em hexadecimal minúsculo")

    def ids(obj, path, take_nullable: bool):
        if "room" in obj and (not isinstance(obj["room"], str) or not ROOM_ID.match(obj["room"])):
            iss.error("id.invalid", path + "/room", "id de sala do documento de cena")
        t = obj.get("take")
        if "take" in obj and not ((t is None and take_nullable) or (isinstance(t, str) and TAKE_ID.match(t))):
            iss.error("id.invalid", path + "/take", "id de take do edit.json" + (" ou null" if take_nullable else ""))

    if not fields(data, _TOP, ""):
        return iss.items
    if data.get("schema") != SCHEMA:
        iss.error("schema.mismatch", "/schema", f"precisa ser {SCHEMA!r}")
        return iss.items
    if data.get("version") != VERSION or isinstance(data.get("version"), bool):
        iss.error("version.unsupported", "/version", f"versão suportada: {VERSION}")
        return iss.items
    if not isinstance(data.get("document"), str) or not data["document"].endswith(".json") or \
            Path(data["document"]).name != data["document"]:
        iss.error("value.invalid", "/document", "nome do arquivo .json do documento de cena, sem pasta")
    if data.get("authorizesPublication") is not False:
        iss.error("approval.publication", "/authorizesPublication",
                  "sempre false: aprovar uma prévia não autoriza publicar")
    approvals = data.get("approvals")
    if not isinstance(approvals, list):
        iss.error("type.invalid", "/approvals", "lista")
        return iss.items
    last = None
    for i, a in enumerate(approvals):
        p = pointer("approvals", i)
        if not isinstance(a, dict):
            iss.error("type.invalid", p, "precisa ser objeto")
            continue
        scope = a.get("scope")
        if scope == "take":
            if not fields(a, _TAKE, p):
                continue
            ids(a, p, take_nullable=False)
            hashes(a, p)
            if a.get("level") not in TAKE_LEVELS:
                iss.error("value.invalid", p + "/level", f"nível de prévia de um take: {', '.join(TAKE_LEVELS)}")
        elif scope == "piece":
            if not fields(a, _PIECE, p):
                continue
            if a.get("level") not in PIECE_LEVELS:
                iss.error("value.invalid", p + "/level", "a peça inteira é aprovada no N6 (rascunho completo no anúncio)")
            takes = a.get("takes")
            if not isinstance(takes, list) or not takes:
                iss.error("type.invalid", p + "/takes", "lista não vazia, uma entrada por sala")
            else:
                rooms = set()
                for j, t in enumerate(takes):
                    tp = p + f"/takes/{j}"
                    if not fields(t, _PIECE_TAKE, tp):
                        continue
                    ids(t, tp, take_nullable=True)
                    hashes(t, tp)
                    if t.get("room") in rooms:
                        iss.error("id.duplicate", tp + "/room", f"sala repetida {t.get('room')!r}")
                    rooms.add(t.get("room"))
        else:
            iss.error("value.invalid", p + "/scope", "\"take\" ou \"piece\"")
            continue
        phrase = a.get("phrase")
        if "phrase" in a and (not isinstance(phrase, str) or not phrase.strip() or len(phrase) > PHRASE_MAX):
            iss.error("approval.phrase", p + "/phrase", f"a frase literal do usuário, de 1 a {PHRASE_MAX} caracteres")
        at = a.get("at")
        if "at" not in a:
            continue
        if not isinstance(at, str) or not AT.match(at):
            iss.error("approval.date", p + "/at", "data e hora ISO 8601 com fuso, ex. 2026-12-16T18:03:00-03:00")
        else:
            try:
                when = parse_at(at)
            except ValueError:
                iss.error("approval.date", p + "/at", "data inexistente")
                continue
            if last is not None and when < last:
                iss.error("approval.order", p + "/at", "as aprovações são acrescentadas em ordem de tempo")
            last = when
    return iss.items


class ApprovalError(ValueError):
    pass


def load_approval(path: Path) -> dict:
    """The parsed file; ApprovalError with every issue when it is invalid."""
    text = read_text(Path(path))
    issues = [i for i in validate_approval(text) if i.severity == "error"]
    if issues:
        raise ApprovalError(f"{path} inválido:\n" + "\n".join("  " + i.line() for i in issues))
    return loads_strict(text)


def default_path(document: Path) -> Path:
    document = Path(document)
    return document.with_name(document.stem + ".approval.json")


def empty(document: Path) -> dict:
    return {"schema": SCHEMA, "version": VERSION, "document": Path(document).name,
            "authorizesPublication": False, "approvals": []}

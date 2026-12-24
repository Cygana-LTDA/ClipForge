"""`clipforge.library-item` v1: the card every module exports (docs/index.html#biblioteca).

Every field is always there. What a module does not know stays empty (`""`, `[]`, or null in `approval`): a card never
guesses. `id` is `<module>/<kind>/<name>`, with `@<version>` when the module keeps versions, so the same name in two
modules (or a character and a place of one module) are two items."""
from __future__ import annotations

import datetime as dt
import re

CONTRACT, VERSION = "clipforge.library-item", 1

# kind -> how it is called on screen. Closed: the filters of the library and of the app are this list.
KINDS = {
    "character": "personagem", "place": "lugar", "object": "objeto", "action": "ação", "effect": "efeito",
    "material": "material", "light": "luz", "template": "modelo de cena", "element": "elemento de tela",
    "caption": "legenda", "track": "trilha", "sound": "som", "voice": "voz", "brand": "marca",
}
TEXTS = ("id", "module", "kind", "title", "summary", "style", "owner", "license", "version", "source", "preview")
FIELDS = ("contract", "contractVersion", "id", "module", "kind", "title", "summary", "tags", "style", "owner", "license",
          "version", "source", "preview", "approval")
REQUIRED_TEXT = ("id", "module", "kind", "title")
APPROVAL_FIELDS = ("words", "date", "where")

FREE = "livre"                       # owner of what any channel may use
USER = "usuario"                     # owner of what is the user's own person: the voice
OWN_WORK = "ClipForge"               # licence of what this repository draws by code, with nothing of third parties
# What a brand card says in `license`: whose rule it is, never what the rule says (decision of the user, 23/12/2026).
BRAND_RULE = "regra de uso do logotipo é da marca e fica fora do ClipForge"

SLUG = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]*")


def item(module: str, kind: str, name: str, title: str, *, version: str = "", **fields) -> dict:
    """A card with every field, the ones not given empty."""
    card = {"contract": CONTRACT, "contractVersion": VERSION,
            "id": f"{module}/{kind}/{name}" + (f"@{version}" if version else ""),
            "module": module, "kind": kind, "title": title, "summary": "", "tags": [], "style": "", "owner": "",
            "license": "", "version": version, "source": "", "preview": "", "approval": None}
    unknown = set(fields) - set(card)
    if unknown:
        raise TypeError(f"campo fora do contrato: {', '.join(sorted(unknown))}")
    return {**card, **fields}


def name_of(card: dict) -> str:
    """The name the module itself uses, without the version."""
    return card["id"].split("/", 2)[-1].split("@")[0]


def _in_voices(path: str) -> bool:
    return "voices" in path.replace("\\", "/").lower().split("/")


def problems(card) -> list[str]:
    """What breaks the contract, in words; empty when the card is valid."""
    if not isinstance(card, dict):
        return ["a ficha precisa ser um objeto"]
    out = [f"falta {f}" for f in FIELDS if f not in card] + [f"campo desconhecido: {f}" for f in card if f not in FIELDS]
    if out:
        return out
    if card["contract"] != CONTRACT or type(card["contractVersion"]) is not int or card["contractVersion"] != VERSION:
        return [f"contrato {card['contract']!r} v{card['contractVersion']!r}: só {CONTRACT} v{VERSION} é lido"]
    out = [f"{f} precisa ser texto" for f in TEXTS if not isinstance(card[f], str)]
    tags = card["tags"]
    if not isinstance(tags, list) or any(not isinstance(t, str) or not t.strip() for t in tags) or len(set(tags)) != len(tags):
        out.append("tags precisa ser uma lista de textos sem repetição")
    if out:
        return out
    out += [f"{f} não pode ficar vazio" for f in REQUIRED_TEXT if not card[f].strip()]
    if card["kind"] not in KINDS:
        out.append(f"kind {card['kind']!r} fora da lista: {', '.join(KINDS)}")
    if not SLUG.fullmatch(card["module"]):
        out.append(f"module {card['module']!r} não é um nome curto em minúsculas")
    head, tail = f"{card['module']}/{card['kind']}/", f"@{card['version']}" if card["version"] else ""
    name = card["id"][len(head):len(card["id"]) - len(tail)]
    if not card["id"].startswith(head) or not card["id"].endswith(tail) or not NAME.fullmatch(name):
        out.append(f"id {card['id']!r} não é {head}<nome>{tail}")
    if card["owner"] and not SLUG.fullmatch(card["owner"]):
        out.append(f"owner {card['owner']!r} não é um canal, «{FREE}» nem «{USER}»")
    for f in ("source", "preview"):
        # The user's voice is never a file of the library, whoever the card says it belongs to.
        if _in_voices(card[f]) or (card[f] and card["owner"] == USER):
            out.append(f"{f} aponta para um arquivo do usuário: a ficha da voz não leva caminho")
    return out + _approval(card["approval"])


def _approval(approval) -> list[str]:
    if approval is None:
        return []
    if not isinstance(approval, dict) or set(approval) != set(APPROVAL_FIELDS):
        return [f"approval é null ou {{{', '.join(APPROVAL_FIELDS)}}}"]
    out = [f"approval.{f} precisa de texto" for f in APPROVAL_FIELDS
           if not isinstance(approval[f], str) or not approval[f].strip()]
    if not out:
        try:
            if dt.date.fromisoformat(approval["date"]).isoformat() != approval["date"]:
                raise ValueError
        except ValueError:
            out.append(f"approval.date {approval['date']!r} não é AAAA-MM-DD")
    return out

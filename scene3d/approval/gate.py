"""What still holds in an approval file, and the delivery gate (docs/index.html#cenario-3d-aprovacao).

An approval holds while the room's takeHash AND the edit's take (editTake) are the ones it recorded:
a change of the room, of its assets, of the recording or of the take in the edit drops it by
itself. Nothing is ever deleted from the file; status() just says which approvals still match.

The delivery (N7) runs only when some piece approval (scope "piece", N6) matches every room of the
scene as it is now. That approval is what the user gave after seeing the full draft assembled in
the ad; a take approved alone at a preview level is not enough for the delivery. Synthetic word times
(validate/edit.py) are refused before any approval is read: nobody heard them.
"""
from __future__ import annotations

from pathlib import Path

from scene3d.validate.edit import synthetic_words

from .contract import ApprovalError, default_path, load_approval


def _holds(entry: dict, cur: dict | None) -> bool:
    return cur is not None and entry["takeHash"] == cur["takeHash"] and entry["editTake"] == cur["editTake"]


def status(approval: dict, current: dict) -> dict:
    """{"takes": {room: [approval with "holds", newest first]}, "pieces": [piece with "holds" and
    "stale" (rooms that changed or are missing)], "deliverable": bool}."""
    takes: dict = {r: [] for r in current}
    pieces = []
    for a in approval["approvals"]:
        if a["scope"] == "take":
            takes.setdefault(a["room"], []).insert(0, {**a, "holds": _holds(a, current.get(a["room"]))})
        else:
            listed = {t["room"]: t for t in a["takes"]}
            stale = [r for r in current if r not in listed or not _holds(listed[r], current[r])]
            stale += [r for r in listed if r not in current]
            pieces.insert(0, {**a, "holds": not stale, "stale": stale})
    return {"takes": takes, "pieces": pieces, "deliverable": any(p["holds"] for p in pieces)}


def delivery_refusal(document: Path, data: dict, approval_path: Path | None = None) -> tuple[str, str] | None:
    """(code, message) when the delivery must not run; None when an N6 piece approval matches."""
    from .hashes import from_render_input
    words = (data.get("words") or {}).get("path")
    if words and synthetic_words(Path(words)):
        return ("words.synthetic", f"a entrega (N7) não aceita palavras sintéticas ({words}): os eventos de luz "
                                   "precisam cair na fala ouvida. Use o words.json do build do anúncio")
    path = Path(approval_path) if approval_path else default_path(document)
    if not path.is_file():
        return ("approval.missing", f"a entrega (N7) só roda depois que o usuário aprova a peça inteira no N6; "
                                    f"não há {path}. Registre com python -m scene3d.approval record --piece "
                                    "quando ele aprovar de verdade")
    try:
        approval = load_approval(path)
    except (ApprovalError, OSError, ValueError) as e:
        return ("approval.invalid", str(e))
    st = status(approval, from_render_input(data))
    if st["deliverable"]:
        return None
    if not st["pieces"]:
        return ("approval.missing", f"{path} não tem aprovação da peça inteira (N6); a entrega espera por ela")
    latest = st["pieces"][0]
    return ("approval.stale", "a peça mudou depois da aprovação de " + latest["at"] + ": "
            + ", ".join(latest["stale"]) + " diferem do aprovado. Mostre a peça de novo (N6) e registre a "
            "aprovação nova; aprovar não autoriza publicar")

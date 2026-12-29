"""The door of the Cenário 3D for the vertical ad: what `verticalad/` may use of it (docs/index.html#arquitetura-fronteiras).

The ad imports only this file; the room itself it asks for by the command, `python -m scene3d.render`. The door the other way is
verticalad/scripts/montagem/for_scene3d.py. Each name opens its file only when somebody asks for it, so an ad without a 3D room
never loads the validator. The checker (scripts/boundaries.py) refuses any other file of scene3d in the ad."""
import importlib

_DOOR = {      # name here -> file of scene3d it comes from
    # the scene document, valid against the edit that times it, and the edit as the scene reads it
    "validate_file": "validate.document", "load_edit": "validate.edit",
    # the push-in: how much the person on a mark grows, in the whole take and frame by frame
    "layer_gain": "validate.moves", "layer_zoom": "validate.moves",
    # the credit of the CC BY assets a scene shows
    "credit_entries": "library.credits", "scene_asset_ids": "library.credits", "write_credits": "library.credits",
}
__all__ = list(_DOOR)


def __getattr__(name):
    if name not in _DOOR:
        raise AttributeError(f"scene3d.for_ad não tem {name!r}; a porta tem {', '.join(_DOOR)}")
    return getattr(importlib.import_module(f"scene3d.{_DOOR[name]}"), name)

"""The door of the vertical ad for the Cenário 3D: what `scene3d/` may use of it (docs/index.html#arquitetura-fronteiras).

The room reads the person's layer, the colour and the caption through the ad's own code on purpose: the layer geometry (normalized
size, scale rounded to even pixels, `alpha` levels, the matte frame offset, the intro lead of the first take), the `grade` and the
contact shadow have one source of truth, and a copy there would drift. Only scene3d/person/adlink.py opens this file, and the
checker (scripts/boundaries.py) refuses any other file of the ad there. The door the other way is scene3d/for_ad.py.

Each name opens its file only when somebody asks for it: a command of the room that does not look at the person loads none of the ad."""
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder, scheduler/ and the repository on sys.path)

_DOOR = {      # name here -> file of the ad it comes from, with «:its name there» when that one says nothing from outside
    # the edit, by the rules of the ad
    "load_edit": "adlib", "apply_defaults": "adlib", "OVERLAY_COLORS": "adlib",
    # where each cut-out layer goes on the frame
    "layer_plans": "layer_plan", "feather_edges": "layer_plan", "lead_frames": "layer_plan",
    # the colour: the rules of `grade` and its filters
    "validate_grade": "ad_grade", "grade_filters": "adcolor:finished",
    # the contact shadow, how lit the person is and the push-in of the camera
    "contact_settings": "contact_shadow:settings", "contact_shadow": "contact_shadow:shadow", "find_feet": "contact_shadow",
    "luma": "scene_light", "LayerMove": "scene_move", "full_frame": "scene_move",
    # the caption: its groups, the head it stays away from and the contrast with the background
    "read_captions": "capgroups:read", "person_boxes": "capface",
    "region_stats": "capcontrast", "combine_stats": "capcontrast:combine", "contrast_issue": "capcontrast:issue",
    # the words of a take on the times Whisper heard, and their place in the cache. Only the pilot, which makes a whole ad, asks for these
    "parse_marked_text": "speech", "align_text": "speech", "shared_words": "take_speech",
    # what the plate does, for the test that compares a board with it
    "GRADES": "ad_grade", "take_filter_parts": "plate_filters",
}
__all__ = list(_DOOR)


def __getattr__(name):
    if name not in _DOOR:
        raise AttributeError(f"for_scene3d não tem {name!r}; a porta tem {', '.join(_DOOR)}")
    home, _, there = _DOOR[name].partition(":")
    return getattr(importlib.import_module(home), there or name)

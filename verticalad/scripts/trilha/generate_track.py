"""A generated track (python -m audio clima) that covers one ad exactly: its duration is the total of the edit, and its drop falls on an anchor word.

  .venv/Scripts/python.exe verticalad/scripts/trilha/generate_track.py --mood punchy --edit EDIT.json --work artifacts/vertical-ad/<slug>/build
       [--drop-on R1:IRISAC] (--out OUT.wav | --register [--dir Clips/_trilhas] [--id ID]) [--json]
  reajuste, the track of another cut of the ad with the length of this one: ... --from-track <id|file.wav> --edit EDIT.json --work DIR ...

Every other option is of the generator (--help shows them). The anchor goes into the licence note («Âncora da virada: <anchor>») and the catalog (dropOn),
where music.py apply finds it. For a track that follows no edit, call the generator itself.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder, scheduler/ and the repository on sys.path)
import ad_files  # noqa: E402
import ad_timing  # noqa: E402
import adlib  # noqa: E402
import audio  # noqa: E402


def edit_fit(edit: str, work: str, drop_on: str | None, inherited: str | None = None) -> tuple[float, float, str]:
    """(duration, drop time, anchor) of a built edit: the track then covers the video exactly.
    Anchor: --drop-on > the edit's music.dropOn > `inherited` (the original's, --from-track) > the
    last take, the same order as music.py apply. An inherited anchor that is not in this edit is an
    error (ValueError): it belongs to another cut."""
    ed = adlib.load_edit(edit)
    ad_timing.load_timing(ed, Path(work).resolve())
    spec = drop_on or (ed.data.get("music") or {}).get("dropOn") or inherited or ed.takes[-1].id
    try:
        at = adlib.resolve(ed, spec)
    except (KeyError, IndexError, ValueError) as e:
        if spec != inherited or drop_on or (ed.data.get("music") or {}).get("dropOn"):
            raise
        raise ValueError(f"the original's drop anchor {spec!r} does not resolve in this edit ({e}); pass --drop-on") from None
    return float(ed.total), float(at), spec


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, add_help=False, allow_abbrev=False)
    ap.add_argument("-h", "--help", action="store_true", help="this text and the options of the generator")
    ap.add_argument("--edit", help="edit.json of the ad")
    ap.add_argument("--work", help="its build folder, with timing.js")
    args, rest = ap.parse_known_args()
    if args.help:
        print(__doc__)
        return audio.generate_track(["--help"])
    if not args.edit or not args.work:
        ap.error("--edit and --work are required: without an ad to follow, use «python -m audio clima»")
    return audio.generate_track(rest, folder=ad_files.TRACKS, fit=lambda drop_on, inherited: edit_fit(args.edit, args.work, drop_on, inherited))


if __name__ == "__main__":
    sys.exit(main())

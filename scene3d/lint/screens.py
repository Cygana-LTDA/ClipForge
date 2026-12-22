"""N0 with the live screens: does the video of a screen break the flash rule?

The measure is scene3d/render/screens.flash_forecast, which reads the video, so like lint/cutout.py it
runs from the command line and only where the file is; a missing video is said and nothing fails here
(the render command refuses it). Every range render measures the finished frames again.
"""
from __future__ import annotations

from pathlib import Path

from scene3d.validate.screen import screens_of

from .geometry import MESSAGES, Finding, LintReport
from .projection import camera_at

CODE = "flash.screen"


def lint_screens(scene, report: LintReport, document: Path) -> None:
    """Appends one check per live screen, and a finding when its video flashes too much."""
    if not any(screens_of(r.data) for r in scene.rooms):
        return
    from scene3d.render.screens import ScreenError, flash_forecast
    from . import dolly
    paths = dolly.scene_paths(scene)
    rooms = {r.id: r for r in scene.rooms}
    try:
        rows = flash_forecast(scene, Path(document), lambda room, k: camera_at(scene.data["camera"], k, room.frames,
                                                                               path=paths.get(room.id)))
    except (ScreenError, OSError) as e:
        report.checks.append(("vídeo das telas: regra de flash", "aviso", f"não medido, {e}"))
        return
    for row in rows:
        room, worst = rooms[row["room"]], row["worst"]
        name = f"sala {room.id}, {row['prop']}: flash no vídeo da tela"
        if worst is None:
            report.checks.append((name, "ok", f"a tela ocupa até {row['areaPx']} px²"))
            continue
        detail = f"{worst.flashes:g} flashes em 1 s"
        report.findings.append(Finding(CODE, room.id, room.take, row["prop"], worst.frame,
                                       min(room.end_frame, worst.frame + scene.fps) - 1, int(worst.flashes), detail))
        report.checks.append((name, "aviso", f"{MESSAGES[CODE]} ({detail})"))

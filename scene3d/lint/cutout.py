"""N0 with the recording: are the feet of the cut-out on the floor mark?

The rest of N0 projects a planned figure and never opens a video. This check reads some frames of the
take's matte (scene3d/person/fit.py), so it runs only from the command line and only where the matte
is already on this machine; without it the line says so and nothing fails. The fix is
`python -m scene3d.person fit` (docs/index.html#cenario-3d-encaixe).
"""
from __future__ import annotations

from scene3d.person import fit
from scene3d.person.footage import cast_footage
from scene3d.validate import moves

from .geometry import Finding, LintReport

CODE = "person.feet_off_mark"
MESSAGE = "os pés do recorte ficam longe da marca, e a sombra vai junto com eles"


def lint_cutouts(scene, report: LintReport, overrides: dict | None = None) -> None:
    """Appends one check per person in layer mode, and a finding when the feet are off the mark."""
    if not moves.holds_layer(scene.data["camera"]):
        return                                            # no plane, no mark to stand on (person/placement.py)
    frames = {r.id: (r.start_frame, r.end_frame - 1) for r in scene.rooms}
    for cf in cast_footage(scene, overrides):
        if cf.mode != "layer":
            continue
        name = f"sala {cf.room}, {cf.slot}: pés do recorte na marca"
        if cf.footage is None:
            report.checks.append((name, "ok", f"não medido, {cf.reason}"))
            continue
        try:
            m = fit.measure(cf.footage)
            off = fit.off_mark(scene.data["camera"], cf, m)
        except (ValueError, RuntimeError, OSError) as e:       # an unreadable matte is not a wrong place
            report.checks.append((name, "aviso", f"não medido, {e}"))
            continue
        if off is None:
            report.checks.append((name, "ok", ""))
            continue
        detail = fit.describe(off)
        first, last = frames[cf.room]
        report.findings.append(Finding(CODE, cf.room, cf.take, cf.slot, first, last, off["px"], detail))
        report.checks.append((f"aviso {CODE}", "aviso", f"sala {cf.room}, {cf.slot}: {MESSAGE} ({detail}); "
                              f"python -m scene3d.person fit --take {cf.take} encaixa a camada"))

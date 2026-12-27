"""`camera` of the scene document: the rig and its fields, and the path of the lateral dolly.

The rigs that move without a pillar (push-in, orbit) have their own numbers and path in moves.py.
"""
from __future__ import annotations

from . import moves
from . import registry as R
from .fields import Checker, is_number
from .issues import Issues, pointer
from .scene import ResolvedScene


def check_camera(c: Checker, data: dict) -> None:
    if "camera" not in data:
        return
    camera = data["camera"]
    if not isinstance(camera, dict):
        c.iss.error("type.invalid", "/camera", "precisa ser objeto")
        return
    rig = camera.get("rig")
    if rig not in R.RIGS:
        if "rig" not in camera:
            c.iss.error("field.required", "/camera/rig", "campo obrigatório 'rig'")
        else:
            c.iss.error("ref.rig_unknown", "/camera/rig", f"{rig!r} não é um de: {', '.join(R.RIGS)}")
        return
    spec = R.RIGS[rig]
    c.fields(camera, {"rig", *spec["required"], *spec["optional"]}, set(spec["required"]), "/camera")
    if not spec["available"]:
        # A registered rig whose builder and lint do not exist yet (registry.RIGS): refused here,
        # before any input or queue turn, with the same code the builder uses (builder/run.py).
        # Every rig is available since F3; the check stays for the next rigs (docs/pendencias.md) and is
        # covered by a unit test with a registered rig, since no fixture can name one today.
        ready = ", ".join(r for r, sp in R.RIGS.items() if sp["available"])
        c.iss.error("camera.rig_not_available", "/camera/rig",
                    f"o rig {rig!r} entra na {spec.get('phase', 'próxima fase')} e ainda não tem construtor "
                    f"nem lint; use um de: {ready}")
    c.number(camera, "height", "/camera", *R.CAMERA_HEIGHT_RANGE_M)
    c.number(camera, "focal", "/camera", *R.FOCAL_RANGE_MM)
    c.number(camera, "distance", "/camera", *R.CAMERA_DISTANCE_RANGE_M)
    c.number(camera, "x", "/camera", -20.0, 20.0)
    c.number(camera, "tilt", "/camera", *R.CAMERA_TILT_RANGE_DEG)
    c.enum(camera, "speed", "/camera", R.CAMERA_SPEEDS)
    c.enum(camera, "hiddenCut", "/camera", R.HIDDEN_CUTS)
    if rig == "dolly-lateral":
        _check_dolly_fields(c, camera)
    moves.check_fields(c, camera)


def _check_dolly_fields(c: Checker, camera: dict) -> None:
    # F3: the dolly camera stands outside the rooms, in front of their open fourth
    # walls, so the partition can come forward and end in the pillar (scene3d.lint.dolly)
    d = camera.get("distance")
    if is_number(d) and R.CAMERA_DISTANCE_RANGE_M[0] <= d < R.DOLLY["minDistance"]:
        c.iss.error("value.out_of_range", "/camera/distance",
                    f"no deslize lateral a câmera fica fora das salas: distance >= {R.DOLLY['minDistance']} m")
    c.number(camera, "inset", "/camera", *R.DOLLY["insetRange"])
    c.number(camera, "pillarWidth", "/camera", *R.DOLLY["pillarWidthRange"])


def check_dolly_path(iss: Issues, scene: ResolvedScene) -> bool:
    """Hard rules of the lateral dolly (F3, docs/index.html#cenario-3d-pilastra), on the projection of every frame:

    - more than one room needs the pillar: without it, the frames near a cut would show the
      neighbour room, which neither the render (one room per Blender session) nor the take hash
      covers (scene3d.lint.dolly);
    - the camera path of a room must move left to right (a room narrower than twice the inset
      has no path);
    - the pillar covers every cut for at least registry.PILLAR_MIN_COVER_FRAMES frames in a row,
      with registry.PILLAR_MIN_SIDE_FRAMES on each side of it (numbers and reason in the registry).
    Never repaired: the message says what to change (pillarWidth, the room width or the take).
    True when they hold, and for every other rig."""
    camera = scene.data["camera"]
    if camera["rig"] != "dolly-lateral":
        return True
    from scene3d.lint import dolly        # lazy: scene3d.lint imports this package
    paths = dolly.layout(camera, [(r.id, r.data["size"], r.frames) for r in scene.rooms])
    if len(paths) > 1 and camera.get("hiddenCut") != "pillar":
        iss.error("camera.hidden_cut_required", "/camera/hiddenCut",
                  "várias salas no deslize precisam da pilastra (hiddenCut: pillar): sem ela os quadros "
                  "perto do corte mostrariam a sala vizinha, que o render do take não monta")
        return False
    ok = True
    for pth, r in zip(paths, scene.rooms):
        if pth.x1 <= pth.x0:
            iss.error("camera.path_invalid", pointer("rooms", r.index, "size"),
                      f"a sala {r.id!r} tem {pth.size[0]:g} m de largura: com inset de "
                      f"{dolly.params(camera)['inset']:g} m o deslize não anda (diminua camera.inset)")
            ok = False
    if not ok:
        return False
    for cut in dolly.cuts(camera, paths):
        if (cut.cover >= R.PILLAR_MIN_COVER_FRAMES and cut.cover_before >= R.PILLAR_MIN_SIDE_FRAMES
                and cut.cover_after >= R.PILLAR_MIN_SIDE_FRAMES):
            continue
        fps = scene.fps
        iss.error("camera.pillar_short", pointer("rooms", cut.index + 1),
                  f"a pilastra entre {cut.left!r} e {cut.right!r} cobre {cut.cover_before} quadro(s) antes do "
                  f"corte e {cut.cover_after} depois; a regra pede {R.PILLAR_MIN_COVER_FRAMES} seguidos, "
                  f"{R.PILLAR_MIN_SIDE_FRAMES} de cada lado (câmera a {cut.speed_before * fps:.2f} e "
                  f"{cut.speed_after * fps:.2f} m/s). Alargue camera.pillarWidth, estreite as salas ou "
                  "alongue os takes")
        ok = False
    return ok

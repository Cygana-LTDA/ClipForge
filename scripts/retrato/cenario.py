"""The Cenário 3D without Blender: what the render would receive, every cache key, the person beside the room and what the ad asks of it (steps 3 and 5)."""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import numpy as np

from .caderno import digest, written
from .chaves import environment, files, refused
from .entradas import opened
from .tarefas import task

PROFILES = ("N1", "N2", "N3", "N4", "N5", "N6", "N7")
PUSH = {"rig": "push-in", "height": 1.35, "focal": 26, "distance": 1.1, "travel": 0.5}


def pilot(book, name: str = "piloto", change=None) -> Path:
    """The pilot with its recording, in a folder that may be written. `change` edits the scene document before anybody reads it."""
    folder = opened(book.inputs, "piloto", book.work / name)
    book("media_cache").set_root(folder / "va-cache")
    if change:
        path = folder / "scene.json"
        scene = json.loads(path.read_text(encoding="utf-8"))
        change(scene)
        path.write_text(json.dumps(scene, ensure_ascii=False, indent=1), encoding="utf-8")
    return folder


def cast(**fields):
    def change(scene: dict) -> None:
        scene["rooms"][0]["cast"][0].update(fields)
    return change


def pushed(scene: dict) -> None:
    cast(contactShadow=True)(scene)
    scene["camera"] = PUSH


def fronted(scene: dict) -> None:
    cast(contactShadow={"strength": 0.7})(scene)
    scene["rooms"][0]["props"].append({"id": "balcao", "procedural": "balcao", "at": [1.2, 0.0, -0.9], "front": True})


VERSIONS = {"como é": None, "com sombra e luz": cast(contactShadow=True, relight=True), "câmera que chega": pushed, "móvel na frente": fronted}


def footage_entries(book, seen: list):
    """The `people` of build_render_input, without cutting the PNG sequence: only what decides the pixels."""
    material, cast_footage = book("s3_footage", "material", "cast_footage")

    def people(scene) -> list:
        for cf in cast_footage(scene, None):
            seen.append(cf)
        return [{"room": cf.room, "slot": cf.slot, "mode": cf.mode, "material": material(cf, scene.data["camera"]),
                 "sequence": {"path": str(book.work / "sequencia.json"), "sha256": "0" * 64}} for cf in seen if cf.footage is not None]
    return people


@task("cenario/render", seconds=10, mib=190)
def render_input(book) -> None:
    """a entrada do render em cada nível, e a chave de cada quadro, trecho, máscara, luz e sequência da pessoa"""
    build = book("s3_build_input", "build_render_input")
    frame_key, for_key = book("s3_resolve", "frame_cache_key", "profile_for_key")
    chunk_key, mask_key, light_key = book("s3_pipeline", "chunk_key"), book("s3_masks", "key"), book("s3_relight", "key")
    sequence_key = book("s3_sequence", "sequence_key")
    for version, change in VERSIONS.items():
        folder = pilot(book, version.replace(" ", "-"), change)
        for profile in PROFILES if change is None else ("N6",):
            seen, budgets = [], {}
            made = build(folder / "scene.json", profile, output_dir=folder / "render", words_path=folder / "words.json", check_files=False,
                                                   people=footage_entries(book, seen), room_budgets=budgets, **({"frames": [0, 48]} if profile in ("N1", "N3", "N4") else {"range_": [0, 48]} if profile == "N5" else {}))
            case = f"{version}/{profile}"
            # The edit names the recording by its whole path, so its sum is another in each folder: the text has the edit itself instead.
            said = written(folder / "edit.json")
            book.text(f"{case}/entrada", {**made, "edit": {**made["edit"], "sha256": said if made["edit"]["sha256"] == digest((folder / "edit.json").read_bytes()) else "não é a do edit"}})
            book.text(f"{case}/orçamento", budgets)
            book.text(f"{case}/perfil da chave", for_key(made["profile"]))
            for room in made["rooms"]:
                take = room["takeHash"]
                book.key(f"{case}/{room['id']}/sala", take)
                book.key(f"{case}/{room['id']}/quadro", frame_key(take, made["profile"], 7))
                book.key(f"{case}/{room['id']}/trecho", chunk_key(take, made["profile"], 0, 48, "libx264", "previa"))
                if profile == "N6":
                    book.key(f"{case}/{room['id']}/máscara", mask_key(take))
                    book.key(f"{case}/{room['id']}/luz", light_key(take))
            if profile == "N6":
                book.text(f"{case}/pessoas", [{f: v for f, v in dataclasses.asdict(cf).items()} for cf in seen])
                for person in made["people"]:
                    for mode in ("layer", "card"):
                        book.key(f"{case}/sequência {mode}", sequence_key(person["material"], mode))


@task("cenario/documentos", seconds=1, mib=30)
def documents(book) -> None:
    """os documentos de sala de exemplo: o que a validação e a conferência de enquadramento respondem"""
    validate = book("scene3d_document", "validate_file")
    lint = book("s3_geometry", "lint_scene")
    entries, ids, write = book("scene3d_credits", "credit_entries", "scene_asset_ids", "write_credits")
    root = book.code.file("scene3d fixtures")
    found = sorted([*(p for p in (root / "documents" / "valid").glob("*.json") if ".expected" not in p.name), *(root / "e2e").glob("*.json"), book.code.file("scene3d pilot") / "scene.json"])
    if len(found) < 8:
        raise RuntimeError(f"só achei {len(found)} documentos de sala")
    for path in found:
        name = path.parent.name + "/" + path.stem
        result = validate(path)
        book.text(f"{name}/avisos", {"vale": result.valid, "avisos": [vars(i) if hasattr(i, "__dict__") else str(i) for i in result.issues]})
        if not result.valid:
            continue
        scene = result.resolved
        report = lint(scene)
        book.text(f"{name}/conferência", [repr(f) for f in report.findings] + [list(c) for c in report.checks])
        used = ids(scene)
        credit = entries(scene.library, used)
        book.text(f"{name}/créditos", {"peças": used, "créditos": credit, "arquivo": (lambda p: p and written(p))(write(book.work / f"{path.stem}.txt", credit))})


@task("cenario/anuncio", seconds=1, mib=30)
def asked_by_the_ad(book) -> None:
    """o que o anúncio pergunta à sala: quadros, comando do render, palavras, aproximação e aprovação"""
    folder = pilot(book)
    said = json.loads((folder / "edit.json").read_text(encoding="utf-8"))
    said["sources"]["SALA"] = {"kind": "scene3d", "document": "scene.json", "profile": "N6"}
    (folder / "edit.json").write_text(json.dumps(said, ensure_ascii=False), encoding="utf-8")
    ed = book("adlib", "load_edit")(folder / "edit.json")
    resolve, frames, command, uses, credits, status = book("scene3d_source", "resolve_scene3d", "scene3d_frames", "scene3d_command", "scene3d_uses", "scene3d_credits", "scene3d_status")
    scene = resolve(ed, "SALA")
    end = frames(ed, "SALA", scene)
    book.text("fonte", {"usa": uses(ed, "SALA"), "quadros": end, "vídeo": ed.sources["SALA"].path, "comando": command(ed, "SALA", end, folder / "words.json"), "créditos": credits(scene), "estado": status(ed)})
    load_edit, load_words, synthetic = book("scene3d_edit", "load_edit", "load_words", "synthetic_words")
    info = load_edit(folder / "edit.json")
    book.text("edit lido", dataclasses.asdict(info))
    book.text("palavras", {"tempos": load_words(folder / "words.json", info), "inventadas": synthetic(folder / "words.json")})
    zoom, gain = book("scene3d_moves", "layer_zoom", "layer_gain")
    book.text("aproximação", {"cresce": zoom(PUSH, [0.1, 0.0, -1.5], 40), "ganho": gain(PUSH, [0.1, 0.0, -1.5]), "de mais longe": gain({**PUSH, "distance": 2.0, "tilt": -4}, [0.1, 0.0, -1.5])})
    current, edit_hash = book("s3_approval", "current", "edit_take_hash")
    book.text("aprovação", current(folder / "scene.json", words=folder / "words.json"))
    for name, room in {"sem sala": None, "com sombra": {"cast": [{"contactShadow": True}]}, "com luz": {"cast": [{"relight": True}]}}.items():
        book.key(f"aprovação/{name}", edit_hash(folder / "edit.json", "R1", room))


@task("cenario/pessoa", seconds=30, mib=210)
def person(book) -> None:
    """a pessoa ao lado da sala: camada, sombra, luz, máscara, aproximação, medidas, conferências e cor do anúncio"""
    folder = pilot(book, "piloto", pushed)
    validate = book("scene3d_document", "validate_file")
    cast_footage = book("s3_footage", "cast_footage")
    frames, over, alpha, contact_of, composite = book("s3_composite", "person_frames", "over", "output_alpha", "contact_of", "composite")
    moving = validate(folder / "scene.json").resolved
    walking, = cast_footage(moving, None)
    still_folder = pilot(book, "parado", cast(contactShadow=True))
    scene = validate(still_folder / "scene.json").resolved
    standing, = cast_footage(scene, None)
    if standing.footage is None or walking.footage is None:
        raise RuntimeError(f"o piloto ficou sem a pessoa: {standing.reason or walking.reason}")
    room = np.linspace(60, 220, 640 * 360 * 3).reshape(640, 360, 3).astype(np.uint8)
    mask = np.zeros((640, 360), np.float32)
    mask[430:] = 1
    contact = contact_of(scene, standing)
    leveled = dataclasses.replace(standing.footage, alpha=(40, 220))
    book.text("sombra pedida", contact)
    for name, (f, options) in {"simples": (standing.footage, {}), "com sombra": (standing.footage, {"contact": contact}), "com níveis": (leveled, {"contact": contact}),
                               "no escuro": (standing.footage, {"contact": contact, "gain": (120, 90, 60)}), "atrás do móvel": (standing.footage, {"contact": contact, "mask": mask}),
                               "aproximando": (walking.footage, {"contact": contact})}.items():
        for k in (0, 200):
            book.image(f"composta/{name}/{k:03d}", composite(room, f, k, **options))
    for name, f in (("parada", standing.footage), ("aproximando", walking.footage)):
        for k, a in alpha(f, [5, 250], (270, 480)).items():
            book.image(f"recorte na tela/{name}/{k:03d}", a)
    measure, fit, height, off = book("s3_fit", "measure", "fit", "body_height", "off_mark")
    m = measure(standing.footage)
    camera = scene.data["camera"]
    book.text("medida", {"na gravação": dataclasses.asdict(m), "altura": height(camera, standing), "fora da marca": off(camera, standing, m), "largura filmada": book("s3_fit", "recorded_width")(standing.footage),
                         "encaixe": refused(fit, camera, standing.mark, 1.75, m), "encaixe com escala": refused(fit, camera, standing.mark, 1.75, m, 0.9)})
    follow, start_rows = book("s3_stance", "follow", "start_rows")
    followed, note = follow(standing.footage, camera, standing.mark)
    book.text("pés", {"segue": followed, "aviso": note, "linhas": start_rows(followed, camera, standing.mark) if followed else None})
    shown = alpha(standing.footage, list(range(0, standing.footage.frames, 15)), (270, 480))
    band, face, opinion, contrast = book("s3_caption", "caption_band", "caption_face", "face_opinion", "contrast")
    take = scene.edit.take("R1")
    box = band(take)
    book.text("legenda", {"faixa": box, "rosto": face(shown, box, 0.25, height(camera, standing)), "rosto com a faixa em cima": face(shown, (0, 300, 1080, 900), 0.25),
                          "detector": opinion(composite(room, standing.footage, 0), alpha(standing.footage, [0], (360, 640))[0], (0, 300, 1080, 900)), "contraste": contrast([room], box)})
    from importlib import import_module
    book.text("pés no chão", book("s3_feet", "feet_shadow")(shown, import_module("scene3d.person.placement").figure(camera, standing.mark, 1.75), 1.75, contact))
    edge, folder_footage = book("s3_matte_check", "edge_report", "folder_footage")
    whole, info = folder_footage(still_folder / "gravacao" / "matte", still_folder / "edit.json", "R1")
    book.text("borda do recorte", {"relatório": edge(whole, 40, True), "de": info["schema"], "suaviza": whole.feather})
    moments = book("s3_moments", "person_moments")
    book.text("momentos", moments(shown, height(camera, standing)))
    grade_of, graded = book("s3_colour", "grade_of", "graded")
    for grade in ("neutral", "lotus-dark", None):
        said = json.loads((still_folder / "edit.json").read_text(encoding="utf-8"))
        said.pop("grade", None)
        path = still_folder / f"cor-{grade}.json"
        path.write_text(json.dumps(said | ({"grade": grade} if grade else {})), encoding="utf-8")
        filters = grade_of(path)
        book.text(f"cor/{grade}", filters)
        book.image(f"cor/{grade}/quadro", graded([composite(room, standing.footage, 0)], filters)[0])


@task("cenario/gravacao", seconds=10, mib=870)
def recording(book) -> None:
    """a sequência de PNGs da pessoa, a gravação desenhada e a pasta de trabalho feita de uma gravação"""
    folder = pilot(book, "piloto", cast(contactShadow=True))
    scene = book("scene3d_document", "validate_file")(folder / "scene.json").resolved
    material, cast_footage = book("s3_footage", "material", "cast_footage")
    cf, = cast_footage(scene, None)
    short = {**material(cf, scene.data["camera"]), "frames": 5, "pad": 2, "alpha": [40, 220]}
    prepare = book("s3_sequence", "prepare")
    for mode in ("layer", "card"):
        manifest = prepare(short, cf.footage, mode, root=book.work / "pessoas", log=lambda *_: None)
        book.text(f"sequência/{mode}/manifesto", {k: v for k, v in json.loads(manifest.read_text(encoding="utf-8")).items() if k != "frames"} | {"arquivos": files(manifest.parent)})
        book.text(f"sequência/{mode}/quadros", json.loads(manifest.read_text(encoding="utf-8"))["frames"])
        for name in ("p000000", "p000004"):
            book.png(f"sequência/{mode}/{name}", manifest.parent / f"{name}.png")
    figure_frame, spaced, make = book("s3_synthetic", "figure_frame", "word_times", "make_recording")
    person_ = scene.data["rooms"][0]["cast"][0]
    made = make(book.folder_of("desenhada"), scene.data["camera"], person_["mark"], 1.75, 0.5, "um dois três")
    book.text("desenhada/resumo", made)
    book.text("desenhada/matte.json", json.loads((book.work / "desenhada" / "matte" / "matte.json").read_text(encoding="utf-8")))
    for name in ("raw.mp4", "matte/pha.mp4"):
        book.video(f"desenhada/{name}", book.work / "desenhada" / name, keep=(3,))
    for t in (0.0, 1.3):
        rgb, a = figure_frame(t, made["figure"], [(1.0, 1.5)])
        book.image(f"figura/{t}", np.dstack([rgb, a]))
    book.text("palavras espaçadas", spaced(["um", "dois", "três"], 3.0))
    with environment(CLIPFORGE_RVM_ALLOW_UNKNOWN="1", CLIPFORGE_RVM_MODEL=str(book.inputs / "modelos" / "rvm_mobilenetv3_fp32.onnx")):
        out = book.work / "de uma gravação"
        done = book("s3_recording", "prepare")(out, folder / "gravacao" / "raw.mp4", pilot=book.code.file("scene3d pilot"), take="R1", matte=folder / "gravacao" / "matte", start=1.0, end=6.0, words="synthetic",
                                               log=lambda *_: None)
        book.text("de uma gravação/resposta", done)
        book.text("de uma gravação/arquivos", {n: written(out / n) for n in files(out) if n.endswith((".json", ".js")) and "cache" not in n})

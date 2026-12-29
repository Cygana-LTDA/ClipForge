"""The person: cut out with the real network, found by the face, composed over the screen, the photo or the 3D room (steps 3, 4 and 5).

The real network runs on the CPU over drawn figures (entradas.py): what counts here is that the same figures give the same mask, not that the mask is good."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

from .caderno import decode
from .chaves import files, refused
from .entradas import opened
from .tarefas import task

SILENT = {"log": lambda *_: None}


def matte_case(book, name: str, made: dict, keep: tuple[int, ...]) -> None:
    book.text(f"{name}/matte.json", made["info"])
    book.key(f"{name}/chave", Path(made["json"]).stem)
    book.video(f"{name}/pessoa", made["fgr"], keep=keep[:1])
    book.video(f"{name}/recorte", made["pha"], keep=keep, kind="gray")


@task("pessoa/recorte-retrato", seconds=35, mib=2300)
def tall(book) -> None:
    """a rede de verdade num vídeo em pé: aquecimento, corte no meio, imagem repetida e a pasta que a pessoa aponta"""
    matte_frames, link_into, read, preview, to_end, cuts, warm = book("matte", "matte_frames", "link_into", "read_matte_folder", "preview", "frames_to_end", "detect_cuts", "warm_frames")
    raw = book.inputs / "brutos"
    made = matte_frames(raw / "retrato.mp4", 0.5, 8, **SILENT)
    matte_case(book, "em pé", made, (0, 7))
    book.text("em pé/de novo", matte_frames(raw / "retrato.mp4", 0.5, 8, **SILENT)["cached"])
    matte_case(book, "com corte", matte_frames(raw / "corte.mp4", 0.8, 10, warmup=0.2, **SILENT), (0, 9))
    matte_case(book, "sem procurar corte", matte_frames(raw / "corte.mp4", 0.8, 8, warmup=0.0, cuts=[], **SILENT), (7,))
    folder = link_into(made, book.work / "pasta")
    book.text("pasta/arquivos", files(folder))
    book.text("pasta/lida", read(folder))
    book.text("pasta/já ocupada", refused(link_into, made, folder))
    book.text("pasta/sem recorte", refused(read, book.folder_of("vazia")))
    seen = preview(folder)
    book.text("previa/dados", {k: v for k, v in seen.items()})
    book.video("previa/filme", seen["mp4"])
    book.png("previa/folha", seen["png"], "rgb24")
    book.text("até o fim", {name: to_end(raw / name, 0.5, fps) for name, fps in (("retrato.mp4", 30), ("paisagem.mp4", 24), ("hlg.mp4", 30))})
    book.text("cortes", {f"{name} {a}-{b} {t}": cuts(raw / name, a, b, t) for name, a, b, t in (("corte.mp4", 0.0, 2.0, 8.0), ("corte.mp4", -1.0, 0.5, 8.0), ("corte.mp4", 0.0, 2.0, 95.0), ("retrato.mp4", 0.0, 2.0, 8.0))})
    book.text("aquecimento", [warm(2.0, 1.0, []), warm(0.4, 1.0, []), warm(2.0, 1.0, [1.5]), warm(2.0, 1.0, [2.0]), warm(2.0, 1.0, [2.5], 24)])


@task("pessoa/recorte-outros", seconds=26, mib=2200)
def other(book) -> None:
    """a rede num vídeo deitado de 24 fps, num HDR de 60 fps, num girado, com outra medida, e na foto"""
    matte_frames, matte_still, is_still, still_png = book("matte", "matte_frames", "matte_still", "is_still", "still_png")
    raw = book.inputs / "brutos"
    matte_case(book, "deitado a 24", matte_frames(raw / "paisagem.mp4", 0.25, 5, fps=24, warmup=0.2, **SILENT), (4,))
    matte_case(book, "deitado a 30", matte_frames(raw / "paisagem.mp4", 0.25, 8, warmup=0.2, **SILENT), (7,))
    matte_case(book, "hdr", matte_frames(raw / "hlg.mp4", 0.2, 5, tonemap=True, warmup=0.1, **SILENT), (4,))
    matte_case(book, "girado e menor", matte_frames(raw / "girado.mp4", 0.1, 4, width=540, ratio=0.4, warmup=0.1, **SILENT), (3,))
    for name, options in {"foto": {}, "foto sem níveis": {"levels": None, "passes": 2, "width": 540}}.items():
        made = matte_still(raw / "foto.png", **options)
        book.key(f"{name}/chave", Path(made["png"]).stem)
        book.png(name, made["png"])
    book.png("foto aberta", still_png(raw / "foto.png", book.work / "aberta.png"), "rgb24")
    book.text("o que é foto", {n: is_still(n) for n in ("a.HEIC", "a.png", "a.mov", "a")})
    # A cut without enough frames is refused, and nothing of it stays in the cache.
    book.text("bruto que acaba antes", refused(matte_frames, raw / "girado.mp4", 0.9, 30, warmup=0.0, **SILENT))


@task("pessoa/mascara-edicao", seconds=28, mib=650)
def editing(book) -> None:
    """a máscara de cor da Edição (worker/matting/person.py), em pé, deitada, com corte e sem quadro nenhum"""
    program, folder = book.code.file("person.py"), book.folder_of("mascaras")
    for name, base, start, end, size, seek in (("retrato.mp4", "1/15360", 7680, 12800, "720x1280", 0.0), ("paisagem.mp4", "1/12288", 6144, 9216, "1280x720", 0.0),
                                               ("corte.mp4", "1/15360", 12800, 17920, "360x640", 0.0), ("retrato.mp4", "1/15360", 9_000_000, 9_100_000, "360x640", 0.0)):
        out = folder / f"{Path(name).stem}-{start}.nut"
        done = subprocess.run([sys.executable, str(program), str(book.inputs / "brutos" / name), str(out), "--stream", "0", "--time-base", base, "--from-pts", str(start), "--to-pts", str(end),
                               "--size", size, "--seek", str(seek)], capture_output=True, text=True, encoding="utf-8")
        case = f"{Path(name).stem} de {start}"
        book.text(f"{case}/resposta", {"saiu": done.returncode, "disse": done.stdout, "reclamou": done.stderr[-400:]})
        if out.exists():
            book.video(case, out, keep=(0,), kind="gray")
            packets = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "packet=pts:stream=time_base", "-of", "json", str(out)], capture_output=True, text=True, check=True).stdout
            book.text(f"{case}/tempos", json.loads(packets))


# ------------------------------------------------------------------ the face and the areas of the screen

@task("pessoa/rosto", seconds=37, mib=1300)
def face(book) -> None:
    """onde está o rosto, em cada tipo de gravação e pelo edit, as tiras do olhar, a boca e a prévia"""
    raw = book.inputs / "brutos"
    auto, track, resolve, probe, grab, detect, locate = book("face", "auto_face", "auto_face_track", "resolve_face", "probe_frame", "grab_frames", "detect_face", "locate_face")
    for name, (a, b) in {"retrato.mp4": (0.0, 4.0), "paisagem.mp4": (0.2, 2.8), "hlg.mp4": (0.0, 1.0), "girado.mp4": (0.0, 1.0), "camera-anda.mp4": (0.0, 3.0), "sem-rosto.mp4": (0.0, 1.5),
                         "corte.mp4": (0.0, 5.0)}.items():
        book.text(f"achado/{name}", auto(str(raw / name), a, b))
        book.text(f"medida/{name}", probe(str(raw / name)))
    book.text("depois do fim", auto(str(raw / "retrato.mp4"), 9.0, 12.0))
    book.text("caminho", track(str(raw / "camera-anda.mp4"), 0.0, 3.0, block=1.0))
    book.text("caminho sem rosto", track(str(raw / "sem-rosto.mp4"), 0.0, 1.5))
    source, window = str(raw / "retrato.mp4"), (0.0, 3.0)
    edits = edits_for(book)
    asked = {"nada": {}, "manual": {"face": "540,690"}, "manual com medida": {"face": "540,690", "window": window, "measure_size": True}, "manual longe": {"face": "60,1800", "window": window, "measure_size": True},
             "automático": {"window": window}, "automático desligado": {"window": window, "auto": False}, "manual fora": {"face": "2000,1"}, "manual torto": {"face": "a"},
             **{f"pelo edit {n}": {"edit": str(p), "window": window} for n, p in edits.items()}, "pelo edit, outro trecho": {"edit": str(edits["v2"]), "take": "R2"}, "pelo edit, trecho que não há": {"edit": str(edits["v2"]), "take": "R9"}}
    for name, options in asked.items():
        book.text(f"resolvido/{name}", refused(resolve, source, **options) if "fora" in name or "torto" in name or "não há" in name else resolve(source, **options))
    book.text("resolvido/pelo edit deitado", resolve(str(raw / "paisagem.mp4"), edit=str(edits["v2"])))
    frames = grab(source, [0.2, 0.8, 1.4], 180)
    book.image("quadros para medir", frames)
    book.text("detectado", {"detect_face": detect(frames), "sem relativo": detect(frames, relative=False), "locate_face": locate(frames), "vazio": detect(np.zeros((3, 320, 180, 3), np.uint8))})
    strip_box, strip_filter, write_strip, mouth, span, write_preview, burst = book("face", "strip_box", "strip_filter", "write_strip", "mouth_motion", "span_mean", "write_preview", "burst_times")
    found = resolve(source, window=window)
    boxes = {"medido": strip_box(found["x"], found["y"], 1080, 1920, face_size=found["size"]), "sem medida": strip_box(540, 690, 1080, 1920), "no canto": strip_box(5, 1900, 1080, 1920, fraction=0.3)}
    book.text("tiras/caixas", boxes)
    book.text("tiras/filtros", [strip_filter(boxes["medido"], 12), strip_filter(boxes["no canto"], 3, 2.0, 96, 2, True)])
    book.png("tiras/retrato", write_strip(source, 0.0, 2.5, boxes["medido"], book.work / "tira.png"), "rgb24")
    book.png("tiras/hdr", write_strip(str(raw / "hlg.mp4"), 0.0, 1.0, boxes["sem medida"], book.work / "tira-hdr.png", hdr=True), "rgb24")
    series = mouth(source, 0.0, 3.0, found, 1920)
    book.text("boca", series)
    book.text("boca/trechos", [span(series, 0.5, 1.5), span(series, 0.501, 0.502), span(series, 0.0, 9.0, "raw")])
    book.png("prévia", write_preview(source, 1.0, found, book.work / "previa.png"), "rgb24")
    book.png("prévia sem rosto", write_preview(source, 1.0, {"x": None}, book.work / "previa-sem.png"), "rgb24")
    book.text("momentos", [burst(0, 4), burst(1, 1.5), burst(0, 60, 5)])


def edits_for(book) -> dict[str, Path]:
    raw = (book.inputs / "brutos").as_posix()
    common = {"schema": "clipforge.vertical-ad-edit", "brand": "pixel", "fps": 30, "title": "t", "intro": {"seconds": 0}, "endCard": {"seconds": 1}, "overlay": {"timeline": "timeline.js"}, "output": "saida/a.mp4"}
    takes = [{"id": "R1", "source": "A", "start": 0.5, "end": 1.5, "text": "um dois"}, {"id": "R2", "source": "A", "start": 2.0, "end": 3.0, "text": "três", "frame": {"scale": 1.3, "cropX": 120, "cropY": 200, "face": [600, 640]}},
             {"id": "R3", "source": "B", "start": 0.5, "end": 1.5, "text": "quatro", "frame": {"scale": 3.2, "cropX": 700, "cropY": 0, "face": [500, 700]}}]
    said = {"v1": common | {"version": 1, "source": f"{raw}/retrato.mp4", "frame": {"scale": 1.1, "cropX": 54, "cropY": 100, "face": [540, 660]}, "takes": [{k: v for k, v in takes[0].items() if k != "source"}]},
            "v2": common | {"version": 2, "sources": {"A": {"file": f"{raw}/retrato.mp4"}, "B": {"file": f"{raw}/paisagem.mp4"}}, "frame": {"scale": 1.0, "cropX": 0, "cropY": 0, "face": [540, 690]}, "takes": takes}}
    folder, out = book.folder_of("edits"), {}
    for name, data in said.items():
        out[name] = folder / f"{name}.json"
        out[name].write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return out


@task("pessoa/areas", seconds=1, mib=50)
def zones(book) -> None:
    """as áreas da tela que cada rede cobre, e os avisos de quem entra nelas"""
    z = book("zones")
    book.text("áreas", {"destinos": z.DESTINATIONS, "de sempre": z.DEFAULT_DESTINATIONS, "papéis": [z.CHECKED_ROLES, z.ROLE_PT], "folga": [z.TOLERANCE, z.MIN_FRAMES]})
    for name, dests in {"todas": None, "reels": ["reels"], "duas": ["tiktok", "shorts"]}.items():
        book.text(f"{name}/retângulos", z.unsafe_rects(dests))
        book.text(f"{name}/máscara", z.mask_filter(dests))
        book.text(f"{name}/livre", [z.free_box(box, dests) for box in ((100, 860, 1000, 1240), (0, 0, 1080, 100), (700, 900, 1060, 1500), (200, 100, 500, 1900))])
    book.text("nomes", [z.parse_destinations("reels, tiktok"), z.parse_destinations(""), refused(z.destinations_of, ["orkut"])])
    book.text("entra", [z.penetration((0, 200, 100, 300), (0, 0, 1080, 220)), z.penetration((0, 220, 100, 300), (0, 0, 1080, 220))])
    rects = {"fps": 30, "rects": {str(f): [["cap", "caption", 100, 1200 + f, 900, 1300 + f, "Fora do"[:4 + f]], ["fundo", "backdrop", 0, 0, 1080, 1920, ""], ["botao", "cta", 960, 1100, 1040, 1200, "Clique"]]
                                    for f in [*range(0, 12), *range(20, 23), *range(40, 52)]}}
    found = z.check_rects(rects, None)
    book.text("avisos", found)
    book.text("avisos/ditos", [z.summarize(found), z.summarize(found, 1)])


@task("pessoa/enquadramento", seconds=7, mib=600)
def reframing(book) -> None:
    """a procura do rosto na Edição (worker/reframing/detect.py), como a API a chama: detect.py ao lado de face.py"""
    # The API copies both files to its output; here a folder on PYTHONPATH says where `face` is.
    program, grab = book.code.file("detect.py"), book("face", "grab_frames")
    home = Path(book("face").__file__).parent
    others = [Path(book("media_tools").__file__).parent]
    for name, times in {"retrato": [0.1, 0.4, 0.7, 1.2, 1.5, 1.8], "camera-anda": [0.1, 0.4, 0.7, 1.2, 1.5, 1.8], "sem-rosto": [0.1, 0.3, 0.5, 0.8, 1.0, 1.2]}.items():
        folder = book.folder_of(name)
        for i, frame in enumerate(grab(str(book.inputs / "brutos" / f"{name}.mp4"), times, 120)):
            (folder / f"scan-{i:03d}.ppm").write_bytes(b"P6\n%d %d\n255\n" % (frame.shape[1], frame.shape[0]) + frame.tobytes())
        (folder / "pedido.json").write_text("[[0,1,2],[3,4,5]]", encoding="utf-8")
        for way, more in {"procura": [], "segue": ["--follow", ".35", ".25", ".3", ".2"], "segue do meio": ["--follow", ".35", ".25", ".3", ".2", "--from", "3"]}.items():
            done = subprocess.run([sys.executable, str(program), str(folder / "pedido.json"), *more], capture_output=True, text=True, encoding="utf-8",
                                  env=os.environ | {"PYTHONPATH": os.pathsep.join(map(str, [home, *others, home.parent, book.code.root]))})
            if done.returncode:
                raise RuntimeError(f"detect.py saiu com {done.returncode}: {done.stderr[-1500:]}")
            book.text(f"{name}/{way}", json.loads(done.stdout))


# ------------------------------------------------------------------ the layer of the person in the ad

MARK, PUSH = [0.1, 0.0, -1.5], {"rig": "push-in", "height": 1.35, "focal": 26, "distance": 1.1, "travel": 0.5}
FPS = 30


def ffmpeg(*command: str, feed: bytes | None = None) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, command)], input=feed, check=True)


def room_edit(book, folder: Path, *, contact=None, relight=None, props=None, camera=None, layer: dict | None = None, zoom: float | None = None, grade="neutral", picture: str = "SALA"):
    """An ad with the person cut out over a room of the Cenário 3D that is already drawn: what the render leaves, made by hand. After the tests of the ad."""
    folder.mkdir(parents=True)
    raw = book.inputs / "piloto" / "gravacao"
    opened(raw.parent, raw.name, folder / "m")
    cam = folder / "m" / "raw.mp4"
    person = {"slot": "ana", "take": "R1", "mode": "layer", "mark": MARK} | ({"contactShadow": contact} if contact is not None else {}) | ({"relight": relight} if relight is not None else {})
    scene = {"rooms": [{"id": "sala", "take": "R1", "cast": [person]} | ({"props": props} if props else {})]} | ({"camera": camera} if camera else {})
    (folder / "scene.json").write_text(json.dumps(scene), encoding="utf-8")
    take = {"id": "R1", "source": "cam", "start": 1.2, "end": 1.8, "text": "a", "picture": {"source": picture, "start": 0.0}, "layers": [{"source": "cam", "matte": "m/matte", **(layer or {})}]}
    said = {"schema": "clipforge.vertical-ad-edit", "version": 2, "title": "t", "brand": "cygana", "fps": FPS, "intro": {"seconds": 0.2, "videoLead": 0.1}, "variant": "organic", "endCard": "none",
            "takes": [take | ({"zoom": zoom} if zoom else {})], "grade": grade, "frame": {"scale": 1.0, "cropX": 0, "cropY": 0, "face": [540, 960]}, "overlay": {"timeline": "timeline.js"}, "output": "out/001 - T.mp4",
            "sources": {"site": {"file": (book.inputs / "brutos" / "camera-anda.mp4").as_posix(), "tonemap": "off"}, "cam": {"file": cam.as_posix(), "tonemap": "off"},
                        "SALA": {"kind": "scene3d", "document": "scene.json", "profile": "N6"}}}
    (folder / "edit.json").write_text(json.dumps(said), encoding="utf-8")
    ed = book("adlib", "load_edit")(folder / "edit.json")
    room = ed.sources["SALA"].path
    room.parent.mkdir(parents=True, exist_ok=True)
    down = np.linspace(0, 1, 1920)[:, None, None]
    wall = np.broadcast_to(np.round((1 - down) * (200, 192, 180) + down * (96, 106, 120)), (1920, 1080, 3)).astype(np.uint8)
    ffmpeg("-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", str(FPS), "-i", "-", "-vf", f"loop=loop={2 * FPS - 1}:size=1", "-c:v", "libx264", "-preset", "veryfast", "-crf", "8", "-pix_fmt", "yuv420p", room, feed=wall.tobytes())
    left = {}
    if relight:
        left["relight"] = [{"room": "sala", "slot": "ana", "startFrame": 0, "gains": [[6, 255, 255, 255], [6, 200, 180, 140], [40, 60, 60, 80]]}]
    if props:
        mask = np.zeros((1920, 1080), np.uint8)
        mask[1300:, 200:900], mask[1299, 200:900] = 255, 128
        png = folder / "mascara.png"
        ffmpeg("-f", "rawvideo", "-pix_fmt", "gray", "-s", "1080x1920", "-i", "-", "-frames:v", "1", png, feed=mask.tobytes())
        left["masks"] = [{"room": "sala", "file": str(png), "sha256": hashlib.sha256(png.read_bytes()).hexdigest()}]
    if left:
        room.with_suffix(".render.json").write_text(json.dumps(left), encoding="utf-8")
    return ed


ROOMS = {
    "a pessoa na sala": {},
    "com sombra de contato": {"contact": True},
    "sombra dirigida": {"contact": {"strength": 0.8, "direction": [-0.6, 0.2]}},
    "com a luz da sala": {"contact": True, "relight": True},
    "atrás do balcão": {"contact": True, "props": [{"id": "balcao", "procedural": "balcao", "front": True}]},
    "com a câmera que chega": {"contact": True, "camera": PUSH},
    "tudo junto": {"contact": True, "relight": True, "props": [{"id": "balcao", "procedural": "balcao", "front": True}], "camera": PUSH, "zoom": 1.08},
    "no canto do site": {"picture": "site", "layer": {"scale": 0.52, "x": -30, "y": 922, "feather": {"right": 220}, "alpha": [120, 235]}, "grade": "lotus-dark"},
    "suave por igual": {"picture": "site", "layer": {"scale": 0.8, "x": 300, "y": 384, "feather": 60}},
}


@task("pessoa/camada", seconds=58, mib=1750)
def layers(book) -> None:
    """a placa com a pessoa: sobre o site, na sala 3D, com sombra, com a luz, atrás do móvel e com a câmera que anda"""
    plate_jobs, plate_paths, provider, plans = [*book("take_plates", "plate_jobs", "plate_paths"), book("layer_matte", "provider"), book("layer_plan", "layer_plans")]
    receipt = book("base_stage", "base_receipt")
    for name, options in ROOMS.items():
        folder = book.work / "salas" / name.replace(" ", "-")
        ed = room_edit(book, folder, **options)
        (_, k, picture, args, encode), = plate_jobs(ed, folder, {0})
        book.key(f"{name}/chave", plate_paths(picture, args, folder / "cache")[1].stem)
        book.key(f"{name}/base", receipt(ed, folder).key)
        encode(out := folder / "placa.mp4")
        book.video(f"{name}/placa", out, keep=(0, decode_count(out) - 1))
        shown = provider(ed, k, folder, [int(round(k.out * FPS)) + n for n in (0, 9, 17)], (270, 480))
        for frame, alpha in sorted((shown or {}).items()):
            book.image(f"{name}/onde ela está/{frame:03d}", alpha)
        plan, = plans(ed, k, k.frames, 0)
        book.text(f"{name}/plano", {field: getattr(plan, field, None) for field in ("layer", "shown", "pad", "offset", "inputs", "contact", "src")})


def decode_count(path: Path) -> int:
    return len(decode(path, "gray"))


@task("pessoa/sombra", seconds=1, mib=50)
def shadow(book) -> None:
    """a sombra de contato sozinha: dois pés, um no ar, cortada pelo quadro, ninguém"""
    settings, find_feet, draw = book("contact_shadow", "settings", "find_feet", "shadow")

    def person(sole=600, feet=((140, 170), (195, 225)), lift=(0, 0)):
        a = np.zeros((640, 360), np.float32)
        a[200:sole - 90, 145:220] = 1
        for (x0, x1), up in zip(feet, lift):
            a[sole - 100:sole - up, x0:x1] = 1
        return a
    book.text("ajustes", {str(v): refused(settings, v) for v in (None, False, True, {"direction": [-1, 0]}, {"strength": 2}, "sim")})
    for name, (alpha, options) in {"dois pés": (person(), {}), "um pé no ar": (person(lift=(0, 60)), {"strength": 0.9}), "de lado": (person(), {"direction": (1.0, 0.1)}),
                                   "cortada": (person(sole=640), {}), "no chão da gravação": (person(), {"floor": 600}), "ninguém": (np.zeros((640, 360), np.float32), {})}.items():
        book.text(f"{name}/pés", repr(find_feet(alpha, options.get("floor"))))
        book.image(name, draw(alpha, **options))

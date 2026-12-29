"""The cache keys and where each thing is kept: with another key, every ad already made is made again (steps 3, 5 and 9)."""
from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from .caderno import written
from .tarefas import task

LONG = "longo.mp4"                  # as long as the last take of the shared examples


@contextlib.contextmanager
def environment(**values: str | None):
    before = {k: os.environ.get(k) for k in values}
    try:
        for k, v in values.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        yield
    finally:
        for k, v in before.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


def refused(call, *args, **options) -> str:
    """What the code answers when it refuses; a value when it does not is an answer too."""
    try:
        return f"aceitou: {call(*args, **options)}"
    except Exception as error:
        return f"{type(error).__name__}: {error}"


def files(folder: Path) -> list[str]:
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())


# ------------------------------------------------------------------ the pieces

@task("chaves/pecas", seconds=1, mib=20)
def pieces(book) -> None:
    """as peças que fazem chave, carimbo e lugar no cache, uma a uma"""
    input_key, file_stamp, tool_stamp, content_hash = book("keys", "input_key", "file_stamp", "tool_stamp", "content_hash")
    raw, work = book.inputs / "brutos", book.folder_of("pecas")
    (work / "vazio.txt").touch()
    (work / "linhas.txt").write_bytes(b"um\r\ndois\n")
    # A path that is not in its shortest form: the stamp says the real one, or the same file would have two keys.
    book.key("uma chave por um caminho torto", input_key("prova", file_stamp(work / ".." / "pecas" / "linhas.txt")))
    book.text("input_key", {name: input_key(*values) for name, values in {
        "nada": (), "um texto": ("a",), "acento": ("ação — «ok»",), "ordem das chaves": ({"b": 1, "a": [1.0, 2, True, None]},), "número quebrado": (0.1 + 0.2, 1e-7, 1e21),
        "vários": ("matte-v2", "sha256:x", "1.0000", 30, False, ["cuts", []])}.items()})
    book.text("file_stamp", {name: file_stamp(path) for name, path in {
        "arquivo": raw / "foto.png", "vazio": work / "vazio.txt", "não existe": work / "nada", "pasta": work}.items()})
    book.text("tool_stamp", {name: tool_stamp(name) for name in ("ffmpeg", "ffprobe", "node", "programa-que-nao-existe")})
    book.key("uma chave com carimbo", input_key("prova", file_stamp(raw / "foto.png"), tool_stamp("ffmpeg")))
    book.text("content_hash", {p.name: content_hash(p) for p in (raw / "voz.wav", work / "vazio.txt", work / "linhas.txt")})


@task("chaves/lugares", seconds=1, mib=20)
def places(book) -> None:
    """o nome e o lugar de cada entrada do cache, e as pastas antigas"""
    cache = book("media_cache")
    raw, folder = book.inputs / "brutos", book.folder_of("raiz")
    ids = {p.name: cache.source_id(p) for p in sorted(raw.iterdir())}
    book.text("identidade das gravações", ids)
    book.text("índice", {name: json.loads((cache.root() / name).read_text(encoding="utf-8")) for name in files(cache.root())})
    cid = ids["retrato.mp4"]
    kinds = {"words": ".json", "pcm16000": ".wav", "pcm48000": ".wav", "plates": ".mp4", "mattes": ".pha.mp4", "sites": ".mp4", "index": ".json"}

    def where() -> dict:
        return {"raiz": cache.root(), "entradas": {k: cache.entry(k, cid, "chave", s) for k, s in kinds.items()}, "pastas": cache.source_folders("mattes", cid)}
    book.text("na pasta do ambiente", where())
    cache.set_root(folder)
    book.text("na pasta pedida", where())
    cache.set_root(None)
    # Without either, the entries are in the user's folder. Only the address is asked, and the machine's old folders stay out of the answer.
    with environment(CLIPFORGE_VA_CACHE_DIR=None):
        book.text("na pasta de sempre", {"raiz": cache.root(), "entrada": cache.root() / "words" / cid.split(":")[1][:16] / "chave.json"})
        # Of the old folders, only the one of the code under proof: the main checkout is another in each machine (tests of the ad ask for it).
        book.text("pasta antiga desta cópia", cache.legacy_checkouts()[0])
    cache.set_root(folder)
    entry = cache.entry("words", cid, "chave", ".json")
    cache.write_entry_json(entry, {"version": 1, "source": cid, "start": "1.0000", "duration": "2.0000", "words": [{"text": "olá", "start": 0, "end": 1, "p": 0.5}]})
    cache.write_entry_json(entry, {"quem": "chega depois não troca"})
    book.text("quem chega depois", written(entry))
    cache.replace_entry_json(cache.entry("words", cid, "outra", ".json"), {"version": 1, "words": []})
    old = book.folder_of("antiga") / "plate-x.mp4"
    old.write_bytes(b"placa")
    cache.adopt(old, cache.entry("plates", cid, "adotada", ".mp4"))
    book.text("arquivos", files(folder))
    for name in ("chave", "outra", "não existe"):
        book.text(f"palavras lidas/{name}", cache.read_words_entry(cache.entry("words", cid, name, ".json")))
    entry.write_text("[]", encoding="utf-8")
    book.text("palavras lidas/lista antiga", cache.read_words_entry(entry))
    entry.write_text("{meio", encoding="utf-8")
    book.text("palavras lidas/arquivo quebrado", refused(cache.read_words_entry, entry))


@task("chaves/reaproveitamento", seconds=1, mib=20)
def reuse(book) -> None:
    """por que uma fala foi transcrita de novo, e o relatório de reaproveitamento"""
    cache = book("media_cache")
    miss, has, scope, note, summary = book("media_cache", "words_miss_reason", "has_entries", "reuse_scope", "note", "summary_lines")
    cache.set_root(book.folder_of("raiz"))
    cid = "sha256:" + "ab" * 32
    book.text("sem nada", [miss(cid, "1.0000", "2.0000"), has("words", cid)])
    other = "sha256:" + "cd" * 32
    cache.write_entry_json(cache.entry("words", other, "a", ".json"), {"version": 1, "source": other, "start": "1.0000", "duration": "2.0000", "words": []})
    book.text("motivos", {f"{a}+{d}": miss(other, a, d) for a, d in (("1.0000", "2.0000"), ("1.0000", "3.0000"), ("0.5000", "2.5000"), ("7.0000", "1.0000"))} | {"tem": has("words", other)})
    work, said = book.folder_of("obra"), []
    items = [("R1", "words", "shared", None), ("R2", "words", "legacy", None), ("R3", "words", "processed", "início novo"), ("R1", "pcm16000", "processed", "fonte nova"),
             ("R1", "pcm48000", "shared", None), ("R1", "plate", "processed", "sem cache"), ("R2", "plate", "shared", None)]
    for section, mine in (("words", items[:4]), ("plates", items[5:]), ("vazia", [])):
        with scope(work, section, log=said.append):
            for item in mine:
                note(*item)
    with contextlib.suppress(ZeroDivisionError), scope(work, "falhou", log=said.append):
        note(*items[0])
        raise ZeroDivisionError
    book.text("reuse.json", written(work / ".build-cache" / "reuse.json"))
    book.text("ditas", said)
    book.text("resumo", summary([dict(zip(("take", "kind", "status", "reason"), i)) for i in items]))


@task("chaves/checkout", seconds=1, mib=30)
def checkout(book) -> None:
    """qual é a pasta principal, a partir de uma pasta de trabalho do Git"""
    find = book("checkout", "_main_checkout")
    root = book.folder_of("git")
    main, tree = root / "principal", root / "arvore"
    (main / ".git" / "worktrees" / "arvore").mkdir(parents=True)
    (main / ".git" / "worktrees" / "arvore" / "commondir").write_text("../..\n", encoding="utf-8")
    (tree / "verticalad" / "scripts").mkdir(parents=True)
    (tree / ".git").write_text(f"gitdir: {(main / '.git' / 'worktrees' / 'arvore').as_posix()}\n", encoding="utf-8")
    broken, strange = root / "quebrada", root / "estranha"
    for folder, text in ((broken, f"gitdir: {root.as_posix()}/nao-existe\n"), (strange, "outra coisa\n")):
        folder.mkdir()
        (folder / ".git").write_text(text, encoding="utf-8")
    book.text("achada", {name: find(path) for name, path in {"da principal": main, "da árvore": tree, "de dentro da árvore": tree / "verticalad" / "scripts",
                                                              "de uma quebrada": broken, "de uma estranha": strange}.items()})


@task("chaves/ferramentas", seconds=1, mib=40)
def tools(book) -> None:
    """o que o código lê de cada gravação, os filtros de cor de tela e a escrita segura"""
    probe, hdr, to_sdr, ff_value, count, run = book("media_tools", "probe_source", "is_hdr", "to_sdr", "ff_value", "probe_count", "run")
    raw = book.inputs / "brutos"
    book.text("gravações", {p.name: {**probe(str(p)), "is_hdr": hdr(str(p))} for p in sorted(raw.iterdir()) if p.suffix in (".mp4", ".png")})
    book.text("sem vídeo", refused(probe, str(raw / "voz.wav")))
    book.text("to_sdr", {f"{h} {c}": to_sdr(h, c) for h in (True, False) for c in ("", "scale=in_color_matrix=bt601")})
    book.text("ff_value", {v: ff_value(v) for v in ("C:/a b/Exo2-VF.ttf", "C:\\Users\\d'água\\x[1],2;3.cube", "simples")})
    book.text("probe_count", [count("12\n"), count("12,\n")])
    book.text("tonemaps", list(book("media_tools", "TONEMAPS")))
    book.text("comando que falha", re.sub(r"\[[^\]]* @ [0-9a-fx]+\]", "[]", refused(run, ["ffmpeg", "-v", "error", "-i", str(raw / "nao-existe.mp4"), "-f", "null", "-"])))
    write_text, write_json = book("safe_write", "write_text", "write_json")
    folder = book.folder_of("escrita")
    write_text(folder / "a.txt", "ação\n")
    write_json(folder / "b" / "b.json", {"é": [1, 2.5]}, indent=2, end="\n")
    write_json(folder / "b" / "b.json", {"é": 1})
    book.text("escrita", {name: written(folder / name) for name in files(folder)})


# ------------------------------------------------------------------ the person cut out

@task("chaves/recorte", seconds=1, mib=30)
def mattes(book) -> None:
    """a chave do recorte em cada pedido, a versão antiga que continua valendo e onde o modelo é procurado"""
    matte_key, cached, other, hint, find, known, dirs = book("matte", "matte_key", "cached_matte", "other_mattes", "other_mattes_hint", "find_model", "known_model", "model_dirs")
    cache, raw = book("media_cache"), book.inputs / "brutos"
    model = book.inputs / "modelos" / "rvm_mobilenetv3_fp32.onnx"
    tall = raw / "retrato.mp4"
    with environment(CLIPFORGE_RVM_MODEL=str(model), CLIPFORGE_RVM_ALLOW_UNKNOWN="1"):
        asked = {"simples": {}, "24 fps": {"fps": 24}, "menor": {"width": 540}, "hdr": {"tonemap": True}, "outra razão": {"ratio": 0.4}, "sem aquecer": {"warmup": 0.0}, "outro corte": {"cut_threshold": 12.0},
                 "sem cortes": {"cuts": []}, "cortes ditos": {"cuts": [0.5, 1.25]}, "de outra matriz": {"convert": "scale=in_color_matrix=bt601"}, "de novo": {"renew": True}}
        for name, options in asked.items():
            book.key(f"vídeo/{name}", matte_key(tall, 0.5, 45, **options)[1])
        for name in ("paisagem.mp4", "hlg.mp4", "girado.mp4"):
            book.key(f"vídeo/{name}", matte_key(raw / name, 0.0, 12)[1])
        cid, now, _ = matte_key(tall, 0.5, 45)
        book.text("sem recorte", [cached(cid, now), other(cid, 0.5, 45), hint(tall, 0.5, 45)])
        # A finished matte of the version before: its key keeps answering, or an approved piece would be cut out again.
        text = book.digests.texts[now]
        old = book("keys", "input_key")(*[{"matte-v2": "matte-v1"}.get(v, v) if isinstance(v, str) else v for v in json.loads(text)])
        finished(cache, cid, old, {"sourceId": cid, "fps": 30, "start": 0.5, "frames": 45, "ratio": 0.25, "model": "rvm_mobilenetv3_fp32.onnx"})
        book.key("vídeo/com o recorte antigo pronto", matte_key(tall, 0.5, 45)[1])
        book.key("vídeo/com o antigo pronto e pedido de novo", matte_key(tall, 0.5, 45, renew=True)[1])
        book.text("com o recorte antigo", {"achado": cached(cid, old), "dentro": other(cid, 0.7, 30), "fora": other(cid, 0.0, 45), "outra taxa": other(cid, 0.5, 45, 24), "dica": hint(tall, 0.7, 30)})
        book.text("modelo", {"do ambiente": find(), "pedido": find(model), "conteúdo": known(model), "não existe": refused(find, book.work / "x.onnx")})
    book.text("modelo que ninguém conhece", refused(known, model))
    book.text("lugar do modelo", {"primeiro": dirs()[0], "nesta pasta": dirs()[1], "modelos": sorted(book("matte", "MODELS"))})


def finished(cache, cid: str, key: str, info: dict) -> None:
    """An entry that looks complete to who only asks whether it exists."""
    folder = cache.source_folders("mattes", cid)[0]
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("fgr.mp4", "pha.mp4"):
        (folder / f"{key}.{name}").write_bytes(b"x")
    (folder / f"{key}.json").write_text(json.dumps(info), encoding="utf-8")


# ------------------------------------------------------------------ the stages of the ad

EXAMPLES = ("edit-v1-irisac", "edit-v1-pixel", "edit-v1-without-frame", "edit-v2-pixel", "edit-v2-without-frame", "edit-v2-layers", "edit-v2-picture-speed", "edit-v2-redact",
            "edit-v2-caption-style", "edit-v2-caption-hide", "edit-v2-caption-face-checked", "edit-v2-color-document")


def example(book, name: str):
    """One of the shared examples of edit.json, in a folder of its own, with a file made by code where it names each recording."""
    adlib = book("adlib")
    home = book.folder_of(f"exemplos/{name}/a/b/c")
    said = json.loads((book.code.file("ad examples") / f"{name}.json").read_text(encoding="utf-8"))
    if isinstance(said.get("source"), str) and Path(said["source"]).is_absolute():
        said["source"] = "brutos/" + Path(said["source"]).name
    named = [said["source"]] if isinstance(said.get("source"), str) else [s["file"] for s in said["sources"].values()]
    for path in named:
        target = home / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(book.inputs / "brutos" / LONG, target)
    if said.get("music"):
        track = (home / said["music"]["file"]).resolve()
        if not track.is_relative_to(book.work):
            raise RuntimeError(f"{name}: a trilha {track} cairia fora da pasta do caso")
        track.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(book.inputs / "trilhas" / "trilha.mp3", track)
    for layer in (ly for k in said["takes"] for ly in k.get("layers", []) if ly.get("matte") not in (None, "auto")):
        folder = home / layer["matte"]
        folder.mkdir(parents=True, exist_ok=True)
        for part in ("fgr.mp4", "pha.mp4"):
            shutil.copyfile(book.inputs / "brutos" / LONG, folder / part)
        (folder / "matte.json").write_text(json.dumps({"schema": "clipforge.vertical-ad-matte", "version": 1, "start": 0.0, "end": 160.0, "fps": 30, "frames": 4800, "width": 1080, "height": 1920,
                                                       "sourceId": book("media_cache", "source_id")(home / named[0])}), encoding="utf-8")
    (home / "edit.json").write_text(json.dumps(said, ensure_ascii=False), encoding="utf-8")
    ed = adlib.load_edit(home / "edit.json")
    # The words are never heard: each one gets a tenth of a second, as the tests of the ad do.
    for k in ed.takes:
        k.words = [{"text": w, "start": k.out + i / 10, "end": k.out + i / 10 + 0.1} for i, w in enumerate(re.split(r"[\s|]+", k.text))]
    return ed, home


@task("chaves/montagem", seconds=6, mib=40)
def stages(book) -> None:
    """a chave de cada etapa do anúncio em doze exemplos: som, falas, placas, base, blocos e imagem final"""
    audio_inputs = book("ad_sound", "audio_inputs")
    base_receipt = book("base_stage", "base_receipt")
    compose_receipt = book("compose_stage", "compose_receipt")
    base_block, base_segments = book("cached_blocks", "base_block", "base_segments")
    compose_blocks = book("final_video", "compose_blocks")
    plate_jobs, plate_paths = book("take_plates", "plate_jobs", "plate_paths")
    shared_words, legacy_words, take_pcm = book("take_speech", "shared_words", "legacy_words_path", "take_pcm_paths")
    with environment(CLIPFORGE_RVM_MODEL=str(book.inputs / "modelos" / "rvm_mobilenetv3_fp32.onnx"), CLIPFORGE_RVM_ALLOW_UNKNOWN="1"):
        for name in EXAMPLES:
            ed, home = example(book, name)
            work = book.folder_of(f"obras/{name}")
            glitch = {"glitch": [[1.0, 1.2]]}
            book.key(f"{name}/som", audio_inputs(ed, work, work / "cache")[-1].key)
            for blocks in (False, True):
                book.key(f"{name}/base{' em blocos' if blocks else ''}", base_receipt(ed, work, blocks).key)
            book.key(f"{name}/imagem final", compose_receipt(ed, work, glitch, None).key)
            plates = {}
            for i, k, picture, args, _ in plate_jobs(ed, work, set(range(len(ed.takes)))):
                _, shared, legacy = plate_paths(picture, args, work / "cache")
                plates[k.id] = {"no cache": shared, "na pasta antiga": legacy}
                book.key(f"{name}/placa {k.id}", shared.stem)
            words = {}
            for k in ed.takes:
                if not k.text:
                    continue
                entry, meta = shared_words(k, ed.data.get("hotwords", ""), ed.data.get("language", "pt"))
                words[k.id] = {"fala": entry, "nota": meta, "fala na pasta antiga": legacy_words(k, "", "pt", work / "cache"), "som": [take_pcm(k, sr, work / "cache") for sr in (16000, 48000)]}
            book.text(f"{name}/lugares", {"placas": plates, "falas": words})
            segments = []
            for seg, start, n in base_segments(ed):
                plate = None
                if isinstance(seg, int):              # a block is keyed by the bytes of its plate
                    plate = work / f"v_{seg}.mp4"
                    plate.write_text(f"placa {seg}", encoding="utf-8")
                if n:
                    segments.append({"segment": str(seg), "start": start, "frames": n, "file": "bloco.mp4", "key": base_block(ed, seg, n, plate)[2]})
            book.text(f"{name}/blocos da base", segments)
            plan = compose_blocks(ed, segments, ["quadro"] * ed.total_frames, glitch, work)
            book.text(f"{name}/blocos da imagem", plan)
            book.key(f"{name}/imagem final em blocos", compose_receipt(ed, work, glitch, plan).key)


# ------------------------------------------------------------------ a whole ad

def build(book, edit: Path, work: Path, *options: str) -> None:
    """build.py in this process: only here a key has the same value in any folder (caderno.Digests)."""
    main = book("build", "main")
    before = sys.argv
    sys.argv = ["build.py", str(edit), "--work", str(work), "--no-whisper", "--allow-synthetic-words", *options]
    try:
        main()
    finally:
        sys.argv = before


def said(folder: Path) -> dict:
    """{name: content} of the small files the build writes to itself."""
    return {name: json.loads((folder / name).read_text(encoding="utf-8")) for name in files(folder) if name.endswith(".json")}


def hours_of(folder: Path) -> dict[str, int]:
    return {name: (folder / name).stat().st_mtime_ns for name in files(folder)}


@contextlib.contextmanager
def recorded_screens(book, name: str):
    """While it is on, the frames of the interface that frames.js leaves are compared, one by one, with the tolerance of the browser, and get the
    recorded bytes before the build reads them: the receipts, the keys and the video that come after are then compared exactly."""
    real, seen = subprocess.run, []

    def run(command, *args, **options):
        done = real(command, *args, **options)
        if isinstance(command, list) and len(command) > 3 and Path(str(command[1])).name == "frames.js":
            for png in sorted(Path(command[3]).glob("*.png")):
                book.screen(f"{name}/{png.stem}", png)
                seen.append(png.name)
        return done
    subprocess.run = run
    try:
        yield
    finally:
        subprocess.run = real
    if not seen:
        raise RuntimeError("não vi nenhum quadro sair de frames.js: a montagem o chama de outro jeito, e a comparação não valeria")


MEASURED = "<quanto demorou>"


def measured(seconds) -> str:
    """The name that goes in the place of a time that was measured; anything that is no time stays, and shows."""
    return MEASURED if isinstance(seconds, (int, float)) and not isinstance(seconds, bool) and 0 <= seconds < 3600 else seconds


@task("chaves/anuncio", seconds=32, mib=1070)
def whole(book) -> None:
    """um anúncio pequeno montado de verdade: recibos, entradas do cache, quadros, som, e a segunda montagem que não refaz nada"""
    home, work = book.work / "anuncio", book.work / "obra"
    edit = book("sample_ad", "make")(book.code.file("ad fixture"), home, log=lambda *_: None)
    cache = book("media_cache", "root")()
    with recorded_screens(book, "interface/quadros"):
        build(book, edit, work)
    code = [(content(book, book.code.file(name)), f"<conteúdo de {name}>") for name in ("frames.js", "probe.js", "renderer lock")]
    # The key of the frames has the content of the renderer, which has its own case below: the rest of the receipt must not move with it.
    receipts = said(work / ".build-cache")
    frames = receipts.pop("frames.json")
    key = frames.pop("key")
    for stage in receipts["times.json"].values():
        stage["seconds"] = measured(stage["seconds"])
    book.text("recibos", receipts)
    book.text("interface/recibo", frames)
    book.key("interface/chave", key, swap=dict(code))
    book.text("interface/arquivos", {name: value for value, name in code})
    book.text("cache/arquivos", files(cache))
    book.text("obra/arquivos", files(work))
    book.text("obra/dados", {name: written(work / name) for name in files(work) if "/" not in name and name.endswith((".json", ".txt"))})
    delivery = home / "entrega"
    book.text("entrega/arquivos", files(delivery))
    book.video("entrega", delivery / "exemplo.mp4", keep=(5, 30, 60))
    book.png("entrega/capa", delivery / "capa.png", "rgb24")
    book.text("entrega/som", sound(delivery / "exemplo.mp4"))
    before = hours_of(work) | hours_of(cache)
    build(book, edit, work, "--overwrite")
    after = hours_of(work) | hours_of(cache)
    book.text("segunda vez/refeitos", sorted(n for n in after if after[n] != before.get(n)))
    build(book, edit, work, "--plan")
    plan = json.loads((work / ".build-cache" / "plan.json").read_text(encoding="utf-8"))
    for version in plan["versions"]:            # the forecast comes from the times just measured
        estimate = version["estimate"]
        version["estimate"] |= {"seconds": measured(estimate["seconds"]), "stages": {stage: measured(s) for stage, s in estimate["stages"].items()}}
    book.text("plano", plan)
    blocks = book.work / "obra em blocos"
    with recorded_screens(book, "interface/quadros"):
        build(book, edit, blocks, "--blocks", "--overwrite")
    book.text("em blocos/arquivos", [n for n in files(blocks) if not n.startswith("ov/")])
    book.video("em blocos/entrega", delivery / "exemplo.mp4", keep=(30,))


def content(book, path: Path) -> str:
    return book("keys", "content_hash")(path)


def sound(video: Path) -> str:
    return subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-map", "0:a", "-f", "md5", "-"], capture_output=True, text=True, check=True).stdout.strip()

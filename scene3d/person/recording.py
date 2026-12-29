"""The pilot with a REAL recording (`python -m scene3d.person.pilot --recording VIDEO`).

The synthetic pilot proves the chain; this one answers "how do I look in that room?". The scene is the
versioned pilot (or --document) and the recording enters as the ad would use it: the source of the take
and of the person's layer in an edit.json, with the room attached by scene3d.author.attach. So what the
boards show is what the ad's build will read, and nothing has to be redone by hand afterwards.

Differences from the synthetic pilot, on purpose:
- the machine's own matte cache is used (an "auto" layer finds a matte the ad already made) and nothing
  is written into the ad's caches: synthetic words there would pass for a transcript;
- with --edit the user's file is changed, as a revision (author/revisions.py); it is validated by the
  ad before it is written;
- the ad is not built: its output is the user's delivery, and it transcribes the voice. The command
  is printed instead.
"""
from __future__ import annotations

import json
from pathlib import Path

from media import media_tools
from scene3d.author import AuthorError, attach, check_edit, read_json, relative
from scene3d.author.revisions import write_revision
from scene3d.validate.edit import load_edit, load_words, parse_edit, synthetic_words

from . import adlink
from .synthetic import words_json

SOURCE = "GRAVACAO"          # id of the recording in an edit that does not declare it yet


def write_synthetic_words(edit_path: Path, out: Path) -> Path:
    data = words_json(load_edit(Path(edit_path).resolve()))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return Path(out)


def with_recording(edit: dict, edit_path: Path, take_id: str, recording: Path, *, matte: Path | None = None,
                   start: float | None = None, end: float | None = None, duration: float) -> dict:
    """A copy of the edit whose take speaks from the recording and has the person's layer cut from it.
    An edit that already shows this recording in the take keeps its own times unless --start/--end say
    otherwise; a take that pointed elsewhere starts with the whole file."""
    out = json.loads(json.dumps(edit))
    if out.get("version") != 2:
        raise AuthorError("a camada da pessoa existe só no edit v2 (migrate_edit.py gera a v2)")
    take = next((t for t in out.get("takes", []) if t.get("id") == take_id), None)
    if take is None:
        raise AuthorError(f"o edit não tem o take {take_id!r} "
                          f"(takes: {', '.join(str(t.get('id')) for t in out.get('takes', []))})")
    recording, folder = Path(recording).resolve(), Path(edit_path).resolve().parent
    sources = out.setdefault("sources", {})
    sid = next((s for s, v in sources.items() if isinstance(v, dict) and isinstance(v.get("file"), str)
                and (folder / v["file"]).resolve() == recording), None)
    if sid is None:
        sid = SOURCE
        n = 2
        while sid in sources:
            sid, n = f"{SOURCE}{n}", n + 1
        sources[sid] = {"file": str(recording)}
    if take.get("source") != sid or start is not None or end is not None:
        same = take.get("source") == sid
        take["start"] = round(float(start if start is not None else take["start"] if same else 0.0), 4)
        take["end"] = round(float(end if end is not None else take["end"] if same else duration), 4)
    if not 0 <= take["start"] < take["end"] <= duration + 1e-3:
        raise AuthorError(f"trecho {take['start']:g}-{take['end']:g} s fora da gravação, que tem {duration:.2f} s")
    take["source"] = sid
    layers = take.get("layers") or []
    hits = [i for i, ly in enumerate(layers) if "matte" in ly]
    if len(hits) > 1:
        raise AuthorError(f"o take {take_id} tem {len(hits)} pessoas; troque a camada certa com scene3d.author layer")
    value = relative(matte, folder) if matte and _same_drive(matte, folder) else str(Path(matte).resolve()) if matte else None
    if hits:
        layer = layers[hits[0]]
        moved = layer.get("source") != sid
        layer["source"] = sid
        layer.pop("start", None)              # the layer follows the take: same recording, same instant
        if value or moved:
            layer["matte"] = value or "auto"
    else:
        layers.append({"source": sid, "matte": value or "auto"})
        take["layers"] = layers
    return out


def _same_drive(a: Path, b: Path) -> bool:
    return Path(a).resolve().drive.lower() == Path(b).resolve().drive.lower()


def needs_words(scene_data: dict) -> list[str]:
    """Rooms of the document with a light event anchored to a word: they do not render without times."""
    return [r["id"] for r in scene_data.get("rooms", [])
            if any(isinstance(e.get("at"), dict) and "word" in e["at"] for e in r.get("events", []))]


def prepare(out: Path, recording: Path, *, pilot: Path, take: str, matte: Path | None = None,
            start: float | None = None, end: float | None = None, edit: Path | None = None,
            document: Path | None = None, words: str | None = None, log=print) -> dict:
    """Writes the workspace; returns the same keys as pilot.prepare() plus "synthetic"."""
    out, recording = Path(out).resolve(), Path(recording).resolve()
    if not recording.is_file():
        raise AuthorError(f"gravação não encontrada: {recording}")
    if matte is not None and not (Path(matte) / "matte.json").is_file():
        raise AuthorError(f"--matte: {matte} não tem matte.json (é a pasta de um matte.py --out)")
    if edit is None and words not in (None, "synthetic"):
        raise AuthorError("--words com arquivo vale só com --edit: o words.json é do build daquele edit")
    source = Path(document).resolve() if document else pilot / "scene.json"
    scene = read_json(source)
    anchored = needs_words(scene)
    if anchored and words is None:
        raise AuthorError(f"a sala {', '.join(anchored)} tem evento de luz preso a uma palavra: passe --words "
                          "WORDS.json (o do build do anúncio) ou --words synthetic, com os tempos espaçados pelo "
                          "texto, só para ver a sala")
    probe = media_tools.ffprobe_json(str(recording))
    if not any(s.get("codec_type") == "video" for s in probe.get("streams", [])):
        raise AuthorError(f"{recording}: não tem vídeo")
    try:
        duration = float(probe["format"]["duration"])
    except (KeyError, TypeError, ValueError):
        raise AuthorError(f"{recording}: a duração do vídeo não foi lida") from None
    out.mkdir(parents=True, exist_ok=True)
    edit_path = Path(edit).resolve() if edit else out / "edit.json"
    if edit:
        base = read_json(edit_path)
    else:
        base = read_json(pilot / "edit.json")
        base["title"] = base["title"] + " [gravação real]"
        base["output"] = str((out / "anuncio" / "piloto.mp4").resolve())
        base["sources"] = {k: v for k, v in base["sources"].items() if k not in ("CAM", "SALA")}
        adlink.start_edit(base, edit_path)
        timeline = out / "timeline.js"
        if not timeline.exists():
            timeline.write_bytes((pilot / "timeline.js").read_bytes())
    changed = with_recording(base, edit_path, take, recording, matte=matte, start=start, end=end, duration=duration)
    if document is None:
        scene["timing"]["edit"] = relative(edit_path, out)
        scene["title"] = scene["title"] + " [gravação real]"
        doc = out / "scene.json"
        write_revision(doc, scene)
    else:
        doc = source
    # attach() reads the edit from a file: a draft beside the real one resolves the same relative paths,
    # and the user's edit is written once, only after the ad's own validator accepts the result
    draft = edit_path.with_name(f".{edit_path.stem}.piloto.json")
    try:
        draft.write_text(json.dumps(changed, ensure_ascii=False), encoding="utf-8")
        data, notes = attach(doc, draft)
    finally:
        draft.unlink(missing_ok=True)
    info_edit = parse_edit(data, edit_path)
    if words not in (None, "synthetic"):
        load_words(Path(words), info_edit)                # another revision of the edit: refused here
    check_edit(data, edit_path)
    kept = write_revision(edit_path, data)
    for note in notes:
        if not note.startswith("o timing.edit"):          # it names the draft, never the user's file
            log(f"nota: {note}")
    log(f"edit: {edit_path}" + (f" (anterior em {kept})" if kept else ""))
    words_path = None
    if words == "synthetic":
        target = out / "words.json"
        if target.exists() and not synthetic_words(target):
            raise AuthorError(f"{target} tem os tempos da fala ouvida; use outra --out para o sintético")
        words_path = write_synthetic_words(edit_path, out / "words.json")
        log("palavras sintéticas (synthetic: true): a aprovação e a entrega não as aceitam")
    elif words is not None:
        words_path = Path(words).resolve()
    seconds = next(k.frames / info_edit.fps for k in info_edit.takes if k.id == take)
    info = {"scene": str(doc), "edit": str(edit_path), "words": str(words_path) if words_path else None,
            "recording": str(recording), "takeSeconds": round(seconds, 4), "vaCache": None, "voice": "gravação",
            "heard": None, "synthetic": words == "synthetic"}
    (out / "pilot.json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    log(f"piloto: take {take} com {seconds:.2f} s da gravação")
    return info


def next_steps(info: dict, take: str, log=print) -> None:
    """Where the feet fall, and what the user runs next."""
    from scene3d.lint.cutout import lint_cutouts
    from scene3d.lint.geometry import LintReport
    from scene3d.validate.document import validate_file
    scene = validate_file(Path(info["scene"]), edit=load_edit(Path(info["edit"]))).resolved
    report = LintReport(scene.fps, scene.total_frames, scene.scene_start_frame)
    lint_cutouts(scene, report)
    for name, status, detail in report.checks:
        log(f"[{status}] {name}" + (f": {detail}" if detail else ""))
    log(f"encaixar na marca: python -m scene3d.person fit --document \"{info['scene']}\" --edit \"{info['edit']}\" --take {take}")
    log(f"montar o anúncio: python verticalad/scripts/montagem/build.py \"{info['edit']}\" --work PASTA")

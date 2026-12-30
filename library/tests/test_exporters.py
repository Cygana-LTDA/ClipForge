"""Each exporter on a small catalogue of its module's own shape, and all of them on the real repository."""
import json
import zipfile
from collections import Counter

import pytest

from library import contract
from library.exporters import ALL, animation, audio, brands, cards_module, pixelstudio, scene3d, tracks, verticalad, voices
from library.paths import ROOT, main_checkout, resolve, written


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def by_name(export):
    assert [contract.problems(c) for c in export.items if contract.problems(c)] == []
    return {contract.name_of(c): c for c in export.items}


# --- animation

def entry(name, category, description="x", props=None, version=1, **more):
    return {"id": name, "version": version, "name": name, "description": description, "category": category, "props": props or {}, **more}


def test_the_owner_of_an_engine_item_is_what_the_entry_declares_and_never_a_guess(tmp_path):
    team = {"who": {"type": "enum", "values": ["lotus", "pixel", "irisac"]}}
    write(tmp_path / "animation/dist/animation.manifest.json", {"brands": [], "templates": [entry("maps.compare", "maps")], "elements": [
        entry("scene.lab-room", "scene", "Sala fechada.", owner="shiva-labs"), entry("character.cast", "character", "Um por marca", team, owner="lotus"),
        entry("scene.other", "scene", "Cita a AtomX, sem dizer de quem é"), entry("text.pill", "text", owner="livre"), entry("scene.shop", "scene", owner="padaria"),
        entry("character.guest", "character", "Visita", {"style": {"type": "enum", "values": ["traço", "pixel"]}}),
        entry("texture.grain", "texture", "Grão de 2 pixels"), entry("texture.grain", "texture", "Grão", version=2)]})
    write(tmp_path / "animation/src/elements/scene/lab-room/manifest.ts", "export const x = defineEntry({\n  id: 'scene.lab-room',\n")
    out = animation.export(tmp_path)
    cards = by_name(out)
    assert {n: (c["kind"], c["owner"]) for n, c in cards.items()} == {
        "scene.lab-room": ("place", "lotus"), "character.cast": ("character", "lotus"), "character.guest": ("character", ""),
        "scene.other": ("place", ""), "text.pill": ("element", "livre"), "scene.shop": ("place", "padaria"),
        "texture.grain": ("element", ""), "maps.compare": ("template", "")}
    assert cards["scene.lab-room"]["tags"] == ["scene", "shiva-labs"] and cards["scene.other"]["tags"] == ["scene", "atomx"]
    assert cards["scene.shop"]["tags"] == ["scene"]
    assert cards["scene.lab-room"]["source"] == "animation/src/elements/scene/lab-room/manifest.ts"
    assert [c["id"] for c in out.items if "grain" in c["id"]] == ["animation/element/texture.grain@1", "animation/element/texture.grain@2"]


def test_every_icon_an_entry_draws_is_a_tag(tmp_path):
    icon = {"type": "enum", "label": "Ícone", "values": ["none", "ship"]}
    write(tmp_path / "animation/dist/animation.manifest.json", {"brands": [], "elements": [entry("data.ghost-icon", "data", props={"icon": icon})], "templates": [
        entry("flow.handoff", "flow", props={"parties": {"type": "list", "of": {"type": "object", "fields": {"icon": {**icon, "values": ["gear"]}}}},
                                             "patient": {"type": "object", "fields": {"icon": icon}}, "tint": {"type": "enum", "label": "Cor do ícone", "values": ["fg"]}})]})
    assert {n: c["tags"] for n, c in by_name(animation.export(tmp_path)).items()} == {"data.ghost-icon": ["data", "ship"], "flow.handoff": ["flow", "gear", "ship"]}


def test_an_engine_not_built_is_said_with_the_path_and_the_command(tmp_path):
    out = animation.export(tmp_path)
    assert out.items == [] and "animation/dist/animation.manifest.json" in out.notices[0] and "npm run build" in out.notices[0]


def test_a_manifest_older_than_the_code_is_said(tmp_path):
    import os
    manifest = write(tmp_path / "animation/dist/animation.manifest.json", {"brands": [], "templates": [], "elements": []})
    code = write(tmp_path / "animation/src/a.ts", "")
    os.utime(manifest, (1000, 1000)), os.utime(code, (2000, 2000))
    assert "pode estar velha" in animation.export(tmp_path).notices[0]
    os.utime(manifest, (3000, 3000))
    assert animation.export(tmp_path).notices == []


# --- pixelstudio

def test_a_pixel_card_keeps_the_channel_and_does_not_choose_between_two():
    d = {"id": "sofa_azul", "tipo": "objeto", "resumo": "sofá de dois lugares", "canal": "livre", "arquivo": "acervo/objetos/casa.py"}
    card = pixelstudio.card(d)
    assert contract.problems(card) == []
    assert (card["id"], card["title"], card["owner"], card["source"]) == (
        "pixelstudio/object/sofa_azul", "sofa azul", "livre", "pixelstudio/acervo/objetos/casa.py")
    shared = pixelstudio.card({**d, "canal": ["pixel", "irisac"]})
    assert (shared["owner"], shared["tags"]) == ("lotus", ["pixel", "irisac"])       # two brands of one channel
    assert pixelstudio.card({**d, "canal": ["pixel", "outro-canal"]})["owner"] == ""
    assert pixelstudio.card({**d, "nome": "sofá azul"})["title"] == "sofá azul"


# --- audio

def test_a_sound_keeps_the_id_it_was_born_with_and_says_where_it_lives_now():
    """`pixelstudio/sound/...` is written in the edit.json of videos already made: the id does not follow the code."""
    card = audio.card({"id": "trovao", "tipo": "som", "resumo": "trovão ao longe", "canal": "livre", "arquivo": "acervo/sons/clima.py", "variantes": ["perto", "1"]})
    assert contract.problems(card) == []
    assert (card["id"], card["module"], card["kind"], card["source"], card["tags"]) == (
        "pixelstudio/sound/trovao", "pixelstudio", "sound", "audio/acervo/sons/clima.py", ["perto"])


# --- tracks

def track(**fields):
    return {"id": "calma", "file": "calma.wav", "title": "Calma", "author": "Alguém", "licenseNote": "calma.txt", "duration": 35.0, "bpm": 90, **fields}


def test_a_missing_track_catalogue_is_said_with_the_path_and_is_no_error(tmp_path, monkeypatch):
    monkeypatch.delenv(tracks.SETTING, raising=False)
    out = tracks.export(tmp_path)
    assert out.items == []
    assert out.notices == ["catálogo de trilhas não encontrado nesta máquina; procurei em Clips/_trilhas/catalogo.json"]


def test_a_track_has_a_licence_only_with_the_note_beside_it(tmp_path, monkeypatch):
    monkeypatch.delenv(tracks.SETTING, raising=False)
    folder = tmp_path / "Clips/_trilhas"
    write(folder / "calma.txt", "nota")
    write(folder / "catalogo.json", {"schema": "clipforge.track-catalog", "version": 1, "tracks": [
        track(), track(id="sem-nota", file="b.wav", licenseNote=None), track(id="nota-sumiu", file="c.wav", licenseNote="c.txt"),
        track(id="da-casa", file="d.wav", author="Lotus Squad (gerador próprio)", origin="generated")]})
    cards = by_name(tracks.export(tmp_path))
    assert {n: c["license"] for n, c in cards.items()} == {
        "calma": "nota calma.txt", "sem-nota": "", "nota-sumiu": "", "da-casa": "gerada por código (ClipForge); nota calma.txt"}
    assert (cards["calma"]["owner"], cards["da-casa"]["owner"]) == ("", "lotus")
    assert (cards["calma"]["summary"], cards["calma"]["source"]) == ("Alguém · 35 s · 90 BPM", "Clips/_trilhas/calma.wav")


def test_the_track_catalogue_follows_the_setting_of_the_api(tmp_path, monkeypatch):
    path = write(tmp_path / "outra/catalogo.json", {"schema": "clipforge.track-catalog", "version": 1, "tracks": [track()]})
    monkeypatch.setenv(tracks.SETTING, str(path))
    assert list(by_name(tracks.export(tmp_path))) == ["calma"]
    write(path, {"schema": "clipforge.track-catalog", "version": 2, "tracks": []})
    with pytest.raises(ValueError, match="não é clipforge.track-catalog v1"):
        tracks.export(tmp_path)


# --- voices

@pytest.fixture
def voice_files(tmp_path):
    write(tmp_path / voices.ENGINES, 'public const string A = "voxcpm2:clone-user";\npublic const string B = "qwen:ryan";\n')
    write(tmp_path / voices.SETTINGS, {"Narration": {"DefaultVoices": {"en-us": {"Voice": "am_michael"}, "pt-br": {"Voice": "voxcpm2:clone-user"}}}})
    return tmp_path


def test_the_users_voice_is_a_card_without_any_path(voice_files):
    write(voice_files / "voices/pt-BR/clone-reference.24k.wav", "segredo")
    write(voice_files / "voices/pt-BR/clone-reference.txt", "texto da gravação")
    out = voices.export(voice_files)
    card = by_name(out)["voxcpm2:clone-user"]
    assert (card["owner"], card["source"], card["preview"]) == ("usuario", "", "")
    text = json.dumps(out.items, ensure_ascii=False)
    assert "clone-reference" not in text and "voices/pt-BR" not in text and "gravação" not in text
    assert not any("voices" in p.relative_to(voice_files).parts for p in voices.inputs(voice_files))


def test_kokoro_shows_what_is_installed_or_only_the_default(voice_files):
    out = voices.export(voice_files)
    assert set(by_name(out)) == {"voxcpm2:clone-user", "qwen:ryan", "am_michael"} and "models/kokoro" in out.notices[0]
    path = voice_files / voices.KOKORO
    path.parent.mkdir(parents=True)
    with zipfile.ZipFile(path, "w") as z:
        for name in ("af_heart.npy", "am_michael.npy", "pf_dora.npy"):       # the API narrates only English with Kokoro
            z.writestr(name, b"")
    out = voices.export(voice_files)
    assert set(by_name(out)) == {"voxcpm2:clone-user", "qwen:ryan", "am_michael", "af_heart"} and out.notices == []


# --- vertical ad, brands

def test_an_ad_scene_without_documentation_still_shows_up(tmp_path):
    write(tmp_path / verticalad.LOOKS, {"looks": [{"id": "caixa", "name": "Frase em caixa", "note": "calma"}]})
    for name in ("core", "page", "chat", "nova"):
        write(tmp_path / verticalad.SCENES / f"{name}.js", "")
    write(tmp_path / verticalad.SCENES_DOC, "### `Scenes.chat`: conversa\n\nBalões com `in`, ver [regra](x.md).\n\n- **Dados:** x\n")
    cards = by_name(verticalad.export(tmp_path))
    assert set(cards) == {"chat", "nova", "caixa"}
    assert (cards["chat"]["title"], cards["chat"]["summary"]) == ("conversa", "Balões com in, ver regra.")
    assert (cards["nova"]["title"], cards["nova"]["summary"]) == ("nova", "")


def test_a_brand_of_another_client_is_its_own_channel(tmp_path):
    kit = {"name": "Padaria", "colors": {"accent": "#112233"}, "font": {"family": "Exo 2"}, "logos": {"vertical": "logo.svg", "onDark": "vertical"}}
    write(tmp_path / brands.KITS / "padaria/brand.json", kit)
    write(tmp_path / brands.KITS / "padaria/logo.svg", "<svg/>")
    write(tmp_path / brands.KITS / "pixel/brand.json", kit)
    write(tmp_path / "animation/dist/animation.manifest.json", {"brands": [
        {"id": "lotus", "name": "Lotus", "colors": {"accent": "#BE1622"}, "fonts": [{"token": "display", "family": "Exo 2"}, {"token": "math", "family": "K"}]},
        {"id": "pixel", "name": "Pixel", "colors": {}, "fonts": []}]})
    cards = by_name(brands.export(tmp_path))
    assert {n: c["owner"] for n, c in cards.items()} == {"padaria": "padaria", "pixel": "lotus", "lotus": "lotus"}
    assert cards["padaria"]["preview"].endswith("padaria/logo.svg") and cards["pixel"]["preview"] == ""
    assert cards["lotus"]["summary"] == "cor #BE1622 · fonte Exo 2" and all(c["license"] == contract.BRAND_RULE for c in cards.values())


# --- the real repository

@pytest.fixture(scope="module")
def real():
    return {m.MODULE: m.export(ROOT) for m in ALL}


def test_every_real_card_is_valid_and_has_its_own_id(real):
    cards = [c for e in real.values() for c in e.items]
    assert {c["id"]: contract.problems(c) for c in cards if contract.problems(c)} == {}
    assert [i for i, n in Counter(c["id"] for c in cards).items() if n > 1] == []
    written_as = {m.MODULE: cards_module(m) for m in ALL}
    assert all(c["module"] == written_as[m] for m, e in real.items() for c in e.items)


def test_no_real_card_carries_the_folder_of_the_user_or_an_invented_approval(real):
    text = json.dumps([e.items for e in real.values()], ensure_ascii=False)
    assert "clone-reference" not in text and "C:/" not in text and "Users" not in text
    # only these catalogue entries record the user's words, each as they were said
    said = {c["id"]: (c["approval"]["words"], c["approval"]["date"]) for e in real.values() for c in e.items if c["approval"]}
    assert said == {"pixelstudio/track/irisac_orquestra": ("Gostei da terceira", "2026-12-23"), "pixelstudio/track/cygana_assalto": ("B", "2026-12-24"),
                    "pixelstudio/track/hd_por_dentro": ("Aprovado a musica", "2026-12-28"),
                    "pixelstudio/track/atomx_faroeste": ("Aprovados", "2026-12-28"),
                    "pixelstudio/track/lotus_obrigado": ("Salva os assets", "2026-12-29"), "pixelstudio/track/lotus_bossa_de_espera": ("Salva os assets", "2026-12-29"),
                    # the pieces of the P1 proof that were not in the library yet
                    **{f"pixelstudio/object/{n}": ("Eu gostei dos assets desse daqui", "2026-12-25") for n in ("bacia", "desenho_buque_girassois")}}


def test_the_sounds_made_by_code_are_found_in_portuguese(real):
    from library.search import search
    cards = [c for e in real.values() for c in e.items]
    ids = lambda text: [c["id"] for c in search(cards, text)[0]]
    assert "pixelstudio/sound/patinho" in ids("patinho") and "pixelstudio/sound/telefone_de_mesa" in ids("telefone") and "pixelstudio/sound/fundo_mar" in ids("mar")
    assert all("/sound/" in i for i in ids("barulho")[:20]) and "pixelstudio/track/cygana_assalto" in ids("musica cygana")
    # a track is chosen by someone who cannot listen: by genre, mood, instrument and use
    tracks = lambda text: [i for i in ids(text) if i.startswith("pixelstudio/track/")]
    assert ids("música engraçada de suspense") == ["pixelstudio/track/cygana_assalto"] == tracks("praia") == tracks("detetive")
    assert tracks("faroeste") == ["pixelstudio/track/atomx_faroeste"] and set(tracks("vibrafone")) == {f"pixelstudio/track/{n}" for n in ("atomx_faroeste", "cygana_assalto", "lotus_bossa_de_espera", "lotus_obrigado")}
    assert tracks("romântica") == ["pixelstudio/track/irisac_orquestra"] == tracks("música com violino") == tracks("música para um pedido")
    assert all(c["license"] == "ClipForge" and "sem amostra" in c["summary"] for c in cards if c["module"] == "pixelstudio" and c["kind"] in ("sound", "track"))


def test_every_icon_of_the_engine_is_found_in_portuguese(real):
    """A new icon fails here until the glossary has its name."""
    from library.search import newest, search
    manifest = json.loads(animation._manifest(ROOT).read_text(encoding="utf-8"))
    icons = {name for group in ("elements", "templates") for e in manifest[group] for name in animation._icons(e["props"])}
    named = {w for alike in json.loads((ROOT / "library/glossary.json").read_text(encoding="utf-8"))["words"].values() for w in alike}
    not_icons = {"shape", "dot", "square", "sound"}     # the outline and the points of data.sprite-swarm; «som» is already a kind
    assert {"ship", "gear", "router"} <= icons and icons - not_icons <= named
    assert [c["id"] for c in search(newest(real["animation"].items), "navio")[0]][0] == "animation/element/data.ghost-icon@2"


def test_the_real_catalogues_are_whole(real):
    from scene3d.validate.registry import PROCEDURAL_PROPS
    names = {c["id"] for e in real.values() for c in e.items}
    assets = json.loads((ROOT / "scene3d/library/library.json").read_text(encoding="utf-8"))["assets"]
    assert len(real["scene3d"].items) == len(assets) + len(PROCEDURAL_PROPS) + len(list((ROOT / "scene3d/rooms").glob("*.room.json")))
    assert {"scene3d/object/balcao", "pixelstudio/action/acenar", "voices/voice/am_michael", "brands/brand/pixel",
            "verticalad/element/chat", "scene3d/place/bancada-tecnica"} <= names
    owners = {c["id"]: c["owner"] for e in real.values() for c in e.items}
    assert owners["pixelstudio/character/irisac"] == owners["scene3d/place/bancada-tecnica"] == "lotus"
    assert owners["scene3d/place/sala-servidor"] == "livre"                          # no brand in the room: it serves any of them
    credited = [c for c in real["scene3d"].items if c["license"].startswith("CC-BY")]
    assert credited and all("com crédito a" in c["license"] for c in credited)


def test_a_room_is_called_by_its_title(real):
    assert {c["title"] for c in real["scene3d"].items if c["kind"] == "place"} >= {"Bancada técnica", "Escritório pequeno"}


def test_the_colour_map_is_the_image_of_a_material_only_when_it_is_installed(tmp_path, monkeypatch):
    monkeypatch.setenv("CLIPFORGE_SCENE3D_ASSETS", str(tmp_path))
    maps = [p for p in scene3d.inputs(ROOT) if p.is_relative_to(tmp_path)]
    assert len(maps) == sum(c["kind"] == "material" for c in scene3d.export(ROOT).items)
    assert not any(c["preview"] for c in scene3d.export(ROOT).items)
    write(maps[0], "x")
    assert [resolve(c["preview"]) for c in scene3d.export(ROOT).items if c["preview"]] == [maps[0]]


def test_paths_are_written_without_the_user(tmp_path, monkeypatch):
    from pathlib import Path
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "casa")
    assert written(tmp_path / "repo/a/b.txt", tmp_path / "repo") == "a/b.txt"
    assert written(tmp_path / "casa/x.png", tmp_path / "repo") == "~/x.png"
    assert main_checkout(tmp_path) == tmp_path

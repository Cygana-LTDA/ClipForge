"""scripts/boundaries.py: the real repository follows its list, and each kind of wrong link is reported."""
import copy
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
import boundaries  # noqa: E402
import module_map  # noqa: E402

FILES = {
    "som/__init__.py": "", "som/base/onda.py": "import math", "som/editar/pista.py": "from som.base import onda",
    "som/voz/fala.py": "", "video/montagem/junta.py": "import som\n", "video/montagem/corte.py": "",
    "backend/src/ClipForge.Core/Color/Lut.cs": "public sealed class Lut { }",
    "backend/src/ClipForge.Core/Editing/Cut.cs": "public sealed class Cut { Lut look; }",
}
LISTED = {
    "modules": {"som": {"what": "x", "door": ["som"], "order": ["base", "editar"], "isolated": ["voz"]},
                "video": {"what": "x"}, "backend": {"what": "x"}},
    "links": {"video -> som": {"why": "usa o som"}}, "circles": [],
    "csharp": {"uses": {"Core:Editing": ["Core:Color"]}, "circles": []}, "resources": [],
}


def check(changed: dict[str, str | None] = {}, listed: dict | None = None, others: list[str] = ()) -> list[str]:
    files = {k: v for k, v in {**FILES, **changed}.items() if v is not None}
    return boundaries.problems(boundaries.Code(files, others), listed or LISTED)


def test_the_repository_follows_the_list():
    code = boundaries.read_repo()
    assert len(code.links) > 30 and len(code.folders) > 20, "the reader of links stopped finding them"
    listed = json.loads(boundaries.LIST.read_text(encoding="utf-8"))
    found = boundaries.problems(code, listed) + boundaries.drawing_problems(code, listed)
    assert found == [], "veja docs/index.html#arquitetura-fronteiras"
    # The drawing here too: reading the whole repository again would be another two seconds.
    drawn = (boundaries.REPO / "docs/modulos.html").read_text(encoding="utf-8")
    assert drawn == module_map.draw(code, listed), "desenho velho: rode python scripts/module_map.py --out docs/modulos.html"


def test_the_small_repository_of_these_tests_is_right():
    assert check() == []


@pytest.mark.parametrize(("path", "text", "said"), [
    ("video/a.py", "from som.base import onda", "video/a.py usa som.base"),
    ("video/a.py", "def f():\n    import onda", "video/a.py usa onda"),
    ("video/a.py", "from som import base", "video/a.py usa som.base"),
    ("video/a.py", "from som import _segredo", "video/a.py usa som._segredo"),
    ("video/a.py", "import som\nsom.base.onda", "video/a.py usa som.base"),
    ("video/a.py", "import som as s\nx = s._PORTA", "video/a.py usa som._PORTA"),
    ("video/a.py", "import som\nx = som.__all__, som.medir", None),
    ("video/a.py", "importlib.import_module('som.base.onda')", "video/a.py usa som.base.onda"),
    ("video/a.py", "x = import_module('onda')", "video/a.py usa onda"),
    ("video/a.py", "x = __import__('onda')", "video/a.py usa onda"),
    ("video/a.py", "runpy.run_module('onda')", "video/a.py usa onda"),
    ("video/a.py", "sys.path.insert(0, str(ROOT / 'som' / 'base'))", "video/a.py usa som/base"),
    ("video/a.py", "P = '../som/base/onda.py'", "video/a.py usa som/base/onda.py"),
    ("video/a.py", "run([exe, '-m', 'som.editar'])", "video/a.py usa -m som.editar"),
    ("video/a.py", "run([exe], cwd=ROOT / 'som')\nimport video", None),
    ("video/a.py", "run([exe], cwd=root / 'video')\nx = pasta / 'som' / f'{n}.wav'", None),
    ("som/base/b.py", "import corte", "som/base/b.py usa corte (som -> video)"),
    ("video/a.ts", "import { x } from '../som/base/onda.py';", "video/a.ts usa som/base/onda.py"),
    ("video/a.ts", "import { x } from '../som/tela';", "video/a.ts usa som/tela"),
    ("video/a.ts", "const all = import.meta.glob('../som/*/tela.ts');", "video/a.ts usa som/*/tela.ts"),
    ("backend/src/ClipForge.Core/A.cs", 'var p = Path.Combine(root, "som", "base", "onda.py");', "usa som/base/onda.py"),
    ("backend/src/ClipForge.Core/A.cs", 'Run(python, "-m", "som.base");', "usa -m som.base"),
])
def test_a_link_outside_the_list_is_reported(path, text, said):
    found = check({path: text}, others=["som/tela.ts"])
    assert found == [] if said is None else any("ligação nova" in f and said in f for f in found), found


@pytest.mark.parametrize(("said", "others", "counts"), [
    ("../som/tela.js", ["som/tela.ts"], True), ("../som/dist/tela.js", ["som/tela.ts"], True), ("../som/${n}.ts", ["som/tela.ts"], True),
    ("../som/lista", ["som/lista.json"], True), ("../som/lista.json", ["som/lista.json"], True), ("../som/base", [], True),
    ("../som/X.tsx", ["som/tela.ts"], True), ("../som/X.tsx", ["som/tela.ts", "video/telas/som/X.tsx"], False),      # right from video/telas/<folder>/
    ("../som/X.tsx", ["som/X.tsx", "video/telas/som/X.tsx"], True),
    ("../som/X.tsx", [], False),        # som has no script: the program writes a file for another folder, and this is an import of that one
])
def test_an_address_of_a_script_counts_also_when_no_file_has_that_name(said, others, counts):
    assert bool(check({"video/a.ts": f"import y from '{said}'"}, others=others)) == counts


@pytest.mark.parametrize("text", [
    '"""Veja som/base/onda.py."""', "# import onda", "raise ValueError('o som/base não abriu')\nx = 'som/nada/aqui.py'",
    "import base64", "NOTE = 'docs/index.html'"])
def test_prose_is_not_a_link(text):
    assert [f for f in check({"video/a.py": text}, others=["docs/index.html"]) if "x.py" in f] == []


def test_a_folder_of_its_own_without_init_is_not_the_one_of_another_module():
    """pixelstudio/comandos has no __init__.py, and audio/comandos has."""
    files = {"som/base/__init__.py": "", "video/base/x.py": "from base import x"}
    assert check(files) == [] and any("usa base" in f for f in check({**files, "video/base/x.py": None, "video/a.py": "from base import x"}))


def test_what_left_the_code_leaves_the_list():
    assert check({"video/montagem/junta.py": ""}) == ["a ligação video -> som acabou: tire da lista"]
    listed = copy.deepcopy(LISTED)
    listed["links"]["video -> som"] |= {"debt_note": "antiga", "debt": {"video/montagem/junta.py": ["som.base"]}}
    assert check({"video/montagem/junta.py": "import som\nimport som.base"}, listed) == []
    assert check(listed=listed) == ["dívida paga: tire som.base de video/montagem/junta.py em video -> som"]
    del listed["links"]["video -> som"]["debt_note"]
    assert any("debt_note" in f for f in check({"video/montagem/junta.py": "import som\nimport som.base"}, listed))


def test_a_folder_without_owner_and_a_new_circle():
    assert "pasta sem dono: declare «novo» em modules" in check({"novo/a.py": ""})
    listed = copy.deepcopy(LISTED)
    listed["links"]["som -> video"] = {"why": "x"}
    assert check({"som/base/b.py": "import corte"}, listed) == ["círculo novo entre módulos: som <-> video"]


def test_the_order_inside_a_module():
    assert check({"som/base/b.py": "from som.editar import pista"}) == ["fora da ordem em som: som/base/b.py usa som/editar"]
    assert check({"som/base/b.py": "from ..editar.pista import x"}) == ["fora da ordem em som: som/base/b.py usa som/editar"]
    assert check({"som/voz/b.py": "import som.base.onda"}) == ["fora da ordem em som: som/voz/b.py usa som/base"]
    # and nobody uses the isolated one, not even the door, by import or by the path of its program
    for text in ("from som.voz import fala", "from som import voz", "P = ROOT / 'som' / 'voz' / 'fala.py'", "run([exe, 'som/voz/fala.py'])"):
        assert check({"som/editar/b.py": text}) == ["fora da ordem em som: som/editar/b.py usa som/voz"], text
        assert check({"som/__init__.py": text}) == ["fora da ordem em som: som/__init__.py usa som/voz"], text
    assert check({"som/editar/b.py": '"""Veja som/voz/fala.py."""'}) == []
    # the programs of the isolated one import each other by the bare name; another folder that does the same is caught
    assert check({"som/voz/b.py": "import fala"}) == []
    assert check({"som/editar/b.py": "import fala"}) == ["fora da ordem em som: som/editar/b.py usa som/voz"]
    assert check({"som/base/b.py": "import_module('som.editar.pista')"}) == ["fora da ordem em som: som/base/b.py usa som/editar"]
    assert check({"som/novo/b.py": "from som.base import onda"}) == ["som/novo não tem lugar na ordem de som"]


def test_the_bare_name_in_a_package_is_the_file_of_the_other():
    """scene3d and the ad both have a matte.py: with the folder of the ad open, `import matte` in scene3d loads the one of the ad."""
    both = {"pacote/__init__.py": "", "pacote/corte.py": "", "pacote/usa.py": "import corte"}
    listed = {**LISTED, "modules": {**LISTED["modules"], "pacote": {"what": "x"}}}
    assert check(both, listed) == ["ligação nova: pacote/usa.py usa corte (pacote -> video)"]
    assert check({**both, "pacote/usa.py": "from pacote import corte"}, listed) == []


def test_the_folders_of_the_csharp():
    lut = "backend/src/ClipForge.Core/Color/Lut.cs"
    assert check({lut: "public sealed class Lut { Cut c; }"}) == [
        "ligação nova no C#: Core:Color passou a usar Core:Editing", "círculo novo entre pastas do C#: Core:Color <-> Core:Editing"]
    assert check({lut: 'public sealed class Lut { /* Cut */ string s = "Cut"; } // Cut'}) == []
    assert check({lut: "public sealed class Lut { Editing.Cut c; }"})[0] == "ligação nova no C#: Core:Color passou a usar Core:Editing"      # with its folder before
    assert check({lut: "public sealed class Lut { ClipForge.Core.Editing.Cut c; }"})[0].endswith("Core:Color passou a usar Core:Editing")
    loose = {"backend/src/ClipForge.Api/Services/Loose.cs": "public class Loose { }", "backend/src/ClipForge.Api/Models/Shot.cs": "public class Shot { Services.Loose x; }"}
    assert check(loose) == ["ligação nova no C#: Api:Models passou a usar Api:(soltos)"]
    assert check({lut: "public sealed class Lut { int x = Look.Cut + shot.Cut; }"}) == []
    assert check({"backend/src/ClipForge.Core/Editing/Cut.cs": "public sealed class Cut { }"}) == [
        "dívida paga no C#: Core:Editing não usa mais Core:Color, tire da lista"]


def test_in_the_core_a_type_of_the_api_is_only_a_word():
    """The Core cannot see the API: a member there with the name of a type of it, like «Narration», is not a link."""
    api = "backend/src/ClipForge.Api/Models/Shot.cs"
    assert check({api: "public sealed class Shot { }", "backend/src/ClipForge.Core/Color/Lut.cs": "public sealed class Lut { int Shot; }"}) == []


@pytest.mark.parametrize("path, text", [
    ("video/a.py", 'f = "loudnorm=I=-14"'), ("video/a.py", "def true_peak(x): pass"), ("video/a.ts", 'const f = `alimiter=limit=0.9`'),
    ("video/a.py", 'w = wave.open(path)'), ("backend/src/ClipForge.Core/A.cs", 'h[..4].SequenceEqual("RIFF"u8) &&\n  h[8..12].SequenceEqual("WAVE"u8)'),
    ("video/a.py", 'f = "zscale=t=linear,tonemap=tonemap=hable:desat=0"'), ("video/a.py", 'stamp = [info.st_dev, info.st_ino]'), ("video/a.py", 'x = gitdir / "commondir"'),
    ("video/a.py", 'c = cv2.CascadeClassifier(path)'), ("video/a.py", 'x = net.run(None, dict(downsample_ratio=r))'), ("video/a.py", 'def free_box(box): pass'),
    ("video/a.py", "import verticalad.scripts.montagem.for_scene3d as porta"), ("video/a.py", 'porta = import_module("for_scene3d")'),
    ("video/a.py", "from verticalad.scripts.montagem import (\n    for_scene3d)"), ("video/a.py", 'porta = import_module(\n    "for_scene3d")'),
    ("video/a.cjs", "const c = ['C:/Program Files/Google/Chrome/Application/chrome.exe'];"), ("video/a.py", r'c = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"'),
    ("video/a.py", 'c = shutil.which("msedge")'), ("video/a.py", 'c = shutil.which("chromium")'), ("video/a.js", "const c = ['/usr/bin/chromium'];"), ("video/a.py", 'c = base / "chrome.exe"'),
    ("video/a.py", "f = 'ebur128'"), ("video/a.py", 'run(["ffmpeg", "-af", "volumedetect"])'), ("video/a.py", "f = cv2.FaceDetectorYN.create(m, '', s)"), ("video/a.py", "import mediapipe as mp"),
    ("video/a.py", "net = ort.InferenceSession(str(model))"), ("video/a.py", 'c = base / "Google" / "Chrome" / "Application"'), ("video/a.cjs", "const c = path.join(base, 'Microsoft', 'Edge', 'Application');"),
    ("video/a.mjs", "export async function paintFrame(canvas, composition) {}"), ("video/a.ts", "const paintSceneFrame = () => 1")])
def test_a_new_copy_of_what_has_a_home_is_reported(path, text):
    """With the marks of the real list: what they stop finding, nobody sees."""
    real = json.loads(boundaries.LIST.read_text(encoding="utf-8"))["resources"]
    listed = {**LISTED, "resources": [{**rule, "others": {}} for rule in real]}
    found = check({path: text}, listed)
    assert len(found) == 1 and found[0].startswith(f"cópia nova: {path} faz por conta própria")
    assert check({path: "x = 1"}, listed) == []
    assert check({path: text}, {**listed, "resources": [{**rule, "others": {path: "why"}} for rule in listed["resources"]]})[0].startswith(f"{path} não faz mais")


def test_a_comment_or_the_image_of_the_same_family_is_not_a_copy():
    real = json.loads(boundaries.LIST.read_text(encoding="utf-8"))["resources"]
    listed = {**LISTED, "resources": [{**rule, "others": {}} for rule in real]}
    assert check({"video/a.py": "# loudnorm= is of the sound", "backend/src/ClipForge.Core/A.cs": '// alimiter=\nh.SequenceEqual("RIFF"u8) && h.SequenceEqual("WEBP"u8)',
                  "video/b.mjs": "const own = join(cache, 'chrome-headless-shell.exe');  // Chromium"}, listed) == []      # the animation has a browser of its own

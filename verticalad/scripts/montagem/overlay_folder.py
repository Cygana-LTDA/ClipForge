"""The overlay stage: the folder the UI layer is rendered from (template + brand kit + logos + the video's own timeline and
scene + data).
"""
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import ad_timing
import adlib
import module_home
from media import media_tools


def hex_rgb(h):
    h = h.lstrip("#"); return ",".join(str(int(h[i:i + 2], 16)) for i in (0, 2, 4))


def apply_color_overrides(kit: dict, overrides: dict | None) -> dict:
    """Kit colours with the edit's per-video `colors` applied (item 8: e.g. a chat-green problem
    phase for one video). A key the kit does not define is a colour of this video only, for its own
    timeline, scene.css or a variable the template reads with a fallback. The template reads no other,
    so the log names it: a typing error would otherwise change nothing, in silence."""
    own = sorted(set(overrides or {}) - set(kit))
    if own:
        media_tools.log(f"! edit.json colors: {', '.join(own)} não está no kit e vale só neste vídeo, como var(--{own[0]}); "
                        f"o kit tem {', '.join(sorted(kit))}")
    return {**kit, **(overrides or {})}


def brand_css(colors: dict, font_name: str) -> str:
    css = [f"@font-face{{font-family:'BrandFont';src:url('{font_name}') format('truetype');font-weight:100 900}}",
           ":root{--font:'BrandFont';" + "".join(f"--{k}:{v};--{k}Rgb:{hex_rgb(v)};" for k, v in colors.items()) + "}"]
    return "\n".join(css) + "\n"


SCENE_MARKER = "<!--SCENE-->"
# Only a marker alone on its line is replaced: the template's header comment mentions the marker
# too, and injecting markup there would land inside (or break) that comment.
SCENE_MARKER_LINE = re.compile(r"^[ \t]*<!--SCENE-->[ \t]*$", re.M)


def inject_scene(html: str, scene_html: str | None, with_css: bool) -> str:
    """Per-video scene (item 3): scene.html replaces the template's <!--SCENE--> marker line and
    scene.css is linked after brand.css/template styles so the video's rules win."""
    if scene_html is not None:
        if SCENE_MARKER_LINE.search(html):
            html = SCENE_MARKER_LINE.sub(lambda _: scene_html, html, count=1)
        else:
            media_tools.log(f"! template overlay.html has no {SCENE_MARKER} marker; scene.html copied but not injected")
    if with_css:
        if "</head>" not in html:
            raise ValueError("template overlay.html has no </head>: cannot link scene.css")
        html = html.replace("</head>", '<link rel="stylesheet" href="scene.css">\n</head>', 1)
    return html


SAFE_SCRIPTS = '<script src="safe.js"></script>\n<script src="fitsafe.js"></script>\n'
TIMELINE_TAG = '<script src="timeline.js"></script>'


def inject_fit_safe(html: str) -> str:
    """scenes.fitSafe: load safe.js (window.SAFE) and fitsafe.js after the scene library, right
    before the video's timeline.js, which is where the cards are created and rendered."""
    if TIMELINE_TAG not in html:
        raise ValueError("template overlay.html has no timeline.js script tag: cannot load fitsafe.js")
    return html.replace(TIMELINE_TAG, SAFE_SCRIPTS + TIMELINE_TAG, 1)


def stage_fit_safe(ed: adlib.Edit, ov: Path) -> bool:
    """scenes.fitSafe (opt-in, 2026-12-10): the Scenes cards stay in the safe area of the edit's
    destinations (renderer/fitsafe.js, the zones.free_box rule). Writes safe.js, copies fitsafe.js
    and loads both in overlay.html; without the field both files are removed (an overlay folder
    reused after turning it off must hash like a fresh one) and the page is the template's."""
    from formats import zones
    files = (ov / "safe.js", ov / "fitsafe.js")
    if (ed.data.get("scenes") or {}).get("fitSafe") is not True:
        for f in files:
            f.unlink(missing_ok=True)
        return False
    rects = [list(r) for _, _, r in zones.unsafe_rects(zones.destinations_of(ed))]
    module_home.write_js(files[0], "SAFE", {"w": zones.W, "h": zones.H, "zones": rects})
    shutil.copy2(module_home.MODULE_DIR / "renderer" / "fitsafe.js", files[1])
    page = ov / "overlay.html"
    page.write_text(inject_fit_safe(page.read_text(encoding="utf-8")), encoding="utf-8")
    return True


LOGO_DEFAULT = "vertical"
# Appended to brand.css when the template's logo is a variant (edit.json `logo` or brand.json
# logos.onDark): on 01/12 the all-red logo lost contrast over the template's red glows, and on 07/12
# the rule became the all-red logo on a dark background with the red glow moved away from it, not
# another version of the logo. So the brand flash gets a dark halo instead of the red one and the
# end card's red glow moves down, behind the title and button. !important: the flash halo is an
# inline style and the template's own #endbg rule comes after brand.css.
LOGO_VARIANT_CSS = (
    "/* logo variant (edit.json logo / brand.json logos.onDark): dark halo, red glow away from the logo */\n"
    "#logoFlash>div{background:radial-gradient(circle,rgba(var(--bgRgb),.85),transparent 62%) !important}\n"
    "#endbg{background:radial-gradient(800px 800px at 50% 62%,rgba(var(--accentRgb),.34),transparent 70%),"
    "radial-gradient(1200px 900px at 50% 100%,rgba(var(--accentDeepRgb),.28),transparent 70%),var(--bg) !important}\n")


def overlay_logo_key(ed: adlib.Edit, logos: dict) -> str:
    """Key of brand.json `logos` shown by the template (#logoFlash, #eLogo): the edit's `logo`, else
    the kit's `onDark` (the variant for the dark backgrounds of the template), else `vertical`. Kits
    without `onDark` and edits without `logo` keep the logo every approved video used."""
    files = {k: v for k, v in logos.items() if k != "onDark"}
    default = logos.get("onDark", LOGO_DEFAULT)
    if default not in files:
        raise ValueError(f"brand {ed.data['brand']}: logos.onDark {default!r} is not a logo of the kit ({', '.join(files)})")
    key = ed.data.get("logo", default)
    if key not in files:
        raise ValueError(f"edit.json logo {key!r}: the {ed.data['brand']} kit has the logos {', '.join(files)}")
    return key


def stage_logos(ed: adlib.Edit, brand_dir: Path, logos: dict, ov: Path) -> str:
    """Brand logos of the overlay page: logo-vertical.svg is the logo the template shows
    (overlay_logo_key), logo-symbol.svg the icon, and every logo of the kit is also copied to
    logos/<key>.svg so a scene.html can use another one (<img src="logos/red.svg">) instead of
    pasting the SVG (Shiva 09/12). Returns the key shown."""
    key = overlay_logo_key(ed, logos)
    shutil.copy2(brand_dir / logos[key], ov / "logo-vertical.svg")
    shutil.copy2(brand_dir / logos["symbol"], ov / "logo-symbol.svg")
    folder = ov / "logos"
    shutil.rmtree(folder, ignore_errors=True)       # a previous build of another kit left its own logos
    folder.mkdir()
    for k, name in logos.items():
        if k != "onDark":
            shutil.copy2(brand_dir / name, folder / f"{k}{Path(name).suffix}")
    return key


DATA_SCRIPT = '<script src="data.js"></script>'


def stage_overlay_data(ed: adlib.Edit, ov: Path) -> None:
    """overlay.data (2026-12-10): overlay/data.js with window.DATA (the JSON files by name) and
    window.DATA_TAKES (pagetext.page_takes), loaded right before engine.js. Only edits with the field get the
    file and the script tag; template/scenes/page.js (Scenes.page, pageAt) reads them."""
    import pagetext
    data = pagetext.load_pages(ed)
    if not data:
        # an overlay folder reused after removing overlay.data must hash like a fresh one (stage_fit_safe)
        (ov / "data.js").unlink(missing_ok=True)
        return
    for name, doc in data.items():
        if pagetext.is_page(doc) and name not in ed.sources:
            media_tools.log(f"! overlay.data.{name}: a site scroll named after no source; pageAt only follows a page "
                            f"named after the source of the take (sources: {', '.join(ed.sources)})")
    takes = pagetext.page_takes(ed, data)
    (ov / "data.js").write_text(
        "window.DATA = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n" +
        "window.DATA_TAKES = " + json.dumps(takes, ensure_ascii=False, indent=1) + ";\n", encoding="utf-8")
    page = ov / "overlay.html"
    html = page.read_text(encoding="utf-8")
    if DATA_SCRIPT not in html:
        anchor = '<script src="engine.js"></script>'
        if anchor not in html:
            raise RuntimeError("overlay.html has no engine.js script tag to load data.js before")
        page.write_text(html.replace(anchor, DATA_SCRIPT + "\n" + anchor, 1), encoding="utf-8")
    pages = sorted({t["page"] for t in takes.values()})
    media_tools.log(f"overlay data: {', '.join(data)}" + (f" · páginas: {', '.join(pages)} em {', '.join(takes)}" if takes else ""))


def stage_overlay(ed: adlib.Edit, work: Path, fit_captions: bool = True):
    """`fit_captions=False` (build.py --plan) skips captions.fitSafe, which measures in the browser."""
    d = ed.data
    ov = work / "overlay"; ov.mkdir(exist_ok=True)
    # copy the whole template folder (overlay.html, engine.js and any subfolder such as scenes/), so
    # template additions reach the renderer without touching this stage
    shutil.copytree(module_home.MODULE_DIR / "template", ov, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__"))
    brand_dir = module_home.BRANDS_DIR / d["brand"]
    b = json.loads((brand_dir / "brand.json").read_text(encoding="utf-8"))
    logo = stage_logos(ed, brand_dir, b["logos"], ov)
    font = brand_dir / b["font"]["file"]
    shutil.copy2(font, ov / font.name)
    colors = apply_color_overrides(b["colors"], d.get("colors"))
    (ov / "brand.css").write_text(brand_css(colors, font.name) + (LOGO_VARIANT_CSS if logo != LOGO_DEFAULT else "")
                                  + adlib.scene_shape_css(d.get("scenes")), encoding="utf-8")
    text = ((d.get("scenes") or {}).get("shape") or {}).get("text", 1)
    if not adlib.SCENE_TEXT_EASY[0] <= text <= adlib.SCENE_TEXT_EASY[1]:
        media_tools.log(f"! scenes.shape.text {text:g}: confira os textos na prévia; a esteira, o fluxograma e o que tem altura fixa não crescem com a letra")
    for f in ("timing.js", "captions.js"):
        shutil.copy2(work / f, ov / f)
    ad_timing.refresh_picture_timing(ed, ov / "timing.js")
    import capstyle
    if capstyle.hidden_takes(ed):
        # takes[].caption.hide: the hidden takes' groups leave overlay/captions.js (the words stage's
        # file keeps them, with the timing), so engine.js draws no caption there
        import safearea
        module_home.write_js(ov / "captions.js", "CAPS", capstyle.drop_hidden(ed, safearea.read_caps(ov / "captions.js")))
    if capstyle.has_styles(ed):
        # captions.style / takes[].caption (capstyle.py): each group gets its take's style as `s`.
        # Only overlay/captions.js changes, so moving a caption needs --stages overlay (no words, no
        # Whisper queue) and edits without the fields keep the words stage's file byte for byte.
        # Before captions.fitSafe, so the fit measures the groups where they are drawn.
        import safearea
        for note in capstyle.reading_notes(ed):
            media_tools.log(f"! {note}")
        module_home.write_js(ov / "captions.js", "CAPS", capstyle.apply_to_caps(ed, safearea.read_caps(ov / "captions.js")))
    # window.HOOK: {id, title} of a hook version (engine.js uses title for the opening headline and
    # timelines may branch on HOOK.id); {id: null, title: null} for the main version
    module_home.write_js(ov / "hook.js", "HOOK", {"id": (ed.hook or {}).get("id"), "title": (ed.hook or {}).get("title")})
    o = d["overlay"]
    shutil.copy2(ed.rel(o["timeline"]), ov / "timeline.js")
    scene_html = None
    for key, name in (("html", "scene.html"), ("css", "scene.css")):
        if o.get(key):
            src = ed.rel(o[key])
            if not src.is_file():
                raise FileNotFoundError(f"overlay.{key}: {src} not found")
            shutil.copy2(src, ov / name)
            if key == "html":
                scene_html = src.read_text(encoding="utf-8")
    if scene_html is not None or o.get("css"):
        page = ov / "overlay.html"
        page.write_text(inject_scene(page.read_text(encoding="utf-8"), scene_html, bool(o.get("css"))), encoding="utf-8")
    stage_overlay_data(ed, ov)
    if stage_fit_safe(ed, ov):
        media_tools.log("scenes.fitSafe: os cards da biblioteca de Scenes ficam na área segura dos destinos")
    if fit_captions and (d.get("captions") or {}).get("fitSafe") is True:
        # Opt-in only: without captions.fitSafe the caption groups (and every approved render) stay
        # exactly as the words stage wrote them; preview/review then only warn and suggest the break.
        # The fit measures the groups in this very page (renderer/capfit.js) and rewrites only
        # overlay/captions.js, so the frames receipt sees the change.
        import safearea
        for line in safearea.fit_overlay_captions(ed, work):
            media_tools.log(line)
    media_tools.log(f"overlay folder ready: {ov}")

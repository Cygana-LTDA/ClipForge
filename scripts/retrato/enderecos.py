"""Where each piece under proof lives: the one table that a step of the plan changes when it moves something.

Each piece has its addresses from the newest to the oldest. An address is `package.module` (from the root of the code) or
`folder:module` (a loose module, found through sys.path as the ad's are). For each function the first address that has it answers, so a
file divided in two stays one line here: put both homes in it. The cases never name an address, only the piece.

A piece that is in no address is an error, never a case left out. A file that exists and does not import is an error too."""

AD = "verticalad/scripts"

# {piece: (addresses, newest first)}
PIECES = {
    # Steps 3 and 4: the media module, and the areas of the screen.
    "media_tools": ("media.media_tools", f"{AD}/comum:media_tools"),
    "safe_write": ("media.safe_write", f"{AD}/comum:safe_write"),
    "media_cache": ("media.media_cache", f"{AD}/comum:reuse_report", f"{AD}/comum:media_cache"),
    "keys": ("media.keys", f"{AD}/comum:build_cache"),
    "checkout": ("media.checkout", f"{AD}/comum:module_home"),
    "matte": ("media.matte", f"{AD}/recorte:matte"),
    "face": ("media.face", f"{AD}/comum:face"),
    "zones": ("formats.zones", f"{AD}/comum:zones"),
    # Step 5: the two doors between the ad and the Cenário 3D.
    "scene3d_document": ("scene3d.for_ad", "scene3d.validate.document"),
    "scene3d_edit": ("scene3d.for_ad", "scene3d.validate.edit"),
    "scene3d_moves": ("scene3d.for_ad", "scene3d.validate.moves"),
    "scene3d_credits": ("scene3d.for_ad", "scene3d.library.credits"),
    # What stays where it is, and is asked through the pieces above.
    "adlib": (f"{AD}/comum:adlib",),
    "ad_sound": (f"{AD}/montagem:ad_sound",),
    "base_stage": (f"{AD}/montagem:base_stage",),
    "build": (f"{AD}/montagem:build",),
    "cached_blocks": (f"{AD}/montagem:cached_blocks",),
    "compose_stage": (f"{AD}/montagem:compose_stage",),
    "contact_shadow": (f"{AD}/montagem:contact_shadow",),
    "final_video": (f"{AD}/montagem:final_video",),
    "layer_matte": (f"{AD}/recorte:layer_matte",),
    "layer_plan": (f"{AD}/montagem:layer_plan",),
    "sample_ad": (f"{AD}/material:sample_ad",),
    "scene3d_source": (f"{AD}/montagem:scene3d_source",),
    "take_plates": (f"{AD}/montagem:take_plates",),
    "take_speech": (f"{AD}/montagem:take_speech",),
    "s3_approval": ("scene3d.approval.hashes",),
    "s3_build_input": ("scene3d.validate.build_input",),
    "s3_caption": ("scene3d.checks.caption",),
    "s3_colour": ("scene3d.person.colour",),
    "s3_composite": ("scene3d.person.composite",),
    "s3_feet": ("scene3d.checks.feet",),
    "s3_fit": ("scene3d.person.fit",),
    "s3_footage": ("scene3d.person.footage",),
    "s3_geometry": ("scene3d.lint.geometry",),
    "s3_masks": ("scene3d.render.masks",),
    "s3_matte_check": ("scene3d.checks.matte",),
    "s3_moments": ("scene3d.preview.moments",),
    "s3_pilot": ("scene3d.person.pilot",),
    "s3_pipeline": ("scene3d.render.pipeline",),
    "s3_recording": ("scene3d.person.recording",),
    "s3_relight": ("scene3d.render.relight",),
    "s3_resolve": ("scene3d.validate.resolve",),
    "s3_sequence": ("scene3d.person.sequence",),
    "s3_stance": ("scene3d.person.stance",),
    "s3_synthetic": ("scene3d.person.synthetic",),
    "library_previews": ("library.previews",),
}

# {file: (paths, newest first)}, for what is not Python or runs as a command of its own.
FILES = {
    "motion.cjs": ("carousel/motion.cjs", "verticalad/renderer/motion.cjs"),
    "svg.cjs": ("carousel/svg.cjs", "verticalad/renderer/svg.cjs"),
    "canvas.mjs": ("carousel/canvas.mjs", "frontend/src/motion/canvas.mjs"),
    "frames.js": ("verticalad/renderer/frames.js",),
    "probe.js": ("verticalad/renderer/probe.js",),
    "renderer lock": ("verticalad/renderer/package-lock.json",),
    "person.py": ("worker/matting/person.py",),
    "detect.py": ("worker/reframing/detect.py",),
    "build.py": (f"{AD}/montagem/build.py",),
    "ad examples": ("backend/tests/ClipForge.Core.Tests/Fixtures/vertical-ad",),
    "ad fixture": ("verticalad/tests/fixtures/ad/edit.json",),
    "brands": ("skills/clipforge-vertical-ad/brands",),
    "scene3d fixtures": ("scene3d/fixtures",),
    "scene3d pilot": ("scene3d/pilots/pixel-escritorio",),
}

# A function that changed its name when it moved: {"piece.old name": "new name"}. The old name is still tried.
RENAMED: dict[str, str] = {"checkout._main_checkout": "main_checkout"}

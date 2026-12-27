"""The filmed person of a scene (docs/index.html#cenario-3d-pessoa; F2).

The person is never modelled: she is a recording cut out by the RVM of the vertical ad
(`matte.py`: fgr.mp4 + pha.mp4 + matte.json). This package connects that recording to the room:

- footage.py    which matte belongs to a cast entry, read through the ad's OWN code
                (adlib.load_edit + layer_plan.layer_plans), so the frame the room uses is the frame the
                ad composes; never a copy of the ad's rules;
- placement.py  pure geometry: the plane in the room that projects exactly onto the ad's layer
                rectangle (layer mode: shadow-only plane; card mode: the visible card);
- sequence.py   the RGBA PNG sequence of a take for the builder, in the render cache, with the
                SHA-256 of every frame (`clipforge.scene3d-person` manifest);
- composite.py  the layer over a rendered frame, for boards and checks (approximation of the ad's
                plate without the grade and the zoom);
- synthetic.py  a synthetic recording (animated silhouette, plain wall, fake speech) to test the
                whole chain end to end while the real recording does not exist (F2).

- fit.py        the measure of the cut-out and the layer that puts her feet on the mark;
- recording.py  the pilot with a real recording (a workspace over the versioned pilot or over an edit).

Only footage.py and synthetic.py touch the ad's scripts; placement.py is pure Python.
"""

# The same option in the lint, the boards, the approval and the render commands
MATTE_HELP = ("usa este recorte (pasta de um matte.py --out) no lugar do que a camada do take aponta; pode repetir. "
              "Só troca o recorte: o take já precisa ter a camada da pessoa, sobre a mesma gravação de onde ele saiu")

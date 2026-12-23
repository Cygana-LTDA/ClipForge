"""Preview boards of the Cenário 3D (docs/index.html#cenario-3d-pranchas; F2).

`python -m scene3d.boards` renders one level of the preview ladder (through scene3d.render, so the
queue, the cache and the hashes are the render command's) and builds what the user sees:

- one board per take and one of the whole piece, with the frames chosen by
  scene3d/preview/frames.py (never changed here: F3 adds candidates there), each labelled with
  take, number, time in the finished ad and reason, and the guides drawn: the safe zones of the
  ad's destinations (the ad's zones.py), the caption band, and the head/neck box found in the
  person's alpha;
- the person composed over the room in layer mode (scene3d/person/composite.py: the ad's layer
  geometry, without its punch-in, so the label says «aproximado»; N6 in the ad is the reference);
- the ad's `grade` over the finished frame (scene3d/person/colour.py), from N3 on, and one board with
  the frames without and with it: a dark room that reads well as rendered can vanish in the video;
- the automatic checks of the first gate (scene3d/checks): exposure and black frame of every board
  frame, caption contrast, caption × face by the alpha in every frame of the take, the matte edge at
  full resolution, and flashes and static stretches on the video levels;
- a short MP4 with the guides for the video levels (N2, N5, N6), never a GIF (its palette lies
  about light);
- from the second round on (`--before <boards.json of the previous round>`), before and after side
  by side on the same frames.

The boards are pictures for the user; the agent opens them first (docs/index.html#cenario-3d-escada, gate 1).
"""

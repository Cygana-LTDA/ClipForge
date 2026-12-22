"""Automatic checks of the Cenário 3D previews (docs/index.html#cenario-3d-escada: the agent's first
gate), ported from the animation engine's lint and from the vertical ad:

- image.py    exposure and histogram, black frame (animation/src/lint and review.py's colour
              numbers), on every rendered frame;
- motion.py   basic flash rule (WCAG 2.3.1 general flash, the animation lint's numbers, whole frame)
              and static stretches, on frame sequences (the MP4 levels). The full flash rule with
              the 10° window is F3's;
- caption.py  caption background contrast (capcontrast.py's rule and numbers) and caption × face
              by the PERSON'S ALPHA in every frame of the take: never by skin colour, which wood and
              amber light already passed for in 3D;
- feet.py     feet × shadow: how far the soles are, frame by frame, from where the room's shadow starts,
              and the stretches where the contact shadow finds no feet;
- matte.py    the cut-out's edge measured on pha.mp4 at full resolution, even when the preview is
              small (soft edge width, frame-to-frame jitter, touching the phone frame's border,
              semi-transparent parts inside the silhouette: pitfall 25 of the ad).

Results are findings for the user to judge; nothing here changes a document or a render.
"""

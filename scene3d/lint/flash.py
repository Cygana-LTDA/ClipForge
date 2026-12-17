"""Flash rule (WCAG 2.3.1 general flash), ported from the animation engine's layout lint
(animation/src/lint/motion.ts, FlashDetector) to the frames of the Cenário 3D (docs/modulo-cenario-3d.md,
7.9: "regra de flash ... portada do lint do motor de animação").

It catches what the scene can do to a viewer: the cut to black (`blackout`), a light flickering too
fast and, with the dolly, a dark pillar passing too often. Same numbers and the same algorithm as
the engine, so both modules judge a flash the same way:

- per block, a transition is a move of >= FLASH_DELTA of relative luminance from the last turning
  point in the opposite direction, with the darker side below FLASH_DARK_LIMIT;
- a frame has an up (or down) transition when the blocks that completed one cover >=
  FLASH_AREA_FRACTION of some 10-degree window (FLASH_FIELD_PX square of the 1080 px frame);
- counted transitions alternate in direction; a flash is a pair, so a one-second window with t
  transitions has t / 2 flashes; more than MAX_FLASHES_PER_SECOND is the finding.

Pure Python (no numpy): the N0 lint feeds it a predicted one-block grid per frame (the frame's
relative luminance from the light levels, geometry.predicted_luminance), and the render command
feeds it the block grid of every rendered frame (scene3d/render/flashcheck.py). A test keeps the
constants equal to the engine's.
"""
from __future__ import annotations

from dataclasses import dataclass

FLASH_DELTA = 0.1
FLASH_DARK_LIMIT = 0.8
FLASH_FIELD_PX = 864          # a 10-degree field on a phone at ~30 cm, in 1080 px frame units
FLASH_AREA_FRACTION = 0.25
MAX_FLASHES_PER_SECOND = 3
# Block grid of the rendered frames: the engine's motion pass (270 x 480 frame, 10 px blocks, each
# block 40 px of the 1080 px frame).
GRID_WIDTH, GRID_HEIGHT, BLOCK = 270, 480, 10
BLOCK_LAYOUT_PX = 1080 / GRID_WIDTH * BLOCK


@dataclass
class FlashWindow:
    frame: int        # first frame of the worst one-second window (in the frames fed)
    flashes: float    # pairs of opposing transitions in it


class FlashDetector:
    """Streaming counter; `add(frame, values, cols, rows)` with the mean relative luminance of
    each block, row-major. A one-block grid (cols = rows = 1) is the whole frame."""

    def __init__(self, fps: int, block_layout_px: float = BLOCK_LAYOUT_PX):
        self.fps = fps
        self.block_layout_px = block_layout_px
        self.cols = self.rows = 0
        self.direction: list[int] = []
        self.extreme: list[float] = []
        self.low: list[float] = []
        self.high: list[float] = []
        self.last_direction = 0
        self.transitions: list[int] = []

    def add(self, frame: int, values, cols: int = 1, rows: int = 1) -> None:
        values = list(values)
        if self.cols == 0:
            self.cols, self.rows = cols, rows
            self.direction = [0] * len(values)
            self.extreme, self.low, self.high = list(values), list(values), list(values)
            return
        if (cols, rows) != (self.cols, self.rows):
            raise ValueError("a grade de blocos mudou de tamanho entre quadros")
        up = [0] * len(values)
        down = [0] * len(values)
        for i, value in enumerate(values):
            d = self.direction[i]
            if d == 0:
                # no turning point yet: compare with the darkest and brightest values seen
                if value - self.low[i] >= FLASH_DELTA and self.low[i] < FLASH_DARK_LIMIT:
                    up[i], self.direction[i], self.extreme[i] = 1, 1, value
                elif self.high[i] - value >= FLASH_DELTA and value < FLASH_DARK_LIMIT:
                    down[i], self.direction[i], self.extreme[i] = 1, -1, value
                else:
                    self.low[i] = min(self.low[i], value)
                    self.high[i] = max(self.high[i], value)
            elif d == 1:
                if value > self.extreme[i]:
                    self.extreme[i] = value
                elif self.extreme[i] - value >= FLASH_DELTA and value < FLASH_DARK_LIMIT:
                    down[i], self.direction[i], self.extreme[i] = 1, -1, value
            else:
                if value < self.extreme[i]:
                    self.extreme[i] = value
                elif value - self.extreme[i] >= FLASH_DELTA and self.extreme[i] < FLASH_DARK_LIMIT:
                    up[i], self.direction[i], self.extreme[i] = 1, 1, value
        if self._covers_field(up):
            self._count(frame, 1)
        if self._covers_field(down):
            self._count(frame, -1)

    def _count(self, frame: int, direction: int) -> None:
        # only alternating transitions form flashes; two "up" frames in a row are one long change
        if direction == self.last_direction:
            return
        self.last_direction = direction
        self.transitions.append(frame)

    def _covers_field(self, mask: list[int]) -> bool:
        if not any(mask):
            return False
        side = max(1, round(FLASH_FIELD_PX / self.block_layout_px))
        width, height = min(side, self.cols), min(side, self.rows)
        needed = FLASH_AREA_FRACTION * width * height
        stride = self.cols + 1
        table = [0] * (stride * (self.rows + 1))
        for y in range(self.rows):
            row = 0
            for x in range(self.cols):
                row += mask[y * self.cols + x]
                table[(y + 1) * stride + x + 1] = table[y * stride + x + 1] + row
        for y in range(self.rows - height + 1):
            for x in range(self.cols - width + 1):
                s = (table[(y + height) * stride + x + width] - table[y * stride + x + width]
                     - table[(y + height) * stride + x] + table[y * stride + x])
                if s >= needed:
                    return True
        return False

    def worst_window(self) -> FlashWindow | None:
        if not self.transitions:
            return None
        best = None
        start = 0
        for end in range(len(self.transitions)):
            while self.transitions[end] - self.transitions[start] >= self.fps:
                start += 1
            flashes = (end - start + 1) / 2
            if best is None or flashes > best.flashes:
                best = FlashWindow(self.transitions[start], flashes)
        return best

    def too_many(self) -> FlashWindow | None:
        """The worst window when it breaks the rule, else None."""
        w = self.worst_window()
        return w if w is not None and w.flashes > MAX_FLASHES_PER_SECOND else None


def channel_to_linear(value: int) -> float:
    """sRGB 8-bit channel -> linear (WCAG relative luminance), as animation/src/lint/math.ts."""
    c = value / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

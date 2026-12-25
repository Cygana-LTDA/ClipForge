/**
 * React key of a box that moves, grows or fades, in the horizontal: each pose gets a new element, so Chromium
 * rasters it from scratch. Without it the box kept the raster of the frame drawn before, and the same frame came out
 * different with the seek order (a few pixels on edges and dots), which breaks the double render of
 * docs/index.html#animacao-pacote. The vertical gets no key: its published frames stay as they are.
 */
export function repaintKey(horizontal: boolean, ...pose: (number | string)[]): string | undefined {
  return horizontal ? pose.join('|') : undefined;
}

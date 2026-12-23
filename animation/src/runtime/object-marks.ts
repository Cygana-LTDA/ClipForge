/**
 * Object marks: the names an element gives to what it draws that is not a text, so the layout lint (src/lint,
 * docs/index.html#animacao-lint) can tell when a caption is over it. Like the text marks, they never change a pixel and
 * nothing reads them while drawing.
 *
 * - `data-cf-object`: what it is, in Portuguese, for the message. Elements of one layer with the same name are one object.
 * - `data-cf-object-key`: it matters even when it stands still (a face): the caption must not cover it.
 * - `data-cf-object-box`: the part that counts, `x y width height` in px of the frame from the corner of the element,
 *   for a drawing whose own box has empty room around it (a canvas).
 * - `data-cf-object-at`: where its middle is in the world of a scene in perspective, `x y z` in px. The camera moves
 *   everything on the frame; only what changes place in the world moves on its own.
 */
export const OBJECT_MARK_ATTRIBUTES = {
  name: 'data-cf-object',
  key: 'data-cf-object-key',
  box: 'data-cf-object-box',
  at: 'data-cf-object-at',
} as const;

export interface ObjectMark {
  name: string;
  key?: boolean;
  box?: { x: number; y: number; width: number; height: number };
  at?: readonly [number, number, number];
}

const numbers = (values: readonly number[]) => values.map((value) => Number(value.toFixed(2))).join(' ');

/** Attributes to spread on the element that draws the object. */
export function objectMark({ name, key, box, at }: ObjectMark): { [key: `data-cf-${string}`]: string } {
  return {
    [OBJECT_MARK_ATTRIBUTES.name]: name,
    ...(key ? { [OBJECT_MARK_ATTRIBUTES.key]: '' } : {}),
    ...(box ? { [OBJECT_MARK_ATTRIBUTES.box]: numbers([box.x, box.y, box.width, box.height]) } : {}),
    ...(at ? { [OBJECT_MARK_ATTRIBUTES.at]: numbers(at) } : {}),
  };
}

/** Mark of the head of a standing character drawn on a canvas at `canvas`, from its feet and its height, px of the frame. */
export function headMark(canvas: { left: number; top: number }, feet: { x: number; y: number }, tall: number): { [key: `data-cf-${string}`]: string } {
  const [width, height] = [tall * HEAD.width, tall * HEAD.height];
  return objectMark({ name: 'rosto do personagem', key: true, box: { x: feet.x - width / 2 - canvas.left, y: feet.y - tall - canvas.top, width, height } });
}
/** Share of the height of a character: close to all of them, which have big heads. */
const HEAD = { width: 0.34, height: 0.36 } as const;

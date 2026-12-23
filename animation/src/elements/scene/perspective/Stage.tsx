/**
 * Stage of a scene in perspective: floor, table, hard shadows and solids under one camera, as flat vectors in one SVG.
 * How to build a scene with it: skills/clipforge-animation-engine/references/elements-perspective.md.
 */
import { Fragment, type ReactNode } from 'react';
import { useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { HostedLayer } from '../../../runtime/hosted-layers.tsx';
import { objectMark } from '../../../runtime/object-marks.ts';
import { textMark } from '../../../runtime/text-marks.ts';
import { StandingPlaceContext, type StandingPlace } from '../../character/client/place.ts';
import type { Pt } from '../../diagram/path.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useTitleFace } from '../../text/shared/face.ts';
import { KERNING_OFF, placeWords, type TypeFace } from '../../text/shared/glyphs.ts';
import { ahead } from './ahead.ts';
import { eye, project, scaleAt, type Camera, type V3 } from './camera.ts';
import { roundedRect, times, type Mark } from './marks.ts';
import { footprint, standing, type Person } from './person.ts';
import { drawingOrder, hull, mix, place, seen, shadows, sides, sideTone, type Placed, type Solid, type Tones } from './solid.ts';

/** The layout lint blocks a thinner line (docs/index.html#animacao-lint). */
const MIN_LINE = 3;

const polygon = (points: readonly Pt[]) => `M${points.map((p) => `${p.x.toFixed(2)} ${p.y.toFixed(2)}`).join('L')}Z`;

/** A face of a solid: corner, one px along its width, one px down its height, one px out of it. */
interface Plane {
  o: V3;
  u: V3;
  v: V3;
  n: V3;
}

const on = ({ o, u, v, n }: Plane, p: Pt, out = 0): V3 => [0, 1, 2].map((i) => o[i] + u[i] * p.x + v[i] * p.y + n[i] * out) as unknown as V3;

/**
 * One word on a face, drawn with the flat slant the camera gives it at its middle. A word is short next to the distance
 * of the camera, so the slant changes less than 1 px from one end to the other, and the text stays a text of the page.
 */
function Word({ camera, plane, text, x, y, width, size }: { camera: Camera; plane: Plane; text: string; x: number; y: number; width: number; size: number }) {
  const c = { x: x + width / 2, y: y - size * 0.35 };
  const at = (dx: number, dy: number) => project(camera, on(plane, { x: c.x + dx, y: c.y + dy }));
  const [m, l, r, t, b] = [at(0, 0), at(-1, 0), at(1, 0), at(0, -1), at(0, 1)];
  const [ax, ay, bx, by] = [(r.x - l.x) / 2, (r.y - l.y) / 2, (b.x - t.x) / 2, (b.y - t.y) / 2];
  const matrix = [ax, ay, bx, by, m.x - ax * c.x - bx * c.y, m.y - ay * c.x - by * c.y].map((value) => Number(value.toFixed(5)));
  return (
    <text x={x} y={y} transform={`matrix(${matrix.join(' ')})`}>
      {text}
    </text>
  );
}

export function Drawing({ camera, plane, marks, face, fontFamily }: { camera: Camera; plane: Plane; marks: readonly Mark[]; face: TypeFace; fontFamily: string }) {
  const flat = (points: readonly Pt[], out = 0) => points.map((p) => project(camera, on(plane, p, out)));
  return marks.map((mark, i): ReactNode => {
    if (mark.kind === 'area') return <path key={i} d={polygon(flat(mark.points))} fill={mark.fill} />;
    if (mark.kind === 'line') {
      const middle = mark.points[Math.floor(mark.points.length / 2)];
      const width = Math.max(MIN_LINE, mark.width * scaleAt(camera, on(plane, middle)));
      return <path key={i} d={polygon(flat(mark.points)).slice(0, -1)} fill="none" stroke={mark.color} strokeWidth={width.toFixed(2)} strokeLinecap="round" strokeLinejoin="round" />;
    }
    if (mark.kind === 'raised') {
      const boxes = mark.items.map((item) => {
        const outline = roundedRect(item);
        const top = flat(outline, mark.h);
        return { top: polygon(top), all: polygon(hull([...flat(outline), ...top])) };
      });
      return boxes.map((box, k) => [<path key={`${i}-${k}s`} d={box.all} fill={mark.side} />, <path key={`${i}-${k}t`} d={box.top} fill={mark.top} />]);
    }
    const [row] = placeWords(face, mark.text.split(/\s+/u), mark.size, Number.POSITIVE_INFINITY);
    return (
      <g key={i} {...textMark({ prop: mark.prop, maxLines: 1 })} style={{ ...KERNING_OFF, fontFamily, fontWeight: face.weight, fontSize: mark.size, color: mark.color, fill: 'currentColor' }}>
        {row.words.map((word) => <Word key={word.index} camera={camera} plane={plane} text={word.text} x={mark.x + word.x} y={mark.y} width={word.width} size={mark.size} />)}
      </g>
    );
  });
}

/** The middle of a part in the world, for the mark of the object. */
function middleOf({ solid, part: { box }, low, high }: Placed): V3 {
  const { x, y } = place(solid, { x: box.x + box.w / 2, y: box.y + box.d / 2 });
  return [x, y, (low + high) / 2];
}

export function PartView({ camera, item, face, fontFamily }: { camera: Camera; item: Placed; face: TypeFace; fontFamily: string }) {
  const { solid, part, low, high } = item;
  const from = eye(camera);
  const at = (p: Pt, z: number): V3 => [p.x, p.y, z];
  const all = sides(solid, part);
  const visible = all.map(({ a, normal }) => seen(from, at(a, low), at(normal, 0)));
  const { x, y, w, d } = part.box;
  const [o, right, down] = [place(solid, { x, y }), place(solid, { x: x + 1, y }), place(solid, { x, y: y + 1 })];
  const [u, v]: [V3, V3] = [[right.x - o.x, right.y - o.y, 0], [down.x - o.x, down.y - o.y, 0]];
  const minus = ([a, b, c]: V3): V3 => [-a, -b, -c];
  const planes = [
    { marks: part.top, plane: { o: at(o, high), u, v, n: [0, 0, 1] as V3 } },
    { marks: part.front, plane: { o: at(place(solid, { x, y: y + d }), high), u, v: [0, 0, -1] as V3, n: v } },
    { marks: part.right, plane: { o: at(place(solid, { x: x + w, y: y + d }), high), u: minus(v), v: [0, 0, -1] as V3, n: u } },
  ];
  return (
    <>
      {all.map(({ a, b, normal }, i) => {
        if (!visible[i]) return null;
        // Each side goes a little under the next one, which is painted after it: no hairline between two of them.
        const next = (i + 1) % all.length;
        const under = visible[next] && next !== 0 ? [{ x: (b.x + all[next].b.x) / 2, y: (b.y + all[next].b.y) / 2 }] : [];
        const line = [a, b, ...under];
        return <path key={i} d={polygon([...line.map((p) => at(p, high)), ...line.reverse().map((p) => at(p, low))].map((p) => project(camera, p)))} fill={sideTone(part.tones, normal)} />;
      })}
      {from[2] > high && <path d={polygon(part.outline.map((p) => project(camera, at(place(solid, p), high))))} fill={part.tones.top} />}
      {planes.map(({ marks, plane }, i) => marks && seen(from, plane.o, plane.n) && <Drawing key={`f${i}`} camera={camera} plane={plane} marks={marks} face={face} fontFamily={fontFamily} />)}
    </>
  );
}

function PersonLayer({ camera, person, pass, color }: { camera: Camera; person: Person; pass: StandingPlace['pass']; color: string }) {
  const { feet, scale, shadow } = standing(camera, person);
  return (
    <StandingPlaceContext.Provider value={{ pass, feet, height: person.height * scale, ...(person.room ? { room: person.room * scale } : {}), shadow: { ...shadow, color }, ...(person.reach ? { reach: { ...project(camera, person.reach.at), amount: person.reach.amount } } : {}) }}>
      <HostedLayer id={person.layer} />
    </StandingPlaceContext.Provider>
  );
}

/** One full-frame drawing. A scene with a person is cut in more than one, because the person is a layer of the page. */
export function Sheet({ children, background }: { children?: ReactNode; background?: string }) {
  return (
    <svg width={1080} height={1920} viewBox="0 0 1080 1920" aria-hidden="true" style={{ position: 'absolute', left: 0, top: 0, overflow: 'hidden', ...(background ? { background } : {}) }}>
      {children}
    </svg>
  );
}

/**
 * Solids and people over what is already drawn, from the farthest to the nearest. `under` goes in the first sheet, below
 * every shadow. Without a person it is one sheet.
 */
export function Scenery({ camera, solids, people = [], shadow, under, background }: { camera: Camera; solids: readonly Solid[]; people?: readonly Person[]; shadow: string; under?: ReactNode; background?: string }) {
  const face = useTitleFace();
  const fontFamily = useFontFamily('display');
  const thrown = solids.flatMap((solid) => shadows(solid).map((shape) => polygon(shape.map((p) => project(camera, [p.x, p.y, 0]))))).join('');
  const prints = new Map(people.map((person) => [footprint(camera, person), person]));
  const groups: { items: Placed[]; person?: Person }[] = [{ items: [] }];
  for (const item of drawingOrder([...solids, ...prints.keys()], camera)) {
    const person = prints.get(item.solid);
    if (person) {
      groups[groups.length - 1].person = person;
      groups.push({ items: [] });
    } else groups[groups.length - 1].items.push(item);
  }
  const parts = (items: readonly Placed[]) => items.map((item, i) => (
    <g key={i} {...objectMark({ name: item.solid.id, at: middleOf(item) })}>
      <PartView camera={camera} item={item} face={face} fontFamily={fontFamily} />
    </g>
  ));
  const ground = (
    <>
      {under}
      <path fill={shadow} d={thrown} />
    </>
  );
  const sheet = background ? { background } : {};
  if (people.length === 0) return <Sheet {...sheet}>{ground}{parts(groups[0].items)}</Sheet>;
  return (
    <>
      <Sheet {...sheet}>{ground}</Sheet>
      {people.map((person) => <PersonLayer key={person.layer} camera={camera} person={person} pass="shadow" color={shadow} />)}
      {groups.map(({ items, person }, i) => (
        <Fragment key={i}>
          {items.length > 0 && <Sheet>{parts(items)}</Sheet>}
          {person && <PersonLayer camera={camera} person={person} pass="figure" color={shadow} />}
        </Fragment>
      ))}
    </>
  );
}

export interface Table {
  /** Top of the table, in the world; its height is the thickness below z 0. */
  box: { x: number; y: number; w: number; d: number };
  r: number;
  h: number;
  /** Distance between two seams of the top. */
  module: number;
}

/** The floor is a square around the table, this far below its top. It ends before the eye. */
const FLOOR = { z: -620, half: 3400, tile: 420, seam: 9 } as const;

export function Stage({ camera, table, solids, people = [] }: { camera: Camera; table: Table; solids: readonly Solid[]; people?: readonly Person[] }) {
  const { ground, plane: seam, shadow } = useSurface();
  const face = useTitleFace();
  const fontFamily = useFontFamily('display');
  const { box, module } = table;
  const flat = (points: readonly Pt[], z: number) => polygon(points.map((p) => project(camera, [p.x, p.y, z])));
  const strip = (x: number, y: number, w: number, h: number, z: number) => flat(roundedRect({ x, y, w, h }), z);
  // With the camera in diagonal a corner of the floor is behind the eye.
  const floor = (x: number, y: number, w: number, h: number) => {
    const shape = ahead(camera, roundedRect({ x, y, w, h }), FLOOR.z);
    return shape.length > 2 ? flat(shape, FLOOR.z) : '';
  };
  // The floor is the ground of the brand in the shade of the room: the table is the light place.
  const room = mix(ground, shadow, 0.72);
  const front = Math.min(FLOOR.half, camera.target.y + camera.distance * 0.75);
  const tiles = Math.floor((FLOOR.half * 2) / FLOOR.tile);
  const outline = roundedRect({ x: box.x, y: box.y, w: box.w, h: box.d, r: table.r });
  const tones: Tones = { top: ground, light: mix(ground, '#FFFFFF', 0.3), mid: shadow, dark: mix(shadow, '#000000', 0.25) };
  const top: Solid = { id: 'table', x: 0, y: 0, parts: [{ outline, box, z: -table.h, h: table.h, tones }] };
  const [tableItem] = drawingOrder([top], camera);
  const seams = (from: number, length: number) => times(Math.floor(length / module), (i) => from + (i + 0.5) * module);
  return (
    <>
      <Scenery
        camera={camera}
        solids={solids}
        people={people}
        shadow={shadow}
        background={room}
        under={
          <>
            <path
              fill={mix(room, '#000000', 0.12)}
              d={[
                ...times(tiles, (i) => floor(-FLOOR.half + i * FLOOR.tile, -FLOOR.half, FLOOR.seam, FLOOR.half + front)),
                ...times(tiles, (i) => -FLOOR.half + i * FLOOR.tile).filter((y) => y < front).map((y) => floor(-FLOOR.half, y, FLOOR.half * 2, FLOOR.seam)),
              ].join('')}
            />
            <PartView camera={camera} item={tableItem} face={face} fontFamily={fontFamily} />
            <path fill={seam} d={[...seams(box.x, box.w).map((x) => strip(x, box.y, 5, box.d, 0)), ...seams(box.y, box.d).map((y) => strip(box.x, y, box.w, 5, 0))].join('')} />
          </>
        }
      />
      <FullFrameGuard />
    </>
  );
}

/**
 * Stage of a scene with walls: flat places (wall, floor), the shadows on them, and bodies in any direction under one camera.
 * The table of `Stage.tsx` is seen from above; a room is seen from the front. Same camera, same drawing on a face, one SVG.
 */
import { Fragment } from 'react';
import { useFontFamily } from '../../../runtime/environment.tsx';
import { HostedLayer } from '../../../runtime/hosted-layers.tsx';
import { objectMark } from '../../../runtime/object-marks.ts';
import { StandingPlaceContext, type StandingPlace } from '../../character/client/place.ts';
import type { Pt } from '../../diagram/path.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useTitleFace } from '../../text/shared/face.ts';
import { cut } from './clip.ts';
import { ahead, bodyOrder, box, facing, join, on, shadowMarks, swung, type Body, type Light, type Plane } from './body.ts';
import { eye, project, type Camera, type V3 } from './camera.ts';
import type { Mark } from './marks.ts';
import { standing, type Person } from './person.ts';
import { hull, seen } from './solid.ts';
import { Drawing, Sheet } from './Stage.tsx';

/** A flat part of the room, from the farthest to the nearest. */
export interface Place {
  plane: Plane;
  area: readonly Pt[];
  fill: string;
  marks: readonly Mark[];
  /** Color of the shadows on it. */
  shadow: string;
  /** Which bodies throw one here; without it, all of them. */
  casts?: (body: Body) => boolean;
}

const polygon = (points: readonly Pt[]) => `M${points.map((p) => `${p.x.toFixed(2)} ${p.y.toFixed(2)}`).join('L')}Z`;

/** The floor goes on under the eye: only what is this far ahead of it is drawn, px. */
const AHEAD = 200;

/** The part of a drawing the camera can see. Lines are left as they are: a long one on the floor is an area. */
function inSight(camera: Camera, plane: Plane, marks: readonly Mark[]): Mark[] {
  return marks.map((mark) => (mark.kind === 'area' ? { ...mark, points: cut(mark.points, (p) => ahead(camera, on(plane, p)) - AHEAD) } : mark)).filter((mark) => mark.kind !== 'area' || mark.points.length > 2);
}

/** The middle of a body in the world, for the mark of the object. */
function middleOf({ hulls }: Body): { at?: V3 } {
  const points = hulls.flatMap((hull) => hull.points);
  if (points.length === 0) return {};
  return { at: [0, 1, 2].map((i) => points.reduce((sum, p) => sum + p[i], 0) / points.length) as unknown as V3 };
}

function BodyView({ camera, body }: { camera: Camera; body: Body }) {
  const face = useTitleFace();
  const fontFamily = useFontFamily('display');
  const from = eye(camera);
  const flat = (points: readonly V3[]) => points.map((p) => project(camera, p));
  return (
    <>
      {body.paint.map((paint, i) => {
        if (paint.kind === 'under') return <path key={i} d={polygon(hull(flat(paint.points)))} fill={paint.fill} />;
        if (paint.kind === 'face') return seen(from, paint.points[0], paint.normal) && <path key={i} d={polygon(flat(paint.points))} fill={paint.fill} />;
        return seen(from, paint.plane.o, paint.plane.n) && <Drawing key={i} camera={camera} plane={paint.plane} marks={paint.marks} face={face} fontFamily={fontFamily} />;
      })}
    </>
  );
}

/** Someone standing in the room, with a light of their own when the one of the objects would throw the shadow on the wall. */
export interface Guest extends Person {
  light: Light;
  /** Color of the shadow on the floor. */
  shadow: string;
  /** px across it takes for the order of the pieces; the arms of 120 px stay close to the body. */
  wide?: number;
}

const NONE = '#000000';
/** What a person takes of the floor: a thin box, only to find what is in front of it and what is behind. Who is filmed from any side has it turned to the camera. */
const place = (camera: Camera, { layer, x, y, z = 0, height, staged, wide = 120 }: Guest): Body => {
  const from = eye(camera);
  const yaw = staged ? Math.atan2(from[0] - x, from[1] - y) : 0;
  const [c, s] = [Math.cos(yaw), Math.sin(yaw)];
  const corner = facing([x - (wide / 2) * c - 12 * s, y + (wide / 2) * s - 12 * c, z + height]);
  return join(`personagem ${layer}`, box(staged ? swung(corner, (-yaw * 180) / Math.PI) : corner, { x: 0, y: 0, w: wide, h: height }, 24, { front: NONE, up: NONE, left: NONE, right: NONE, down: NONE }));
};

function GuestLayer({ camera, guest, pass }: { camera: Camera; guest: Guest; pass: StandingPlace['pass'] }) {
  const { x, y, z = 0, height, room, light, reach, staged } = guest;
  const { feet, scale, shadow } = standing(camera, guest);
  // One px of height lies on the floor this far from the feet.
  const [a, b] = [-1, 1].map((side) => project(camera, [x + (side * light[0]) / -light[2], y + (side * light[1]) / -light[2], z]));
  // How far the target is ahead of the feet, on the way to the camera.
  const from = eye(camera);
  const flat = Math.hypot(from[0] - x, from[1] - y);
  const near = reach ? (((reach.at[0] - x) * (from[0] - x) + (reach.at[1] - y) * (from[1] - y)) / flat) * scale : 0;
  const up = { x: (b.x - a.x) / 2 / scale, y: (b.y - a.y) / 2 / scale };
  return (
    <StandingPlaceContext.Provider value={{ pass, feet, height: height * scale, ...(room ? { room: room * scale } : {}), shadow: { right: shadow.right, up, color: guest.shadow }, ...(reach ? { reach: { ...project(camera, reach.at), amount: reach.amount, ...(staged ? { near } : {}) } } : {}), ...(staged ? { staged } : {}) }}>
      <HostedLayer id={guest.layer} />
    </StandingPlaceContext.Provider>
  );
}

export function RoomStage({ camera, places, bodies, light, background, people = [] }: { camera: Camera; places: readonly Place[]; bodies: readonly Body[]; light: Light; background: string; people?: readonly Guest[] }) {
  const face = useTitleFace();
  const fontFamily = useFontFamily('display');
  const guests = new Map(people.map((guest) => [place(camera, guest), guest]));
  // The person is a layer of the page: the drawing is cut where it comes in.
  const groups: { bodies: Body[]; guest?: Guest }[] = [{ bodies: [] }];
  for (const body of bodyOrder([...bodies, ...guests.keys()], camera)) {
    const guest = guests.get(body);
    if (guest) {
      groups[groups.length - 1].guest = guest;
      groups.push({ bodies: [] });
    } else groups[groups.length - 1].bodies.push(body);
  }
  const drawn = (list: readonly Body[]) => list.map((body) => (
    <g key={body.id} {...objectMark({ name: body.id, ...middleOf(body) })}>
      <BodyView camera={camera} body={body} />
    </g>
  ));
  const room = places.map(({ plane, area, fill, marks, shadow, casts = () => true }, i) => (
    <g key={i}>
      <Drawing camera={camera} plane={plane} marks={inSight(camera, plane, [{ kind: 'area', points: area, fill }, ...marks, ...shadowMarks(plane, area, bodies.filter(casts), light, shadow)])} face={face} fontFamily={fontFamily} />
    </g>
  ));
  return (
    <>
      <Sheet background={background}>
        {room}
        {people.length === 0 && drawn(groups[0].bodies)}
      </Sheet>
      {people.map((guest) => <GuestLayer key={guest.layer} camera={camera} guest={guest} pass="shadow" />)}
      {people.length > 0 &&
        groups.map(({ bodies: list, guest }, i) => (
          <Fragment key={i}>
            {list.length > 0 && <Sheet>{drawn(list)}</Sheet>}
            {guest && <GuestLayer camera={camera} guest={guest} pass="figure" />}
          </Fragment>
        ))}
      <FullFrameGuard />
    </>
  );
}

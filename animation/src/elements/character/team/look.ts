/** What each main character declares: measures, drawings laid on them, poses and the way it moves. */
import type { Ink, Light } from './ink.ts';
import type { Bone, Flat, Rings, V3, Volume } from './space.ts';

export type TeamMood = 'neutral' | 'smile' | 'doubt' | 'discovery' | 'focused' | 'listening' | 'talking';
/** What the face draws. Listening has the neutral face: the head and the eyes do the rest. */
export type Face = Exclude<TeamMood, 'listening'>;
export type HandName = 'closed' | 'open' | 'loose' | 'flat' | 'thumb' | 'point';
export type ToolName = 'driver' | 'fan' | 'plug' | 'drive' | 'folder' | 'bell' | 'flask';

export interface Tones {
  base: string;
  shade: string;
  deep: string;
  lip: string;
  iris: string;
}

/** What a detail of the head may draw on. */
export interface HeadParts {
  skull: Volume;
  cap: Volume;
  jaw: Volume;
  light: Light;
  /** Keeps an ink inside the outline of the head. */
  within: (ink: Ink) => Ink;
}

export interface HeadLook {
  skull: Rings;
  /** Volume over the skull; without it the skull itself has `color`. */
  cap?: Rings;
  color: string;
  /** Where the face shows through what is over it. */
  opening: string;
  /** Shade of the cap on the face. */
  edge?: string;
  tufts?: { size: number; glint: string };
  brow: { color: string; width: number; high: number; knit?: number };
  eyes?: { y?: number; open?: number };
  mouth: { y: number; smile: number };
  dot?: { x: number; y: number };
  jaw?: { shape: string; rings: Rings; color: string; clear: string; plane: string };
  /** Over the jaw; the first one goes under its dark strip. */
  onJaw?: (parts: HeadParts) => Ink[];
  onMouth?: (parts: HeadParts) => Ink[];
  onCap?: (parts: HeadParts) => Ink[];
  /** Over the nose. */
  onNose?: (parts: HeadParts) => Ink[];
  /** On the back of the cap, seen from behind. */
  onBack?: (cap: Volume, light: Light) => Ink[];
  nose?: { y: number; out: number };
  hoops?: boolean;
  lenses?: { shape: Flat; x: number; y: number; w: number; h: number; color: string; clear?: string; glass: string; opacity: number; line: number; bridge: number };
}

/** What the clothes draw on: the trunk, and the trunk with wide shoulders, for the collars. */
export interface TrunkParts {
  trunk: Volume;
  wide: Volume;
  light: Light;
  base: (color: string) => Ink;
  shades: (out: number, dark: number, clear: number) => Ink;
}
/** The back of the trunk, and the same with wide shoulders. */
export interface BackParts {
  trunk: Volume;
  wide: Volume;
  light: Light;
}

export interface Leg {
  hip: V3;
  knee: V3;
  foot: V3;
  /** Where the foot looks, degrees, and how much of the heel is up. */
  toe: number;
  heel?: number;
  /** The whole foot off the floor, and how much of the toes is up. */
  up?: number;
  toes?: number;
}
export interface LegsLook {
  width: readonly [number, number, number];
  left: Leg;
  right: Leg;
  shoe: 'boot' | 'sneaker' | 'dress';
  colors: readonly [string, string];
  color: string;
  /** Turned-up hem (`out`) or knitted cuff. */
  hem?: { color: string; out: boolean };
  pockets?: boolean;
}

export interface SleeveLook {
  color: string;
  /** Sleeve of the arm away from the light. */
  dark?: string;
  /** How much of the forearm it covers; negative, how much of the arm it leaves bare. */
  covers: number;
  cuff: string;
  width: readonly [number, number, number];
}

/** Drawn on the bare skin of an arm: x goes from the shoulder or the elbow (0) to the next joint (1), y from one edge (-1) to the other (1). */
export interface SkinMark {
  /** The arm on the left (-1) or on the right (1) of the drawing. */
  side: 1 | -1;
  part: 'upper' | 'lower';
  shapes: readonly (readonly [path: string, color: string])[];
}

export interface ArmPose {
  elbow: V3;
  hand: V3;
  shape: HandName | 'hidden';
  /** Degrees. */
  angle?: number;
  tool?: ToolName;
  toolSize?: number;
}

export interface Pose {
  /** Sideways step of the head, its tilt (degrees) and its nod (radians, down is positive). */
  shift?: number;
  tilt?: number;
  nod?: number;
  /** Degrees the head turns past the body. */
  turn?: number;
  lean?: number;
  /** The arm nearer to us and the one on the side it faces, both as when it faces right. */
  near: ArmPose;
  far: ArmPose;
}

export interface MemberLook {
  /** Taller than the shortest one by this, units. */
  taller: number;
  /** From the feet to the top of the head, units of the drawing, measured on its tallest state. */
  tall: number;
  tones: Tones;
  head: HeadLook;
  trunk: Rings;
  shoulders: readonly [number, number];
  nape: number;
  clothes: (parts: TrunkParts) => Ink[];
  /** Seen from behind, over the clothes. */
  back?: (parts: BackParts) => Ink[];
  /** Behind the neck. */
  behind?: (bone: Bone) => Ink[];
  legs: LegsLook;
  sleeve: SleeveLook;
  /** Drawn on the hands and on the right wrist, in their own space. */
  onHand?: Ink[];
  onWrist?: Ink[];
  /** On the right arm, above the elbow. */
  onArm?: Ink[];
  marks?: readonly SkinMark[];
  /** Colors of the hands when they are not bare. */
  gloves?: Pick<Tones, 'base' | 'shade'>;
  poses: Record<TeamMood, Pose>;
  /** The arms while it talks: each sentence takes the next pair, and after the last one the first comes back. */
  speech: readonly Pick<Pose, 'near' | 'far'>[];
  /** The arms with the tool of its trade (`tool`). An arm that carries does not reach. */
  carries: { near?: ArmPose; far?: ArmPose };
  motion: {
    seconds: number;
    /** How much of the way is done, sideways and up: each may have its own time. */
    way: (k: number) => readonly [number, number];
    /** How far out the hand goes in the middle of the way, units. */
    arc?: number;
    /** Slow sway of the head at rest, degrees. */
    sway: number;
    /** Seconds of its own clock at frame 0: two of them never blink together. */
    phase: number;
  };
}

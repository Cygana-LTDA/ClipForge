import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';
import type { PropSchema } from '../../../manifest/types.ts';

/** Poses of the mascot, all drawn by our own SVG (no third-party art). */
export const MASCOT_POSES = ['idle', 'happy', 'surprised', 'thinking', 'wow', 'sad'] as const;
export type MascotPose = (typeof MASCOT_POSES)[number];
export const MASCOT_CORNERS = ['bottom-left', 'bottom-right'] as const;
export type MascotCorner = (typeof MASCOT_CORNERS)[number];

/** Pose changes, shared with the templates that embed the mascot. */
export const MASCOT_POSES_FIELD = {
  type: 'list',
  required: false,
  min: 0,
  max: 24,
  of: {
    type: 'object',
    fields: {
      from: { type: 'integer', required: true, min: 0, max: 5400, label: 'A partir do quadro', description: 'Quadro relativo ao início da camada ou cena.' },
      pose: { type: 'enum', required: true, values: [...MASCOT_POSES], label: 'Pose' },
    },
  },
  label: 'Trocas de pose',
  description: 'Cada item troca a pose a partir de um quadro; antes do primeiro, idle.',
} satisfies PropSchema;

/**
 * `ui.reaction-mascot` v1: small robot avatar in a bottom corner (75–100% of
 * the height, docs/index.html#animacao-catalogo) that swaps pose at given frames,
 * bobs gently and blinks. Everything is a function of the frame.
 */
export const reactionMascotEntry = defineEntry({
  id: 'ui.reaction-mascot',
  version: 1,
  name: 'Mascote que reage',
  description: 'Avatar de robô no canto que troca de pose em quadros definidos.',
  category: 'ui',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only its own shapes over a transparent page, never a full-frame background, so it may go
  // over video in the overlay mode (F5, AnimationOverlay.Check).
  constraints: { sizes: [VERTICAL_1080], alpha: true, requiresGpu: false },
  props: {
    poses: MASCOT_POSES_FIELD,
    corner: { type: 'enum', required: false, default: 'bottom-left', values: [...MASCOT_CORNERS], label: 'Canto' },
    size: { type: 'integer', required: false, default: 220, min: 120, max: 360, label: 'Tamanho' },
    color: { type: 'color', required: false, default: 'accent', label: 'Cor do corpo' },
  },
});

export interface MascotPoseChange {
  from: number;
  pose: MascotPose;
}

export interface ReactionMascotProps {
  poses?: MascotPoseChange[];
  corner: MascotCorner;
  size: number;
  color: string;
}

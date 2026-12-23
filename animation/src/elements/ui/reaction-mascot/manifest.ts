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

/** Color of the antenna in the poses that call attention, from v2 on. */
export const MASCOT_ALERT_FIELD = { type: 'color', required: false, default: 'fg', label: 'Cor da antena em alerta', description: 'Ponta da antena em surprised e wow; nas outras poses, a cor do corpo.' } satisfies PropSchema;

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
  owner: 'livre',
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

/** `ui.reaction-mascot` v2: v1 with the color of the antenna as a prop; the yellow of v1 is now a choice of the document. */
export const reactionMascotEntryV2 = defineEntry({
  ...reactionMascotEntry,
  version: 2,
  props: { ...reactionMascotEntry.props, alertColor: MASCOT_ALERT_FIELD },
});

/** `ui.reaction-mascot` v3: the body and the dots of the thought follow the ground, so nothing of it is lost on a light one. */
export const reactionMascotEntryV3 = defineEntry({
  ...reactionMascotEntryV2,
  version: 3,
  props: { ...reactionMascotEntryV2.props, color: { type: 'color', required: false, label: 'Cor do corpo', description: 'Sem valor, a cor de destaque da superfície: a da marca, ou a tinta quando o fundo já é a cor da marca.' } },
});

export interface MascotPoseChange {
  from: number;
  pose: MascotPose;
}

export interface ReactionMascotProps {
  poses?: MascotPoseChange[];
  corner: MascotCorner;
  size: number;
  /** Always there before v3. */
  color?: string;
  /** From v2 on. */
  alertColor?: string;
}

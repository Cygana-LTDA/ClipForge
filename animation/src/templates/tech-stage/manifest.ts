import { defineEntry, VERTICAL_1080 } from '../../catalog/define.ts';
import { CAPTION_FIELDS, CAPTION_FIELDS_V5, CAPTION_FIELDS_V7, type CaptionFieldProps } from '../../elements/text/caption/manifest.ts';
import { DEVICE_KINDS, type DeviceKind } from '../../elements/ui/device-mock/manifest.ts';
import { MASCOT_ALERT_FIELD, MASCOT_CORNERS, MASCOT_POSES_FIELD, type MascotCorner, type MascotPoseChange } from '../../elements/ui/reaction-mascot/manifest.ts';
import { SPEC_TABLE_FIELDS, SPEC_TABLE_FIELDS_V2, type SpecTableFieldProps } from '../../elements/ui/spec-table/manifest.ts';

/**
 * `tech-stage.scene` v1 — "Palco preto tech" (docs/index.html#animacao-catalogo,
 * template 2): black stage, `progressive` caption at the top (~19%) with a
 * SelectionBox on the keywords, a central stage (25–70%) with one or two
 * device mockups labeled side by side (leader lines or chips) or a spec table
 * with the winner column and crown, a gray source line (~75%) and a reacting
 * mascot in a bottom corner (75–100%).
 *
 * Timing: usually by narration words (`{ wordStart, wordEnd }`), one scene
 * per beat; `range` also accepts `durationFrames`, so a scene can be
 * previewed before the narration exists (the caption is then empty).
 */
export const techStageEntry = defineEntry({
  id: 'tech-stage.scene',
  version: 1,
  name: 'Palco preto tech',
  description: 'Palco preto com legenda progressiva no topo, mockups de dispositivo rotulados ou tabela de specs, nota de fonte e mascote.',
  category: 'tech-stage',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 15, maxFrames: 1800 },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    caption: {
      type: 'object',
      required: false,
      default: {},
      label: 'Legenda',
      fields: {
        mode: { type: 'enum', required: false, default: 'progressive', values: ['progressive', 'none'], label: 'Modo' },
        ...CAPTION_FIELDS,
      },
    },
    stage: { type: 'enum', required: false, default: 'devices', values: ['devices', 'table', 'none'], label: 'Palco' },
    devices: {
      type: 'list',
      required: false,
      min: 1,
      max: 2,
      label: 'Dispositivos (lado a lado)',
      of: {
        type: 'object',
        fields: {
          kind: { type: 'enum', required: false, default: 'phone', values: [...DEVICE_KINDS], label: 'Dispositivo' },
          image: { type: 'asset', required: false, kinds: ['image'], label: 'Imagem da tela' },
          screenColor: { type: 'color', required: false, default: 'accent', label: 'Cor da tela (sem imagem)' },
          screenText: { type: 'text', required: false, maxChars: 20, maxLines: 2, label: 'Texto na tela (sem imagem)' },
          label: { type: 'text', required: false, maxChars: 16, maxLines: 1, label: 'Rótulo', description: 'Caixa alta espaçada, abaixo do dispositivo.' },
        },
      },
    },
    labelStyle: { type: 'enum', required: false, default: 'leader', values: ['leader', 'chip'], label: 'Estilo dos rótulos' },
    table: { type: 'object', required: false, label: 'Tabela de specs (palco "table")', fields: SPEC_TABLE_FIELDS },
    footnote: { type: 'text', required: false, maxChars: 120, maxLines: 2, label: 'Nota de fonte' },
    mascot: { type: 'boolean', required: false, default: true, label: 'Mascote' },
    mascotPoses: MASCOT_POSES_FIELD,
    mascotCorner: { type: 'enum', required: false, default: 'bottom-left', values: [...MASCOT_CORNERS], label: 'Canto do mascote' },
    background: { type: 'color', required: false, default: 'bg', label: 'Fundo' },
    accent: { type: 'color', required: false, default: 'accent', label: 'Cor de destaque (mascote, tabela)' },
  },
});

/**
 * `tech-stage.scene` v2 (F5, chips in JetBrains Mono approved by the user on
 * 14/12/2026): identical props and duration rule; only the `chip` labels change
 * typeface (label.chip v2). v1 keeps its frames for existing revisions.
 */
export const techStageEntryV2 = defineEntry({
  ...techStageEntry,
  version: 2,
  description: 'Palco preto com legenda progressiva no topo, mockups de dispositivo rotulados (chips em JetBrains Mono) ou tabela de specs, nota de fonte e mascote.',
});

/**
 * `tech-stage.scene` v3: v2 with the caption of `text.caption` v5 (cut by sense, blocks of the author), and the crown and
 * the antenna of the mascot in a declared color instead of a fixed yellow.
 */
export const techStageEntryV3 = defineEntry({
  ...techStageEntryV2,
  version: 3,
  props: {
    ...techStageEntryV2.props,
    caption: { ...techStageEntry.props.caption, fields: { ...techStageEntry.props.caption.fields, ...CAPTION_FIELDS_V5 } },
    table: { ...techStageEntry.props.table, fields: SPEC_TABLE_FIELDS_V2 },
    mascotAlertColor: MASCOT_ALERT_FIELD,
  },
});

/** `tech-stage.scene` v4: the caption follows `text.caption` v7 (band, light ground, and its own first and last word). The frames of v3 do not move. */
export const techStageEntryV4 = defineEntry({
  ...techStageEntryV3,
  version: 4,
  props: { ...techStageEntryV3.props, caption: { ...techStageEntry.props.caption, fields: { ...techStageEntry.props.caption.fields, ...CAPTION_FIELDS_V7 } } },
});

export interface TechStageCaption extends CaptionFieldProps {
  mode: 'progressive' | 'none';
}

export interface TechStageDevice {
  kind: DeviceKind;
  image?: string;
  screenColor: string;
  screenText?: string;
  label?: string;
}

export interface TechStageProps {
  caption: TechStageCaption;
  stage: 'devices' | 'table' | 'none';
  devices?: TechStageDevice[];
  labelStyle: 'leader' | 'chip';
  table?: SpecTableFieldProps;
  footnote?: string;
  mascot: boolean;
  mascotPoses?: MascotPoseChange[];
  mascotCorner: MascotCorner;
  /** From v3 on. */
  mascotAlertColor?: string;
  background: string;
  accent: string;
}

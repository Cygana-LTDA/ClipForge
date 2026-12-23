import { defineEntry, VERTICAL_1080 } from '../../../catalog/define.ts';

export const BENCH_VIEWS = ['wide', 'low', 'top', 'close'] as const;
const EVENTS = {
  name: 'a etiqueta com o nome cai na bancada',
  seat: 'o cooler desce para o lugar dele',
  screw: 'a chave aperta o primeiro dos três parafusos',
  plug: 'o cabo da bateria encaixa e a luz da placa acende',
  spin: 'as pás começam a girar; o calor sai 14 quadros depois',
} as const;

const eventAt = (what: string, at: number) => ({ type: 'integer', required: false, default: at, min: 0, max: 5390, label: `Quadro em que ${what}` }) as const;
const eventWord = (what: string) => ({ type: 'integer', required: false, min: 0, max: 99999, label: `Palavra em que ${what} (índice)`, description: 'Índice na transcrição; vale no lugar do quadro.' }) as const;

/**
 * `scene.repair-bench` v1: the bench of Shiva Labs in perspective. The cooler of an open notebook comes out, gets its
 * name, goes back to its place, is screwed, turns and lets the heat out; the camera goes slowly from one view to another.
 *
 * A published version is immutable (references/new-template.md, "Versões").
 */
export const repairBenchEntry = defineEntry({
  id: 'scene.repair-bench',
  version: 1,
  name: 'Bancada de reparo',
  description: 'Bancada em perspectiva com um notebook aberto. O cooler sai, recebe o nome, volta ao lugar, é parafusado, gira e solta o calor, enquanto a câmera se move devagar.',
  category: 'scene',
  owner: 'shiva-labs',
  durationRule: { kind: 'range', minFrames: 45, maxFrames: 900 },
  constraints: { sizes: [VERTICAL_1080], alpha: false, requiresGpu: false },
  props: {
    label: { type: 'text', required: false, default: 'COOLER', maxChars: 10, maxLines: 1, label: 'Nome na etiqueta' },
    cameraFrom: { type: 'enum', required: false, default: 'low', values: [...BENCH_VIEWS], label: 'Câmera no começo' },
    cameraTo: { type: 'enum', required: false, default: 'top', values: [...BENCH_VIEWS], label: 'Câmera no fim', description: 'Igual à do começo, a câmera fica parada.' },
    nameAt: eventAt(EVENTS.name, 20),
    nameAtWord: eventWord(EVENTS.name),
    seatAt: eventAt(EVENTS.seat, 60),
    seatAtWord: eventWord(EVENTS.seat),
    screwAt: eventAt(EVENTS.screw, 90),
    screwAtWord: eventWord(EVENTS.screw),
    plugAt: eventAt(EVENTS.plug, 150),
    plugAtWord: eventWord(EVENTS.plug),
    spinAt: eventAt(EVENTS.spin, 170),
    spinAtWord: eventWord(EVENTS.spin),
  },
});

/**
 * `scene.repair-bench` v2: v1 with a character standing on the bench (`person`), in front of the notebook. Its hand goes
 * to the tag with the name and points to the battery when it is plugged. Without a person it draws the same pixels as v1.
 */
export const repairBenchEntryV2 = defineEntry({
  ...repairBenchEntry,
  version: 2,
  description: 'Bancada em perspectiva com um notebook aberto e um personagem de pé no tampo. O cooler sai, recebe o nome, volta ao lugar, é parafusado, gira e solta o calor, enquanto a câmera se move devagar.',
  props: {
    ...repairBenchEntry.props,
    person: { type: 'layerRef', required: false, label: 'Personagem', description: 'Id da camada do personagem (character.client), na mesma cena. A bancada decide o lugar, o tamanho e a sombra.' },
  },
});

/**
 * `scene.repair-bench` v3: v2 with `area`: in an ad the camera is farther, the notebook is whole inside AD_FREE_AREA and the
 * screwdriver stays below the caption. In a post it draws the same pixels as v2.
 */
export const repairBenchEntryV3 = defineEntry({
  ...repairBenchEntryV2,
  version: 3,
  props: {
    ...repairBenchEntryV2.props,
    area: { type: 'enum', required: false, default: 'post', values: ['post', 'ad'], label: 'Uso', description: 'ad: notebook, etiqueta e rosto dentro da área que nenhum aplicativo cobre em anúncio (x 120 a 780, y 288 a 1248).' },
  },
});

export interface RepairBenchPropsV2 extends RepairBenchProps {
  person?: string;
  /** From v3 on. */
  area?: 'post' | 'ad';
}

export interface RepairBenchProps {
  label: string;
  cameraFrom: (typeof BENCH_VIEWS)[number];
  cameraTo: (typeof BENCH_VIEWS)[number];
  nameAt: number;
  nameAtWord?: number;
  seatAt: number;
  seatAtWord?: number;
  screwAt: number;
  screwAtWord?: number;
  plugAt: number;
  plugAtWord?: number;
  spinAt: number;
  spinAtWord?: number;
}

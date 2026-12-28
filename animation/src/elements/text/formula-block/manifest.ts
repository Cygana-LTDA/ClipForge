import { BOTH_SIZES, defineEntry, WHOLE_HORIZONTAL } from '../../../catalog/define.ts';

/**
 * `text.formula-block` v1 (docs/index.html#animacao-catalogo): a formula drawn with KaTeX as DOM text, split in terms
 * that enter one after the other and can be highlighted. `terms[].tex` follows the closed grammar of
 * src/validate/tex.ts, checked by both validators.
 */
export const formulaBlockEntry = defineEntry({
  id: 'text.formula-block',
  version: 1,
  name: 'Fórmula',
  description: 'Fórmula matemática em TeX, dividida em termos que entram em sequência e podem ser destacados.',
  category: 'text',
  owner: 'livre',
  durationRule: { kind: 'range', minFrames: 1, maxFrames: 5400 },
  // alpha: draws only glyphs and rules over a transparent page.
  constraints: { sizes: BOTH_SIZES, alpha: true, requiresGpu: false },
  props: {
    terms: {
      type: 'list',
      required: true,
      min: 1,
      max: 24,
      label: 'Termos',
      description: 'Partes da fórmula, na ordem de leitura. Cada uma é um TeX completo: uma fração ou raiz não se divide entre termos.',
      of: {
        type: 'object',
        fields: {
          tex: { type: 'text', required: true, maxChars: 160, maxLines: 1, label: 'TeX', description: 'Só os comandos da lista aceita; sem $ em volta.' },
          at: { type: 'integer', required: false, min: 0, max: 5399, label: 'Quadro da entrada', description: 'Contado do início da camada. Sem ele, o termo entra staggerFrames depois do anterior.' },
          color: { type: 'color', required: false, label: 'Cor do termo' },
          emphasisAt: { type: 'integer', required: false, min: 0, max: 5399, label: 'Quadro do destaque', description: 'Quando o termo passa para a cor de destaque.' },
          emphasisEnd: { type: 'integer', required: false, min: 1, max: 5400, label: 'Fim do destaque', description: 'Quando ele volta à cor normal; sem ele, o destaque fica.' },
          newLine: { type: 'boolean', required: false, default: false, label: 'Começa uma linha nova' },
        },
      },
    },
    x: { type: 'integer', required: false, default: 540, min: 0, max: 1080, label: 'Âncora horizontal (x)' },
    y: { type: 'integer', required: false, default: 960, min: 0, max: 1920, label: 'Centro vertical (y)' },
    align: { type: 'enum', required: false, default: 'center', values: ['left', 'center', 'right'], label: 'Alinhamento na âncora (x)' },
    size: { type: 'integer', required: false, default: 96, min: 48, max: 220, label: 'Tamanho da fonte' },
    lineGap: { type: 'integer', required: false, default: 32, min: 0, max: 300, label: 'Espaço entre linhas' },
    color: { type: 'color', required: false, default: 'fg', label: 'Cor da fórmula' },
    emphasisColor: { type: 'color', required: false, default: '#FF8A1F', label: 'Cor de destaque' },
    staggerFrames: { type: 'integer', required: false, default: 12, min: 0, max: 300, label: 'Quadros entre termos' },
    enterFrames: { type: 'integer', required: false, default: 12, min: 0, max: 60, label: 'Quadros da entrada de cada termo' },
  },
  formats: {
    horizontal: {
      durationRule: WHOLE_HORIZONTAL,
      props: {
        terms: { of: { fields: { at: { max: 35_999 }, emphasisAt: { max: 35_999 }, emphasisEnd: { max: 36_000 } } } },
        x: { default: 960, max: 1920 },
        y: { default: 400, max: 1080 },
        size: { default: 120 },
      },
    },
  },
});

/** `text.formula-block` v2: v1 that shrinks until its widest line fits. A formula that already fits keeps the pixels of v1, but for the emphasis, now in the color of the brand. */
export const formulaBlockEntryV2 = defineEntry({
  ...formulaBlockEntry,
  version: 2,
  props: {
    ...formulaBlockEntry.props,
    size: { ...formulaBlockEntry.props.size, label: 'Maior tamanho da fonte', description: 'A fórmula inteira diminui até a linha mais larga caber em maxWidth, sem passar de 40 px para baixo.' },
    maxWidth: { type: 'integer', required: false, min: 120, max: 1080, label: 'Largura máxima (px)', description: 'Sem valor, a que cabe entre as margens a partir do x.' },
    emphasisColor: { type: 'color', required: false, label: 'Cor de destaque', description: 'Sem valor, a cor de destaque da superfície.' },
  },
  formats: { horizontal: { ...formulaBlockEntry.formats!.horizontal, props: { ...formulaBlockEntry.formats!.horizontal!.props, maxWidth: { max: 1920 } } } },
});

export type FormulaAlign = 'left' | 'center' | 'right';

export interface FormulaTerm {
  tex: string;
  at?: number;
  color?: string;
  emphasisAt?: number;
  emphasisEnd?: number;
  newLine: boolean;
}

/** Props as the component receives them: the validator already applied the defaults. */
export interface FormulaBlockProps {
  terms: FormulaTerm[];
  x: number;
  y: number;
  align: FormulaAlign;
  size: number;
  lineGap: number;
  color: string;
  /** Always there in v1. */
  emphasisColor?: string;
  staggerFrames: number;
  enterFrames: number;
  /** From v2 on. */
  maxWidth?: number;
}

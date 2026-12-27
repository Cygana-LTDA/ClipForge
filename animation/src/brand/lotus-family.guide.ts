/** Guide lines the four arms of the Lotus Squad share (tokens of lotus-family.ts); each arm's guide adds its own. */
import type { BrandGuideSource } from './guide.ts';
import { MATH_FONT_USES } from './math-fonts.ts';

export const FAMILY_COLORS: BrandGuideSource['colors'] = [
  { token: 'bg', use: 'Preto do manual: fundo de toda cena, com a textura de texture.brand-ground (cerca de 60% da tela).' },
  { token: 'fg', use: 'Branco: título e texto sobre vermelho.' },
  { token: 'accent', use: 'Vermelho da família, cerca de 15% da tela: preenchimento, linha e título grande. Nunca em texto pequeno sobre o preto (cerca de 3:1, o lint bloqueia).' },
  { token: 'muted', use: 'Cinza 300: fonte, aviso («Situação ilustrativa») e rodapé.' },
  { token: 'accentDeep', use: 'Vermelho Faceta: fundo de texto branco menor. É a mesma amostra de facet.' },
  { token: 'facet', use: 'Vermelho Faceta com o nome que existe em todos os kits: pílula e etiqueta com texto branco.' },
  { token: 'accentHi', use: 'Rosa Destaque: palavra-chave, número, link e sobretítulo sobre o escuro (7,3:1).' },
  { token: 'accentLight', use: 'Rosa Destaque, com o nome que alguns templates leem.' },
  { token: 'graphite', use: 'Grafite: superfície opaca e etiqueta neutra.' },
  { token: 'gray600', use: 'Cinza 600: trilho, divisória e estado inativo; não serve para texto.' },
  { token: 'lightGray', use: 'Cinza Claro: texto corrido e ícone de traço.' },
  { token: 'problem', use: 'Rosa Destaque na fase do problema, sempre com texto em problemInk.' },
  { token: 'problemInk', use: 'Preto: texto sobre problem e accentHi.' },
];

export const EXO2_USES: BrandGuideSource['fonts'] = [
  { token: 'display', use: 'Exo 2 SemiBold para títulos, texto cinético e números grandes.' },
  { token: 'body', use: 'Exo 2 Regular ou Medium para texto corrido, legendas e rótulos.' },
  { token: 'mono', use: 'JetBrains Mono só dentro de interface desenhada (terminal, código, endereço).' },
  ...MATH_FONT_USES,
];

export const FAMILY_DO: string[] = [
  'Ponha o gancho ou a ação já visível no quadro 0 e um evento visual novo a cada 45 a 90 quadros, só quando houver informação nova.',
  'Mostre só números com fonte, vindos de uma série em data[]; caso inventado leva «Situação ilustrativa» na tela.',
  'Feche com brand.sign-off: o logotipo aprovado entra por corte seco, inteiro, e fica parado.',
];

export const FAMILY_DONT: string[] = [
  'Não aplique efeito, escala, giro nem opacidade reduzida ao logotipo e não misture o símbolo de um braço ao de outro.',
  'Não use glitch como enfeite, brilho com blur, pílula laranja ou âmbar, emoji em texto nem pop em toda palavra.',
  'Não mostre tela real de cliente, promessa sem processo nem exclamação em série.',
  'Não escreva segundos nem timestamps: o tempo é durationFrames ou índices de palavras da transcrição.',
];

export const GESTURE_NOTE = 'O gesto da marca é código (o kit em animation/src/brand): os elementos novos o aplicam sozinhos, e nenhuma prop pede curva ou percurso.';

export function familySources(kit: string): string[] {
  return ['docs/planos/identidade-animacao-lotus.md', `animation/src/brand/${kit}.ts`, 'animation/src/brand/lotus-family.ts', `skills/clipforge-vertical-ad/brands/${kit}/brand.json`];
}

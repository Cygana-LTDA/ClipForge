import type { BrandGuideSource } from './guide.ts';
import { GESTURE_NOTE } from './lotus-family.guide.ts';
import { MATH_FONT_USES } from './math-fonts.ts';

/** Guide of the IRISAC kit (docs/planos/identidade-animacao-lotus.md, "IRISAC: convergir"): own palette and typeface. */
export const irisacGuide: BrandGuideSource = {
  brand: 'irisac',
  summary:
    'IRISAC é o produto de atendimento ao cliente, com a assinatura «Conecte você ao seu cliente.» e identidade própria: não usa o vermelho, os cinzas, a grade nem a fonte da Lotus. O gesto dele é convergir: duas coisas vêm de lados opostos, em curva suave, e se encontram no meio.',
  tone: ['Direto, prático e humano: frases curtas, com o resultado antes da tecnologia.', 'Nome em caixa alta e no masculino: o IRISAC.'],
  do: [
    'Ponha o gancho ou a ação já visível no quadro 0.',
    'Ponha as curvas finas de texture.brand-ground no fundo e o brilho longe do texto.',
    'Pinte só a palavra-chave em accentHi; o degradê fica na estrela e em detalhe pequeno.',
    'Tempo de espera e fila inventados levam «Demonstração • dados fictícios» na tela; número real vem de data[] com fonte.',
    'Feche com brand.sign-off: o logotipo branco entra por corte seco, inteiro, e fica parado.',
  ],
  dont: [
    'Não use vermelho, flor ou grade da Lotus, verde como cor de marca nem jargão.',
    'Não gire a estrela nem faça chuva de estrelas; ela marca só o item atual.',
    'Não aplique efeito, escala, giro nem opacidade reduzida ao logotipo.',
    'Não ponha texto branco pequeno sobre accent (cerca de 4:1): use accentDeep.',
    'Não escreva segundos nem timestamps: o tempo é durationFrames ou índices de palavras da transcrição.',
  ],
  pacing: ['Ritmo de conversa: um lado, 8 a 12 quadros, o outro; 45 a 75 quadros por ideia.', GESTURE_NOTE],
  colors: [
    { token: 'bg', use: 'Preto do manual: fundo de toda cena.' },
    { token: 'fg', use: 'Branco: título e legenda.' },
    { token: 'accent', use: 'Rosa IRISAC: botão, brilho e linha. Branco em cima só em título ou botão.' },
    { token: 'muted', use: 'Cinza: rodapé e aviso.' },
    { token: 'accentDeep', use: 'Rosa Profundo: pílula da legenda na solução, com texto branco.' },
    { token: 'facet', use: 'Rosa Profundo com o nome que existe em todos os kits: pílula e etiqueta com texto branco.' },
    { token: 'accentHi', use: 'Rosa Destaque: palavra-chave e número.' },
    { token: 'accentLight', use: 'Rosa Claro: fim do degradê da estrela.' },
    { token: 'graphite', use: 'Superfície dos cards.' },
    { token: 'gray600', use: 'Linha e estado inativo; não serve para texto.' },
    { token: 'lightGray', use: 'Texto corrido.' },
    { token: 'problem', use: 'Rosa Destaque na fase do problema, sempre com texto em problemInk.' },
    { token: 'problemInk', use: 'Preto: texto sobre problem e accentHi.' },
    { token: 'online', use: 'Verde só para status conectado, botão do WhatsApp desenhado e confirmação; nunca cor da marca.' },
  ],
  fonts: [
    { token: 'display', use: 'Urbanist Bold para títulos, texto cinético e números. Não tem algarismos de largura fixa: contador usa caixa fixa por algarismo.' },
    { token: 'body', use: 'Urbanist Regular ou Medium para texto corrido, legendas e rótulos.' },
    { token: 'mono', use: 'JetBrains Mono só dentro de interface desenhada (código, endereço).' },
    ...MATH_FONT_USES,
  ],
  motion: [
    { token: 'enterFrames', use: 'Tempo de cada lado até o encontro.' },
    { token: 'enterCurve', use: 'Curva suave que chega sem pressa.' },
    { token: 'spring', use: 'Respiro leve no encontro dos dois lados.' },
  ],
  templates: [
    { id: 'keyword-pill.scene', versions: [3], use: 'Gancho com pílula na palavra-chave sobre B-roll do projeto.' },
    { id: 'tech-stage.scene', versions: [4], use: 'Explicação narrada do produto, com mockup.' },
  ],
  sources: ['docs/planos/identidade-animacao-lotus.md', 'animation/src/brand/irisac.ts', 'skills/clipforge-vertical-ad/brands/irisac/brand.json'],
};

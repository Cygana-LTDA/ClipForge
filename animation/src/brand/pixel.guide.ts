import type { BrandGuideSource } from './guide.ts';
import { MATH_FONT_USES } from './math-fonts.ts';

/**
 * Brand and motion guide of the Pixel kit. Every statement is grounded on a file
 * listed in `sources` (the brand manual notes of the vertical-ad kit, the
 * engine documentation and the template references); values come from `pixel.ts` at
 * build time, so this file names tokens and never repeats a number of the
 * brand code. Changing a token in `pixel.ts` without updating its line here
 * fails the build (guide.ts).
 */
export const pixelGuide: BrandGuideSource = {
  brand: 'pixel',
  summary:
    'Pixel é a marca do cliente, de tecnologia, com o slogan «Pequenos detalhes, grandes soluções». A base é escura: pelo manual, preto em cerca de 60% da tela, cinzas em 25% e o Vermelho Pixel em 15%. Tipografia Exo 2 (display e body), mais Caveat (hand) na Lousa dev e JetBrains Mono (mono) em terminal, código e chips, só dentro de interface desenhada. O gesto da marca é encaixar: tudo mora na grade e se move uma célula, reto e sem passar do lugar. As animações são verticais, explicativas e com dado real, no nível das referências analisadas no plano do motor.',
  tone: [
    'Pelo manual, a Pixel é clara, prestativa e organizada: mostra o próximo passo, com processo, prazo e registro. Das referências do motor vem o jeito direto e factual, com a informação na tela desde o primeiro quadro.',
    'Escreva o nome como Pixel no texto corrido (a Pixel, da Pixel); só o logotipo é PIXEL. Os planos mantêm o prefixo: Pixel Starter, Pixel Business, Pixel Enterprise, Pixel Partner e Pixel Black.',
    'Narração em pt-BR ou inglês; o texto na tela acompanha a fala pelos índices de palavras da transcrição, nunca por tempos escritos à mão.',
    'Qualidade acima de volume: cada peça é feita sob demanda para uma história real e precisa chegar perto das referências do catálogo; nada de visual genérico feito só para preencher.',
  ],
  do: [
    'Ponha texto ou o elemento principal no quadro 0 e a proposta do vídeo nos primeiros 3 s (gancho); 20 de 22 Shorts e 22 de 23 Reels analisados tinham texto no primeiro quadro.',
    'Use corte seco entre cenas, como a maioria das referências. O documento v2 aceita outras transições (fade, wipe, slide, push, zoom): use uma quando a passagem disser algo.',
    'Mostre só números que vêm de uma série em data[] com fonte real consultada (publicador, URL e data de acesso) e deixe a fonte visível na nota de rodapé.',
    'Destaque palavras-chave, números e links em accentHi sobre o fundo escuro; deixe accent para formas grandes, linhas e preenchimentos.',
    'Dê a cada cena uma ideia só e um name descritivo: os ajustes são pedidos pelo nome da cena.',
    'Respeite o lint de layout: área segura, texto acima do tamanho mínimo, traço visível e contraste no quadro renderizado.',
    'Com B-roll atrás de texto, escureça a imagem (dim) para o texto manter o contraste.',
  ],
  dont: [
    'Não use accent em texto pequeno sobre o preto: o contraste fica perto de 3:1 e o lint bloqueia a entrega (lint.contrast.low).',
    'Não use problem como cor da marca nem no logotipo: é o azul funcional de «erro de sistema / tela azul» da fase de problema.',
    'Não troque as cores do logotipo (o manual proíbe) e não invente cores fora dos tokens quando um token cumpre o papel.',
    'Não encha a tela de destaques, emojis e pop em toda palavra (estilo Hormozi): as referências mostram sinais de cansaço desse formato.',
    'Nada de diagonal, curva, rotação nem mola que passa do ponto: não são da Pixel.',
    'Não simule glitch nem efeitos de transição: não apareceram nas redes analisadas.',
    'Não invente dado, fonte, citação nem número arredondado sem dizer; dado não conferido leva PLACEHOLDER no rótulo e na fonte.',
    'Não escreva segundos nem timestamps: o tempo é durationFrames ou índices de palavras da transcrição.',
    'Não produza peças repetitivas em escala: o YouTube endureceu a regra de monetização para conteúdo inautêntico.',
  ],
  pacing: [
    'Duração: padrão de 15 a 30 s para Shorts (mediana de 25 s no YouTube; 11 a 20 s tiveram a maior mediana de views num estudo com 108 mil Shorts). Explicativos no Instagram vão a 74 s de mediana. Acima de 90 s a validação avisa (Reels do Facebook) e acima de 180 s é erro.',
    'Cena: 3 a 5 s em gráficos e mapas; 0,8 a 4 s em explicativos.',
    'Legenda: troca a cada 0,3 a 1 s; texto na tela até 5 a 10 palavras por segundo (acima de 10 a validação avisa).',
    'DataSound: 5 a 7 métricas de cerca de 3,3 a 4 s, sem intro, corte seco entre métricas.',
    'Mapas: 3 a 5 s por comparação; na linha do tempo, uma fronteira nova a cada 1,5 a 3 s.',
    'Fatos em sequência: um bloco a cada 5 a 7 s nas referências.',
    'Mais de 3 s sem mudança visual é aviso do lint (trecho estático): faça algo entrar, crescer ou trocar.',
    'Loop perfeito em vídeos de até 7 s aumentou os replays em 18,7% (Emplifi); fala humana nos primeiros 3 s melhorou a retenção aos 10 s.',
  ],
  colors: [
    { token: 'bg', use: 'Preto do manual: fundo de quase todas as cenas, a base escura da marca.' },
    { token: 'fg', use: 'Branco: texto principal, valores, títulos e legendas sobre o preto.' },
    {
      token: 'accent',
      use: 'Vermelho Pixel, a cor do cliente: linhas de gráfico, preenchimentos, barras e o pill do gancho com texto branco. Cerca de 15% da tela; nunca em texto pequeno sobre o preto.',
    },
    { token: 'muted', use: 'Cinza 300: notas de fonte, texto secundário e ícones fantasma (padrão de label.source-footnote e data.ghost-icon).' },
    { token: 'accentDeep', use: 'Derivado do Vermelho Pixel (não é amostra do manual): pills e abas ativas com texto branco.' },
    {
      token: 'accentHi',
      use: 'Rosa Destaque do manual: palavras-chave, números e links sobre fundo escuro (7,3:1 sobre o preto). É a escolha para texto destacado; também é a borracha do lápis da Lousa dev.',
    },
    { token: 'accentLight', use: 'Derivado do Rosa Destaque (não é amostra do manual): rótulos pequenos, anéis e brilho de luz.' },
    { token: 'graphite', use: 'Grafite do manual: superfícies e cartões sobre o preto, dentro dos 25% de cinzas.' },
    { token: 'gray600', use: 'Cinza 600 do manual: divisórias, trilhos e estados inativos.' },
    { token: 'lightGray', use: 'Cinza Claro do manual: a cor do símbolo «P» da marca; traços e ícones claros secundários.' },
    {
      token: 'problem',
      use: 'Azul funcional de «erro de sistema / tela azul», só na fase de problema de uma história; nunca é cor da marca nem do logotipo. Mantido para as peças publicadas; peça nova usa accentHi com texto em problemInk.',
    },
    { token: 'facet', use: 'Vermelho Faceta do manual: pílula e etiqueta com texto branco nas peças novas.' },
    { token: 'problemInk', use: 'Preto: texto sobre accentHi.' },
    { token: 'data.cyan', use: 'Paleta de dados do DataSound (cor de dado, não da marca): uma cor por métrica, legível no preto. Tela clara num device-mock troca o texto para escuro.' },
    { token: 'data.pink', use: 'Paleta de dados do DataSound: uma cor por métrica, legível no preto.' },
    { token: 'data.purple', use: 'Paleta de dados do DataSound: uma cor por métrica, legível no preto.' },
    { token: 'data.orange', use: 'Paleta de dados do DataSound; é também o laranja do rótulo, do sublinhado e dos nós da Lousa dev.' },
    { token: 'data.green', use: 'Paleta de dados do DataSound: uma cor por métrica, legível no preto.' },
    { token: 'data.red', use: 'Paleta de dados do DataSound: uma cor por métrica, legível no preto. Não confunda com accent, o vermelho da marca.' },
  ],
  fonts: [
    { token: 'display', use: 'Exo 2 para títulos e números grandes; o manual pede SemiBold nos títulos e os templates usam pesos da mesma família.' },
    { token: 'body', use: 'Exo 2 para texto corrido, legendas e rótulos.' },
    { token: 'hand', use: 'Caveat só na escrita à mão da Lousa dev e dos diagramas desenhados (padrão de dev-board.scene e diagram.*).' },
    { token: 'mono', use: 'JetBrains Mono em terminal, código, bits e chips (label.chip v2 e tech-stage.scene da v2 em diante, com espaçamento de 0,04 em).' },
    ...MATH_FONT_USES,
  ],
  motion: [
    {
      token: 'enterFrames',
      use: 'Duração-padrão das entradas da marca, em quadros a 30 fps, lida pelos templates. As props enterFrames dos elementos têm padrões próprios no manifesto, já no ritmo do template: mude só com motivo; entrada longa atrasa a leitura.',
    },
    {
      token: 'enterCurve',
      use: 'Curva cubic-bezier das entradas: anda uma célula e trava no lugar. Não é prop do documento; os elementos a aplicam (as entradas publicadas antes do gesto da marca têm a curva própria delas).',
    },
    {
      token: 'spring',
      use: 'Mola determinística sem passar do ponto, para o elemento que merece ênfase. Os selos publicados com pop mantêm a mola de origem.',
    },
  ],
  templates: [
    { id: 'data-sound.sequence', use: '«If [X] had sound» com tempo fixo por métrica: várias métricas de séries com fonte numa cena, sem narração obrigatória.' },
    { id: 'data-sound.metric', use: 'Uma cena por métrica do DataSound, quando cada métrica segue um trecho da narração ou precisa de duração própria.' },
    { id: 'tech-stage.scene', versions: [4], use: 'Explicação tech narrada: palco preto, legenda progressive no topo, mockups, rótulos e tabela de specs. Use a v4 em documentos novos.' },
    { id: 'dev-board.scene', versions: [4], use: 'Lousa dev: diagrama que se constrói passo a passo numa tomada longa, com letra à mão, terminal e menu.' },
    { id: 'keyword-pill.scene', versions: [3], use: 'Gancho com pill na palavra-chave sobre B-roll do projeto e legenda pill.' },
    { id: 'curiosity.scene', versions: [3], use: 'Curiosidade pt-BR com legenda punch, faixa de título, setas, rótulos, selo de acelerado e CTA sobre B-roll.' },
    { id: 'maps.compare', use: 'Comparação «A = B × N» de áreas, com N calculado de duas séries com fonte.' },
    { id: 'maps.timeline', use: 'Território que muda ao longo dos anos, com fonte obrigatória.' },
    { id: 'story.hook-reveal', versions: [3], use: 'Gancho que dá lugar à revelação com a palavra-chave destacada.' },
    { id: 'story.countdown', versions: [3], use: 'Contagem regressiva / Top N: uma cena por item.' },
    { id: 'story.myth-truth', versions: [3], use: 'Mito × Verdade com carimbo FALSO/VERDADE.' },
    { id: 'story.rapid-facts', versions: [3], use: 'Fatos em sequência rápida, um bloco por fato com corte seco.' },
    { id: 'basic.title-card', use: 'Cartão de título simples; prefira um template de história quando houver um que sirva.' },
  ],
  sources: [
    'skills/clipforge-vertical-ad/brands/pixel/brand.json',
    'animation/src/brand/pixel.ts',
    'docs/planos/identidade-animacao-lotus.md',
    'docs/index.html',
    'skills/clipforge-animation-engine/references/template-data-sound.md',
    'skills/clipforge-animation-engine/references/template-tech-stage.md',
    'skills/clipforge-animation-engine/references/template-dev-board.md',
    'skills/clipforge-animation-engine/references/template-keyword-pill.md',
    'skills/clipforge-animation-engine/references/template-curiosity.md',
    'skills/clipforge-animation-engine/references/template-maps.md',
    'skills/clipforge-animation-engine/references/narrative-structures.md',
    'skills/clipforge-animation-engine/references/captions.md',
  ],
};

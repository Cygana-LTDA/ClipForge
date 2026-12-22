import type { BrandGuideSource } from './guide.ts';
import { MATH_FONT_USES } from './math-fonts.ts';

/**
 * Brand and motion guide of the Lotus Squad kit (decision of 15/12/2026: own
 * kit and own tone, Pixel's token values). The statements about tone, palette
 * proportions, logo and video rules come from the Lotus Squad brand manual and
 * editing standard, which live OUTSIDE this repository (the Lotus knowledge
 * base); the repository files in `sources` are the code and engine references
 * the guide is checked against. Values are resolved from lotus.ts at build time
 * (guide.ts): this file names tokens and never repeats a number of the brand.
 */
export const lotusGuide: BrandGuideSource = {
  brand: 'lotus',
  summary:
    'Lotus Squad é a holding de tecnologia de Campo Largo (PR), assinatura «Tecnologia com propósito», que reúne quatro braços: Pixel (suporte e terceirização de T.I.), AtomX (rede e infraestrutura), Cygana (software, sites e automação) e Shiva Labs (reparo de hardware). A peça da Lotus é institucional: o ecossistema como um todo, os braços trabalhando juntos, um parceiro só. Base escura com grade sutil e brilho vermelho num canto; pelo manual, preto em cerca de 60% da tela, cinzas em 25% e vermelho em 15%. Exo 2 em tudo (títulos SemiBold, texto Regular). O gesto da marca é reunir: partes que chegam das bordas e formam um conjunto.',
  tone: [
    'Elegante, seguro e próximo: frases limpas, sem gíria, sem exagero e sem exclamação em série. A propriedade técnica é traduzida para a linguagem do negócio.',
    'Trata o cliente como parceiro: «a gente», «sua empresa», «vamos juntos». Fala assim: «Conte o que a sua empresa precisa. A gente indica o braço certo.» Não fala com superlativo em caixa alta, «chama no zap» nem promessa de resolver tudo.',
    'A pauta da Lotus (e não de um braço) é o ecossistema: o problema que mora entre fornecedores que não conversam e a resposta de um time só. Cada braço aparece pelo nome (Pixel, AtomX, Cygana, Shiva Labs), sem logos de terceiros.',
    'Narração em pt-BR com a voz do usuário; o texto na tela acompanha a fala pelos índices de palavras da transcrição, nunca por tempos escritos à mão.',
    'Qualidade acima de volume: história real ou caso ilustrativo declarado como tal, com sentido técnico. A Gestão já reprovou imagem gerada por IA e cena sem sentido técnico.',
  ],
  do: [
    'Abra com conflito visível no quadro 0 (o problema já acontecendo, texto na tela) e corte seco entre cenas; o cartão de título sobre preto antes da fala é vetado.',
    'Use o fundo da marca (preto com grade sutil e brilho vermelho suave num canto, fora do texto) com texture.brand-ground; nunca fundo preto chapado nem brilho feito de círculos com anéis visíveis.',
    'Legenda de 1 a 3 palavras perto de y 1180 com a palavra-chave numa pílula: gray600 na fase do problema e accent na solução, sempre com texto branco.',
    'Destaque palavras-chave, números e links em accentHi; o sobretítulo é caixa alta espaçada em accentHi com um traço curto antes.',
    'Cards translúcidos sobre o preto (graphite e bordas claras discretas, cantos de 18 a 28 px) e botões em pílula, com a ação principal em accent.',
    'Logotipo só a partir dos arquivos aprovados (o símbolo importado como asset do projeto) e montado como no cabeçalho do site: símbolo, «LOTUS» em fg com tracking largo sobre «SQUAD» em accent, menor e mais espaçado.',
    'Caso ilustrativo leva o aviso «Situação ilustrativa» na tela (texto secundário) e na legenda do post.',
    'Dê a cada cena uma ideia só e um name descritivo: os ajustes são pedidos pelo nome da cena.',
  ],
  dont: [
    'Não use accent em texto pequeno sobre o preto (cerca de 3:1, o lint bloqueia): vermelho no preto só em títulos grandes, traços, linhas e preenchimentos.',
    'Nunca use pílula laranja ou âmbar com texto escuro (foi reprovada); data.orange não entra em pílula nem legenda da Lotus.',
    'Não use problem (o azul funcional da Pixel): na Lotus a fase do problema é cinza (gray600).',
    'Não aplique efeito, glitch, rotação nem opacidade reduzida ao logotipo, e não o recrie com outra fonte; nada de logo em PNG com caixa preta.',
    'Não use número de clientes, horas, dispositivos nem resultado sem fonte verificável; preço, depoimento e condição comercial só com material confirmado.',
    'Não use IRISAC com o vermelho da Lotus: o IRISAC tem identidade visual própria.',
    'Fora de pauta: celebridades, esportes, saúde e bem-estar.',
    'Não escreva segundos nem timestamps: o tempo é durationFrames ou índices de palavras da transcrição.',
  ],
  pacing: [
    'Orgânico: 30 a 45 s, terminando no auge, com tela final de 1,5 a 2,5 s (ou sem tela final) e CTA integrada à fala. Anúncio: tela final de cerca de 3,5 s.',
    'Gancho com o conflito dito em até 3 s; escalada em três tempos, com um evento visual novo a cada 2 a 3 s; re-gancho perto dos 14 s.',
    'Legenda troca a cada 1 a 3 palavras; texto na tela até 5 a 10 palavras por segundo.',
    'Mais de 3 s sem mudança visual é aviso do lint (trecho estático): o relógio, a fila ou o card do chamado mantêm o quadro vivo.',
    'Trilha 18 a 25 dB abaixo da voz, com energia que sobe na escalada e respira na virada; o mix final fica em −14 LUFS.',
  ],
  colors: [
    { token: 'bg', use: 'Preto da marca: fundo de todas as cenas (cerca de 60% da tela), sob a imagem de fundo com grade e brilho.' },
    { token: 'fg', use: 'Branco: texto principal, rótulos dos nós, legendas e «LOTUS» no logotipo. Branco sobre accent também serve para texto (pílula da solução).' },
    {
      token: 'accent',
      use: 'Vermelho Lotus (cerca de 15% da tela): linhas, traços, anel e preenchimentos, pílula da legenda na fase da solução com texto branco, «SQUAD» no logotipo e títulos grandes. Nunca em texto pequeno sobre o preto.',
    },
    { token: 'muted', use: 'Cinza secundário: avisos («Situação ilustrativa»), endereço antigo riscado, notas de rodapé.' },
    { token: 'accentDeep', use: 'Derivado do vermelho (não é amostra do manual): estado pressionado de botão em pílula; raro nas animações.' },
    { token: 'accentHi', use: 'Rosa Destaque: sobretítulo, palavras-chave, números e links sobre o escuro (7,3:1); o traço do «braço» que segue o fio e o círculo feito à mão.' },
    { token: 'accentLight', use: 'Derivado do Rosa Destaque (não é amostra do manual): brilhos e anéis pequenos; nunca texto corrido.' },
    { token: 'graphite', use: 'Grafite: superfície dos cards translúcidos, chips e etiquetas, dentro dos 25% de cinzas.' },
    { token: 'gray600', use: 'Cinza da fase do problema: pílula da legenda (texto branco, cerca de 9:1), linhas entre os nós antes da solução, estados inativos.' },
    { token: 'lightGray', use: 'Cinza claro: ícones de traço dos nós, linha consertada e bordas claras.' },
    { token: 'problem', use: 'Azul funcional herdado da Pixel; não é usado na Lotus (a fase do problema é gray600). Existe no kit só para templates que o leem por nome.' },
    { token: 'facet', use: 'Vermelho Faceta do manual: pílula e etiqueta com texto branco nas peças novas.' },
    { token: 'problemInk', use: 'Preto: texto sobre accentHi.' },
    { token: 'data.cyan', use: 'Paleta de dados (cor de dado, não da marca): só em template de dados com série com fonte.' },
    { token: 'data.pink', use: 'Paleta de dados: só em template de dados com série com fonte.' },
    { token: 'data.purple', use: 'Paleta de dados: só em template de dados com série com fonte.' },
    { token: 'data.orange', use: 'Paleta de dados: só em template de dados; nunca em pílula ou legenda (pílula laranja com texto escuro foi reprovada na Lotus).' },
    { token: 'data.green', use: 'Paleta de dados: só em template de dados com série com fonte.' },
    { token: 'data.red', use: 'Paleta de dados: só em template de dados; não confunda com accent, o vermelho da marca.' },
  ],
  fonts: [
    { token: 'display', use: 'Exo 2 para títulos, rótulos dos nós e o logotipo («LOTUS» SemiBold, «SQUAD» Medium), como no manual.' },
    { token: 'body', use: 'Exo 2 Regular para texto corrido, chips de fala e legendas.' },
    { token: 'hand', use: 'Caveat: fora do estilo Lotus; não use em peças da Lotus (fica no kit só para templates que o leem por nome).' },
    { token: 'mono', use: 'JetBrains Mono em endereços, relógio e dados técnicos (o detalhe técnico que dá credibilidade).' },
    ...MATH_FONT_USES,
  ],
  motion: [
    { token: 'enterFrames', use: 'Duração-padrão das entradas dos braços e das partes que se reúnem: a leitura vem antes do efeito.' },
    { token: 'enterCurve', use: 'Curva das entradas e deslizes do palco: sai rápido e assenta devagar; nada pisca nem treme.' },
    { token: 'spring', use: 'Mola do card do chamado chegando num nó, do carimbo «RESOLVIDO» e dos rótulos dos braços acendendo; reserve para esses momentos.' },
  ],
  templates: [
    {
      id: 'flow.handoff',
      use: '«Empurra-empurra»: um caso (chamado, pedido, dado) passa de mão em mão entre partes que não conversam, o defeito aparece na ligação entre duas delas, alguém segue o fio e conserta, e as partes viram um time; fecha com o logotipo. Um palco só, com estado contínuo entre cortes.',
    },
    { id: 'cast.counter', use: 'História encenada por personagens 2.5D num balcão (dono, fila, fornecedores jogando a culpa): o conflito do dia a dia do cliente com corpo e rosto, roupas nos tokens da marca e luz de recorte accent. Estilo aprovado pelo usuário em 15/12/2026.' },
    { id: 'keyword-pill.scene', use: 'Gancho com pílula na palavra-chave sobre B-roll real do projeto (accent com texto branco), legenda em pílula.' },
    { id: 'tech-stage.scene', versions: [2], use: 'Explicação técnica narrada de um produto ou serviço de um braço, com mockups e tabela de specs.' },
  ],
  sources: [
    'animation/src/brand/lotus.ts',
    'docs/identidade-animacao-lotus.md',
    'animation/src/brand/pixel.ts',
    'skills/clipforge-vertical-ad/brands/pixel/brand.json',
    'docs/index.html',
    'skills/clipforge-animation-engine/references/captions.md',
    'skills/clipforge-animation-engine/references/template-flow-handoff.md',
  ],
};

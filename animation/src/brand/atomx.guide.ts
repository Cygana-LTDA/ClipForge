import type { BrandGuideSource } from './guide.ts';
import { EXO2_USES, FAMILY_COLORS, FAMILY_DO, FAMILY_DONT, familySources, GESTURE_NOTE } from './lotus-family.guide.ts';

/** Guide of the AtomX kit (docs/planos/identidade-animacao-lotus.md, "AtomX: percorrer"). */
export const atomxGuide: BrandGuideSource = {
  brand: 'atomx',
  summary:
    'AtomX é o braço de rede e infraestrutura da Lotus Squad, com a assinatura «O X da questão». O gesto dela é percorrer: uma linha sai de um ponto, faz cotovelos de 45° e chega a outro, e o que ela toca acende.',
  tone: ['Precisa, caprichosa e confiável: metros, pontos e velocidades reais.', 'Acabamento também é entrega.', 'Sobretítulo «INFRAESTRUTURA DE T.I.».'],
  do: [
    ...FAMILY_DO,
    'Deixe accent para a linha ativa e o nó de chegada; linha inativa em gray600.',
    'Mostre números medidos e com unidade, e faça o contador parar quando a linha chega (data.counter-metric).',
    'Abra siglas no termo por extenso (text.acronym-reveal).',
  ],
  dont: [...FAMILY_DONT, 'Não mostre cabo solto na solução, curva orgânica (é do IRISAC), número estimado nem tremor; não desenhe o X das órbitas como textura.'],
  pacing: ['Ritmo contínuo: a linha corre em velocidade constante e o texto entra já legível.', GESTURE_NOTE],
  colors: FAMILY_COLORS,
  fonts: EXO2_USES,
  motion: [
    { token: 'enterFrames', use: 'Tempo dos elementos ligados à linha.' },
    { token: 'enterCurve', use: 'Quase constante, como quem percorre um trajeto.' },
    { token: 'spring', use: 'Mola sem passar do ponto, para um nó que acende.' },
  ],
  templates: [
    { id: 'tech-stage.scene', versions: [4], use: 'Explicação técnica narrada de rede, com mockup e tabela de specs.' },
    { id: 'dev-board.scene', versions: [4], use: 'Diagrama de rede que se constrói passo a passo.' },
  ],
  sources: familySources('atomx'),
};

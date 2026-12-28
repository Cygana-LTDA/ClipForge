import type { BrandGuideSource } from './guide.ts';
import { EXO2_USES, FAMILY_COLORS, FAMILY_DO, FAMILY_DONT, familySources, GESTURE_NOTE } from './lotus-family.guide.ts';

/** Guide of the Shiva Labs kit (docs/planos/identidade-animacao-lotus.md, "Shiva Labs: golpe preciso"). */
export const shivaLabsGuide: BrandGuideSource = {
  brand: 'shiva-labs',
  summary:
    'Shiva Labs é o laboratório de reparo de hardware da Lotus Squad, com a assinatura «Cuidado dos deuses». O gesto dela é o golpe preciso: um movimento vertical curto, em três tempos quando vem em grupo, e depois nada se mexe.',
  tone: ['Transparente, ágil e cuidadosa: diz o que tem, quanto custa e quanto leva.', 'Explica o defeito sem assustar.', 'Sobretítulo «LABORATÓRIO DE REPAROS».'],
  do: [
    ...FAMILY_DO,
    'Use accent na etiqueta da peça e no anel do ponto do defeito; mostre a foto recortada com ui.paper-cutout.',
    'Diga valor, prazo e temperatura só com medida ou orçamento real.',
  ],
  dont: [...FAMILY_DONT, 'Nada de tremor de câmera, faísca, raio, caveira ou susto; o tridente não é arma nem cursor; nada ligado a pirataria.'],
  pacing: ['Contraste de rápido e parado: o golpe e depois 40 quadros ou mais sem nada mexer além da foto.', GESTURE_NOTE],
  colors: FAMILY_COLORS,
  fonts: EXO2_USES,
  motion: [
    { token: 'enterFrames', use: 'Tempo do golpe.' },
    { token: 'enterCurve', use: 'Quase todo o percurso nos primeiros quadros, com uma parada seca.' },
    { token: 'spring', use: 'Mola firme, quase sem passar do ponto, para uma peça que volta ao lugar.' },
  ],
  templates: [
    { id: 'keyword-pill.scene', versions: [3], use: 'Gancho sobre B-roll real da bancada, com pílula na palavra-chave.' },
    { id: 'tech-stage.scene', versions: [4], use: 'Explicação narrada de uma peça, com tabela de specs.' },
  ],
  sources: familySources('shiva-labs'),
};

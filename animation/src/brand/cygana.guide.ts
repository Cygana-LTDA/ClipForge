import type { BrandGuideSource } from './guide.ts';
import { EXO2_USES, FAMILY_COLORS, FAMILY_DO, FAMILY_DONT, familySources, GESTURE_NOTE } from './lotus-family.guide.ts';

/** Guide of the Cygana kit (docs/planos/identidade-animacao-lotus.md, "Cygana: abrir o olho"). */
export const cyganaGuide: BrandGuideSource = {
  brand: 'cygana',
  summary:
    'Cygana é a software house da Lotus Squad (software, sites e automação), com a assinatura «Chega de adivinhações». O gesto dela é revelar: uma máscara redonda abre a partir do ponto que importa e mostra o que já estava lá. O conteúdo não anda.',
  tone: ['Criativa, direta e segura: ideia com imagem e exemplo.', 'Fala na ordem dor, solução e prazo.', 'Sobretítulo «SOFTWARE HOUSE».'],
  do: [
    ...FAMILY_DO,
    'Revele com motion.clip-wipe em círculo a partir do foco, com contorno em accent; prefira o antes e depois da mesma tela de demonstração a números.',
    'Use letras embaralhadas que assentam na resposta (text.char-scramble) uma vez por vídeo.',
  ],
  dont: [...FAMILY_DONT, 'Não desenhe um olho que pisca, não use o símbolo como máscara, não deslize blocos em grade e não prometa prazo nem conversão.'],
  pacing: ['Espera e abertura: 20 a 30 quadros de dúvida, a máscara abrindo e 45 quadros ou mais para olhar.', GESTURE_NOTE],
  colors: FAMILY_COLORS,
  fonts: EXO2_USES,
  motion: [
    { token: 'enterFrames', use: 'Tempo que a máscara leva para abrir.' },
    { token: 'enterCurve', use: 'A máscara começa devagar, acelera no meio e assenta: a dúvida, depois a resposta.' },
    { token: 'spring', use: 'Mola de ênfase, no máximo uma por cena; o conteúdo revelado não usa mola.' },
  ],
  templates: [
    { id: 'tech-stage.scene', versions: [4], use: 'Explicação narrada de um sistema, com mockup e tabela de specs.' },
    { id: 'curiosity.scene', versions: [4], use: 'Imagem com setas e rótulos; o ponto do rótulo, o selo e a chamada nascem na cor da marca.' },
    { id: 'dev-board.scene', versions: [4], use: 'Regra de negócio que se desenha passo a passo, com terminal e menu.' },
  ],
  sources: familySources('cygana'),
};

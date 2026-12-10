# Brief de melhoria dos Anúncios Verticais

Fazer o Claude chegar mais cedo a uma prévia que o Leon consiga avaliar e, depois de uma correção, reaproveitar tudo o que continuou válido.

O escopo é a Skill de Anúncios Verticais do ClipForge, da preparação do material à revisão e exportação local.

## Já entregue (Skill 1.3.0, 09/12)

Estes itens saíram da lista; o detalhe está no `CHANGELOG.md` da Skill:

- montagem no papel com miniaturas e bilhete do esquete;
- posição e estilo da legenda por tomada, com contorno e sombra, e o aviso de legenda sobre rosto ou pescoço, inclusive quando a posição pedida é inviável;
- cache compartilhado de palavras, áudio e placas;
- prévia por intervalo com prioridade e posição na fila, e os tempos de espera e de execução;
- `timing.js` regenerado a partir das palavras em cache;
- base e composição final por blocos, com gravação em temporário;
- rampa sem quadros repetidos, rampa acelerada chegando a 1× e leitura de rosto além do fim do arquivo.

## O que falta

### 1. Evitar rodadas de edição desnecessárias

- **Validar o layout com poucos quadros reais.** Usar o primeiro recorte pronto para testar rosto, gesto na borda, legenda e o trecho mais carregado da tela. A prévia ainda não detecta legenda sobre o texto do site. [Nota geral da Cygana](docs/notas-fluxo/2026-12-07-cygana-react-site-ia.md#como-foram-as-versões-do-layout)

### 2. Fazer uma correção pequena custar pouco

- **Mostrar o que será refeito antes de rodar.** Hoje o build lista o que reaproveitou e o que processou durante a execução. Falta dizer antes quais tomadas, overlays e etapas serão refeitos.

### 3. Incorporar à Skill o que hoje exige scripts por vídeo

- **React de site.** Levar para a Skill a captura móvel determinística, o recorte de pessoa e a composição em camadas.
  - A captura gera o vídeo e um mapa de rolagem, de elementos e de cabeçalhos fixos.
  - Selos e contornos usam esse mesmo mapa para acompanhar a página e evitar texto.
  - Comece pelo mapa compartilhado, que elimina a cópia das chaves de rolagem para o `timeline.js`.
  - Em seguida, incorpore o recorte de foto e vídeo, o fundo de capa, o HEIC e a sincronia entre câmera e tela pelo áudio.

  Fontes: [Nota geral da Cygana](docs/notas-fluxo/2026-12-07-cygana-react-site-ia.md#o-que-melhoraria-no-clipforge) · [Cygana, frente B](docs/notas-fluxo/2026-12-07-cygana-react-site-ia-frente-b.md#o-que-melhoraria-no-clipforge)
- **Correções de qualidade.**
  - Sugerir pontos de corte pela energia perto das palavras.
  - Dar avisos de revisão específicos para câmera e para tela.
  - Nas trilhas, indicar baixa confiança quando a medição de BPM ou da virada for ambígua, e manter a decisão pela escuta.

  Fontes: [Cygana, frente A](docs/notas-fluxo/2026-12-07-cygana-react-site-ia-frente-a.md#o-que-melhoraria-no-clipforge) · [Revisão da Cygana v002](docs/notas-fluxo/2026-12-08-cygana-parte1-v2.md#o-que-melhoraria-no-clipforge)

## Medição

Registrar as etapas executadas, os trechos reaproveitados, a espera na fila e o tempo de processamento. Para medir desempenho, comparar antes e depois na mesma máquina de trabalho, com o mesmo material e rodadas com cache frio e quente.

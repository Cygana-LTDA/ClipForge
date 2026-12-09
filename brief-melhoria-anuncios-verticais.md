# Brief de melhoria dos Anúncios Verticais

Fazer o Claude chegar mais cedo a uma prévia que o Leon consiga avaliar e, depois de uma correção, reaproveitar tudo o que continuou válido. O fluxo deve mostrar o que mudou, quais etapas precisam rodar e quanto tempo foi gasto na fila e no processamento.

O escopo é a Skill de Anúncios Verticais do ClipForge, da preparação do material à revisão e exportação local.

## Ponto de partida

O fluxo atual já tem ingestão de tomadas curtas, B-roll sem fala, contraplano, congelamento, rampa de câmera lenta até 1×, prévia `--range`, checagem de áreas seguras com `fitSafe`, montagem no papel, separação de vozes por altura e reajuste de trilha. A próxima melhoria da montagem no papel é acrescentar uma prancha com as imagens de cada plano. A rampa existente precisa da correção de quadros repetidos e pulados descrita na Cygana. [Nota da Pixel](docs/notas-fluxo/2026-12-07-pixel-o-chamado.md#o-que-virou-recurso-da-skill-commits-3d9b2e0-477c64f-a3185f8-e-b9bbffb) · [Revisão da Cygana v002](docs/notas-fluxo/2026-12-08-cygana-parte1-v2.md#dificuldades)

## 1. Evitar rodadas de edição desnecessárias

- **Completar a montagem no papel com miniaturas.** Em cada fala, mostrar o quadro que entra, quem aparece, quem fala, o trecho do roteiro e a tomada de origem. Em esquete, incluir um bilhete curto com papéis, bastidores e mudanças em relação ao roteiro. Na Pixel, a leitura errada de quem deveria aparecer durante a fala da cliente custou três rodadas. [Nota da Pixel](docs/notas-fluxo/2026-12-07-pixel-o-chamado.md#dificuldades)
- **Validar o layout com poucos quadros reais.** Usar o primeiro recorte pronto para testar rosto, gesto na borda, legenda e o trecho mais carregado da tela. Permitir posição e estilo da legenda por tomada, com contorno e sombra configuráveis. A prévia deve mostrar colisões com rosto, pescoço, texto do site e áreas seguras, inclusive quando a posição solicitada for inviável naquele enquadramento. [Nota geral da Cygana](docs/notas-fluxo/2026-12-07-cygana-react-site-ia.md#como-foram-as-versões-do-layout) · [Revisão da Cygana v002](docs/notas-fluxo/2026-12-08-cygana-parte1-v2.md#dificuldades)

## 2. Fazer uma correção pequena custar pouco

- **Compartilhar o cache de áudio e palavras entre versões do mesmo material.** Reusar pelo conteúdo da fonte, intervalo e parâmetros de transcrição. Na revisão de voz, guardar o reconhecimento do áudio efetivamente verificado e refazer a comparação quando só a legenda mudar. Se o corte ou o áudio mudar, processar os trechos afetados. A v002 exigiu copiar 259 MB de cache para reaproveitar nove de dez tomadas. [Revisão da Cygana v002](docs/notas-fluxo/2026-12-08-cygana-parte1-v2.md#dificuldades)
- **Melhorar o `--range` existente.** Priorizar prévias curtas entre etapas de builds longos, mostrar posição na fila e exibir os tempos de espera e execução. Se a edição mudar, atualizar o `timing.js` a partir das palavras compatíveis em cache. Antes de rodar, mostrar quais tomadas, overlays e etapas serão refeitos. Na frente A, prévias curtas ficaram cerca de 33 min na fila. [Cygana, frente A](docs/notas-fluxo/2026-12-07-cygana-react-site-ia-frente-a.md#ferramentas)
- **Fazer a base e a composição final reaproveitarem blocos.** Começar por legenda, enquadramento e troca de placa com duração igual. Se o Claude mexer em uma tomada, o ClipForge recodifica os blocos afetados e monta o MP4 completo com os demais. Cortes que deslocam animações e transições também recalculam os blocos dependentes. Gravar placas, rolagens e saídas em arquivo temporário e disponibilizá-las só após validação. A frente B chegou a iniciar um build com uma placa ainda incompleta. [Cygana, frente B](docs/notas-fluxo/2026-12-07-cygana-react-site-ia-frente-b.md#ferramentas)

## 3. Incorporar à Skill o que hoje exige scripts por vídeo

- **React de site.** Levar para a Skill a captura móvel determinística, o recorte de pessoa e a composição em camadas. A captura gera o vídeo e um mapa de rolagem, elementos e cabeçalhos fixos. Selos e contornos usam esse mesmo mapa para acompanhar a página e evitar texto. Começar pelo mapa compartilhado, que elimina a cópia das chaves de rolagem para o `timeline.js`. Em seguida, incorporar recorte de foto e vídeo, fundo de capa, HEIC e sincronia entre câmera e tela por áudio. [Nota geral da Cygana](docs/notas-fluxo/2026-12-07-cygana-react-site-ia.md#o-que-melhoraria-no-clipforge) · [Cygana, frente B](docs/notas-fluxo/2026-12-07-cygana-react-site-ia-frente-b.md#o-que-melhoraria-no-clipforge)
- **Correções de qualidade.** Corrigir primeiro os quadros pulados ou repetidos da rampa e a leitura de rosto além do fim do arquivo. Depois, acrescentar rampa acelerada chegando a 1×, sugestões de corte por energia perto das palavras e avisos de revisão específicos para câmera e tela. Para trilhas, indicar baixa confiança quando a medição de BPM ou virada for ambígua e manter a decisão pela escuta. [Cygana, frente A](docs/notas-fluxo/2026-12-07-cygana-react-site-ia-frente-a.md#o-que-melhoraria-no-clipforge) · [Revisão da Cygana v002](docs/notas-fluxo/2026-12-08-cygana-parte1-v2.md#o-que-melhoraria-no-clipforge)

## Critérios de aceitação

| Cenário | Resultado esperado |
| --- | --- |
| Montar um esquete com contraplano | A montagem no papel mostra quem fala, quem aparece e o quadro de cada tomada antes do primeiro render completo. |
| Gerar um Curto a partir de material já transcrito | As tomadas compatíveis reutilizam áudio e palavras entre pastas de trabalho. O log mostra o que foi reutilizado e o que precisou ser processado. |
| Corrigir a legenda de uma única tomada | A prévia mostra a mudança no intervalo. A exportação reaproveita os blocos fora da alteração e preserva os cortes e a sincronia. |

Registrar etapas executadas, trechos reaproveitados, espera na fila e tempo de processamento. Para medir desempenho, comparar antes e depois na mesma máquina de trabalho, com o mesmo material e rodadas com cache frio e quente.

## Prioridade da primeira entrega

Entregar cache compartilhado, prévia por intervalo com fila visível e posição de legenda por tomada. Depois, avançar para a exportação por blocos e as ferramentas de react de site.

# Cor: o que falta

Só o que ainda não foi feito, e as regras que continuam valendo. O que está pronto está em `docs/index.html#cor` (e nas `#cor-*`); onde fica
cada uma das 45 funções, em `docs/index.html#cor-funcoes`; como usar, na Skill `clipforge-editorial-editing`; as perguntas ao usuário, em
`docs/pendencias.md`. Quando um item for feito, apague-o aqui e lá no mesmo commit. A numeração não é refeita, porque
`docs/pendencias.md` cita os itens pelo número.

A lista das 45 funções é do usuário (26/12/2026) e fica fora do Git. Pesquisa, fórmulas e medidas estão em `artifacts/cor-2026-12/`, só nesta
máquina.

## Decisões que continuam valendo

| Assunto | Escolha |
|---|---|
| Motor | Uma conta só, em C# (`ClipForge.Core/Color`), que gera uma tabela de cor. Edição, prévia e anúncio só aplicam a tabela |
| Organização | Lista de camadas em ordem, com máscara, força e mistura. Sem quadro de nós |
| HDR | A gravação HDR vira vídeo comum. O programa não entrega HDR |
| Log | O programa sugere e a pessoa confirma, nunca em silêncio |
| Anúncio vertical | A cor nova é opcional. Anúncio sem ela sai com os mesmos filtros de antes |
| Estilos | São opções com força de 0 a 100%. O programa não escolhe nenhum |

## Regras para quem mexer na cor

- **Nada antigo muda.** Documento sem o campo novo conserva os bytes, o texto do filtro e a assinatura do resultado, com um teste que prova.
- **Os números são a fonte.** A tabela é cache e pode ser apagada. Mudar uma fórmula cria outro `mathVersion`, e o antigo continua disponível.
- **Precisão até o fim.** A volta para 8 bits acontece depois da cor, sempre pelo filtro `scale`. O `zscale` muda o resultado conforme o número de
  threads.
- **Valor inválido é recusado**, com mensagem em português. Nunca é ajustado em silêncio.
- **Legenda, título e gráfico não recebem cor.**
- **O agente faz o que a tela faz.** Cada controle aparece em `capabilities`, e a API devolve quadros de antes e depois.

## Itens em aberto

### Sem depender do usuário

| # | Problema | Solução proposta | Arquivos |
|---|---|---|---|
| S1 | Igualar a cor só compara trechos da mesma gravação, porque o projeto tem um original só. Duas câmeras em dois arquivos ficam de fora. | Aceitar como referência a medida (`ShotMeasure`) de um trecho de outro projeto, já com a cor dele. | `SequenceColorMeasure.cs`, `SequenceColorProposal.cs`, `ColorAuto.tsx` |
| S2 | No anúncio, o `grade` vale para o vídeo inteiro. O `review.py` calcula os números da tomada que destoa, e não há onde pô-los. | `grade` opcional por tomada no `edit.json`, aplicado antes do geral. | `adcolor.py`, `build.py`, `VerticalAdEditContract.cs` |
| S3 | O anúncio recusa `halation`, `grain` e `mask`. | Quando um anúncio pedir. O halo e a máscara entram na placa; o grão, no quadro composto, antes das legendas. | `adcolor.py`, `build.py`, `backend/tools/ClipForge.Color` |
| S4 | O anúncio não avisa que uma fonte parece ser Log. | Levar `GradeSources.Detect` ao programa de cor e mostrar o aviso no build e na prancha. | `backend/tools/ClipForge.Color`, `adcolor.py` |
| S5 | `format=rgb24` em `matte.py` escurece a pessoa recortada em 1,16 nível. | Passar por 16 bits, como a placa. Muda a chave dos recortes guardados, que são refeitos. | `verticalad/scripts/recorte/matte.py` |
| S6 | Conversão HDR deixa um corte curto 24% mais lento; com cor animada, 61%. Cor animada em 4K custa de 20% a 23%. A meta era 20%. | Ler a tabela de 129 pontos uma vez por vídeo, e não por trecho. | `SequenceRenderPlan.cs`, `SequenceGrade.cs` |
| S7 | Doze trechos animados em 4K usam de 7,5 a 9 GB; com halo, 5,7 GB. | Abrir cada trecho só na sua hora, junto com o item 157 de `docs/pendencias.md`. | `SequenceRenderPlan.cs`, `SequenceReviewMemory.cs` |
| S8 | O automático não corrige contraste em excesso. Igualar perde força com gente andando e, sem as peles marcadas, pode piorar o rosto (0,9 para 2,9, quando a outra tomada tem outra curva de contraste). | Medir o excesso de contraste. Avisar quando a marca muda muito entre os quadros. Sugerir as peles pelo detector de rosto que já existe. | `AutoColor.cs`, `ColorMatch.cs`, `SequenceColorMeasure.cs` |
| S9 | Cores quase puras diferem da conta em até 20 a 23 níveis em `split-toning` e `teal-orange`; uma curva quase vertical, em até 9. | Só se aparecer em vídeo real: tabela de 129 pontos para esses casos. | `GradeStages.cs` |
| S10 | A prévia de HDR parte de uma imagem de 8 bits e erra até 7 níveis em 0,4% dos valores. Códigos acima de 940 são cortados na prévia e no vídeo. | Imagem de 16 bits para a tela. O corte pede outra leitura do original: só com uma gravação que o mostre. | `SequenceColorPreview.cs`, `sequenceColorStage.ts` |
| S11 | As curvas Luma vs. Saturation e Saturation vs. Saturation não têm um valor de referência feito fora do código, como as outras. | Um caso para cada uma, calculado à parte. | `Fixtures/color-grade.json`, `GradeMathTests.cs` |
| S12 | A exportação da Edição mostra 20% até acabar. | Ler o andamento do FFmpeg. | `SequenceReviewService.cs` |
| S13 | O tempo previsto do recorte da pessoa conta 30 quadros por segundo e sai pela metade numa gravação de 60. | Usar os quadros da gravação. | `SequenceReviewEstimate.cs` |
| S15 | Algumas recusas ainda usam ponto decimal e o nome do campo em inglês, como «croma 0.12» e `hueHue`. | Número com vírgula e o nome que a tela usa. | `ColorWarperLayer.cs`, `AdjustLayer.cs`, `Grading.cs`, `ColorTables.cs` |

### Dependem de uma resposta do usuário

| # | O que falta | O que fazer |
|---|---|---|
| S14 | A junção das tomadas com a abertura preta muda a cor nos anúncios de visual antigo: 1,6 nível em média e até 22. | Com o sim, usar `plate_join` também neles. Um anúncio aprovado, refeito, deixa de sair com os mesmos bytes. |

### A conferir

O que passou por inteiro sai daqui.

- Um anúncio inteiro com Log ou com cor animada; a capa com gravação HLG ou Log; o Blender com a cor nova.
- Pela tela: halo e grão numa gravação HDR ou Log, a exportação de PQ e Log contra a prévia, «Ver em movimento» com a cor da sequência e um
  leitor de tela de verdade.
- Cancelar a medida do automático com o FFmpeg rodando.
- O grão em movimento: só foi visto em quadros parados.
- A máscara de pele perto de cabelo e madeira, e seguir um rosto por mais de 900 quadros.
- As gravações reais que faltam: `docs/pendencias.md`, itens 212 a 215.

## O que fica de fora

- **Entregar em HDR.** Pede outra prévia, outro caminho para as legendas e uma tela HDR para aprovar.
- **Quadro de nós.** O documento pode virar grafo depois sem perder nada.
- **Cor em B-roll e em imagens inseridas.** O contrato delas é outro. Entra se o usuário pedir.
- **Modelos novos** (MediaPipe, SAM 2.1) e redes neurais para igualar cores.
- **LUTs de fabricante ou de pacote** dentro do programa. O D-Log M da DJI não tem fórmula pública e pede a LUT do usuário.
- **Detalhe local em Highlights e Shadows** (máscara guiada). Entra se a curva global não bastar em gravação real.

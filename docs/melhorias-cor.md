# Cor: o que falta

Só o que ainda não foi feito, e as regras que continuam valendo. O que está pronto está em `docs/index.html#cor` (e nas `#cor-*`); onde fica
cada uma das 45 funções, em `docs/index.html#cor-funcoes`; como usar, na Skill `clipforge-editorial-editing`. O problema de cada item, com o
que a pessoa percebe, e as perguntas ao usuário estão em `docs/pendencias.md`, «Correção de cor»: aqui fica só o caminho técnico. Quando um
item for feito, apague-o aqui e lá no mesmo commit. A numeração não é refeita, porque `docs/pendencias.md` cita os itens pelo número.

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

HDR e organização têm uma pergunta em aberto ao usuário (item 209 das pendências). Até a resposta, vale a tabela.

## Regras para quem mexer na cor

- **Nada antigo muda.** Documento sem o campo novo conserva os bytes, o texto do filtro e a assinatura do resultado, com um teste que prova.
- **Os números são a fonte.** A tabela é cache e pode ser apagada. Mudar uma fórmula cria outro `mathVersion`, e o antigo continua disponível.
- **Precisão até o fim.** A volta para 8 bits acontece depois da cor, sempre pelo filtro `scale`. O `zscale` muda o resultado conforme o número de
  threads.
- **Valor inválido é recusado**, com mensagem em português. Nunca é ajustado em silêncio.
- **Legenda, título e gráfico não recebem cor.**
- **O agente faz o que a tela faz.** Cada controle aparece em `capabilities`, e a API devolve quadros de antes e depois.

## Itens em aberto

A coluna do meio é o item de `docs/pendencias.md`. A última traz nomes de classe ou de arquivo, sem a pasta.

### Sem depender do usuário

| # | Pendência | Caminho técnico | Onde |
|---|---|---|---|
| S2 | 192 | `grade` opcional por tomada no `edit.json`, aplicado antes do geral. Os números já saem de `qc.match_takes`. | `adcolor.py`, `build.py`, `VerticalAdEditContract` |
| S3 | 193 | `halation` e `mask` entram na placa; `grain`, no quadro composto, antes das legendas. | `adcolor.py`, `build.py`, `ClipForge.Color` |
| S4 | 194 | Levar `GradeSources.Detect` ao programa de cor e mostrar o aviso no build e na prancha. | `ClipForge.Color`, `adcolor.py` |
| S5 | 195 | Trocar `format=rgb24` por uma passagem em 16 bits, como a placa. Muda a chave dos recortes guardados. | `matte.py` |
| S6 | 196 | Ler a tabela de 129 pontos uma vez por vídeo, e não por trecho. | `SequenceRenderPlan`, `SequenceGrade` |
| S7 | 197 | Abrir cada trecho só na sua hora, junto com o item 157. | `SequenceRenderPlan`, `SequenceReviewMemory` |
| S8 | 198 | Medir o excesso de contraste. Avisar quando a marca muda muito entre os quadros e quando um canal passa da referência em mais de 2%. Sugerir as peles pelo detector de rosto que já existe. | `AutoColor`, `ColorMatch`, `SequenceColorMeasure` |
| S9 | 199 | Tabela de 129 pontos para `split-toning`, `teal-orange` e curva quase vertical, só se aparecer em vídeo real. | `GradeStages` |
| S10 | 200 | Imagem de 16 bits para a tela. O corte acima do código 940 pede outra leitura do original: só com uma gravação que o mostre. | `SequenceColorPreview`, `sequenceColorStage.ts` |
| S12 | 202 | Ler o andamento do FFmpeg no caminho de uma rodada só. `ExportPiecesAsync` já informa o dele. | `SequenceReviewRenderer` |
| S15 | 219 | Recusa com código e dados em vez de frase; a tela escreve o texto, e `sequenceColorWords.ts` deixa de procurar por expressão regular. Número com vírgula nas mensagens que usam `FormattableString.Invariant`. | `Grading`, `ColorWarperLayer`, `SequenceFinishing.Range`, `ColorTables`, `sequenceColorWords.ts` |
| S16 | 216 | Hoje `GradeGamut.Push` só entra com fator acima de 1. Limitar o croma também quando `hueHue` muda o matiz com fator 1. A regra do `mathVersion` vale. | `AdjustLayer.Intensity` |
| S17 | 217 | Peso menor da parte `range` no escuro foi medido e recusado: enfraquece a pele escura. Tentar estabilizar o matiz perto do preto, com prova em pele escura. | `GradeMasks` |
| S18 | 218 | Trocar o 60 fixo pelos quadros por segundo da gravação. | `SequencePiecesDisk.RequirePerson` |
| S20 | 220 | O botão só interrompe a consulta. Pedir também o cancelamento da revisão `color-source`. | `ColorPreview` |
| S21 | 221 | Testar com o navegador em inglês. Se confirmar, um campo numérico só para a Edição, com `pointForComma`. | `ColorControl` e os campos `Sequence*` |
| S22 | 223 | Pedir os números só se o programa já estiver preparado. | `qc.py`, `adcolor.py` |
| S23 | 222 | Trava por arquivo entre processos, além do `SemaphoreSlim`. | `ColorRecords`, `ColorLuts`, `ColorStyles` |

### Dependem de uma resposta do usuário

| # | Pendência | Caminho técnico |
|---|---|---|
| S14 | 206 | Com o sim, usar `plate_join` também nos anúncios de visual antigo. Refeitos, deixam de sair com os mesmos bytes. |

### A conferir

A lista está nas pendências, itens 203 e 204, e as gravações reais que faltam, nos itens 212 a 215. O que passar por inteiro sai de lá.

## O que fica de fora

- **Entregar em HDR.** Pede outra prévia, outro caminho para as legendas e uma tela HDR para aprovar.
- **Quadro de nós.** O documento pode virar grafo depois sem perder nada.
- **Cor em B-roll e em imagens inseridas.** O contrato delas é outro. Entra se o usuário pedir.
- **Modelos novos** (MediaPipe, SAM 2.1) e redes neurais para igualar cores.
- **LUTs de fabricante ou de pacote** dentro do programa. O D-Log M da DJI não tem fórmula pública e pede a LUT do usuário.
- **Detalhe local em Highlights e Shadows** (máscara guiada). Entra se a curva global não bastar em gravação real.

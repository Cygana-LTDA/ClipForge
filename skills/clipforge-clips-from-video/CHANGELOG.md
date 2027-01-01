# Changelog

## 1.2.0 (2027-01-01)

- **O manual das rotas saiu (2027-01-01).** `references/cuts-api.md` deixou de existir. O que a rota não diz está em `references/simple-cuts.md`, «Without the helper», e para que serve cada uma se procura em [`rotas-da-api.md`](../rotas-da-api.md).
- **Mapa de planos e texto sobre rosto (2027-01-01).** `shot_map.py` diz onde a câmera corta, onde estão os rostos e propõe a janela de cada plano, com uma folha de imagens. A simulação avisa quando um título ou a legenda cobre um rosto. `aviso volume:` diz o que resolve em cada caso. `--replace-current` só anuncia a gravação que houve, também depois de voltar a uma versão antiga.
- **O clipe montado diz o que o programa já sabe (2027-01-01).** `aviso volume:` quando o MP4 sai fora do volume ou do pico pedidos; vários quadros desenhados numa passada; simular aceita a versão antiga e avisa; `--replace-current` grava por cima da atual só quando pedido; onde `x` e `y` apontam no título e na legenda. Repetir `--replace-current` com o mesmo documento não grava outra versão.
- **Fala e legenda do clipe montado (2027-01-01).** Nomes do vídeo antes de transcrever, ouvir de novo só um trecho, a janela que salta junto com o corte da câmera (`curve: hold`) e onde o bloco da legenda fecha (`endAtSentence`, `breakBefore`).

- **1.1.3 (2026-12-29).** O trecho de um clipe montado agora estica pela borda: a página do corte só aponta os caminhos.

- **1.1.2 (2026-12-29).** Nomes da tela nova da Edição para mover o recorte e seguir a pessoa.

- **1.1.1 (2026-12-29).** Baixar por link: `quality` é obrigatório para vídeo e qual usar em «sem mexer em nada»; o clipe montado sai em 1080p a 30 quadros por segundo; quando o pedido já escolheu, não perguntar. As páginas do corte e do clipe avisam que um trecho da sequência não cresce e dizem onde está o conserto.

- **1.1.0 (2026-12-29).** Entregar só o trecho, sem enfeite, com o que cada caminho perde; o que acontece com as legendas quando o começo do corte muda, e como consertar; legenda traduzida em cada tipo de clipe. Entram tocar o original, ver um lote de candidatos, refazer o render e o que apagar um projeto leva junto.

- **1.0.0 (2026-12-29, quatro Skills numa só).** O caminho do vídeo ao clipe vira uma Skill com capítulos. Novos: baixar por link (lote, metadados, trecho, saúde do YouTube, liberar a fonte), mudar um corte pronto e notas e resultados. O valor `clipforge-editorial-selection` do contrato não muda: ele identifica o procedimento de seleção nos pacotes, não a pasta.

## O que veio antes

O texto completo de cada uma está no Git, no commit `31ba3418`, inclusive a seleção 1.0.0, que ficava em `versions/`.

| Skill antiga, com a última versão | Capítulo | O que mudou nela, em resumo |
|---|---|---|
| `clipforge-end-to-end` 1.1.0 | `SKILL.md`, `references/pipeline-workflow.md` | O tipo de clipe é escolhido com o usuário (23/12). |
| `clipforge-editorial-selection` 1.4.1 | `references/selection.md`, régua, duas passadas e exemplos | 1.1: proveniência no pacote v2. 1.2: cobertura em blocos e consolidação global. 1.3: o critério vem do pedido ou do canal. 1.4: limites por pedido. 1.4.1: ritmo não é densidade. |
| `clipforge-candidate-importer` 1.0.0 | `references/import.md` | |
| `clipforge-clip-producer` 1.5.0 | `references/simple-cuts.md`, `cuts-api.md`, `caption-styles.md`, `composed-clip.md` | 1.1 e 1.2: a aparência é uma escolha. 1.3: o clipe montado. 1.4: comparar cores antes de salvar. 1.5: música, movimento e clipe deitado. |

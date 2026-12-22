# Melhorias da Produção

Plano de 19/12/2026 para a produção narrativa (fases A a C) e os anúncios verticais (D a I). Tudo o
que não dependia de material ou de decisão do usuário foi entregue em 21 e 22/12/2026. Este documento
guarda o que cada fase entregou, as decisões e medidas que explicam o código e o que falta. A
arquitetura está em `docs/index.html#producao-narrativa` e `#composicoes-verticais`; os comandos do
anúncio, na Skill `clipforge-vertical-ad`; as decisões do usuário, em `docs/pendencias.md`.

O que mexe no anúncio por causa da sala 3D (gravação real, sombra de contato, palavra solta) está em
`docs/melhorias-cenario-3d.md`, fases J, K e M.

## Situação das fases

| Fase | O que é | Entrega |
|---|---|---|
| A | Pexels, Pixabay e vidIQ | `47726a2`; falta o teste com chave |
| B | Tempo ativo e intervenções no editor | `6af0baf`, `ddd68b1`, `cb36dff`; falta a primeira medição real |
| C | Paridade em vídeo longo | `c65f556`; medido em 1 e 5 min |
| D | Determinismo do render | `6f5472f`, `3d0a905`, `6cabb2e` |
| E | Limites de fala e ditado | `a219618` |
| F | Rosto e olhar | `e12f78b`, `f7086fb`; o olhar espera a instalação do MediaPipe |
| G | Cenas da biblioteca | `11fd4ff` |
| H | Prévia | `6373278` |
| I | Bruto 4K60 sintético | `3fb1fe4` |
| Anúncios 5 | Teste como usuário | `db1d26a`, `695f172`, `fbb212f` |
| Anúncios 8 | Mudar caixa ou pontuação não pede Whisper | já resolvido no código; teste em `079ff34` |
| Anúncios 7 e 14 | Revisão da Shiva e quadros do IRISAC 003 | falta o material |

## Fases entregues: decisões, medidas e limites

### Produção narrativa

- **A.** O ClipForge não chama o vidIQ: as observações entram por arquivo, no `opportunity-import`. A
  chave dos bancos nunca vai para URL gravada nem para log. O teste vivo só roda com
  `CLIPFORGE_VISUAL_PROVIDERS_LIVE=1`; gasta duas requisições por provedor e não baixa mídia. As
  fixtures atuais são sintéticas.
- **B.** O tempo ativo soma os intervalos entre eventos menores que 60 s. Só eventos, nunca o
  conteúdo da tela. Conta como intervenção o que a pessoa muda depois de uma revisão feita por agente;
  revisão de origem desconhecida é contada à parte. Antes de migrar o banco, o app faz e verifica uma
  cópia; se a cópia falhar, não migra.
- **C.** A prévia monta a timeline inteira, com o mesmo plano do render, então o `loudnorm` de uma
  passada dá o mesmo som nas duas saídas. Em 5 min: pior SSIM 0,9846, PSNR 40,25 dB, corte sem
  diferença, início da fala a 3 ms e som idêntico.

### Anúncios verticais

- **D.** Dois builds dão o mesmo áudio, amostra por amostra. O modo do navegador fica no documento
  (`overlay.browser`): sem o campo vale sempre GPU, e um quadro de um modo nunca é copiado para o
  outro. Medido em 592 quadros: 435 s na GPU, com a máquina ocupada, e 67,5 s por software. A diferença
  é a suavização da borda das letras e o degradê do brilho, em cerca de 1% dos pixels.
- **E.** O limite de frase vai ao vale de energia mais próximo, até 0,6 s. O `takes.py` transcreve com
  0,5 s de contexto real. Conversa de bastidor perto do limiar ganha a marca `nearThreshold`. O
  alinhamento forçado e a separação de vozes por modelo ficaram de fora.
- **F.** O resumo da revisão diz qual detector achou o rosto. O `gaze` só vira `camera` ou `away`
  depois de calibrado com palavras marcadas pelo usuário; sem isso, grava só o ângulo. O MediaPipe
  processa a imagem na máquina, mas envia ao Google métricas de uso, e o aviso de privacidade não diz
  como desligar.
- **G.** `Scenes.airflow`, termômetro que desce (`track`) e `slot` contra a sobreposição nos cortes. O
  `slot` exige entrada e saída em `opts.marks`. Os quadros dos dois exemplos aprovados não mudaram.
- **H.** O fim das cenas sai do `rects.json`, então vale também para cartões feitos à mão.
- **I.** Gerar 20 s levou 118 s; `ingest.py` sem transcrição, 10,4 s; `base` de 6 s de vídeo, de 21 a
  24 s. Nenhum script precisou mudar.
- A etapa `words` avisa a legenda mais larga que a tela, com a quebra sugerida (`2e71bb8`). Só avisa.
- O FFmpeg não abre a fonte da legenda se o caminho passa de 259 caracteres. A pasta de trabalho da
  cena narrativa foi encurtada por isso (`cb19610`).

## Sobras da implementação de 21 e 22/12/2026

### Dependem do usuário

As perguntas estão em `docs/pendencias.md`.

| # | O que falta | O que fazer | Arquivos |
|---|---|---|---|
| S1 | Padrão do navegador nos vídeos novos. | Se ele aprovar o software, a autoria escreve `"browser": "software"` no `overlay` dos vídeos novos. A regra «sem o campo é GPU» não muda. Rodar antes um build completo, com áudio. | documentos novos, `scene3d/author/`, Skill do anúncio |
| S2 | Teste vivo de Pexels e Pixabay. | Com as chaves no ambiente, rodar o teste e revisar as respostas gravadas como fixtures novas. | `VisualAssetServiceTests.cs` |
| S3 | Primeira medição do editor. | Ler o painel «Tempo de edição» depois de um corte real. As sobras S6 e S7 dependem desse número. | nenhum |
| S4 | Olhar para a câmera. | Se ele autorizar o MediaPipe: `gaze.py --install --accept-metrics`, conferir a lista de pacotes (o `opencv-contrib-python` 5.1 é versão maior nova) e calibrar com 5 palavras olhando e 5 não. O instalador e o `gaze_worker.py` nunca rodaram com o pacote real. | `gaze.py`, `gaze_worker.py` |
| S5 | Material de 30/11: brutos, IRISAC 003 aprovado e pasta da Shiva. | Com ele: antes e depois da fase E (`speakers.py` com e sem `--no-refine`); `review.py --summary` da Shiva; quadros 481 a 486 do IRISAC 003; ingestão e cor do 4K60 real (`CLIPFORGE_VA_RAW4K60` só aceita o sintético). | nenhum |

### Sem depender do usuário

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S6 | O tempo depois do último evento da sessão não conta (até 60 s), e tocar o vídeo original também não. | Evento de fechamento e ligação do player, só se a medição mostrar que importa. | `frontend/src/editorActivity.ts` | S3 |
| S7 | Corte criado por intervalo avulso fica com origem desconhecida: a tela e um script fazem o mesmo pedido. | Gravar quem criou o corte, numa coluna nova. | API e banco | S3 |
| S8 | Um agente que opera o navegador da pessoa conta como pessoa, se `navigator.webdriver` não estiver ligado. | Limite aceito: o agente desliga «Registrar a minha atividade», como dizem as Skills de edição. | nenhum | nenhuma |
| S9 | A mixagem narrativa fica abaixo do alvo de −16 LUFS quando as vozes variam muito: −19,5 em 1 min e −17,8 em 5 min, numa fixture com 20 dB de variação. | Medir com uma narração real antes de decidir por duas passadas, que mudam o som das próximas peças. | `NarrativeRenderer.cs` | narração real |
| S10 | O motivo da espera só aparece no job de trilha. Render, transcrição, narração e animação mostram só «Na fila». | Usar `JobWaitReasons.Read` em `/api/jobs/{id}` e nas listas dessas telas. | `JobEndpoints.cs`, telas do frontend | nenhuma |
| S11 | Constantes escolhidas sem material real: janela de 0,6 s, contraste de 10 dB, `nearThreshold` de 3 dB e giros de olho de 30° e 25°. | Conferir com os brutos e ajustar. | `speakers.py`, `gaze.py` | S5 |
| S12 | Os exemplos do anúncio não rodam do começo ao fim: faltam os brutos. Testar a página também exigiu escrever um gerador. | Um anúncio sintético pequeno e completo nas fixtures da Skill (edit, bruto, vozes, faixas e licenças). | `skills/clipforge-vertical-ad/tests/fixtures/` | nenhuma |
| S13 | `examples/irisac-003/edit.json` cita um caminho genérico de outra máquina. | Trocar pelo bruto da S12, sem mudar os quadros. | `skills/clipforge-vertical-ad/examples/` | S12 |
| S14 | Um teste do conjunto narrativo falhou uma vez sem nome (1 em 31) e não voltou em 5 rodadas. | Nada a fazer agora. Se voltar, a mensagem traz o código de saída do processo. | `NarrativeRendererTests.cs` | reaparecer |
| S15 | Uma entrada errada no cache de palavras do anúncio nunca é regravada, e o build só diz «sem palavras em cache». | Dizer qual trecho não casou e o comando que refaz a entrada; refazer sozinho quando a chave não bate. | `skills/clipforge-vertical-ad/scripts/build.py`, `adlib.py` | nada |
| S16 | Um `output` relativo no `edit.json` cai na pasta de onde o comando roda, não ao lado do `edit.json`. | Resolver a partir da pasta do `edit.json`, com aviso quando o arquivo já existir no lugar antigo. | `skills/clipforge-vertical-ad/scripts/adlib.py` | nada |

### A conferir com trabalho real

- Paridade em 30, 60 e 120 min, uma duração por vez, com a máquina livre (cerca de 1 h 30):
  `CLIPFORGE_NARRATIVE_PARITY_MINUTES` e `CLIPFORGE_NARRATIVE_PARITY_OUT`, com
  `run_tests.py api -- --filter FullyQualifiedName~NarrativeParity`.
- Primeira abertura do app com o banco real: duas migrações na mesma vez. Conferir a cópia
  `...-before-20261222005213_AddEditorActivity-...db` em `data/database/backups/`.
- O painel «Tempo de edição» na timeline narrativa e na primeira edição de um corte promovido.
- Espera do 429 com resposta real dos provedores.
- `captions.joinShort` num vídeo real; aviso de sapato perdido numa gravação em que isso aconteça.

## O que fica de fora

- Publicação, analytics e otimização local seguem futuros. Fato para quando chegarem: a página de
  auditoria da YouTube Data API diz que o `videos.insert` de projetos não verificados deixou de ser
  forçado a privado (mudança datada de 02/11/2026; a referência do método ainda mostra a regra de
  2020). A regra do projeto não muda: upload privado ou não listado por padrão, com aprovação exata.
- Alinhamento forçado (wav2vec2) e separação de vozes por embedding: só se nível, tom e energia não
  bastarem. Pedem modelo novo.
- `chrome-headless-shell` com BeginFrame: o modo por software já repete os pixels.
- Lottie e outras bibliotecas de animação para as cenas do anúncio.
- Chamar vidIQ, Pexels ou Pixabay de dentro do render.

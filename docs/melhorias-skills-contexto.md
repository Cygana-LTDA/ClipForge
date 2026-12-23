# Skills e contexto dos agentes: o que falta

Só o que ainda não foi implementado. O padrão de autoria está em `skills/README.md`; a fila e as suítes, em
`docs/index.html#fila-recursos` e na reference `fila-da-maquina.md` da Skill `clipforge-vertical-ad`; as decisões do
usuário, em `docs/pendencias.md`. Quando um item for feito, apague-o aqui no mesmo commit; quando não sobrar nenhum, apague o
arquivo. A numeração não é refeita, porque `docs/pendencias.md` cita os itens pelo número: um número que falta já foi
feito ou descartado.

## Fase J: testes que dá para enxugar (espera o usuário)

Nenhum teste sai sem perder uma regra hoje. O que se ganharia e o que se perderia:

| Candidato | Ganho | O que se perde ou o que precisa antes |
|---|---|---|
| 8 testes de `skills/clipforge-animation-benchmarks/tests/voice/test_normalizers.py`, iguais aos de `worker/tests/test_narration_text.py` | menos de 1 s | Cada arquivo testa a sua cópia do normalizador: só saem se a cópia do benchmark for aposentada e ele importar a do `worker`. |
| `SequenceReviewTests.PerceptionLabelsScenes…(variable: False)` | 36 s | O caminho de taxa fixa, que é o comum; sobraria só o de taxa variável. |
| `SequenceReviewTests.CompositeAndExport…(variable: False)` | 21 s | O mesmo. |
| `SequenceReviewTests.FinishingShares…(False, "dip-white")` | 19 s | É o único que confere o pixel da transição para o branco. |
| `test_site_tools::test_scroll_refuses_to_replace_a_changed_video_without_overwrite` | 7 s | Não sai; dá para juntar ao `test_scroll_redoes_only_what_changed`, que já grava a mesma página. |

Sem remover: `ReframingSamplesTheFullThirtySecondWindow` (49 s) precisa dos 30 s; só o quadro poderia ser menor.

## Itens em aberto

### Escolhas que o programa ainda impõe

As Skills já tratam estilo como opção: o passo comum está em `canais/README.md` e a ficha de cada canal mora fora delas. O que é
da Lotus virou perfil opcional, até a Skill do `lotus-brain` funcionar (lista em `docs/skills-video-da-lotus.md` de lá). Pedido do
usuário (22/12/2026), literal: «As skills nesse repo só devem auxiliar o uso do sistema, nada além disso. E se alguma coisa, por
exemplo, for para criar algo, essa criação também não deve fixar um estilo, ela deve coordenar primeiro como esse estilo deve ser
construído primeiro».

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S24 | O programa ainda obriga escolhas de estilo, e a Skill só pode avisar: cor `lotus-dark` quando o `edit.json` não diz, tela final orgânica só de 1,5 a 2,5 s, legenda em posição, tamanho e grupo fixos, cores da pílula; avisos de ritmo, glitch e trilha com os números da Lotus; três climas no `musicgen.py`; «Tradução:», entradas fixas e pasta de entrega só dos cinco braços no carrossel; roteiro em quatro blocos na ordem fixa; publicação só em inglês, de 1 a 5 títulos; clipe de 15 a 75 s com 8 palavras e 0,35 de fala; `sectionKind` pela posição no `composer.py`. | Cada escolha vira campo opcional, com o padrão atual só para documento que já existe. Limite que protege (área segura, leitura) fica. | `verticalad/scripts/`, `verticalad/template/`, `motion_base.py`, `EnglishScriptValidation.cs`, `PublicationEditorial.cs`, `CandidateParserValidator.cs`, `composer.py` | nenhuma |

### Contexto e conferência

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S26 | As cores dos manuais 2027 não foram conferidas num vídeo montado. | Um build de conferência por marca (pílula, checks, toast e selo sobre o rosa com texto preto) e o `scenes-demo` sem âmbar. Os valores antigos no kit da Pixel do motor ficam: documentos antigos podem citá-los. | `skills/clipforge-vertical-ad/brands/`, exemplos | nenhuma |
| S27 | O `check_skills.py` só roda nos testes: um commit pode entrar com Skill fora do padrão. | Se o usuário quiser, um hook de pre-commit que só roda quando `skills/` ou `AGENTS.md` mudam. | `scripts/` | resposta do usuário |
| S29 | O resultado das conferências feitas à mão só existe em registros fora do Git, e a lista de pendências repete números entre seções. | Cada linha de «A conferir com trabalho real» ganha data e resultado quando alguém confere; número único por item novo nas pendências, sem refazer os antigos. | `docs/pendencias.md`, `docs/melhorias-*.md` | nenhuma |

### Fila e medição

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S1 | Um trabalho grande na cabeça da fila ainda segura os pequenos que caberiam ao lado do que está rodando. | Se voltar a incomodar, deixar passar quem cabe, com o mesmo limite de 3 passadas que já existe. | `scheduler/scheduler.py`, gêmeo em C# | reaparecer |
| S2 | Trabalho sem etapa reserva o pior caso da linha: `color_preview.py` declara 86% de CPU para poucos quadros. | Passar `stage="frames"` ou a etapa certa ao pedir a vez. | `verticalad/scripts/revisao/color_preview.py` e scripts de bancada | nenhuma |
| S4 | Um benchmark que pega a trava de medição de dentro de outra vez ainda pode travar. | Recusar com mensagem quando o processo já descende de uma vez que não é `--measure`. | `scheduler/measure_lock.py`, `lock.mjs` | nenhuma |
| S5 | Ninguém encerra um trabalho travado; o `--status` já mostra o atraso e «sem sinal de CPU», mas só a quem perguntar. Trabalho que usa só GPU também aparece assim. | Manter sem corte automático; avisar na hora em que passa da estimativa e olhar a GPU antes de dizer «sem sinal». | `scheduler/scheduler.py` | nenhuma |
| S7 | Pytest ou `dotnet test` chamados direto não passam pela fila. | Só a regra do `AGENTS.md`; um aviso no `conftest.py` é possível. | `conftest.py` das suítes | nenhuma |
| S9 | Medições de frentes diferentes disputam a mesma máquina livre. | Uma janela única para as medidas do Cenário 3D e da paridade, uma por vez. | nenhum | máquina livre |

### Rodador e testes

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S11 | `foundation-smoke.mjs` do `production-manager` exige a API no ar e não é suíte do rodador. A reference já diz que precisa da API, mas não que ele fica de fora do `--full`. | Uma frase na Skill, ou subir a API de teste. | `skills/clipforge-production-manager/` | nenhuma |
| S13 | `test_starvation_guard...` falhou uma vez com a máquina cheia e passou nas duas rodadas seguintes. | Trocar a espera por tempo por um evento, se voltar. | `scheduler/tests/test_render_queue.py` | reaparecer |
| S14 | `dotnet build` numa pasta de saída fora do repositório quebra os testes que sobem as pastas atrás do `ClipForge.slnx`. Com a API aberta, a pasta padrão fica presa. | Um helper único que aceita a raiz por variável de ambiente. | `backend/tests/` | nenhuma |

### Trabalho de vários agentes

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S15 | (Mesmo trabalho da MOT S31.) O `commit_paths.py` não testa a árvore que monta: um commit pode ficar sem um arquivo de que depende. | Opção que exporta o commit para uma pasta temporária e roda os testes pedidos. | `scripts/commit_paths.py` | nenhuma |
| S16 | Trecho escolhido por padrão pode levar uma linha vizinha de outra frente. | Avisar quando o bloco tem linhas que o padrão não cita e deixar escolher linhas: com as de dois agentes coladas, `--take` não separa e é preciso montar um patch à mão. | `scripts/commit_paths.py` | nenhuma |
| S17 | Não há `.gitattributes` na raiz: o fim de linha muda conforme a ferramenta e suja o diff. | Criar o arquivo sem renormalizar o repositório inteiro de uma vez. | `.gitattributes` | uma hora sem outras frentes |
| S18 | Várias frentes disputam o número da versão da mesma Skill. | Entradas sem número até integrar, e quem coordena numera. O `check_skills.py` já aceita; falta a regra escrita. | `skills/README.md`, `check_skills.py` | nenhuma |
| S19 | Cada agente escreve o seu capturador de página para mostrar uma prancha. | Um script único: página para PNG, com folha de contato, sem biblioteca nova. | `scripts/` | nenhuma |
| S20 | O servidor do Vite não encerra quando a tarefa é parada. | Abrir pelo rodador de processos com Job Object, ou encerrar pelo PID. | `scripts/` | nenhuma |
| S21 | Atritos que voltam entre frentes: pasta temporária comum, porta presa depois de parar um servidor, comando que espera entrada, pedido entre frentes que não chega. | Um bloco padrão no briefing de quem coordena: subpasta por frente, conferir a porta, `</dev/null`, pedido copiado à coordenação. | reference «Worktrees e ambiente» | nenhuma |
| S23 | O `commit_paths.py` leva, sem avisar, o trecho de outro agente quando o arquivo entra inteiro. | Listar os trechos do arquivo e pedir confirmação quando houver mais de um autor de trecho. | `scripts/commit_paths.py` | nenhuma |

### A conferir com trabalho real

- Memória dos renders narrativo, de revisão e de remix e do Whisper `medium`: medidos só com mídia e fala sintéticas.
  Repetir com um trabalho real da API (`scheduler.py --measure`), que pode subir a RAM declarada.
- Uma suíte pequena entrando ao lado de um render em curso: só a regra de admissão foi testada.
- O limite de 15 min do `--measure` numa medição real; o teto de RAM com Blender na árvore; Ctrl+C num
  console de verdade.
- Desligar a máquina com trava e fila ocupadas; dois benchmarks disputando a mesma trava morta.
- E2E do agendador (`CLIPFORGE_SCHEDULER_E2E=1`). A prévia só entre as etapas do build é aceita (22/12).
- Cycles por sala: para declarar a memória de cada uma em vez do teto, falta medir uma sala pequena, uma no
  limite do orçamento e um N7 longo.

## O que fica de fora

- Gerar as references a partir do `--help`, snapshot do `--help` e contador de tokens por tokenizador.
- Instalar o `lychee` ou outro verificador externo: é download e não entende a citação `«Título»`.
- Docker para o sistema ou para os testes.
- Sincronizar `~/.codex/skills` e registrar as Skills no Claude Code: decisões do usuário. Se ele
  registrar, o Claude Code aceita pasta de Skill por link simbólico e corta a `description` em 1.536
  caracteres, acima do teto de 400 do verificador.

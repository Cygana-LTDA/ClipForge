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

Sem remover: o primeiro build de `test_build_blocks.py` e `test_build_plan.py` se repete em cinco
testes (de 8 a 10 s cada) e é o candidato a fixture compartilhada, copiando a pasta de trabalho
pronta; o `SetupAsync` das `SequenceReviewTests` gera a mesma fonte sintética a cada teste.
`ReframingSamplesTheFullThirtySecondWindow` (49 s) precisa dos 30 s; só o quadro poderia ser menor.

## Itens em aberto

### Skills que forçam um estilo

Pedido do usuário (22/12/2026), literal: «eu acho que as skills do repo, elas meio que forçam certos estilos, quando elas
têm que ser um pouco mais flexíveis». Vale para todas.

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S24 | Escolhas de um vídeo aprovado viraram regra da Skill. | Separar cada regra em três: **trava** (aprovação, licença, segurança, contrato, tempo da transcrição, legibilidade), **da marca ou do canal** (vai para a ficha dele) e **ponto de partida** (estilo, ritmo, duração, layout, legenda, trilha), que o pedido e o contexto podem trocar. Toda Skill começa pelo contexto e diz o que é troca livre. Primeiro a tabela de regras de cada Skill para o usuário ver, depois a mudança. | `skills/*/`, `skills/README.md`, `scripts/check_skills.py` | o usuário dizer se o critério é esse |

Onde já se vê, numa leitura rápida (falta ler as outras inteiras):

- `clipforge-vertical-ad`: a descrição e o `style.md` partem do padrão aprovado num vídeo só, o IRISAC 003 (pílula, interface
  animada, trilha, tela final).
- `clipforge-animation-composer`: o gancho tem de ser um conflito de até 3 s, com um arco único.
- `clipforge-clip-producer` e `clipforge-end-to-end`: levam ao corte com fundo desfocado e enfeites. Aqui o limite é do
  programa (S21 de `docs/melhorias-producao.md`).
- `clipforge-editorial-editing`: traz regras de um piloto (a picape) no meio das regras gerais.
- `clipforge-motion-composer`: a fonte indicada é a das marcas da Lotus.
- `clipforge-story-animation`: duração, número de falas e de planos vêm dos cinco primeiros vídeos.

### Fila e medição

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S1 | Um trabalho grande na cabeça da fila ainda segura os pequenos que caberiam ao lado do que está rodando. | Se voltar a incomodar, deixar passar quem cabe, com o mesmo limite de 3 passadas que já existe. | `scheduler.py`, gêmeo em C# | reaparecer |
| S2 | Trabalho sem etapa reserva o pior caso da linha: `color_preview.py` declara 86% de CPU para poucos quadros. | Passar `stage="frames"` ou a etapa certa ao pedir a vez. | `color_preview.py` e scripts de bancada | nenhuma |
| S4 | Um benchmark que pega a trava de medição de dentro de outra vez ainda pode travar. | Recusar com mensagem quando o processo já descende de uma vez que não é `--measure`. | `measure_lock.py`, `lock.mjs` | nenhuma |
| S5 | Ninguém encerra um trabalho travado; o `--status` só diz «sem sinal de CPU». Trabalho que usa só GPU também aparece assim. | Manter sem corte automático; avisar na hora em que passa da estimativa e olhar a GPU antes de dizer «sem sinal». | `scheduler.py` | nenhuma |
| S7 | Pytest ou `dotnet test` chamados direto não passam pela fila. | Só a regra do `AGENTS.md`; um aviso no `conftest.py` é possível. | `conftest.py` das suítes | nenhuma |
| S8 | Rodadas iguais esperam juntas. | Reaproveitar o resultado que passou, com a mesma árvore (hash de `HEAD`, diff e arquivos novos), dizendo que reaproveitou; `--no-reuse` roda de novo. Cerca de 40 linhas. | `scripts/run_tests.py` | nenhuma |
| S9 | Medições de frentes diferentes disputam a mesma máquina livre. | Uma janela única para as medidas do Cenário 3D e da paridade, uma por vez. | nenhum | máquina livre |

### Rodador e testes

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S10 | `test:integration` do renderer, os quadros dourados e o E2E da animação não são suítes do rodador, então o `--full` não os roda. | Suítes próprias, só no `--full`, com a marca `render`. | `scripts/run_tests.py`, `AGENTS.md` | nenhuma |
| S11 | `foundation-smoke.mjs` do `production-manager` exige a API no ar e não é suíte do rodador. A reference já diz que precisa da API, mas não que ele fica de fora do `--full`. | Uma frase na Skill, ou subir a API de teste. | `skills/clipforge-production-manager/` | nenhuma |
| S13 | `test_starvation_guard...` falhou uma vez com a máquina cheia e passou nas duas rodadas seguintes. | Trocar a espera por tempo por um evento, se voltar. | `test_render_queue.py` | reaparecer |
| S14 | `dotnet build` numa pasta de saída fora do repositório quebra os testes que sobem as pastas atrás do `ClipForge.slnx`. Com a API aberta, a pasta padrão fica presa. | Um helper único que aceita a raiz por variável de ambiente. | `backend/tests/` | nenhuma |
| S22 | Os casos rápidos de `SequenceReviewTests` ficam fora do `--changed`, porque a marca `Category=Render` é na classe inteira. | Marcar só os testes lentos. | `backend/tests/` | nenhuma |

### Trabalho de vários agentes

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S15 | O `commit_paths.py` não testa a árvore que monta: um commit pode ficar sem um arquivo de que depende. | Opção que exporta o commit para uma pasta temporária e roda os testes pedidos. | `scripts/commit_paths.py` | nenhuma |
| S16 | Trecho escolhido por padrão pode levar uma linha vizinha de outra frente. | Avisar quando o bloco tem linhas que o padrão não cita e deixar escolher linhas: com as de dois agentes coladas, `--take` não separa e é preciso montar um patch à mão. | `scripts/commit_paths.py` | nenhuma |
| S17 | Não há `.gitattributes` na raiz: o fim de linha muda conforme a ferramenta e suja o diff. | Criar o arquivo sem renormalizar o repositório inteiro de uma vez. | `.gitattributes` | uma hora sem outras frentes |
| S18 | Várias frentes disputam o número da versão da mesma Skill. | Entradas sem número até integrar, e quem coordena numera. O `check_skills.py` precisa aceitar isso. | `skills/README.md`, `check_skills.py` | nenhuma |
| S19 | Cada agente escreve o seu capturador de página para mostrar uma prancha. | Um script único: página para PNG, com folha de contato, sem biblioteca nova. | `scripts/` | nenhuma |
| S20 | O servidor do Vite não encerra quando a tarefa é parada. | Abrir pelo rodador de processos com Job Object, ou encerrar pelo PID. | `scripts/` | nenhuma |
| S21 | Atritos que voltam entre frentes: pasta temporária comum, porta presa depois de parar um servidor, comando que espera entrada, pedido entre frentes que não chega. | Um bloco padrão no briefing de quem coordena: subpasta por frente, conferir a porta, `</dev/null`, pedido copiado à coordenação. | reference «Worktrees e ambiente» | nenhuma |
| S23 | O `commit_paths.py` leva, sem avisar, o trecho de outro agente quando o arquivo entra inteiro. | Listar os trechos do arquivo e pedir confirmação quando houver mais de um autor de trecho. | `scripts/commit_paths.py` | nenhuma |

### A conferir com trabalho real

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

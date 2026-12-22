# Melhorias das Skills e do contexto dos agentes

Plano de 19/12/2026 sobre o contexto dos agentes (fases A a F), as suítes de teste mais leves (G a J)
e as sobras do agendador (K). Foi entregue em 21 e 22/12/2026, com as suítes medidas; da fase J fica a
lista para o usuário decidir. Este documento guarda o que cada fase entregou, as decisões que explicam o
código e o que falta. O padrão de autoria está em `skills/README.md`; a fila, em
`docs/index.html#fila-recursos` e na reference `fila-da-maquina.md` da Skill `clipforge-vertical-ad`;
as decisões do usuário, em `docs/pendencias.md`.

## Situação das fases

| Fase | O que é | Entrega |
|---|---|---|
| A e B | `--help` completo e opções das references conferidas | `7036232`, `38ea5e3` |
| C | Citações de seção em comentários de código | `1e09449`, `3846129` |
| D | Orçamento de contexto como teste | `d008ef6` |
| E | Versão e CHANGELOG em sincronia | `ccad386` |
| F | Worktrees e ambiente; saída em UTF-8 | `798bdba`, `6a9dbe4` |
| G | Medir as suítes | `8ceb89e`, `3ecad4a`, `e658253` |
| H | Rodador de testes e vaga na fila da máquina | `8ff0363`, `ef1d05d` |
| I | Validação em dois níveis | `28766e0` |
| J | Enxugar os testes | em parte (`3ecad4a`); a lista espera o usuário |
| K | Sobras do agendador | `484d638`, `3846129`, `7447c02`, `6ad7894` |
| Extras da fila | Medição, trava órfã, filho de quem tem a vez | `f219bf6`, `fd83298`, `ebe3f04`, `e844b04`, `f208a99`, `bd9de63` |
| Extras dos agentes | Commit por caminho, suíte do frontend, conferência de caminhos | `c1643d9`, `3eec031`, `c3cd6a5`, `670f9c1` |

## Fases entregues: decisões e limites

- **A e B.** O teste lê o código dos scripts (AST), sem importá-los. Ficaram de fora gerar a reference
  a partir do parser e o snapshot do `--help`.
- **C.** O verificador confere arquivo e título citados em comentários. Os CHANGELOG, os planos
  `docs/melhorias-*.md` e `docs/pendencias.md` ficam isentos: são registro ou falam do futuro.
- **D.** Teto de 200 linhas no `AGENTS.md` e de 8.000 tokens por reference (caracteres ÷ 4), sem
  exceções. O contexto de um anúncio simples dá cerca de 18 mil tokens.
- **H.** O `run_tests.py` roda uma suíte por vez, com prioridade baixa e a árvore num Job Object com
  teto de RAM. Docker foi descartado: no Windows gasta RAM numa máquina virtual, não dá acesso
  confiável à GPU AMD e os testes conferem caminhos do Windows.
- Nenhuma linha da tabela entra com número inventado: sem RAM ou VRAM medida, o trabalho reserva a
  máquina inteira.
- **I.** O `--changed` usa o `git status` e aceita caminhos, porque a worktree é compartilhada, e diz
  quantos testes pulou. A marca `render` é para arquivo que chama FFmpeg, navegador ou Blender e leva
  mais de 10 s sozinho, medido. A meta de 2 minutos da validação rápida não vale quando o `vertical-ad`
  entra: sem render, ele sozinho leva 4 min.
- **K.** O `--measure` prende a trava e espera a fila ficar quieta por até 15 min; depois solta por 90 s.
  Trava de dono morto é removida; a de dono vivo, nunca.
- **Filho de quem tem a vez.** Quem descende de um script com a vez em curso roda dentro dela,
  conferido por PID e hora de início. A regra não vale para trabalhos da API: se um render da API
  passar a pedir vez própria pelos scripts, ela precisa definir `CLIPFORGE_SCHEDULER_HELD`.

## Fase G: suítes medidas

`python scripts/measure_suites.py` mede cada suíte com `scheduler.py --measure` e escreve
`artifacts/test-runs/fase-g/medicoes.md`; rodar de novo só quando o peso de uma suíte mudar.

- A linha `test-suite` tem um `stages` por suíte e uma vaga de CPU. A maioria usa menos de 1,6 GiB e
  25% de CPU; o `vertical-ad`, 2,3 GiB. Uma execução focada declara a suíte inteira, várias suítes
  declaram os maiores picos e uma de ponta a ponta, a máquina inteira.
- `DEFAULT_RAM_MIB` passou de 10.240 para 6.144 MiB; ponta a ponta continua em 10.240.
- O `test_build_blocks.py` comprometia 9,6 GB por calcular o PSNR em `float64` sobre os vídeos
  inteiros; quadro a quadro, a suíte do anúncio caiu de 9.603 para 2.798 MiB, sem mudar o que confere.
- Os testes de página que somavam 256 s usam menos quadros: 158 s para 51 s e 98 s para 30 s.

## Fase J: o que ainda dá para enxugar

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

## Fase K, passo 2: medições feitas

Com a máquina quieta, em 22/12/2026. Os números estão na `source` de cada linha do
`job-resources.json`:

- **Prévia do Cenário 3D** (animatic N2 e rascunho N6 completos): de 1,0 a 1,6 GiB de RAM e de 0,4 a
  2,2 GiB de VRAM, abaixo do que o `scene3d.render` declara por sala; a CPU da linha passou de 10
  para 41%.
- **Cycles por sala** (N4, três salas médias): de 1,0 a 1,5 GiB de RAM e de 2,9 a 3,4 GiB de VRAM.
  Continua declarando o teto: uma declaração por sala pede medir também uma sala pequena, uma no
  limite do orçamento e um N7 longo.
- **Recorte v2**: 2.714 MiB de RAM, 151 MiB de VRAM.

## Sobras da implementação de 21 e 22/12/2026

### Fila e medição

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S1 | A suíte reservava a máquina inteira e, quando a cabeça da fila não cabia, segurava todos os de trás. Com a linha medida ela pede uma vaga; um trabalho grande na cabeça da fila ainda segura os pequenos. | Se voltar a incomodar, deixar passar quem cabe, com o mesmo limite de 3 passadas que já existe. | `scheduler.py`, gêmeo em C# | reaparecer |
| S2 | Trabalho sem etapa reserva o pior caso da linha: `color_preview.py` declara 86% de CPU para poucos quadros. | Passar `stage="frames"` ou a etapa certa ao pedir a vez. | `color_preview.py` e scripts de bancada | nenhuma |
| S4 | Um benchmark que pega a trava de medição de dentro de outra vez ainda pode travar. | Recusar com mensagem quando o processo já descende de uma vez que não é `--measure`. | `measure_lock.py`, `lock.mjs` | nenhuma |
| S5 | Ninguém encerra um trabalho travado; o `--status` só diz «sem sinal de CPU». Trabalho que usa só GPU também aparece assim. | Manter sem corte automático; avisar na hora em que passa da estimativa e olhar a GPU antes de dizer «sem sinal». | `scheduler.py` | nenhuma |
| S6 | Um checkout antigo sem o `whisper_lock.py` novo usa a fila da própria pasta. | Some quando o ramo chegar ao `main` e as worktrees velhas forem atualizadas. | nenhum | integração |
| S7 | Pytest ou `dotnet test` chamados direto não passam pela fila. | Só a regra do `AGENTS.md`; um aviso no `conftest.py` é possível. | `conftest.py` das suítes | nenhuma |
| S8 | Rodadas iguais esperam juntas. | Reaproveitar o resultado que passou, com a mesma árvore (hash de `HEAD`, diff e arquivos novos), dizendo que reaproveitou; `--no-reuse` roda de novo. Cerca de 40 linhas. | `scripts/run_tests.py` | depois da S1: o ganho é menor |
| S9 | Medições de frentes diferentes disputam a mesma máquina livre. | Uma janela única para as medidas do Cenário 3D e da paridade, uma por vez. | nenhum | máquina livre |

### Rodador e testes

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S10 | `test:integration` do renderer, os quadros dourados e o E2E da animação não são suítes do rodador, então o `--full` não os roda. | Suítes próprias, só no `--full`, com a marca `render`. | `scripts/run_tests.py`, `AGENTS.md` | nenhuma |
| S11 | `foundation-smoke.mjs` do `production-manager` exige a API no ar e não é suíte. | Deixar fora do rodador e dizer isso na Skill, ou subir a API de teste. | `skills/clipforge-production-manager/` | nenhuma |
| S13 | `test_starvation_guard...` falhou uma vez com a máquina cheia e passou nas duas rodadas seguintes. | Trocar a espera por tempo por um evento, se voltar. | `test_render_queue.py` | reaparecer |
| S14 | `dotnet build` numa pasta de saída fora do repositório quebra os testes que sobem as pastas atrás do `ClipForge.slnx`. Com a API aberta, a pasta padrão fica presa. | Um helper único que aceita a raiz por variável de ambiente. | `backend/tests/` | nenhuma |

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

### A conferir com trabalho real

- Quadros dourados com a trava comum (`npm run test:golden` em `animation`), o E2E do lint e a
  integração do renderer.
- Um `--full` inteiro numa rodada só.
- O limite de 15 min do `--measure` numa medição real; o teto de RAM com Blender na árvore; Ctrl+C num
  console de verdade.
- Desligar a máquina com trava e fila ocupadas; dois benchmarks disputando a mesma trava morta.
- E2E do agendador (`CLIPFORGE_SCHEDULER_E2E=1`), junto dos aceites 2 e 8 de `docs/pendencias.md`.

## O que fica de fora

- Gerar as references a partir do `--help`, snapshot do `--help` e contador de tokens por tokenizador.
- Instalar o `lychee` ou outro verificador externo: é download e não entende a citação `«Título»`.
- Docker para o sistema ou para os testes.
- Sincronizar `~/.codex/skills` e registrar as Skills no Claude Code: decisões do usuário. Se ele
  registrar, o Claude Code aceita pasta de Skill por link simbólico e corta a `description` em 1.536
  caracteres, acima do teto de 400 do verificador.

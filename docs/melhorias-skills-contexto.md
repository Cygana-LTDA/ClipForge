# Melhorias das Skills e do contexto dos agentes

Plano de 19/12/2026 sobre o contexto dos agentes (fases A a F), as suítes de teste mais leves (G a J)
e as sobras do agendador (K). Quase tudo foi entregue em 21 e 22/12/2026; falta medir as suítes e o
que depende dessa medição. Este documento guarda o que cada fase entregou, as decisões que explicam o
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
| G | Medir as suítes | preparada em `8ceb89e`; falta rodar |
| H | Rodador de testes e vaga na fila da máquina | `8ff0363`, `ef1d05d` |
| I | Validação em dois níveis | `28766e0` |
| J | Enxugar os testes | não feita; depende da G |
| K | Sobras do agendador | `484d638`, `3846129`, `7447c02`; falta o passo 2 |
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
- `test-suite` e `matte` entraram na tabela sem inventar números. Sem medição, `test-suite` reserva a
  máquina inteira.
- **I.** O `--changed` usa o `git status` e aceita caminhos, porque a worktree é compartilhada, e diz
  quantos testes pulou. A marca `render` é para arquivo que chama FFmpeg, navegador ou Blender e leva
  mais de 10 s sozinho, medido. A meta de 2 minutos da validação rápida não foi medida.
- **K.** O `--measure` prende a trava e espera a fila ficar quieta por até 15 min; depois solta por 90 s.
  Trava de dono morto é removida; a de dono vivo, nunca.
- **Filho de quem tem a vez.** Quem descende de um script com a vez em curso roda dentro dela,
  conferido por PID e hora de início. A regra não vale para trabalhos da API: se um render da API
  passar a pedir vez própria pelos scripts, ela precisa definir `CLIPFORGE_SCHEDULER_HELD`.

## Fase G: medir as suítes (falta rodar)

Pede a máquina quieta. Um comando só, que retoma o que já mediu:

```powershell
python scripts/measure_suites.py          # --plano mostra sem rodar
```

A tabela sai em `artifacts/test-runs/fase-g/medicoes.md`. Com ela:

1. preencher `ramMiB`, `vramMiB` e `cpuPercent` da linha `test-suite` no `job-resources.json` e tirar
   `test-suite` das exceções dos testes da tabela;
2. rever `DEFAULT_RAM_MIB` no `run_tests.py` (hoje 10.240 MiB, folgado);
3. marcar com `render` (pytest) ou `Category=Render` (xUnit, que ainda não tem nenhum) os testes
   acima de 10 s que renderizam;
4. fazer a lista da fase J.

## Fase J: enxugar o que sobra

Com a tabela da G, atacar só os testes que somam a maior parte do tempo, nesta ordem: trocar render
repetido por fixture de sessão; reduzir a entrada onde a asserção não depende dela; juntar casos que
passam pelo mesmo caminho; remover um teste só quando outro cobre a mesma regra, com o par citado no
commit. Nenhuma asserção é afrouxada, e a lista de remoções vai para o usuário antes do commit.

Já se sabe:

- A sequência de 45 testes narrativos levou 7,5 min, e os de plano e de build incremental do anúncio
  passam de 1 min por arquivo. São os candidatos a fixture compartilhada.
- Oito testes de `skills/clipforge-animation-benchmarks/tests/voice/test_normalizers.py` são iguais aos
  de `worker/tests/test_narration_text.py`, mas cada arquivo testa a sua cópia do normalizador. Só
  podem sair se a cópia do benchmark for aposentada e ele importar a do `worker`.

## Fase K, passo 2: medições que faltam

Medir a sessão inteira da prévia (`blender-preview` declara 10% de CPU, e a sessão deu de 23 a 41%) e o
Cycles por sala, que ainda declara o teto. Usar `scheduler.py --measure -- <comando>` com a máquina livre.

## Sobras da implementação de 21 e 22/12/2026

### Fila e medição

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S1 | Testes focados de 40 s esperaram de 30 a 45 min: a suíte reserva a máquina inteira e, quando a cabeça da fila não cabe, segura todos os de trás. | Preencher a linha `test-suite`; depois, deixar passar quem cabe, com o mesmo limite de 3 passadas que já existe. | `job-resources.json`, `scheduler.py`, gêmeo em C# | fase G |
| S2 | Trabalho sem etapa reserva o pior caso da linha: `color_preview.py` declara 86% de CPU para poucos quadros. | Passar `stage="frames"` ou a etapa certa ao pedir a vez. | `color_preview.py` e scripts de bancada | nenhuma |
| S3 | A linha `matte` tem os números do recorte v1. | `scheduler.py --measure` sobre o `matte.py` com um bruto sintético. | `job-resources.json` | máquina livre |
| S4 | Um benchmark que pega a trava de medição de dentro de outra vez ainda pode travar. | Recusar com mensagem quando o processo já descende de uma vez que não é `--measure`. | `measure_lock.py`, `lock.mjs` | nenhuma |
| S5 | Ninguém encerra um trabalho travado; o `--status` só diz «sem sinal de CPU». Trabalho que usa só GPU também aparece assim. | Manter sem corte automático; avisar na hora em que passa da estimativa e olhar a GPU antes de dizer «sem sinal». | `scheduler.py` | nenhuma |
| S6 | Um checkout antigo sem o `whisper_lock.py` novo usa a fila da própria pasta. | Some quando o ramo chegar ao `main` e as worktrees velhas forem atualizadas. | nenhum | integração |
| S7 | Pytest ou `dotnet test` chamados direto não passam pela fila. | Só a regra do `AGENTS.md`; um aviso no `conftest.py` é possível. | `conftest.py` das suítes | nenhuma |
| S8 | Rodadas iguais esperam juntas. | Reaproveitar o resultado que passou, com a mesma árvore (hash de `HEAD`, diff e arquivos novos), dizendo que reaproveitou; `--no-reuse` roda de novo. Cerca de 40 linhas. | `scripts/run_tests.py` | depois da S1: o ganho é menor |
| S9 | Medições de frentes diferentes disputam a mesma máquina livre. | Uma janela única: G, K2, S3 e as medidas do Cenário 3D e da paridade, uma por vez. | nenhum | máquina livre |

### Rodador e testes

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S10 | `test:integration` do renderer, os quadros dourados e o E2E da animação não são suítes do rodador, então o `--full` não os roda. | Suítes próprias, só no `--full`, com a marca `render`. | `scripts/run_tests.py`, `AGENTS.md` | nenhuma |
| S11 | `foundation-smoke.mjs` do `production-manager` exige a API no ar e não é suíte. | Deixar fora do rodador e dizer isso na Skill, ou subir a API de teste. | `skills/clipforge-production-manager/` | nenhuma |
| S12 | `HELP_DEBT` ainda aceita um argumento sem `help=` no `scheduler.py`, e ele já tem todos. | Esvaziar a lista. | `scripts/tests/test_script_help.py` | nenhuma |
| S13 | `test_starvation_guard...` falhou uma vez com a máquina cheia e passou nas duas rodadas seguintes. | Trocar a espera por tempo por um evento, se voltar. | `test_render_queue.py` | reaparecer |
| S14 | `dotnet build` numa pasta de saída fora do repositório quebra os testes que sobem as pastas atrás do `ClipForge.slnx`. Com a API aberta, a pasta padrão fica presa. | Um helper único que aceita a raiz por variável de ambiente. | `backend/tests/` | nenhuma |

### Trabalho de vários agentes

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S15 | O `commit_paths.py` não testa a árvore que monta: um commit pode ficar sem um arquivo de que depende. | Opção que exporta o commit para uma pasta temporária e roda os testes pedidos. | `scripts/commit_paths.py` | nenhuma |
| S16 | Trecho escolhido por padrão pode levar uma linha vizinha de outra frente. | Avisar quando o bloco tem linhas que o padrão não cita. | `scripts/commit_paths.py` | nenhuma |
| S17 | Não há `.gitattributes` na raiz: o fim de linha muda conforme a ferramenta e suja o diff. | Criar o arquivo sem renormalizar o repositório inteiro de uma vez. | `.gitattributes` | uma hora sem outras frentes |
| S18 | Várias frentes disputam o número da versão da mesma Skill. | Entradas sem número até integrar, e quem coordena numera. O `check_skills.py` precisa aceitar isso. | `skills/README.md`, `check_skills.py` | nenhuma |
| S19 | Cada agente escreve o seu capturador de página para mostrar uma prancha. | Um script único: página para PNG, com folha de contato, sem biblioteca nova. | `scripts/` | nenhuma |
| S20 | O servidor do Vite não encerra quando a tarefa é parada. | Abrir pelo rodador de processos com Job Object, ou encerrar pelo PID. | `scripts/` | nenhuma |
| S21 | Atritos que voltam entre frentes: pasta temporária comum, porta presa depois de parar um servidor, comando que espera entrada, pedido entre frentes que não chega. | Um bloco padrão no briefing de quem coordena: subpasta por frente, conferir a porta, `</dev/null`, pedido copiado à coordenação. | reference «Worktrees e ambiente» | nenhuma |

### A conferir com trabalho real

- Quadros dourados com a trava comum (`npm run test:golden` em `animation`), o E2E do lint e a
  integração do renderer.
- `--full` e `--changed` sobre as suítes grandes; frontend e `animation` inteiros pelo rodador.
- `--measure` com `dotnet` e `node`; o limite de 15 min numa medição real; o teto de RAM com Chrome e
  Blender na árvore; Ctrl+C num console de verdade.
- Desligar a máquina com trava e fila ocupadas; dois benchmarks disputando a mesma trava morta.
- E2E do agendador (`CLIPFORGE_SCHEDULER_E2E=1`), junto dos aceites 2 e 8 de `docs/pendencias.md`.

## O que fica de fora

- Gerar as references a partir do `--help`, snapshot do `--help` e contador de tokens por tokenizador.
- Instalar o `lychee` ou outro verificador externo: é download e não entende a citação `«Título»`.
- Docker para o sistema ou para os testes.
- Sincronizar `~/.codex/skills` e registrar as Skills no Claude Code: decisões do usuário. Se ele
  registrar, o Claude Code aceita pasta de Skill por link simbólico e corta a `description` em 1.536
  caracteres, acima do teto de 400 do verificador.

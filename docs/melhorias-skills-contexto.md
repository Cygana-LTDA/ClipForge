# Melhorias das Skills e do contexto dos agentes

Plano a partir da pesquisa de 19/12/2026 sobre a seção «Skills e contexto dos agentes» do
`docs/pendencias.md` e sobre os atritos repetidos nos relatórios de «Dificuldades usando o
sistema» (piloto N6, catálogo de balcões, aceites da F1.5, teste do RVM, prova de oclusão e os
catálogos de assets). As fases G a J, das suítes de teste, e a K entraram em 21/12/2026 a pedido do
usuário. O padrão de autoria está em `skills/README.md`; o verificador, em
`scripts/check_skills.py` (testes em `scripts/tests`). O que é do módulo Cenário 3D está em
`docs/melhorias-cenario-3d.md` e não se repete aqui.
As decisões do usuário (cópias em `~/.codex/skills` e registro das Skills no Claude Code) já
estão em `docs/pendencias.md`.

## O que a pesquisa concluiu

A reestruturação já cortou o peso (o `AGENTS.md` tem 190 linhas e ~2,7 mil tokens; o `SKILL.md`
do anúncio, ~2,5 mil). O que falta é **fazer o verificador pegar a próxima deriva**, porque
hoje ele só olha Markdown. Três lacunas medidas:

| Lacuna | Exemplo no código de hoje |
|---|---|
| Comentários de código citam seção que não existe mais. O verificador não lê código. | `site.cjs:14` cita «Site em tela cheia» (nenhum título assim; é «React de site»). `footage.py:4` cita «Camadas» e `adlib.py:786` / `build.py:725` citam «Fonte scene3d», hoje em `edit-json-fontes.md`. `adlib.py:712` aponta o `edit-json.md` para a regra do site, que também mudou. |
| A references descrevem opções de linha de comando à mão. | `build.py` tem 13 `add_argument` e, pela pendência, 8 com `help=`; as references citam ~100 `--opções` sem conferência. |
| As regras 3, 9 e 10 do `skills/README.md` (um nível de profundidade, versão e CHANGELOG, teto de reference) valem só por disciplina. | Só o teto do `SKILL.md`, da `description`, o sumário, os links, as âncoras e o roteamento são testados. |

Fora do verificador, os relatórios repetem atritos de **ambiente**, que uma reference
compartilhada resolve (fase F).

## Fases

### Fase A: `--help` completo e teste que o exige

**Problema.** As references repetem opções que já estão (ou deviam estar) no script; quando uma
opção muda, a reference fica velha sem ninguém notar. Regra 8 do `skills/README.md`.

**Soluções.**

| Opção | Trade-off | Complexidade |
|---|---|---|
| 1. Completar o `help=` à mão nos 4 scripts e trocar as listas das references por «rode `<script> --help`». | Simples e é o que a regra 8 pede. Nada impede o próximo argumento sem `help=`. | baixa |
| 2. Opção 1 + teste que lê o código dos scripts (AST) e falha em `add_argument` sem `help=`. | Não exige refatorar: o `build.py` monta o parser dentro do `main`. Não pega `help` montado dinamicamente. | baixa |
| 3. Opção 2 + gerar um bloco de opções dentro da reference a partir do parser (padrão de `argparse-help-markdown` com `cog`). | A reference nunca fica velha, mas pede `build_parser()` em cada script e um passo de geração; as references viram arquivo gerado. | média a alta |
| 4. Teste de snapshot do `--help` (comparar com arquivo guardado, como a suíte do `rich-argparse`). | Pega mudança de texto, mas obriga atualizar o snapshot a cada ajuste; ruído sem ganho aqui. | média |

**Escolhida: 2.** O custo de ler o `--help` sob demanda já é baixo e a regra 8 manda apontar para
ele; o teste tira a única brecha. A geração (3) só compensa se alguma reference precisar mostrar
a tabela de opções, o que a regra 8 desaconselha.

**Arquivos.** `skills/clipforge-vertical-ad/scripts/{build,preview,review,ingest}.py`;
`references/build-e-previas.md`, `revisao.md`, `montagem.md`, `material.md`, `fila-da-maquina.md`;
novo `scripts/tests/test_script_help.py`; `SKILL.md` e `CHANGELOG.md` (patch). Os positionais
(`edit`) ganham `help=` também. Os outros 18 scripts do `scripts/` ficam numa lista de
exceções do teste, retirados um a um.

**Contrato.** Não. **Dependências.** Nenhuma. **Esforço.** ~0,5 dia.

### Fase B: as `--opções` citadas nas references existem no script

**Problema.** Remover ou renomear uma opção não avisa a reference que a cita.

**Soluções.**
1. Teste que extrai de cada reference os trechos `` `script.py … --opção` `` (bloco de código e
   inline) e confere contra os `add_argument` do script citado. Barato, com falso positivo
   controlável (opção de outro programa, como `ffmpeg --…`, só conta junto de um `scripts/*.py`
   na mesma linha ou bloco).
2. Rodar `--help` de verdade em cada script. Pega mais, mas importa o script (Torch, onnx),
   lento e frágil.
3. Nada, confiando na fase A (a reference deixa de listar opções).

**Escolhida: 1**, em cima do mesmo leitor de AST da fase A; mantém as references que ainda
citam uma opção em contexto (regra 8: «opção que já mudou uma entrega»).

**Arquivos.** O mesmo teste da fase A (uma função a mais). **Contrato.** Não.
**Dependências.** A. **Esforço.** ~0,5 dia.

### Fase C: citações de seção em comentários de código

**Problema.** Os comentários do código citam `references/x.md «Seção»`, e o verificador só vê
links Markdown e `docs/index.html#âncora`. O Linux resolve o mesmo problema com um script que
procura referências a arquivos de documentação no código e acusa as quebradas
(`scripts/documentation-file-ref-check`; não consegui abrir a página, ver o relatório).

**Soluções.**
1. Estender o `check_skills.py`: em arquivos rastreados de código, achar
   `(references/|skills/…/)<arquivo>.md` e, se vier `«Título»` logo depois, conferir arquivo e
   título (comparando com os cabeçalhos e o `slug`). Falha com a lista.
2. Trocar a convenção por link com âncora (`edit-json-fontes.md#fonte-scene3d-sourcesidkind-scene3d`):
   a âncora é conferida pelo mesmo código dos links. Ilegível em comentário e frágil ao renomear.
3. Usar o `lychee` (offline, com fragmentos). Confere links, mas não entende `«Título»` e é um
   binário a instalar: fora das regras de download.
4. Manter a pendência «atualizar na próxima mudança». É o que falhou: já há 5 comentários velhos.

**Escolhida: 1**, mais a correção agora dos 5 comentários (`site.cjs`, `adlib.py` ×2, `build.py`,
`footage.py`). Também confere o caminho `skills/<skill>/(references|scripts)/…` citado em
qualquer arquivo rastreado: hoje o único que quebra é uma frase em `animation/scripts/new-template.ts`
(ponto final colado no nome), o que mostra que a regra precisa tolerar pontuação. As menções
históricas em `CHANGELOG.md` (`docs/motor-animacao.md`) ficam de fora por regra: o CHANGELOG é
registro.

**Arquivos.** `scripts/check_skills.py`, `scripts/tests/test_check_skills.py`, os 5 comentários
e `skills/README.md` (regra 6 passa a dizer que vale para código). **Contrato.** Não.
**Dependências.** Nenhuma (os comentários são a «próxima mudança» das pendências).
**Esforço.** ~0,5 dia. Mexe nos arquivos do anúncio (`build.py`, `adlib.py`, `site.cjs`) só em
comentário: combinar com quem estiver neles.

### Fase D: orçamento de contexto como teste

**Problema.** O corte de tokens (−52% no `AGENTS.md`, −84% no `SKILL.md` do anúncio) pode
voltar sem aviso: só o teto do `SKILL.md` é testado, e quatro references passam de 22 mil
caracteres (`benchmarks.md` do scene3d, 31 mil; `edit-json-fontes.md`, 29 mil;
`render-results.md`, 27 mil; `edit-json.md`, 23 mil).

**Soluções.**
1. Teto no `check_skills.py` para o `AGENTS.md` (hoje 190 linhas; meta de 200 linhas da
   documentação do Claude Code) e para o `SKILL.md`, mais teto de reference (~8 mil tokens) com
   `EXCEPTIONS` por motivo. Barato e na mesma estrutura.
2. Orçamento por cenário («anúncio simples ≤ 30 mil tokens lidos»), somando SKILL.md e as
   references obrigatórias. Mede o que importa, mas pede uma tabela de cenários mantida à mão.
3. Contar com tokenizador real. Não há tokenizador do Claude no ambiente; caracteres ÷ 4 já
   é o piso usado na análise.

**Escolhida: 1**, e o cenário simples de 2 só como número no relatório de quem mexer (sem teste).
O Codex corta o conjunto das instruções em 32 KiB (`project_doc_max_bytes`); o `AGENTS.md` está em
~10,8 KB, então o teto de linhas basta. As quatro references grandes entram em `EXCEPTIONS` com o
motivo ou são divididas (a divisão do `edit-json-fontes.md` por fonte é candidata natural).

**Arquivos.** `scripts/check_skills.py`, testes, `skills/README.md` (regra 3 ganha o número).
**Contrato.** Não. **Dependências.** C (mesmo arquivo; um agente por vez). **Esforço.** ~0,5 dia.

### Fase E: versão e CHANGELOG em sincronia

**Problema.** A regra 10 (`metadata.version` e uma entrada no `CHANGELOG.md`) não é testada.
**Solução.** Teste: a versão do `SKILL.md` é a da primeira entrada do `CHANGELOG.md` da Skill.
Alternativa (exigir que o diff mude os dois) pede o Git no teste e atrapalha `git stash`/rebase:
descartada. Não consegui medir quantas Skills divergem hoje (o ambiente do agente não tinha o
`python3` no Git Bash); a primeira execução do teste dirá, e as divergências se corrigem na hora.
**Arquivos.** `check_skills.py`, testes. **Contrato.** Não. **Dependências.** D.
**Esforço.** ~0,25 dia.

### Fase F: «armadilhas de ambiente» numa reference compartilhada

**Problema.** Quatro atritos voltam em relatórios diferentes:

| Atrito | Onde apareceu |
|---|---|
| Worktree sem `node_modules`: o `build.py` recusa (sem `npm install` em runtime) e cada agente inventa uma junção com o checkout principal. | aceites F1.5; piloto N6 |
| Saída com acento quebrado no Git Bash e em pipe (cp1252): `--status` do agendador, log do render. | aceites F1.5; prova de oclusão |
| «Fila vazia» mas a máquina ocupada: suítes de teste de outros agentes fora do agendador contaminam medições. | rvm-teste; aceites F1.5; piloto N6 |
| Número desatualizado na Skill («~0,5 s por quadro» contra 0,20 s medido). | rvm-teste |

**Soluções.**
- *node_modules:* resolvido em 19/12 (o build usa o da checkout principal pelo `NODE_PATH`, com o
  `package-lock.json` idêntico); falta só a fonte `site` (fase K). As opções eram: (1) só documentar a junção; (2) o `build.py` procurar o `node_modules` do
  checkout principal (`git rev-parse --git-common-dir`) e dizer o comando exato quando faltar;
  (3) variável `CLIPFORGE_NODE_MODULES`.
- *UTF-8:* (1) cada agente roda com `PYTHONUTF8=1`; (2) os CLIs de `scheduler.py`,
  `scene3d.render` e `scene3d.boards` reconfiguram `stdout`/`stderr` para UTF-8, como o
  `composer.py` e o `import_candidates.py` já fazem. **Escolhida: 2** (o agente não precisa
  lembrar), com a linha `PYTHONUTF8=1` na reference para os demais.
- *Máquina ocupada:* regra na reference («suíte longa de teste fora do agendador contamina medição:
  confira `--status` antes e anote a carga») e a mudança de código do `--status` (listar os maiores
  consumidores quando a CPU estiver alta e a fila vazia) fica no plano do agendador, não aqui.
- *Números datados:* convenção «medido em <data>, <máquina>» na Skill; sem teste (não dá para
  distinguir número de prosa).

**Arquivos.** `references/fila-da-maquina.md` (nova seção «Worktrees e ambiente»), mensagem de
erro do `build.py`, `scheduler.py` e o ponto de entrada de `scene3d.render`/`boards`, Skill
`clipforge-vertical-ad` (versão, CHANGELOG), teste do UTF-8 (rodar com `PYTHONIOENCODING=cp1252`
e conferir os bytes). **Contrato.** Não. **Dependências.** Nenhuma (o `scheduler.py` é o arquivo
que o agente do agendador edita: combinar). **Esforço.** ~0,75 dia.

## Suítes de teste mais leves (fases G a J)

**Problema.** Em 19/12 o usuário parou um agente porque a validação completa deixou o
computador inutilizável, e isso se repete. O que se vê no código (sem tempo medido ainda):

| Causa provável | Evidência |
|---|---|
| Todo agente roda tudo | A seção «Validation» do `AGENTS.md` pede as suítes completas ao fim de qualquer mudança em contrato, persistência, mídia ou produção. |
| O .NET roda sem limite de paralelismo | Não há `xunit.runner.json` nem `[Collection]`: o xUnit roda as classes em paralelo, até o número de núcleos, e o `dotnet test` da solução roda os dois projetos juntos. |
| A suíte do anúncio é grande e usa processo real | 742 funções de teste, 1.147 casos (57 pulados); 53 dos 78 arquivos chamam `subprocess`. |
| As suítes ficam fora da fila da máquina | Disputam CPU e RAM com renders, com outras suítes e com o usuário. |
| Sobra pouca RAM | 10 a 11 GB de 15,1 GB já em uso por outros programas, medido em 19/12 pelos aceites do agendador. |

### Fase G: medir antes de cortar

**Solução.** Rodar cada suíte uma vez, sozinha, em prioridade baixa, com a máquina livre, e
guardar o tempo por teste e o pico de RAM e de processos da árvore: `--durations=0` e
`--junitxml` no pytest, `--logger trx` no `dotnet test`, o relatório do `node --test`. O
resultado é uma tabela por suíte com os 20 testes mais lentos, quanto do total eles somam e
quais iniciam FFmpeg, Chrome, Node ou Python. Nenhum teste muda nesta fase.

**Arquivos.** Nenhum do repositório; os números vão para o relatório nas notas.
**Contrato.** Não. **Dependências.** Um horário em que o usuário não esteja no computador.
**Esforço.** ~0,5 dia, quase todo de espera.

### Fase H: um rodador que respeita o computador

**Soluções.**

| Opção | Trade-off | Complexidade |
|---|---|---|
| 1. Só `xunit.runner.json` com `maxParallelThreads` baixo e `-m:1` na solução. | Resolve o pico do .NET; não toca nas suítes Python nem na prioridade. | baixa |
| 2. Opção 1 + `scripts/run_tests.py`: uma suíte por vez, prioridade abaixo do normal e a árvore de processos num Job Object do Windows com teto de RAM. | Vale para todas as suítes e para qualquer agente. O teto derruba o teste que passar dele, então sai da medição da G, com folga. | média |
| 3. Opção 2 + um tipo `test-suite` na fila da máquina. | Suíte e render deixam de disputar a máquina. Mexe na tabela de recursos e no gêmeo em C#. | média |
| 4. Docker. | No Windows roda numa máquina virtual (WSL2), que gasta RAM numa máquina em que ela já falta; Blender e narração dependem da GPU AMD, sem caminho confiável dentro do contêiner; os testes conferem caminhos e processos do Windows. O teto de memória que ele daria sai do Job Object. | alta |

**Escolhida: 2, depois 3.** O valor inicial é 2 threads no xUnit; a G confirma ou corrige. O
rodador cancela a árvore inteira no Ctrl+C, para não deixar processo órfão.

**Arquivos.** `scripts/run_tests.py` e o teste dele em `scripts/tests`; `xunit.runner.json` nos
dois projetos de `backend/tests`; no passo 3, `job-resources.json`, `scheduler.py`, o gêmeo em C#
e a fixture. **Contrato.** Não no passo 2. No 3, um tipo novo em `clipforge.job-resources`: seguir
a regra de contratos do `AGENTS.md`. **Dependências.** G para os tetos; o passo 3 parte do
`job-resources` v2 (declaração por etapa). **Esforço.** ~1 dia, mais ~0,5 do passo 3.

### Fase I: validação em dois níveis

**Solução.**
- **Rápida**, o padrão de todo agente: só as suítes da área mexida, sem os testes que
  renderizam. Uma tabela «pasta mexida → suíte» no rodador (`run_tests.py --changed`) escolhe
  pelo `git diff`. Meta inicial: até 2 minutos.
- **Completa** (`run_tests.py --full`): uma vez, no fim de uma fase ou antes de integrar, por quem
  coordena, e não por cada agente; de preferência com o computador livre.
- Os testes que iniciam render, navegador ou FFmpeg de verdade ganham marca (`render` no pytest,
  `[Trait]` no xUnit), pela lista da G. A rápida **diz quantos pulou e de que tipo**, para ninguém
  ler «passou» como validação completa.
- Mudança em contrato roda sempre os testes de contrato dos dois lados (Python e C#), mesmo na
  rápida.

**Arquivos.** `AGENTS.md` (seção «Validation»), `scripts/run_tests.py`, marcas nos testes,
`references/fila-da-maquina.md`. **Contrato.** Não. **Dependências.** G e H. **Esforço.** ~1 dia.

### Fase J: enxugar o que sobra

**Solução.** Com a tabela da G, atacar só os testes que somam a maior parte do tempo, nesta ordem:
1. trocar render repetido por fixture de sessão (um render, várias asserções);
2. reduzir a entrada (menos quadros, resolução menor) onde a asserção não depende disso;
3. juntar casos parametrizados que passam pelo mesmo caminho;
4. remover um teste só quando outro cobre a mesma regra, com o par citado no commit.

Nenhuma asserção é afrouxada (regra do `AGENTS.md`). A lista de remoções vai para o usuário antes
do commit. Aceite: a G repetida mostra o ganho por suíte.

**Arquivos.** Os testes que a G apontar. **Contrato.** Não. **Dependências.** G; roda junto com a I
se não tocar os mesmos testes. **Esforço.** 1 a 2 dias, conforme a G.

### Fase K: sobras do agendador

**Problema.** A correção das declarações (`job-resources` v2, relatório
`agendador-declaracoes-relatorio.md` nas notas) deixou pontas que não dependem do usuário.

**Solução.**
1. `scheduler.py --measure` segura a trava de medição e espera a fila quieta; hoje quem mede
   precisa de um envoltório.
2. Com isso, medir a sessão inteira da prévia: o `cpuPercent` do `blender-preview` (10%) é só o
   render, e a sessão deu 23 a 41% da máquina. Medir o Cycles por sala, que ainda declara o teto.
3. As duas chamadas do `site.cjs` no `build.py` passam pelo `adlib.renderer_ready`, para a fonte
   `site` funcionar numa worktree sem `node_modules`.
4. Os testes entre Python e C# acham o `.venv` da checkout principal; hoje são pulados em toda
   worktree, que é onde os agentes trabalham.
5. Uma sala de fixture perto do limite do orçamento, com assets reais do catálogo.

**Arquivos.** `scheduler.py`, `job-resources.json`, `scene3d/validate/registry.py`, `build.py`,
`MachineSchedulerPythonInteropTests.cs`, fixtures do `scene3d`. **Contrato.** Não: só valores
da tabela. **Dependências.** O passo 2 pede o computador livre, como a G. **Esforço.** ~1 dia.

## Ordem e paralelismo

```
Trilha 1:  A ──► B
Trilha 2:  C ──► D ──► E     (os três mexem no check_skills.py: um agente por vez)
Trilha 3:  F
Trilha 4:  G ──► H ──► I ──► J     (testes; a primeira a fazer)
Trilha 5:  K                     (não junto de F ou H: mesmo scheduler.py)
```

| Fase | Depende de | Arquivos principais | Roda junto com |
|---|---|---|---|
| A | — | `scripts/{build,preview,review,ingest}.py`, references do anúncio, teste novo | C, F (se F não tocar no `build.py` ao mesmo tempo) |
| B | A | teste novo da A | C |
| C | — | `check_skills.py`, 5 comentários | A, F |
| D | C | `check_skills.py` | A, B, F |
| E | D | `check_skills.py` | A, B, F |
| F | — | `fila-da-maquina.md`, `scheduler.py`, entradas do `scene3d` | A, B, C, D, E |
| G | computador livre | nenhum (só medição) | nada: outra carga estraga a medição |
| H | G | `run_tests.py`, `xunit.runner.json`, tabela do agendador | A a E |
| I | H | `AGENTS.md`, marcas nos testes, `fila-da-maquina.md` | A, B, C, E |
| J | G | testes apontados pela G | A a F |
| K | computador livre no passo 2 | `scheduler.py`, `job-resources.json`, `build.py` | B, D, E, I |

A, C e F tocam o `build.py`/`scheduler.py`; combinar com quem estiver no anúncio e no agendador.
Cada fase sobe a versão da Skill tocada, escreve o CHANGELOG e roda `pytest scripts/tests`.

## O que fica de fora

- Gerar as references a partir do `--help` (fase A, opção 3) e snapshot do `--help`.
- Instalar o `lychee` ou outro verificador externo (download e não entende a convenção).
- Contador de tokens por tokenizador real.
- Docker para o sistema ou para os testes (motivos na fase H).
- Mudar o que o `scene3d.library inspect`, o pilot ou o recorte fazem: estão em
  `docs/melhorias-cenario-3d.md`.
- Sincronizar `~/.codex/skills` e registrar as Skills no Claude Code: decisões do usuário em
  `docs/pendencias.md`. Se ele registrar, o Claude Code aceita pasta de Skill por link simbólico e
  corta a `description` em 1.536 caracteres, bem acima do teto de 400 do verificador.

## Decisões do usuário antes de começar

1. **Testes (G):** em que horário a medição pode ocupar o computador.
2. **Testes (J):** aprovar a lista de testes a remover, quando ela existir.

Nenhuma bloqueia as fases A a F. Falta também dizer se quer o `check_skills.py` rodando também antes do
commit (hoje roda só no `pytest scripts/tests`; o repositório não tem hook nem CI).

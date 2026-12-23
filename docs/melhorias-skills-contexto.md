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
construído primeiro». O programa também aceita a escolha, por campo opcional; sem ele, vale o de antes. Skill criativa nova ou
alterada passa pela prova: dois pedidos bem diferentes, a agentes sem contexto, têm de dar resultados diferentes.

### Contexto e conferência

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S26 | As cores dos manuais 2027 não foram conferidas num vídeo montado. | Um build de conferência por marca (pílula, checks, toast e selo sobre o rosa com texto preto) e o `scenes-demo` sem âmbar. Os valores antigos no kit da Pixel do motor ficam: documentos antigos podem citá-los. | `skills/clipforge-vertical-ad/brands/`, exemplos | nenhuma |
| S27 | O `check_skills.py` só roda nos testes: um commit pode entrar com Skill fora do padrão. | Se o usuário quiser, um hook de pre-commit que só roda quando `skills/` ou `AGENTS.md` mudam. | `scripts/` | resposta do usuário |
| S29 | O resultado das conferências feitas à mão só existe em registros fora do Git, e a lista de pendências repete números entre seções. | Cada linha de «A conferir com trabalho real» ganha data e resultado quando alguém confere; número único por item novo nas pendências, sem refazer os antigos. | `docs/pendencias.md`, `docs/melhorias-*.md` | nenhuma |

### Fila e medição

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S7 | Pytest ou `dotnet test` chamados direto não passam pela fila. | Só a regra do `AGENTS.md`; um aviso no `conftest.py` é possível. | `conftest.py` das suítes | nenhuma |
| S9 | Medições de frentes diferentes disputam a mesma máquina livre. | Uma janela única para as medidas do Cenário 3D e da paridade, uma por vez. | nenhum | máquina livre |

### Rodador e testes

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S13 | `test_starvation_guard...` falhou uma vez com a máquina cheia e passou nas duas rodadas seguintes. | Trocar a espera por tempo por um evento, se voltar. | `scheduler/tests/test_render_queue.py` | reaparecer |

### Trabalho de vários agentes

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S17 | Não há `.gitattributes` na raiz: o fim de linha muda conforme a ferramenta e suja o diff. | Criar o arquivo sem renormalizar o repositório inteiro de uma vez. | `.gitattributes` | uma hora sem outras frentes |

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

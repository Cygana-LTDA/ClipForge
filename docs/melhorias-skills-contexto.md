# Skills e contexto dos agentes: o que falta

Só o que ainda não foi implementado. O padrão de autoria está em `skills/README.md`; a fila e as suítes, em
`docs/index.html#fila-recursos` e na reference `fila-da-maquina.md` da Skill `clipforge-vertical-ad`; as decisões do
usuário, em `docs/pendencias.md`. Quando um item for feito, apague-o aqui no mesmo commit; quando não sobrar nenhum, apague o
arquivo. A numeração não é refeita, porque `docs/pendencias.md` cita os itens pelo número: um número que falta já foi
feito ou descartado.

## Itens em aberto

### Escolhas que o programa ainda impõe

As Skills já tratam estilo como opção: o passo comum está em `canais/README.md` e a ficha de cada canal mora fora delas. O que é
da Lotus virou perfil opcional, até a Skill do `lotus-brain` funcionar (lista em `docs/skills-video-da-lotus.md` de lá). Pedido do
usuário (22/12/2026), literal: «As skills nesse repo só devem auxiliar o uso do sistema, nada além disso. E se alguma coisa, por
exemplo, for para criar algo, essa criação também não deve fixar um estilo, ela deve coordenar primeiro como esse estilo deve ser
construído primeiro». O programa também aceita a escolha, por campo opcional; sem ele, vale o de antes. Skill criativa nova ou
alterada passa pela prova: dois pedidos bem diferentes, a agentes sem contexto, têm de dar resultados diferentes.

### A conferir com trabalho real

Entre parênteses, a data e o resultado do que já se conferiu; linha sem data nunca foi conferida. O que passou por inteiro sai.

- Memória dos renders narrativo, de revisão e de remix e do Whisper `medium`, com um trabalho real da API (18/12: medidos com mídia e
  fala sintéticas). Desde 25/12 cada trabalho se mede sozinho: basta usar e olhar o `job-memory.json` do agendador e os avisos no log.
- O limite de 15 min do `--measure` numa medição real; o teto de RAM com Blender na árvore; Ctrl+C do `run_tests.py` num
  console de verdade (22/12: passou no `whisper_lock.py` e no `build.py`).
- Desligar a máquina com trava e fila ocupadas (22/12: passou com processos falsos); dois benchmarks disputando a mesma trava
  morta.
- E2E do agendador (`CLIPFORGE_SCHEDULER_E2E=1`). A prévia só entre as etapas do build é aceita (22/12).
- Cycles por sala: para declarar a memória de cada uma em vez do teto, falta medir uma sala pequena, uma no limite do
  orçamento e um N7 longo (22/12: medidas três salas médias).

## O que fica de fora

- Gerar as references a partir do `--help`, snapshot do `--help` e contador de tokens por tokenizador.
- Instalar o `lychee` ou outro verificador externo: é download e não entende a citação `«Título»`.
- Docker para o sistema ou para os testes.
- Sincronizar `~/.codex/skills` e registrar as Skills no Claude Code: decisões do usuário. Se ele
  registrar, o Claude Code aceita pasta de Skill por link simbólico e corta a `description` em 1.536
  caracteres, acima do teto de 400 do verificador.

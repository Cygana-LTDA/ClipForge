# Agendador da máquina

A fila que os scripts, a API, o Cenário 3D, a narração e as suítes de teste dividem no mesmo computador.
As regras estão em `docs/index.html#agendador-regras`; o uso no dia a dia, em
[`fila-da-maquina.md`](../skills/clipforge-vertical-ad/references/fila-da-maquina.md).

| Arquivo | O que faz |
|---|---|
| `scheduler.py` | Vagas de CPU e GPU, admissão pelo uso medido, `--status`, `--check-profile`, `--check-history`, `--measure`, `--measure-turn`. |
| `measure_window.py` | `--measure`: espera a fila esvaziar, sem segurá-la, e reparte a janela entre as medições. |
| `jobqueue.py` | Tickets, ordem da fila e travas do sistema operacional. |
| `machine_usage.py` | Uso de CPU, RAM e VRAM, e a memória de cada processo. |
| `job_memory.py` | O que os últimos trabalhos de cada tipo usaram de memória, e a reserva do próximo (contrato `clipforge.job-memory`). |
| `measure_turn.py` | `--measure-turn`: mede um comando dentro da vez dele, com vizinhos. |
| `render_lock.py` | Fachada de render: `render_turn` e `BuildTurns` (trabalho longo em pedaços). |
| `whisper_lock.py` | Fila do Whisper em volta de um comando; `--audios` e `--media-seconds` dizem o tamanho do lote. |
| `measure_lock.py` | Trava de medição pesada dos benchmarks. |
| `job-resources.json` | O que cada tipo de trabalho declara (contrato `clipforge.job-resources`). |

Os arquivos são módulos soltos: quem importa põe esta pasta no `sys.path`. Ela não tem `__init__.py` de propósito,
porque um pacote `scheduler` ficaria na frente do `scheduler.py`. Nenhum deles importa outro módulo do repositório; a exceção é
o `measure_turn.py`, que usa a árvore de processos do rodador de testes (`scripts/testrunner/`), só na hora de medir.

As pastas de estado ficam fora do repositório (`%LOCALAPPDATA%\ClipForge\scheduler`, `%USERPROFILE%\.cache\clipforge`) e
não dependem de onde este código está: um clone com o código no lugar antigo entra na mesma fila.

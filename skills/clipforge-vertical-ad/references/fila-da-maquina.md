# Lote e fila da máquina

Reference compartilhada: a fila do Whisper (`scheduler/whisper_lock.py`) e o agendador da
máquina (`scheduler/scheduler.py`, fachada `scheduler/render_lock.py`) valem para os scripts do
anúncio, a API, o Blender do Cenário 3D e o motor de animação. O desenho e as regras do
agendador estão em `docs/index.html#fila-recursos` e `docs/index.html#agendador-regras`; aqui
fica o uso pelos scripts.

Conteúdo:

- [Lote: vídeos em paralelo, uma transcrição por vez](#lote-vídeos-em-paralelo-uma-transcrição-por-vez)
  - quem embrulhar no `whisper_lock.py`, cache compartilhado;
  - vagas da máquina, classe do trabalho, trabalhos curtos à frente, lugar do build longo, no máximo 3 vezes;
  - fila visível (log no PowerShell 5.1), `--status`, pasta da fila, processo que morre.
- [Worktrees e ambiente](#worktrees-e-ambiente): Python, Node, testes, acentos, máquina ocupada
  com a fila vazia e números datados.

## Lote: vídeos em paralelo, uma transcrição por vez

Este é o método padrão para vários vídeos, aprovado pelo usuário no lote "Originais" de 01/12/2026: cinco vídeos ficaram prontos em cerca de 1h35.

- **Um agente por vídeo, todos ao mesmo tempo.** Todos seguem um `BRIEF.md` único, em `artifacts/vertical-ad/_lote-<nome>/`, com o mapa bruto → aba do roteiro → pasta de entrega. O prompt de cada agente aponta para esse BRIEF e exige esta Skill, com seus scripts e `Scenes.*`, e não um pipeline próprio.
- **Uma transcrição Whisper por vez na máquina.** Todo comando que carrega o Whisper passa por `scheduler/whisper_lock.py`, uma fila em ordem de chegada. Depois da vez do Whisper, o comando ainda pede uma vaga de CPU ao agendador da máquina (`scheduler/scheduler.py`). A ordem é sempre essa, Whisper primeiro e máquina depois, para as duas filas nunca se esperarem:
  ```powershell
  & .venv\Scripts\python.exe scheduler/whisper_lock.py -- .venv\Scripts\python.exe verticalad/scripts/material/speakers.py "<bruto>" --work artifacts/vertical-ad/<slug> ...
  ```
  - **Quem embrulhar:**

    | Comando | Entra na fila do Whisper sozinho? | Como rodar |
    | --- | --- | --- |
    | `ingest.py` | Sim | Direto, sem o wrapper |
    | `speakers.py`, `takes.py` | Não | Dentro do `whisper_lock.py` |
    | `review.py` | Não | Dentro do `whisper_lock.py`; com `--no-transcribe`, direto |
    | `build.py` com `words` nas etapas (ou sem `--stages`) | Não | `--stages words` dentro do `whisper_lock.py`; `--stages overlay,base,audio,frames,compose` direto |
    | `build.py --stages words --no-whisper`, `build.py --plan`, `preview.py`, `music.py`, `paperedit.py`, `bounds.py` | Não usa o Whisper | Direto (só palavras em cache; sem elas, o build falha com os trechos que faltam e o comando da fila) |

    Embrulhar o `ingest.py` também funciona: o wrapper passa a vaga ao comando filho (`CLIPFORGE_WHISPER_LOCK_HELD`), e o log diz `vez do comando pai`. Na IRISAC de 09/12, uma cópia sem isso ficou 20 min na posição 2 esperando a vaga do próprio wrapper. Se ainda acontecer (cópia antiga do script, ou um processo que segura a vaga sem o wrapper), o log de quem espera e o `whisper_lock.py --status` dizem `impasse: a posição 2 é filha da posição 1`: pare a árvore inteira e rode de novo sem o wrapper.
  - **Diga quanto vai ouvir.** `whisper_lock.py --audios <n> --media-seconds <s> -- ...` declara o tamanho do lote
    (basta um dos dois): sem isso, um lote longo entra na fila da máquina com o tempo de uma transcrição comum e passa na
    frente de quem é mais curto. No `build.py` e no `review.py`, `--audios` é o número de tomadas a transcrever (o `--plan`
    lista); no `speakers.py`, `--media-seconds` é a duração do bruto. O `ingest.py` declara sozinho.
  - **Cache compartilhado.** Palavras, áudio das tomadas e placas ficam em `%USERPROFILE%\.cache\clipforge\vertical-ad\`, comum a todas as pastas `--work` e worktrees da máquina (a pasta antiga da checkout, `artifacts/vertical-ad/_cache/`, só é lida) e chaveado pelo **conteúdo** do bruto (SHA-256, calculado uma vez por versão do arquivo), pelo intervalo e pelos parâmetros. Vídeos do mesmo material (Parte 1 e Curto, ganchos, uma cópia ou um bruto renomeado) não transcrevem de novo o que já passou pelo Whisper; um bruto alterado não reaproveita nada. Não copie `cache/` entre pastas. O fim da etapa `words` e das placas mostra o que foi reaproveitado e o que foi processado, com o motivo (`palavras reaproveitadas: R1, R2 (cache compartilhado) · transcritas: R3 (início novo)`), e grava o mesmo em `<work>/.build-cache/reuse.json`. Os caches antigos `<work>/cache/` continuam valendo e são promovidos ao compartilhado no primeiro uso. O `review.py` guarda ali o reconhecimento de cada tomada, pelo áudio verificado no `voice.wav`: corrigir só a legenda refaz a comparação sem Whisper, e um corte ou áudio novo retranscreve só as tomadas cujo áudio mudou (e a vizinha que ouve o corte na margem de 0,12 s). Para trocar a pasta, use `--cache-dir` ou `CLIPFORGE_VA_CACHE_DIR`; ela pode ser apagada a qualquer momento.
  - **Enquanto espera:** adiante o plano, o `edit.json` e o `timeline.js`.
- **Vagas da máquina, scripts e API juntos.** Cada render (etapa do `build.py`, `--range`, `color_preview.py`) é um turno do agendador da máquina (`scheduler/scheduler.py`, tipo `vertical-ad-render`), o mesmo usado pela API e pelo Blender. Sem `%LOCALAPPDATA%\ClipForge\scheduler\machine.json`, roda um trabalho pesado por vez na máquina, script ou API. Com o arquivo, rodam tantos quantos as vagas de CPU e o uso medido de CPU, RAM e VRAM permitirem. A GPU sempre tem uma vaga só. Linha da `scheduler/job-resources.json` sem pico medido (só a `test-suite`, por enquanto) ocupa a máquina inteira; o build declara uma vaga de CPU e nenhuma de GPU, com os picos de cada etapa medidos em 18 e 19/12/2026 (`stages` da tabela: 86% de CPU no `base`, 15% no `frames`, 85% no `compose`), então uma prévia pode rodar ao lado dos quadros. A prévia do Cenário 3D declara a RAM e a VRAM da sala que renderiza, não o teto da linha `blender-preview`. Quem espera diz por quê no log, por exemplo `RAM: 7,8 GB de 16,0 GB em uso, faltam 2,0 GB`. Enquanto o `heavy-measure.lock` dos benchmarks existir, nada novo começa. O `build.py` entra na fila em cada etapa pesada (`base`, `frames`, `compose`) e solta a vez ao fim dela; a trava da pasta de trabalho continua valendo no build inteiro. Os agentes podem preparar outros vídeos enquanto esperam, e o render conserva dois workers de quadros por padrão. Ao cancelar à força, finalize a árvore inteira para que nenhum FFmpeg órfão continue consumindo CPU.
  - **Diga a classe do trabalho.** `$env:CLIPFORGE_JOB_CLASS = '<classe>'` vale para o comando e os filhos dele;
    `run_tests.py`, `whisper_lock.py` e `scheduler.py --measure-turn` também aceitam `--class <classe>`. Na ordem:

    | Classe | Para quê |
    | --- | --- |
    | `teste` | Teste curto que libera alguém para continuar, até 60 s |
    | `entrega` | `--changed`, prova curta; é a de quem não declara |
    | `video` | Vídeo longo de prova |
    | `pesquisa` | Pesquisa e medição |

    O teste focado e curto do `run_tests.py` já entra na primeira, e as medições, na última. Declare `video` no render
    longo de prova e `pesquisa` em tudo o que não é entrega. O render pedido pela tela passa à frente das quatro. A cada
    10 min de espera o trabalho sobe uma classe, então ninguém espera para sempre.
  - **Quem coordena:** misture agentes leves e pesados, com no máximo dois pesados (vídeo, narração, medição) ao mesmo
    tempo, e junte as medições no fim. O que trava a fila é o tipo de trabalho, não o número de agentes
    (`docs/index.html#fila-classes` e os números logo abaixo). É recomendação, o código não impõe.
  - **Trabalhos curtos passam à frente.** `build.py --range` e `color_preview.py` são curtos; o build completo é longo. Quando a vaga fica livre, a prévia curta que espera entra antes dos builds longos que esperam, inclusive entre duas etapas de um build longo. Ninguém é interrompido: a prévia espera a etapa em curso terminar. Na Cygana de 07/12, quatro prévias de ~90 s esperaram ~33 min atrás de um build.
  - **Lugar do build longo.** Entre duas etapas, o build guarda o lugar na fila com o tempo que ainda falta: as etapas que faltam vezes o tempo medido por etapa neste build (antes da primeira, a mediana do histórico local). Outro build longo que chegou depois e acaba depois continua esperando o build inteiro, como antes; um trabalho longo que acaba antes passa na frente entre duas etapas, como a prévia. Depois de 3 prévias seguidas passarem à frente de alguém mais antigo, a fila volta à ordem de chegada até ele rodar (`CLIPFORGE_QUEUE_MAX_SHORT_BYPASS` muda o limite).
  - **No máximo 3 vezes seguidas.** O mesmo build (e o render longo do Cenário 3D, que usa o mesmo mecanismo) dá a vez no máximo 3 vezes seguidas entre etapas. Na quarta, segue com a vaga para a etapa seguinte, avisa no log (`cedeu a vez 3 vez(es) seguidas`) e grava uma linha `hold` no `history.jsonl` do agendador; depois a contagem recomeça. Nenhuma etapa é interrompida e nenhum processo é pausado.
  - **Fila visível.** Quem espera vê no log a posição e quem está à frente (descrição, se está rodando e há quanto tempo), de novo quando a fila muda ou a cada minuto. Ao obter e ao soltar a vez, o log mostra a espera e o tempo de execução. Essas mensagens saem no stderr, e o PowerShell 5.1 pinta cada linha como `NativeCommandError` vermelho, o que parece falha sem ser. Para não ver isso, use `whisper_lock.py --log stdout -- ...` (ou `--log <arquivo>`, que grava o andamento num arquivo e deixa stdout e stderr só para o comando); o `--log` vale também para o comando dentro da fila, como o `build.py`. Fora do wrapper, `$env:CLIPFORGE_QUEUE_LOG = 'stdout'` (ou um caminho de arquivo) faz o mesmo para o `build.py`, o `color_preview.py` e o `ingest.py`. O stdout continua sem as mensagens por padrão porque há quem o leia como dado (a última linha de tempos do `build.py`). Não use `2>&1` nem `*> arquivo` no PowerShell 5.1: ele embrulha a primeira linha do stderr no texto do `NativeCommandError` também no arquivo. No fim, o `build.py` resume os tempos: `tempos: fila 12 s · overlay 4 s · base 40 s · audio 8 s · frames 31 s · compose 25 s`.
  - **Ver a fila:** `scheduler/render_lock.py --status` mostra:
    - a configuração da máquina, as vagas ocupadas e o uso medido;
    - a trava de medição;
    - a ordem: prévias (a pedida na tela da Edição vai sempre primeiro), render pedido pela tela, classe, depois o menor tempo restante estimado (medido no próprio trabalho em pedaços; antes do primeiro pedaço, do histórico local), depois a chegada;
    - quem roda, os tickets da API marcados `API` e o motivo de cada espera;
    - quem passou da estimativa, «avançando» ou «sem sinal de CPU nem de GPU»: confira antes de parar, e só o que é seu;
    - num trabalho em pedaços, quantos pedaços estão prontos e quantas vezes seguidas ele já deu a vez.

    `--status --json` dá o mesmo em JSON só com ASCII, legível por qualquer página de código (o texto sai em cp1252 num pipe do Windows). Para saber de quem é cada trabalho, defina `$env:CLIPFORGE_JOB_LABEL = '<sessão ou rodada>'`: ele aparece no `--status` e nas linhas do `history.jsonl`, que também guardam o motivo da espera (`waitReason`) e a declaração (`need`) de cada início.

    O `scheduler/whisper_lock.py --status` mostra a fila do Whisper. Cópias antigas dos scripts, em outros clones e worktrees, continuam esperando: cada trabalho do agendador mantém um ticket na pasta antiga da fila de render. Um pedido antigo vivo, ou a vaga antiga presa, segura o agendador inteiro.
- **Fila do Whisper em `artifacts/vertical-ad/_whisper-lock/` do checkout principal**, também quando o
  script roda numa worktree: uma transcrição por vez no clone inteiro. Para trocar a pasta, use `--lock-dir` ou `CLIPFORGE_WHISPER_LOCK_DIR` (a de render: `CLIPFORGE_RENDER_LOCK_DIR`). A fila do Whisper segue a ordem de chegada e mostra posição e tempos como a de render.
- **Processo que morre** solta a vez sozinho. Já matar só o wrapper deixa o Whisper filho rodando fora da fila: pare a árvore inteira.
- **Transcrição que já começou fora da fila:** segure a vez por ela com `whisper_lock.py -- powershell -NoProfile -Command "Wait-Process -Id <pid>"`.

## Worktrees e ambiente

Vale para qualquer agente, em qualquer Skill.

- **Python.** Uma worktree não tem `.venv`: use o da checkout principal
  (`git rev-parse --git-common-dir` mostra o `.git` dela). O `scripts/run_tests.py` acha sozinho;
  `CLIPFORGE_TEST_PYTHON` troca. Nunca instale pacote por causa da worktree.
- **Node.** O build, a prévia, o `safearea.py` e a gravação da fonte `site` usam o `node_modules`
  da checkout principal quando o `package-lock.json` é idêntico; senão, o erro diz o comando, que
  baixa pacotes e só roda com o OK do usuário. Não crie junção de `node_modules`: uma limpeza
  recursiva a segue até a checkout principal.
- **Testes.** `python scripts/run_tests.py <suíte> [-- arquivo]`: abaixo do normal e com teto de
  RAM (`--list`, `--status`). Há três faixas na máquina, com um pedido por vez em cada: a leve, para o
  teste focado de até 1 min e pouca memória; a rápida, para o que não renderiza e deve acabar em até 2 min; e a geral. Uma rodada focada não espera um
  `--changed`: rode só o arquivo que está mexendo. O `--full` roda sozinho, e todo teste espera ele acabar. Antes da fila ele diz o tempo previsto, somado
  dos testes pedidos; «palpite» quer dizer que algum deles nunca rodou aqui, e o pedido não passa à frente. Erro de compilação do C# aparece em segundos, antes da fila. Ao terminar uma mudança,
  `--changed <caminhos seus>` roda as suítes do que você mexeu (no anúncio, só o assunto e quem o
  importa), sem os testes de render (a marca
  `render` vai no arquivo que usa FFmpeg, navegador ou Blender e leva mais de 10 s sozinho);
  `--full` é de quem coordena. Pytest ou `dotnet test` chamados direto ficam fora da fila.
  Cada execução também toma a vaga `test-suite` do agendador, com a memória que aquele mesmo pedido já usou aqui: uma
  suíte pequena roda ao lado de um render; ponta a ponta (E2E) toma a máquina inteira. As suítes longas rodam em partes e
  abrem mais vagas durante a rodada, quando a memória deixa (`docs/index.html#suites-em-partes`).
- **Memória que cada trabalho reserva.** Vem do que os últimos do mesmo tipo usaram, nos scripts e na API; a linha da tabela é só o
  ponto de partida (`docs/index.html#reserva-de-memoria`). O aviso «usou X MiB e tinha reservado Y» não para nada: a próxima
  reserva já sobe. Se ele pedir revisão da linha, conte a quem coordena.
- **Acentos.** O `--status` do `scheduler.py`, do `render_lock.py` e do `whisper_lock.py` sai em
  UTF-8. Para os outros scripts num pipe ou no Git Bash, defina `PYTHONUTF8=1`
  (`export PYTHONUTF8=1` ou `$env:PYTHONUTF8 = '1'`).
- **Fila vazia, máquina ocupada.** O agendador só vê os trabalhos dele: suíte chamada direto,
  outro programa ou um agente fora da fila não aparecem. Antes de medir um tempo ou de estranhar
  um render lento, veja o «uso medido» do `render_lock.py --status` e o `run_tests.py --status`,
  e anote a carga junto do número. Para medir um trabalho, `scheduler.py --measure -- <comando>`
  espera a fila esvaziar, sem segurar ninguém, e só então prende o `heavy-measure.lock`, roda e imprime os picos e a
  carga de base. Várias medições em espera rodam em sequência na mesma janela. Passou de 5 min, devolve a máquina e
  avisa (`--hold-s` pede mais).
  Com vários agentes a fila quase nunca esvazia: `scheduler.py --measure-turn --kind <linha da tabela> -- <comando>`
  espera a vez e mede só os processos do comando, dizendo em `beside` quem rodou junto. Serve para RAM, VRAM e uma
  ideia do tempo; a medida limpa é a do `--measure`. Com Whisper, o `whisper_lock.py --` vai por fora.
  No `--measure`, o comando medido não entra atrás de quem espera a trava, e a trava de um processo que morreu é
  ignorada: não apague à mão a de um processo vivo. Um comando que nasce de um script com a vez em
  curso (um teste que abre um render) roda dentro dela, mesmo sem `CLIPFORGE_SCHEDULER_HELD`. Quem precisa da trava a pega antes de pedir a
  vez da máquina, nunca de dentro dela.
- **Commit com outros agentes na mesma worktree.** `python scripts/commit_paths.py -m "..."
  <seus arquivos> --take <arquivo compartilhado> "<regex dos seus trechos>"` monta o commit num
  índice privado a partir do HEAD: o que outro agente deixou no índice ou na árvore não entra, e
  o HEAD só anda se ninguém commitou no meio. `--list <arquivo>` mostra os trechos e `--dry-run`, o
  que entraria. Os arquivos de todos (`AGENTS.md`, a página de arquitetura, `skills/README.md`,
  `scheduler/job-resources.json`) só entram por `--take`. O comando avisa quando um trecho leva linha
  que o padrão não cita: se ela for de outro agente, troque por `--take-lines`, que leva só as linhas
  que casam, ou por `--patch`. Se nenhum padrão separa as suas linhas, escolha pela lista: `--list` dá um
  código a cada trecho e numera as linhas dele, e `--pick <arquivo> 3fa9,b210.2-4` leva o trecho `3fa9` e só
  as linhas 2 a 4 do `b210`. O código não muda com o que os outros fazem no arquivo e deixa de valer se o próprio
  trecho mudar. As opções por trecho dizem o que vai junto, inclusive linha apagada, e o que fica de fora: leia com
  `--dry-run` antes. O comando recusa uma pasta no lugar dos arquivos, e recusa rodar de outra pasta de trabalho do
  mesmo repositório: entre na sua e chame o `commit_paths.py` dela. Depois, `python scripts/run_tests.py --commit HEAD <suíte>` diz se o
  commit funciona sozinho, sem o que ficou na worktree; antes do commit, `--changed --alone <caminhos
  seus>` responde o mesmo, e o arquivo pela metade de outro agente não derruba a rodada. De um arquivo
  compartilhado, passe ao `--alone` os mesmos `--take`, `--take-lines`, `--pick` ou `--patch` do commit.
- **Números datados.** Todo número medido que entra numa Skill diz quando e onde
  («medido em 19/12/2026, desktop RX»): sem isso ninguém sabe que ele envelheceu. Uma conferência feita
  à mão também: quem confere um item de «A conferir» escreve a data e o resultado na linha dele, ou, se
  a lista é de outro agente, manda os dois a quem coordena.
- **Servidor de uma tarefa.** `python scripts/dev_server.py api [--web] [-- comando]` sobe a API com
  banco vazio, numa cópia temporária da worktree, e a tela apontada para ela; roda o comando com
  `CLIPFORGE_API_URL` e `CLIPFORGE_WEB_URL` e fecha tudo. O banco real nem fica ao alcance. Outro
  servidor, como o Vite: `dev_server.py run --port N -- <comando>`. Os dois param quando a tarefa é
  parada, porque vigiam o terminal que os abriu, e recusam uma porta ocupada.
- **Mostrar uma tela ou uma prancha.** `node scripts/page_to_png.mjs --out <pasta> --sheet <folha.png>
  <páginas ou imagens>` fotografa páginas locais, em um ou mais tamanhos, e monta a folha de contato,
  com o navegador que o renderer já usa.

### Bloco para o pedido de cada agente

Para implementar planos no código, o pedido completo está na Skill `clipforge-plan-orchestrator`. Num lote de vídeos, quem coordena cola isto no pedido de cada frente e troca `<frente>`:

```text
- Temporário só em %USERPROFILE%\.cache\clipforge\<trabalho>\<frente>\, uma pasta por frente.
- Antes de abrir uma porta, confira que está livre; servidor, só por scripts/dev_server.py. Pare só o que você iniciou, pelo PID.
- Comando que pode esperar teclado leva </dev/null; comando longo roda em segundo plano, com tempo-limite.
- Pedido a outra frente vai para «Pedidos a outras frentes» do relatório e também na resposta à coordenação, que o entrega.
- Skill compartilhada: entrada do CHANGELOG sem número; a coordenação numera ao integrar.
```

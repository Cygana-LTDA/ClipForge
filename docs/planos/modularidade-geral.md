# O resto do sistema está misturado como o áudio?

Auditoria de 28/12/2026, na versão `d7c50047`: o texto é o retrato daquele dia. **Feito desde então:** o conferidor (seção 5, `docs/index.html#arquitetura-fronteiras`), o módulo do áudio e o achado 6 (`Services/JsonFile.cs`). O resto espera o ok do usuário. O áudio tem estudo próprio, em `docs/planos/audio/`; aqui ele só aparece quando se liga a outra parte.

## A resposta em uma página

**Em parte.** O problema existe em outros lugares, mas não em todos. Quatro pontos merecem conserto:

1. **O anúncio vertical virou o depósito de ferramentas da casa.** Recortar a pessoa, achar o rosto e chamar o programa de vídeo são coisas de todos, mas moram dentro do anúncio. O 3D, a Edição e a biblioteca vão buscar lá. Isso já causou um defeito real em dezembro: o programa que acha o rosto para reenquadrar o vídeo ficou quase 14 dias quebrado na versão instalada, por causa de uma mudança feita para o anúncio.
2. **O anúncio e o cenário 3D dependem um do outro.** Não dá para mexer em um com a certeza de não afetar o outro.
3. **O carrossel não tem casa.** O código dele está espalhado em cinco lugares, e parte mora no anúncio.
4. **No servidor (a API), quase tudo alcança quase tudo.** As pastas existem, mas as ligações entre elas são livres.

**Por que aconteceu:** onde há um teste que recusa mistura, a organização se manteve. Onde não há, ela se perdeu.

**Uma correção ao que foi dito antes:** não é só a cor que tem esse teste. A tela inteira e o núcleo de regras (Core) também têm. Falta nos programas em Python, na API fora da cor e entre as pastas do núcleo.

**O que recomendo:** criar primeiro um conferidor único para o sistema todo. Ele aceita as ligações de hoje como dívida anotada e recusa qualquer ligação nova. Depois vem o módulo de áudio, e só então os outros consertos. Não recomendo reformar tudo de uma vez.

### Nota de cada parte

A nota é opinião minha, com base no que está medido abaixo. 10 = separado e protegido; 5 = funciona, mas mexer em um afeta outro.

| Parte | Nota | Problema principal |
|---|---|---|
| Núcleo de regras (`ClipForge.Core`) | 8 | Isolado do disco e da rede, com teste. Dois círculos pequenos entre pastas |
| Tela (`frontend`) | 9 | Quase nenhum. É o modelo a copiar |
| Formatos de vídeo (`formats`) | 9 | Nenhum relevante |
| Motor de animação (`animation`) | 8 | Bem fechado. Lê as marcas dentro de uma Skill |
| Radar e canais | 9 | São textos e modelos, quase sem código |
| Fila da máquina (`scheduler`) | 7 | O anúncio usa uma trava interna dela |
| Testes e utilitários (`scripts`) | 7 | Círculo pequeno com a fila |
| Estúdio de pixel art | 7 | Independente dos outros; por dentro, as peças se chamam em círculo |
| Biblioteca | 7 | Lê os catálogos de todos, que é o papel dela. Um círculo com o anúncio |
| Transcrição e narração (`worker`) | 6 | Pequeno, mas dois programas dependem de arquivos do anúncio |
| Cenário 3D | 5 | Depende de cerca de 18 arquivos do anúncio, e o anúncio depende dele |
| Anúncio vertical | 4 | Guarda ferramentas de todos e participa de dois círculos |
| API | 4 | Peças comuns em arquivos errados; só a cor tem barreira |
| Carrossel (não é um módulo) | 3 | Espalhado em cinco lugares |

### O que depende de você

- Autorizar ou não os consertos. Este trabalho foi só para olhar.
- Se o carrossel vira um módulo próprio, e quando.
- O resto é técnico e não muda vídeo, tela nem marca.

---

# Detalhe técnico

## 1. Mapa das ligações

Feito pelos programas desta pasta, que leem o código: `mapa_py.py` (imports, `sys.path`, carga por caminho), `mapa_js.py`, `mapa_cs.py` (tipos por pasta), `alcance_cs.py` e `dentro_py.py`. Testes não entram na conta.

### 1.1 Entre módulos

| De → para | Quantas | Exemplo | Porta |
|---|---|---|---|
| scene3d → verticalad | cerca de 18 arquivos do anúncio | `scene3d/person/adlink.py`; por fora dele: `scene3d/lint/geometry.py:71`, `scene3d/checks/caption.py:182` | Quase tudo por uma porta, que entrega o interior |
| verticalad → scene3d | 5 | `verticalad/scripts/montagem/scene_move.py:28`, `scene3d_source.py:48` | Por dentro |
| library → verticalad | 7, num arquivo | `library/previews/verticalad_page.py:17-24` | Por dentro |
| verticalad → library | 1 | `verticalad/scripts/montagem/sfxfile.py:46` (áudio) | Por dentro |
| library → scene3d | 12, em 2 arquivos | catálogo e prévias | Esperado |
| worker → verticalad | 2 | `worker/matting/person.py:25-26`, `worker/reframing/detect.py:9` | Por dentro |
| verticalad → scheduler | ~16 | `verticalad/scripts/comum/build_cache.py:13` pega funções internas | Porta, menos essa |
| scripts → scheduler | 23, em 16 arquivos | | Porta |
| scheduler → scripts | 1 | `scheduler/measure_turn.py:37` | Por dentro |
| verticalad → programa da cor | 1 | `verticalad/scripts/comum/adcolor.py:37` | **Boa porta**: roda um programa pequeno |
| verticalad → pixelstudio | 1 | `sfxfile.py:68` (áudio) | Por dentro |
| Skill do carrossel → verticalad | 2 | `trilha_banco.py:30,57`, `trilha_clima.py:24,27` (áudio) | Por dentro |
| Skill de medição → worker, scheduler | 7 e 4 | bancada de vozes | Por dentro; é ferramenta de medida |
| worker → Skill | 1 | `worker/narration/voicebase/evaluate.py:54` | Lê uma versão |
| frontend → animation | 34 arquivos | lista `ENGINE_READERS` | Declarada e testada |
| API → worker, verticalad, scheduler | 14 arquivos copiados só para o recorte | `Services/Editing/Color/SequencePerson.cs:101-104` | Por dentro |
| API → verticalad e frontend | 3 | `Services/Motion/MotionTools.cs:15-17` | Por dentro |
| API → library | 1 | `LibraryCatalog.cs:87` | Boa porta: comando |

### 1.2 Círculos

Entre módulos:

- **verticalad ↔ scene3d.** Ida: `scene_move.py:28` importa `scene3d.validate.moves`. Volta: `scene3d/boards/run.py:386` usa `scene_move` do anúncio. Já era conhecido em 26/12 e foi reduzido, não desfeito.
- **verticalad ↔ library.** `sfxfile.py:46` ↔ `verticalad_page.py:17-24`.
- **scheduler ↔ scripts.** `measure_turn.py:37` ↔ 23 imports.

Dentro da API:

- **Editing ↔ Editing/Color**: vigiado por teste, que só deixa diminuir.
- **Editing ↔ `EditRevisionService.cs`** (`:197` chama `SequenceTextWarnings`).
- **Narration ↔ Scriptwriting**: `EnglishScriptService.cs:165`, `EnglishScriptValidation.cs:34`.
- **Models ↔ Services**: `Models/Entities.cs:314,465,515,518` usa classes dos serviços.

Dentro do Core: **Color ↔ Editing**; **Animation ↔ Transcripts**, este por uma constante (`Transcripts/ScriptSpelling.cs:185`).

Dentro de módulos Python: 6 das 7 pastas do anúncio formam um círculo (`comum` fica de fora, limpa); as 12 pastas do 3D também; no pixel art, `acervo`, `motor`, `gente` e `som` se chamam entre si, com 6 círculos entre arquivos.

### 1.3 Até onde uma mudança chega na API

Segui os tipos citados, arquivo por arquivo. São 269 arquivos na API.

- Partindo de Edição, carrossel, narração, publicação, Radar ou linha do tempo, chega-se a 180 a 195 deles.
- Partindo da fila, a 10. Partindo da biblioteca, a 7.
- O caminho é curto e acidental. O carrossel chega à revisão da Edição assim: `MotionRendering` → `MediaService` → `EditDocument`, que mora em `EditRevisionService.cs:26` → `SequenceTextWarnings` → Edição inteira.
- **Uma seta pesa mais que todas:** sem `EditRevisionService.cs:197` → `SequenceTextWarnings`, a média por pasta cai de 111 para 73 arquivos. É simulação sobre o mapa; não mexi no código.

Isso combina com a pendência 231: os testes da Edição alcançam 245 de 307 arquivos, então quase toda mudança na API roda todos eles.

## 2. Achados, do pior ao menor

Esforço: P = até 1 dia; M = alguns dias; G = semanas. São ordens de grandeza, sem medição. «Usuário» diz se depende de decisão sua.

### 1. O anúncio guarda as ferramentas de mídia e pessoa de todos

- **Prova.** `verticalad/scripts/comum/` e `recorte/matte.py` são usados por scene3d (`adlink.py`), worker (`person.py:25-26`, `detect.py:9`), biblioteca e API (`SequencePerson.cs:101-104`).
- **Caso real.** `4f1f6536` (09/12) fez `adlib` importar `capstyle`. A API copiava `detect.py`, `face.py` e `adlib.py`, mas não `capstyle`. O detector copiado parava com «No module named 'capstyle'» até `0f2233f0` (23/12): quase 14 dias. Li as versões; não sei quantas vezes falhou em uso.
- **Outro.** Em 27/12, `1ae5d995`, uma arrumação do anúncio, teve de mudar o projeto da API, dois serviços, a biblioteca, mais de 9 arquivos do 3D e o mapa de testes.
- **Tentei derrubar.** Desde 27/12 `comum` não carrega as regras do anúncio, e há testes da lista copiada. O risco caiu, mas o endereço continua errado.
- **Conserto.** Módulo neutro de mídia e pessoa: `media_tools`, `safe_write`, `media_cache`, `build_cache`, `module_home`, `face`, `matte`, `zones`.
- **Tamanho** M a G. **Risco** médio: chaves de cache e a lista copiada pela API. **Usuário:** só o ok.

### 2. Anúncio e cenário 3D em círculo

- **Prova.** Seção 1.2. Desde 01/12, os dois mudaram no mesmo commit 9 vezes.
- **Tentei derrubar.** Os imports são tardios, então nada quebra ao carregar. O custo é outro: nenhum dos dois pode ser entendido ou testado sozinho.
- **Conserto.** A conta de movimento (`moves`, `scene_move`) e a geometria da pessoa descem para o módulo do achado 1. `adlink` fica como única porta; os dois desvios somem.
- **Tamanho** M, depois do achado 1. **Risco** médio: imagem do 3D tem de sair igual. **Usuário:** não.

### 3. O carrossel não tem casa

- **Prova.** Cinco lugares: renderizador em `verticalad/renderer/motion.cjs` e `svg.cjs`, que só o carrossel usa; pintor em `frontend/src/motion/canvas.mjs`, **executado pela API** (`MotionTools.cs:17`); testes em `verticalad/tests/revisao/test_motion_carousel.py`; `Services/Motion` e `Core/MotionDocument.cs`; e 2.300 linhas de programa dentro da Skill.
- **Caso real.** `f857b615` (23/12, a cor do carrossel) tocou 15 arquivos em Core, tela, Skill e pasta do anúncio.
- **Regra.** `docs/index.html#arquitetura` diz que programa de módulo não mora em Skill. O carrossel escapa por não ser módulo.
- **Tentei derrubar.** Usar o mesmo pintor na prévia e no vídeo é certo e deve continuar. Errado é ele morar na tela.
- **Tamanho** M. **Risco** médio: a imagem tem de sair igual. **Usuário:** sim, se vira módulo e quando.

### 4. Nada recusa ligação nova em Python, na API e entre as pastas do Core

- **Prova.** Seção 3. `test_ad_subjects.py` e `test_map_reads.py` só exigem que o mapa de testes conheça a ligação; não a proíbem.
- **É a causa dos outros.** O conserto está na seção 5.
- **Tamanho** P a M. **Risco** baixo. **Usuário:** só o ok.

### 5. Na API, peças comuns moram em arquivos de um assunto só

- **`Services/Production` é usada por 12 pastas**, inclusive Edição, cor e Radar, por causa do erro padrão, do JSON e do cálculo de assinatura (`EditorActivityService.cs:221`, `ColorLibrary.cs:270`, `RadarStore.cs:41`).
- **O progresso de todos os trabalhos** mora no serviço do YouTube (`YoutubeDownloadService.cs:581`).
- **Uns 46 arquivos soltos** na raiz de `Services`.
- **Tamanho** P para tirar as peças comuns e a seta da seção 1.3; M para os soltos. **Risco** baixo: muda endereço, não comportamento. **Usuário:** não.

### 6. Gravar arquivo tem respostas diferentes para o mesmo problema

- **O problema.** O Windows recusa trocar um arquivo que alguém está lendo. Testei nesta máquina: erro 5, mesmo com leitura que permite apagar.
- **Quem trata.** A fila tenta até 50 vezes (`SchedulerFormat.cs:126`); o anúncio tenta de novo e avisa; downloads usam trava (`DownloadBatchService.cs:236`).
- **Quem não trata.** `AnimationStore.cs:397` e `MotionStore.cs:255`, que são cópia um do outro. A leitura não pega a trava da gravação.
- **Efeito possível.** Salvar uma animação ou carrossel no instante exato de uma leitura pode falhar. **Deduzido do código e do teste do Windows; não vi acontecer.**
- **Tamanho** P: uma função só. **Risco** baixo. **Usuário:** não.

### 7. Nove listas de onde está o Chrome, já diferentes

- **Prova.** `verticalad/renderer/` (`motion.cjs:18`, `svg.cjs:11`, `frames.js:65`, `site.cjs:73`, `capfit.js:25`, `determinism.cjs:20`), `covers/cover.js:47`, `montagem/ui_frames.py:29` e `ilustracao.py:61` da Skill do carrossel.
- **Já diverge.** `ilustracao.py` ignora `CHROME_PATH`; só parte delas procura o Chrome de 32 bits.
- **Efeito.** Numa máquina com o navegador em outro lugar, uma etapa funciona e outra não.
- **Tamanho** P. **Risco** baixo. **Usuário:** não.

### 8. O anúncio usa a trava interna da fila

- **Prova.** `build_cache.py:13` importa `_try_lock` e `_unlock`. Por isso a API copia 6 arquivos da fila só para recortar uma pessoa.
- **Tamanho** P. **Risco** baixo a médio: trava errada estraga trabalho paralelo. **Usuário:** não.

### 9. A produção narrativa repete o mesmo guardador

- **Prova.** `MutateAsync` tem a mesma sequência em pesquisa, plano, roteiro, narração e linha do tempo. `ReadSnapshotAsync` é idêntico em 4 serviços. A leitura de pedidos de `ProductionEditorialHttp.cs` se repete em `VideoPlanEndpoints.cs` e `ProductionEndpoints.cs`, com uma diferença pequena nos erros tratados.
- **Efeito.** Uma correção precisa ser feita em vários lugares. Não achei defeito causado por isso.
- **Tamanho** M. **Risco** médio: mexe em transação de banco. **Só ao mexer nesses serviços.**

### 10. Pequenos

| O quê | Onde | Tamanho |
|---|---|---|
| Fila ↔ scripts e anúncio ↔ biblioteca | Seção 1.2 (a segunda sai com o áudio) | P |
| Constante que faz a transcrição depender da animação | `ScriptSpelling.cs:185` | P |
| `_lead_frames` copiada | `scene3d/person/footage.py:94` e `recorte/layer_matte.py:33` | P |
| «Qual é a pasta principal» em 3 lugares, iguais hoje | `library/paths.py:14`, `whisper_lock.py:66`, `module_home.py:18` | P |
| Sombra do pixel art projetada em dois lugares | Pendência 188 | P |
| Círculos internos do pixel art e do 3D | Seção 1.2 | Deixar como está |

### Cópias que não são defeito

São de propósito e têm teste com os mesmos casos: validadores da animação (C# e TypeScript), fila (C# e Python), formatos, filtro de cor, contraste da legenda, caixa da palavra, contrato do anúncio e cores das marcas (decisão sua de 24/12). As margens seguras diferentes também são de propósito.

## 3. O que protege hoje

| Teste | O que recusa |
|---|---|
| `frontend/tests/folderBoundary.test.ts` | Na tela: círculo, pasta fora da ordem, arquivo solto |
| `backend/tests/ClipForge.Core.Tests/CoreBoundaryTests.cs` | No Core: disco, rede, processos, bibliotecas da Microsoft |
| `backend/tests/ClipForge.Api.Tests/ColorBoundaryTests.cs` | Ligação nova entre a cor e o resto da Edição |
| `worker/tests/test_person_matting.py` e `SequenceReframingScriptsTests.cs` | Arquivo que falta na lista copiada pela API |

### Regras do AGENTS.md

| Regra | Teste? | Situação |
|---|---|---|
| Core sem disco, rede, processos ou banco | Sim | Cumprida |
| Blender só por `python -m scene3d.render` | Não achei | **Quebrada na letra**: `scene3d/bench/bench.py:149,527` e `bench/runner.py:57,118` chamam direto. É a ferramenta de medir, com trava própria. Falta a exceção escrita ou o desvio |
| Sem Ollama nem IA externa em execução | Não achei | Procurei e não achei violação |
| Nada baixado durante render ou narração | Só em parte do 3D | Não achei violação; downloads são comandos explícitos |
| Tela sem serviço externo nem fonte da internet | Não achei | Não achei violação |
| Dois repositórios separados | Não achei | Não achei referência no código |
| Gravar o trabalho antes de disparar; subir `BUILDER_VERSION` | Não achei teste geral | Não verifiquei caso a caso |

## 4. O que está bom e não precisa de reforma

- Tela em pastas de uma direção só, com teste.
- Core isolado de verdade.
- Cor como parte própria, usada pelo anúncio através de um programa pequeno. É o modelo de porta.
- Formatos num arquivo único.
- Fila clara, usada por todos.
- Motor de animação fechado, com os mesmos casos nas duas linguagens.
- Pixel art quase sem ligações para fora.
- `comum`, dentro do anúncio, já está limpa: é o que torna o achado 1 possível.

Do relatório de 26/12, boa parte já foi feita. Não proponho dividir de novo os sete arquivos grandes (pendência 243).

## 5. Como não voltar: um conferidor só

**Onde mora.** `scripts/boundaries.json` (a lista) e `scripts/tests/test_boundaries.py` (o teste).

**A lista.** Cada módulo declara a porta, quem pode usar e o que pode usar. As ligações erradas de hoje entram como dívida, uma a uma, com motivo.

**As regras.**

1. Ligação fora da lista reprova.
2. Dívida que sumiu do código tem de sair da lista. Assim ela só diminui.
3. Círculo novo entre módulos reprova.
4. Pasta nova sem dono declarado reprova.

**O que lê.**

| Linguagem | Como |
|---|---|
| Python | Imports no topo e dentro de função, `sys.path`, carga por caminho, textos que são caminho. Base: `test_ad_subjects.py` |
| TypeScript e JavaScript | Imports. Base: `folderBoundary.test.ts` |
| C# | Tipos por pasta, caminhos montados e arquivos copiados pelo projeto. Base: `mapa_cs.py` |

Os testes da cor e da tela continuam: são mais finos por dentro.

**Quanto demora.** Meus mapas levaram, medidos agora: Python 5,4 s, JavaScript 0,8 s, C# 0,4 s. Perto de 7 s sem otimizar. A casa limita teste novo a 1 s, então é preciso acelerar a parte de Python ou registrar a exceção em `scripts/test-time/exceptions.json`.

**Como nasce sem travar ninguém.** Entra com tudo o que existe hoje anotado, então passa no primeiro dia. Só reclama de ligação nova. Ele precisa rodar quando qualquer código mudar, o que pede uma regra em `scripts/suite_map.py`.

**O áudio usa o mesmo.** O plano do áudio (`docs/planos/audio/A2-plano-da-mudanca.md`, seção 7) já escreveu as regras dele como dados para este conferidor.

**O que ele não pega.**

- A mesma conta escrita de outro jeito em dois lugares.
- Dois assuntos dentro do mesmo arquivo.
- Caminho montado só durante a execução.
- Em C#, chamada em cadeia que não cita o nome do tipo.
- Conversa por HTTP entre uma Skill e a API.
- Mudança no significado de um dado.

Esses casos continuam dependendo de revisão.

## 6. Ordem sugerida

| Passo | O que | Tamanho | Por que aqui |
|---|---|---|---|
| 1 | Conferidor, com a dívida de hoje | P a M | Impede piorar durante as mudanças |
| 2 | Módulo de áudio | Ver o plano dele | Já decidido |
| 3 | Pequenos: seta `EditRevisionService` → Edição, peças comuns da API, gravação de arquivo, Chrome, trava da fila | P cada | Pouco risco, muito alcance |
| 4 | Módulo de mídia e pessoa | M a G | Resolve o achado 1 e abre o 2 |
| 5 | Desfazer o círculo anúncio ↔ 3D | M | Depende do 4 |
| 6 | Casa do carrossel | M | Depende de você |
| 7 | Guardador da produção narrativa e arquivos soltos da API | M | Só quando alguém mexer ali |

**O que o áudio resolve no caminho:** carrossel → trilha do anúncio, anúncio → comando de sons do pixel art, anúncio ↔ biblioteca (os sons), limitador copiado, música da Edição dependendo da animação. **Não resolve:** os achados 1 a 9; o 1 e o 3 só encolhem um pouco.

## 7. O que não conferi

- Não rodei testes, builds nem renders. O efeito dos consertos é estimativa.
- O mapa de C# é por nome de tipo, não pelo compilador. Tirei os falsos positivos que vi; pode haver outros.
- Comandos escritos só em texto (Skills e documentação que mandam rodar programas de outro módulo) não entraram.
- `pixelstudio/modelos/ambientes.py` é um modelo de texto e não pôde ser lido como Python.
- Scripts PowerShell, CSS e migrações do banco ficaram fora.
- Cópias escritas de forma diferente: só achei as que se parecem no texto.
- Se os argumentos de quadros de vídeo de `animation/render/lib/video-frames.mjs:337` e `AnimationVideoFrameCache.cs` têm casos de teste em comum.

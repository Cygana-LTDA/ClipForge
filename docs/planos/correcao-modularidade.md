# Plano: desfazer a mistura entre os módulos

Parte dos achados de `docs/planos/modularidade-geral.md`, conferidos um a um no código da versão `71272fde`. Nada aqui começa sem o ok do usuário.

## 1. Em uma página

**O que muda para você:** nada no vídeo, na tela, nas marcas ou no jeito de pedir. Os comandos citados nas Skills continuam os mesmos. É uma arrumação por dentro: cada assunto passa a ter uma casa, e quem precisa dele entra por uma porta só.

**O que melhora:** mexer numa parte deixa de quebrar outra sem aviso, e cada mudança passa a chamar menos testes. Exemplo: hoje, 119 dos 132 arquivos de teste da API alcançam a narração por algum caminho. Depois da etapa 2 a conta dá 13.

**A medida:** o conferidor (`scripts/boundaries.py`) guarda a lista do que está errado. Ela tem 72 usos errados, em 11 ligações. O plano leva os 72 a zero. Na API, 4 dos 6 círculos entre pastas somem.

| Etapa | O que faz | Quanto vale | Risco |
|---|---|---|---|
| 1. Base | Grava o retrato de hoje, para provar depois que nada mudou. Resolve quatro ligações pequenas | Alto: sem ela as outras não têm prova | Baixo |
| 2. Setas da API | Corta as ligações que fazem uma parte da API depender de quase todas | Alto: é o que mais reduz teste | Baixo |
| 3. Módulo de mídia | Tira do anúncio as ferramentas de vídeo e de cache que todos usam | Alto: abre as etapas 4, 5, 8 e 9 | Médio |
| 4. Pessoa e áreas da tela | Tira do anúncio o recorte da pessoa, o rosto e as áreas cobertas pelos aplicativos | Alto | Médio |
| 5. Anúncio e Cenário 3D | Os dois passam a se falar por uma porta de cada lado | Médio | Médio |
| 6. Carrossel | Ganha casa própria | Médio | Baixo |
| 7. Peças comuns da API | O que é de todos sai da produção narrativa e dos arquivos soltos | Médio | Baixo |
| 8. Biblioteca e anúncio | Param de abrir um ao outro por dentro | Baixo | Baixo |
| 9. Navegador | Nove listas de onde está o Chrome viram uma | Baixo | Baixo |
| 10. Fecho | Regras contra a volta da mistura, testes por pasta na API, documentação | Alto | Baixo |

**O que roda ao mesmo tempo:** dois agentes escrevendo, em quatro ondas, mais um validador que não escreve. Um terceiro entra só se a máquina estiver livre.

**Os riscos:** um vídeo antigo ser refeito porque a chave do cache mudou, ou uma imagem sair diferente. Por isso a etapa 1 grava as chaves e as imagens antes, e cada etapa só fecha se tudo sair igual.

### O que só você decide

| Decisão | Opções | Recomendação |
|---|---|---|
| 1. Até onde ir | a) tudo; b) parar depois da onda 2, que já resolve o pior; c) só a etapa 2 | **a**, uma onda por vez. Dá para parar entre ondas |
| 2. O carrossel vira módulo? | a) sim, com o que desenha e os testes; os programas da Skill ficam na Skill, e as telas e a API ficam onde estão; b) sim, levando também os programas da Skill; c) deixar como está | **a**. É o mesmo desenho do motor de animação. A opção b mexe em mais 2.290 linhas sem cortar nenhuma ligação errada |
| 3. Se virar módulo: instalar nele o `puppeteer-core`, a peça que controla o Chrome? | a) sim, um download pequeno, uma vez em cada máquina, da mesma versão 23.11.1; b) não: ele usa a instalada no anúncio, e uma ligação com o anúncio fica | **a** |
| 4. Anúncio e Cenário 3D continuam se usando? | a) sim, por uma porta de cada lado; b) separar de vez, com um arquivo novo que descreve a pessoa para o 3D | **a**. A opção b cria um contrato novo e muda o jeito de o 3D ler o anúncio, só para apagar uma linha da lista |
| 5. Quantos agentes | a) dois que escrevem e um validador, com o terceiro só no sinal verde; b) sempre três | **a**. O próprio projeto mediu: com três escrevendo, duas de três janelas ficaram ruins |
| 6. Na etapa 9, cada pasta de anúncio antiga refaz uma vez os quadros da interface, se você a montar de novo | a) aceitar; b) deixar `frames.js` e `ui_frames.py` de fora, cada um com a lista de hoje | **a**. A imagem sai igual, e qualquer mudança nesse arquivo já causa isso |

O ok ao plano cobre o trabalho e os commits no ramo do plano. Levar para a `main`, enviar ao GitHub, baixar e apagar pedem um ok próprio.

## 2. O que foi conferido na auditoria

| Achado | Hoje |
|---|---|
| 1. O anúncio guarda ferramentas de todos | Confirmado. Mas nem todo arquivo pode ir inteiro: cinco conhecem o documento do anúncio e têm de ser divididos (etapas 3 e 4) |
| 2. Anúncio e 3D em círculo | Confirmado. O conserto sugerido estava errado: `scene3d/validate/moves.py` é a conta da câmera do 3D, usada por cerca de 15 arquivos dele, e fica lá |
| 3. Carrossel sem casa | Confirmado, menos a trilha, que já foi para o módulo do áudio |
| 4 e 6. Conferidor e gravação de arquivo | Feitos |
| 5. Peças comuns da API em arquivos errados | Confirmado. A seta que mais pesa é o aviso de fonte que falta: sem ela, a média de arquivos alcançados por arquivo cai de 149 para 89; com os outros cortes, para 69 |
| 7. Listas do Chrome | Confirmado: nove no programa, mais as dos testes |
| 8. Trava interna da fila | Confirmado. Além do anúncio, oito arquivos de `scripts/` usam o mesmo nome interno |
| 9. Guardador repetido na produção narrativa | Fica para depois (parte 6) |
| 10. Pequenos | «Qual é a cópia principal» existe em quatro lugares, não três. A ligação entre biblioteca e anúncio não saiu com o áudio |
| `adlib.py` usa o 3D | Não se confirma: é só a palavra `scene3d`, nome de um tipo de fonte |
| `NarrationEntities.cs` usa um arquivo solto | Não se confirma: um campo tem o mesmo nome de uma classe |

Os números de alcance vêm de uma simulação por nome de tipo. Servem para comparar antes e depois, não como garantia de quais testes rodam.

## 3. Regras de todas as etapas

1. **Regra de corte.** Quem só conhece a ferramenta vai. Quem conhece o documento do vídeo fica e chama a porta. Um arquivo que faz os dois é dividido.
2. **Primeiro o retrato, depois a mudança.** Cada lote é um commit que passa sozinho. Mover e melhorar nunca vão no mesmo commit.
3. **Não mudam:** nomes de pasta de cache, variáveis de ambiente, versões e textos que entram em chave, contratos, rotas, comandos citados nas Skills, textos de erro.
4. **Sem atalho novo** no endereço antigo. Todos os que usam são ajustados na mesma etapa.
5. **Depois de mover, uma regra contra a cópia.** Em `boundaries.json`, a porta do módulo ou uma marca em `resources`.
6. **Testes:** só por `python scripts/run_tests.py`. Focado enquanto trabalha; `--changed` com os próprios caminhos ao entregar. O `--full` é da coordenação, uma vez por onda, com a máquina livre.
7. **Teste movido** com o mesmo nome não pede nada: `scripts/time_limit.py` o acha no lugar novo. Se o nome mudar e ele for lento, entra em `renamed`, no `scripts/test-time/exceptions.json`. O `existing.json` é uma lista congelada, e um teste reprova se ela mudar. Nenhuma conferência fica mais fraca.
8. **Pasta de trabalho:** `python scripts/agent_folder.py`, uma por frente. Commit por `python scripts/commit_paths.py`.

## 4. As etapas

Linhas e arquivos foram medidos. «Usam» conta quem importa a peça. As listas completas estão na parte 8.

### Etapa 1. Base

**Objetivo.** Ter a prova pronta e tirar do caminho as ligações pequenas que as outras frentes disputariam.

**O que fazer**
- **O retrato.** Criar `scripts/retrato_modulos.py` com `grava <pasta>` e `confere <pasta>`. A saída vai para `artifacts/`, fora do Git. Conteúdo, com material falso feito por `verticalad/scripts/material/sample_ad.py`:

| Grupo | O que guarda |
|---|---|
| `chaves` | Chave do recorte (`matte_key`), da base, dos trechos e do recibo de quadros; caminho de cada pasta de cache |
| `pessoa` | Recorte de poucos quadros, posição do rosto, movimento da boca, sombra e luz |
| `cenario` | Chave de cada tomada e de cada quadro do `scene3d/pilots/pixel-escritorio` |
| `biblioteca` | `python -m library list --json` e a chave de cada prévia |
| `carrossel` | Soma de cada PNG de `motion.cjs --frames` e de `svg.cjs`, com um documento que usa todos os tipos de camada |

- Rodar `grava` e `confere` na mesma versão, duas vezes. O grupo que variar sozinho é corrigido ou sai, com o motivo escrito. Uma mudança proposital de um byte em cada grupo tem de ser acusada.
- **A trava da fila.** `_try_lock` e `_unlock`, em `scheduler/jobqueue.py`, viram `try_lock` e `unlock`, com o mesmo corpo. Trocar em quem usa: `scheduler/`, `scripts/`, `build_cache.py` e testes. As cópias de `scheduler/tests/fixtures/legacy_queue/` não mudam. São arquivos vivos: editar numa cópia, conferir e trocar todos de uma vez, sem nada na fila.
- **A bancada do 3D.** `scene3d/bench/runner.py` passa a usar `machine_usage.list_adapters()`, da fila, no lugar do programa da animação. O texto do `luid` sai igual.
- **Só registro.** `scheduler/measure_turn.py` usa a árvore de processos dos testes de propósito, só na hora de medir: vira ligação com «why» e porta `testrunner`. A palavra em `adlib.py` vira porta `scene3d`.

**Prova.** `run_tests.py scheduler`, `scripts` e `vertical-ad -- test_build_turns.py`. Para a bancada, comparar as duas listas de placas no mesmo computador, sem abrir o Blender.
**Some da lista:** 5 usos, em 3 ligações (`verticalad -> scheduler`, `scene3d -> animation`, `scheduler -> scripts`).
**Tamanho:** 20 arquivos com troca de poucas linhas, mais um programa e o teste dele. **Risco:** baixo; o cuidado é a fila estar parada na troca.
**Pronto quando:** o retrato repete igual, acusa a mudança proposital, e o conferidor passa.

### Etapa 2. Setas da API

**Objetivo.** Que mexer num assunto não alcance a API quase inteira.

| Seta errada | Corte |
|---|---|
| Arquivos soltos → Edição, pelo aviso de fonte | `MissingFont` sai de `Editing/SequenceTextWarnings.cs` para `Services/CutFontWarning.cs`. `InstalledFonts` sai de `Editing/FontMetrics.cs` para `Services/InstalledFonts.cs`, junto com `Unreadable`, de que ela depende. `EditDocument` e os registros dele saem de `EditRevisionService.cs` para `EditDocument.cs` |
| Arquivos soltos → Edição, por «quem pediu» | `ApiClient`, `EditorClient`, `ClientHeader` e `ClientOf` saem de `EditorActivityService.cs` para `Services/RequestClient.cs` |
| Modelos → arquivos soltos | `CaptionStyles.cs`, `ClipAppearance.cs`, `PipelineTimings.cs` e o registro `DownloadProgress` vão para `Models/`: só dependem dos modelos. A classe `TranscriptionJob` vira `TranscriptionJobRunner`, porque o conferidor a confunde com o campo do mesmo nome |
| Roteiro → Narração | `NarrationEngines.cs` e `NarrationVoiceProfileDocument` vão para `Services/NarrationVoices/`, usada pelos dois. `library/exporters/voices.py` lê o arquivo no endereço novo |
| Core: transcrição → animação | O limite de 80 letras vira uma constante em `Transcripts/`; `AnimationCaptionFix` e `ScriptSpelling` leem dela |

O namespace acompanha a pasta, como em toda a casa. Nenhuma entidade do banco muda de lugar, então não há migração.

**Prova.** `run_tests.py api core library`. A criar, no primeiro commit: um teste que lista todas as rotas com o método e o formato da resposta e compara com um texto gravado antes. Já existem os 51 comandos gravados em `Fixtures/sequence-record` e os testes de fronteira da cor, do áudio e dos módulos, que têm de passar só com endereço ou nome trocado.
**Some da lista:** 4 círculos do C#: soltos com Edição, soltos com Modelos, Narração com Roteiro, e Animação com Transcrição no Core.
**Tamanho:** 40 arquivos existentes e 11 novos; perto de 400 linhas mudam de lugar, sem mudar de conteúdo. **Risco:** baixo; o compilador acusa quem ficou para trás.
**Pronto quando:** os 4 círculos sumiram e a lista de rotas saiu igual.

### Etapa 3. Módulo de mídia

**Objetivo.** As ferramentas de vídeo, de gravação segura e de cache param de morar no anúncio.

**A casa nova:** a pasta `media/`, pacote Python na raiz, como `audio/`. O nome não bate com nenhum pacote instalado. Só usa a biblioteca do Python e o numpy. Não importa o anúncio nem a fila, e isso é conferido.

| Hoje, em `verticalad/scripts/comum/` | Vai para | O que fica no anúncio |
|---|---|---|
| `media_tools.py` (103 linhas) | `media/media_tools.py` | Nada. `run()` hoje chama `adcolor` para trocar os textos `<cor-…>`. Passa a ter um registro: `adcolor` se inscreve ao ser importado |
| `safe_write.py` (45) | `media/safe_write.py` | Nada |
| `media_cache.py` (460) | `media/media_cache.py` | O relatório do que foi reaproveitado (`note`, `summary_lines`, `reuse_scope`) e as entradas de palavras (`WORDS_VERSION` e as leituras delas), num arquivo novo do anúncio |
| `build_cache.py` (93) | `media/keys.py`: `file_stamp`, `tool_stamp`, `input_key`, `content_hash` | `StageReceipt`, `workspace_lock`, `code_digest`, `other_code`, `tree_content` |
| `module_home.py` (98) | `media/checkout.py`: só o achar a cópia principal | O resto |

**Cuidados**
- `media_cache.py` acha a raiz contando pastas (`parents[3]`). No lugar novo é `parents[1]`. Se errar, os caches antigos deixam de ser achados, sem aviso.
- A pasta `~/.cache/clipforge/vertical-ad/` e a variável `CLIPFORGE_VA_CACHE_DIR` ficam com o nome antigo de propósito.
- Quem usa troca só a linha de import (`from media import media_tools`). O corpo não muda, e os testes que trocam peças continuam valendo.
- Quem recebe a cor precisa importar `adcolor` antes de rodar um filtro com `<cor-…>`. Fazer `run()` recusar um texto desses sem ninguém inscrito, com teste, em vez de mandá-lo ao FFmpeg.
- A API copia estes arquivos para rodar o recorte e o enquadramento: ajustar `ClipForge.Api.csproj`, `PersonCutter.Files` (`SequencePerson.cs`) e `DetectorFiles` (`SequenceReframingRenderer.cs`). Com as chaves separadas da trava, os cinco programas da fila saem da cópia.

**Prova.** `retrato_modulos.py confere`: `chaves` e `pessoa` iguais. `run_tests.py vertical-ad worker library`, com atenção a `test_code_in_keys.py` (os resumos «OF_ALWAYS» não mudam), `test_shared_cache.py`, `test_safe_write.py` e `test_build_incremental.py`. Para a cópia da API: `test_person_matting.py::test_the_application_carries_every_file_the_program_loads` e `SequenceReframingScriptsTests`. Remontar um anúncio de teste já montado: tudo reaproveitado.
**Some da lista:** 23 usos. A ligação `backend -> scheduler` fica só com a tabela de memória.
**Tamanho:** 799 linhas nos cinco arquivos divididos; 152 linhas de import em 85 arquivos (50 de programa, 35 de teste). **Risco:** médio, pela quantidade e pelo cache.
**Pronto quando:** nenhuma chave mudou, nenhum arquivo do anúncio tem cópia do que saiu, e o conferidor recusa `media` usando `verticalad`.

### Etapa 4. Pessoa e áreas da tela

**Objetivo.** O recorte da pessoa e o rosto vão para `media/`. As áreas cobertas pelos aplicativos vão para `formats/`, que já é a casa dos tamanhos de tela.

| Hoje | Vai | Fica no anúncio |
|---|---|---|
| `recorte/matte.py` (772 linhas) | `media/matte.py`: rede, modelo, chaves, cache, leitura da pasta, foto | No mesmo endereço, o comando: `main`, `preview`, `--edit`, a vez na máquina. Assim o comando citado nas Skills não muda |
| `comum/face.py` (983) | `media/face.py`: achar o rosto, faixa de imagens, movimento da boca | O que lê o `edit.json`: `edit_face_to_raw`, `normalisation`, `pick_take`, `face_from_edit`, a parte de `resolve_face` que recebe o anúncio, e o comando |
| `comum/zones.py` (189) | `formats/zones.py`, inteiro: não importa nada | Nada |

**Cuidados**
- `MATTE_VERSION`, `PREVIOUS_VERSIONS`, `JOB_KIND` e as pastas do modelo não mudam. `find_model` também procura na cópia principal: conferir o endereço antigo.
- `frames.js` e `probe.js` citam `zones.py` num comentário. **Não tocar neles:** o conteúdo dos dois entra na chave dos quadros da interface. O nome do arquivo continua verdadeiro.
- `scene3d/lint/geometry.py` abre `zones.py` por caminho: passa a importar `formats.zones`. `animation/tests/captions.test.ts` lê o arquivo por caminho: trocar.
- `worker/matting/person.py` e `worker/reframing/detect.py` importam de `media`. Na API, a cópia do recorte cai de 14 arquivos para 8.
- `test_zones.py` vai para `scripts/tests/`, onde já está o teste dos formatos.

**Prova.** `confere`: `pessoa` e `chaves` iguais. `run_tests.py vertical-ad worker scene3d animation`, com atenção a `test_matte.py`, `test_layer_matte.py`, `test_face.py`, `test_face_detector.py`, `test_scene3d_mattes.py`, `test_lint.py` e `captions.test.ts`. Na API, `SequenceReframingScriptsTests`.
**Some da lista:** 13 usos. As ligações `worker -> verticalad` e as cópias da API acabam.
**Tamanho:** 1.944 linhas nos três arquivos; 36 linhas de import em 32 arquivos. **Risco:** médio.
**Pronto quando:** um recorte já pronto é achado pela mesma chave, e a API, o worker e o 3D não abrem o anúncio para isso.

### Etapa 5. Anúncio e Cenário 3D por uma porta de cada lado

**Objetivo.** Hoje, tirando o que sai nas etapas 3 e 4, o 3D ainda usa 14 nomes do anúncio por `adlink` e tem um desvio que não passa por ele. O anúncio abre quatro peças de dentro do 3D.

**O que fazer**
- **Porta do anúncio:** `verticalad/scripts/montagem/for_scene3d.py`. Entrega ao 3D só o que ele usa: ler o anúncio, plano de camadas, cor, regras da cor, sombra, luz, câmera, legenda (`capface`, `capgroups`, `capcontrast`), fala e filtros da placa. Abre cada peça só quando pedida, como `adlink` faz hoje, para os comandos do 3D não ficarem mais lentos.
- **Porta do 3D:** `scene3d/for_ad.py`, com `validate_file`, `load_edit`, `layer_gain`, `layer_zoom`, `credit_entries`, `scene_asset_ids` e `write_credits`. Usada por `scene3d_source.py` e `scene_move.py`. O render continua pelo comando `-m scene3d.render`.
- `scene3d/person/adlink.py` passa a ser o único arquivo do 3D que conhece a porta do anúncio. `checks/caption.py` deixa de mexer no caminho de import. O que virou de `media` e `formats` é importado direto.
- `_lead_frames` existe igual em `scene3d/person/footage.py` e `recorte/layer_matte.py`: fica no anúncio e passa pela porta.
- `scene3d/builder` não muda, então `BUILDER_VERSION` fica.

**Prova.** `confere`: `cenario` e `pessoa` iguais. `run_tests.py scene3d vertical-ad`. No fim, os testes do Blender descritos na Skill `clipforge-scene3d`, um por vez e com a máquina parada: a imagem sai igual e, na segunda vez, vem toda do cache.
**Some da lista:** 19 usos. A linha do círculo `scene3d <-> verticalad` fica, com um «why» de cada lado (decisão 4).
**Tamanho:** 26 arquivos existentes e 2 novos, quase tudo troca de quem chama. **Risco:** médio.
**Pronto quando:** cada lado só aparece do outro pela porta.

### Etapa 6. Carrossel

Vale se a decisão 2 for **a**.

**Objetivo.** O que desenha o carrossel sai do anúncio e da tela. A prévia e o vídeo continuam usando o mesmo desenhista.

| De | Para |
|---|---|
| `verticalad/renderer/motion.cjs` (202 linhas), `svg.cjs` (71) | `carousel/` |
| `frontend/src/motion/canvas.mjs` (307), `canvas.d.mts` (21) | `carousel/` |
| `verticalad/tests/revisao/test_motion_carousel.py` (280) | `carousel/tests/`, sem pegar o navegador de `test_probe.py` |

**Quem se ajusta:** `MotionTools.cs`; `MotionEditor.tsx`, `MotionPreview.tsx` e `MotionScenes.tsx`; `frontend/vite.config.ts` (deixar ler a pasta) e `folderBoundary.test.ts` (a pasta `motion` pode ler `carousel`); `MotionRenderingTests.cs`; o comentário do desenhista congelado em `Fixtures/`. A coordenação põe `carousel` em `NODE_FOLDERS` (`scripts/commit_checkout.py`), no `README.md` e no mapa de testes, com suíte própria.
**A peça que controla o Chrome:** `carousel/package.json` com a mesma versão, 23.11.1. A instalação espera a decisão 3.

**Prova.** `confere`: `carrossel` com cada PNG igual. `run_tests.py frontend motion-composer`, a suíte nova e, na API, `MotionRenderingTests`, que já compara com o desenhista congelado. Abrir a tela do carrossel e ver a prévia.
**Some da lista:** 3 usos e a ligação `backend -> frontend`.
**Tamanho:** 881 linhas mudam de lugar; 8 arquivos se ajustam. **Risco:** baixo.
**Pronto quando:** nem o anúncio nem a tela têm código que desenha carrossel.

### Etapa 7. Peças comuns da API

**Objetivo.** Doze pastas usam a produção narrativa, e várias só por causa de quatro ou cinco peças que são de todos. E os 49 arquivos soltos misturam o motor da fila com o resto.

| Pasta nova | O que entra |
|---|---|
| `Services/Base/` | `Infrastructure.cs`, `ProcessTreeKiller.cs`, `JsonFile.cs`, `VerifiedFile.cs`, `FfmpegProgress.cs` e, vindos de `Production/`: `ProductionRequestException`, `ProductionJson`, a soma do conteúdo (`GetHash`), `IsIdentifier` e `ProductionEditorialHttp` |
| `Services/Jobs/` | `JobQueue.cs`, `JobDefinition.cs`, `JobTurn.cs`, `JobBar.cs`, `JobWaitReasons.cs`, `JobResourcePolicy.cs`, `JobEndpoints.cs` e `DownloadProgressStore`, que hoje está no fim de `YoutubeDownloadService.cs` |

- As classes ficam com o nome de hoje. Trocar o nome de `ProductionRequestException` mexeria em 36 arquivos sem ganho.
- O namespace acompanha a pasta, com uma linha `global using` por pasta em `GlobalUsings.cs`, na API e nos testes. Assim quem usa não é tocado.
- `Production` fica com o que é dela: projeto, briefing, idiomas, autor.
- Se uma peça de `Base` precisar de um assunto, ela não é de `Base`: fica fora, e o conferidor mostra.
- Os outros arquivos soltos ficam onde estão (parte 6).

**Prova.** `run_tests.py api`, a lista de rotas da etapa 2 igual, e os testes de fronteira.
**Some da lista:** a ligação com `Production` nas pastas que só queriam as peças comuns. Nenhum círculo novo.
**Tamanho:** 32 arquivos existentes; 13 mudam de pasta. **Risco:** baixo.
**Pronto quando:** cor, Edição e Radar não usam mais `Production`.

### Etapa 8. Biblioteca e anúncio

**Objetivo.** Um para de abrir o outro por dentro.

- **Anúncio → biblioteca.** `sfxfile.py` pede a ficha pelo comando `python -m library list --json`, que já existe e a API já usa. Uma chamada por montagem, guardada na memória. As mensagens de recusa (sem dono, sem licença) ficam iguais.
- **Biblioteca → anúncio.** Quem desenha a prévia é o anúncio: `library/previews/verticalad_page.py` (103 linhas) e `verticalad_samples.js` (36) vão para `verticalad/scripts/revisao/`, como comando. `library/previews/verticalad.py` só o chama. A chave das prévias tem de dar o mesmo valor, para nenhuma ser redesenhada.
- `library/paths.py` passa a usar `media/checkout.py` para achar a cópia principal: um dos quatro lugares a menos.

**Prova.** `confere`: `biblioteca` igual. `run_tests.py library` e `vertical-ad -- test_sfx_file.py`. `python -m library previews --dry-run` não pode pedir prévia nova.
**Some da lista:** 9 usos. O círculo `library <-> verticalad` fica, só por comando.
**Tamanho:** 8 arquivos existentes. **Risco:** baixo.

### Etapa 9. Navegador

**Objetivo.** Uma lista só de onde procurar o Chrome ou o Edge: `media/browsers.json`, lida por `media/browser.cjs` e `media/browser.py`.

- Entram: `motion.cjs` e `svg.cjs` (já em `carousel/`), `frames.js`, `site.cjs`, `capfit.js`, `determinism.cjs`, `covers/cover.js`, `ui_frames.py` e `ilustracao.py`, da Skill do carrossel.
- A ordem é a de hoje, com `CHROME_PATH` primeiro. O Chrome de 32 bits, que só dois procuram, entra no fim.
- Muda de propósito: `ilustracao.py` passa a respeitar `CHROME_PATH`, que hoje ignora.
- Os testes do anúncio usam a mesma lista, por `conftest.py`.
- O motor de animação fica fora: tem navegador próprio, com versão fixa.

**Prova.** Um teste em que cada programa escolhe o mesmo navegador de antes. Quadros da interface e capa iguais byte a byte, com `test_determinism.py` e `test_cover.py`. Uma marca em `resources` recusa lista nova.
**Tamanho:** 20 arquivos existentes, com 10 a 15 linhas em cada programa. **Risco:** baixo, com o custo da decisão 6.

### Etapa 10. Fecho

É da coordenação, depois da última onda.

- **Testes por pasta na API (pendência 231).** Regras no mapa para `Narration`, `Motion`, `Library`, `Opportunities`, `Radar`, `Sources`, `Timeline` e `Publication`: na simulação, cada uma chama de 1 a 13 arquivos de teste, de 132. Antes de ligar, provar cada regra: um erro proposital na pasta tem de ser pego pelos testes escolhidos. O `--full` continua rodando tudo.
- **`boundaries.json`:** nenhuma ligação com «debt»; portas de `media`, `carousel`, `verticalad` e `scene3d`; marcas contra segunda lista de navegador, segundo carregador da rede de recorte e segundo detector de rosto.
- **Documentação:** `docs/index.html#arquitetura-fronteiras` e as seções que citam os arquivos movidos; mapa do repositório no `AGENTS.md`, que tem limite de 200 linhas e já está nelas: duas linhas entram e duas saem; `README.md`; `CHANGELOG.md` das Skills tocadas. A pendência feita sai da lista.
- **Retirar o retrato:** depois do último `confere`, em que só podem restar diferenças dos casos de `EXPECTED`, cada uma julgada por escrito, saem do repositório `scripts/retrato_modulos.py`, `scripts/retrato/`, o teste deles e a linha em `skills/internas.json`.
- **Outras máquinas:** depois de receber a versão, instalar a peça do carrossel (decisão 3). Os caches continuam valendo.

### Etapa 11. Documentação revista e diagrama dos módulos

Pedido do usuário em 29/12/2026: «eu quero que a documentacao do projeto seja revista, acho que esta desatualizada e esta faltando diagramas. Quero principalmente o diagrama dos modulos e seu inteiror e como conversam. Seria legal se fosse tipo, eu posso clicar no balao do fluxograma e ele expande e mostra aonde conecta e tudo mais.» Vem depois da etapa 10 e das etapas da Edição que entrarem na mesma entrega, para descrever o sistema como ficou.

**O diagrama, no começo de `docs/index.html#arquitetura`**
- Um balão por módulo, com nome, ícone e uma frase do que ele faz. As linhas dizem quem usa quem.
- Clicar num balão o abre no lugar: as partes de dentro, o que cada uma faz, por onde os outros entram (as portas) e as ligações dele, com o motivo de cada uma em palavras simples. O resto fica apagado. Clicar numa ligação leva ao módulo do outro lado; clicar fora ou Esc volta.
- Também pelo teclado e no celular. Endereço próprio por módulo, para mandar o link de um deles aberto. Sem JavaScript, a mesma informação aparece em lista.
- Sai do código, não da mão: os módulos, as portas, as ligações e os motivos vêm de `scripts/boundaries.json` e da leitura de `scripts/boundaries.py`. Um comando refaz o desenho, e um teste reprova quando ele ficou velho. O que a lista ainda não tem (a frase e as partes de cada módulo) entra nela, ao lado do módulo.
- Uma página só, escura, sem nada baixado da internet, com o desenho dos outros diagramas da documentação.

**Outros desenhos, só onde ajudam:** o caminho de um vídeo da entrada à entrega, a fila de trabalhos, a Edição (tela, versão gravada, prévia e render) e o anúncio vertical.

**A revisão**
- Cada capítulo de `docs/index.html` conferido com o código: o que mudou se corrige, o que não existe mais sai, o que falta entra. Já se sabe de um: o título «Oito módulos, cada um com um ofício».
- Também `README.md`, os guias das pastas, `AGENTS.md` e `docs/funcionalidades_edicao_casos_de_uso.md`. Pasta vazia e texto repetido saem, com a lista mostrada antes ao usuário.
- Onde der, a conferência vira teste: arquivo, comando, rota e contrato citados existem.

**Pronto quando:** alguém que nunca viu o sistema entende pelo diagrama o que cada módulo faz e com quem fala, e o usuário aprova o desenho por uma prova na tela antes de o resto ser desenhado.

## 5. O paralelismo

### Quem depende de quem

```
1 ─┬─ 2 ── 7 ───────────────┐
   ├─ 3 ─┬─ 4 ── 5 ─────────┤
   │     ├─ 8 ──────────────┼── 10
   │     └─ 9 (depois de 4 e 6)
   └─ 6 ───── 9 ────────────┘
```

**Caminho mais longo:** 1 → 3 → 4 → 5 → 10. São passos em fila porque mexem nos mesmos arquivos: 28 em comum entre 3 e 4, 3 entre 4 e 5. É também onde está o trabalho pesado, então a frente da mídia começa primeiro e nunca espera.

### As ondas

| Onda | Frente A | Frente B | Pesado da onda |
|---|---|---|---|
| 0 | Etapa 1, um agente só | | Fila parada na troca da trava |
| 1 | Etapa 3 | Etapa 2 | Suíte inteira do anúncio |
| 2 | Etapa 4 | Etapa 7 | Suíte do anúncio e recorte |
| 3 | Etapa 5 | Etapa 6 | Blender, só da frente A |
| 4 | Etapa 8 | Etapa 9 | Quadros da interface |
| Fecho | Etapa 10, coordenação | | `--full` |

**Terceiro agente, só no sinal verde do `agent_folder.py`:** a etapa 6 pode entrar já na onda 2, e a 8 e a 9 na onda 3. Aí são três ondas em vez de quatro. O caminho mais longo não encurta, então o ganho é pequeno.

**Se a decisão 2 for «deixar como está»:** a etapa 6 sai, a 8 sobe para a onda 3, e a 9 aponta para os dois arquivos no endereço de hoje.

### A conta: quem mexe em quê

As listas foram geradas do código: quem importa cada peça, mais quem cita o caminho dela. «Em comum» é a interseção das listas da parte 8.

| Onda | Par | Arquivos de cada um | Em comum |
|---|---|---|---|
| 1 | 2 e 3 | 51 e 103 | 0 |
| 2 | 4 e 7 | 49 e 35 | 0 |
| 3 | 5 e 6 | 28 e 21 | 0 |
| 4 | 8 e 9 | 10 e 25 | 0 |
| 2, com três | 4, 6 e 7 | 49, 21 e 35 | 0 nos três pares |
| 3, com três | 5, 8 e 9 | 28, 10 e 25 | 0 nos três pares |

Pares que **não** podem andar juntos: 1 e 3 (2 arquivos), 2 e 7 (8), 3 e 4 (28), 3 e 5 (4), 3 e 8 (2), 3 e 9 (5), 4 e 5 (3), 4 e 9 (3), 6 e 9 (3).

**Quem prepara cada onda refaz a conta** no código do dia, antes de abrir as pastas. Se um arquivo aparecer nas duas listas, a frente B espera.

**Arquivos reservados.** Dentro de `backend/`, sete arquivos não são da frente da API:

| Arquivos | Dono |
|---|---|
| `ClipForge.Api.csproj`, `SequencePerson.cs`, `SequenceReframingRenderer.cs`, `SequenceReframingScriptsTests.cs` | Etapas 3 e 4 |
| `MotionTools.cs`, `MotionRenderingTests.cs`, `motion-canvas-b0ac54a.mjs` | Etapa 6 |

O `.csproj` pega arquivos novos sozinho, então as etapas 2 e 7 não precisam dele.

### Os arquivos que todos disputam

Um dono só: a coordenação. São `scripts/suite_map.py`, `scripts/boundaries.json`, `scheduler/job-resources.json`, `scripts/test-time/exceptions.json`, `scripts/commit_checkout.py`, `AGENTS.md`, `README.md`, `docs/index.html`, `docs/pendencias.md` e `skills/internas.json`, a lista dos programas que nenhuma Skill ensina, cujas chaves são caminhos: as etapas 6 e 8 mudam `motion.cjs`, `svg.cjs` e `verticalad_page.py` de pasta. Nenhum está na lista de uma etapa; foi conferido.

1. **Cada frente escreve só as suas linhas** de `boundaries.json`, `suite_map.py`, `commit_checkout.py` e `skills/internas.json`, no mesmo commit que muda o lugar da peça. Assim cada commit passa sozinho, com o conferidor em «ok». Uma porta só se abre com o motivo em «why», e uma dívida nova é erro da frente.
2. **Os outros continuam só da coordenação:** `job-resources.json`, `exceptions.json`, `AGENTS.md`, `README.md`, `docs/index.html` e `docs/pendencias.md`. A frente entrega o texto pronto.
3. **Na entrega**, a frente informa: as linhas que tirou e pôs, os testes que mudaram de lugar, os trechos da documentação que ficaram velhos e as suítes que rodou.
4. **Ao juntar**, uma frente por vez com `git merge --no-ff`. A coordenação lê essas linhas, roda o conferidor e a suíte `scripts`, e só então junta a segunda.

`job-resources.json` não muda de regra: os nomes de trabalho ficam. Só o texto que cita `renderer/motion.cjs` é corrigido.

### A máquina

- **Blender:** um por vez, só na etapa 5, só por `python -m scene3d.render`. Nenhuma outra frente mede tempo nessa hora.
- **Suíte do anúncio:** é a mais longa das rápidas. As etapas 3, 4, 5 e 9 precisam dela ao entregar. Com dois agentes, nunca caem na mesma onda. Com três, a 5 e a 9 caem: a segunda espera a primeira terminar.
- **`--full`:** um por onda, com as duas frentes juntas e ninguém escrevendo.

### O validador

Não escreve e não recebe a opinião de quem fez, só o código e este plano. Entra duas vezes por onda: em cada entrega e no conjunto, antes do `--full`. Confere:

- o retrato igual, rodado por ele;
- o que saiu do lugar antigo não ficou em cópia;
- a diferença é só mudança de endereço, linha a linha nos arquivos movidos (`git diff -M --color-moved`);
- nenhum teste ficou mais fraco ou sumiu: comparar a contagem antes e depois;
- as portas não viraram «tudo liberado».

O que ele acha é corrigido por quem fez, na mesma onda.

## 6. O que não fazer agora

| O que | Por quê |
|---|---|
| Separar de vez o anúncio e o 3D | Pede um contrato novo, com a pessoa descrita num arquivo. O 3D precisa mesmo ler o anúncio (decisão 4) |
| Mover o leitor do `edit.json` (`adlib.py`) | É do anúncio. Tem 40 programas e 55 testes que o usam |
| Juntar o guardador repetido da produção narrativa (achado 9) | Mexe em transação do banco, e nenhum defeito foi achado. Vale quando alguém for trabalhar ali |
| Desfazer Cor com Edição, na API e no Core | A cor usa as regras de quadro-chave da Edição em cerca de 20 arquivos, e a fronteira já é conferida nome a nome |
| Arrumar os outros arquivos soltos da API por assunto | Depois da etapa 7 eles não prendem ninguém. Mudar por estética só atrapalha o histórico |
| Dividir os arquivos grandes (pendência 243) | Já decidido: só quando alguém mexer neles |
| Tirar os atalhos dos endereços antigos (pendência 77) | Depende de atualizar as outras máquinas. Até lá, o círculo da Skill com o anúncio fica |
| Os círculos de dentro do pixel art e do 3D, e a sombra em dois lugares (pendência 188) | Não atravessam módulo. A sombra mexe na imagem aprovada |
| Uma resposta só para «qual é a cópia principal» | A fila e os testes têm de funcionar sozinhos. A biblioteca e a mídia passam a dividir uma |
| Igualar qualquer coisa que mude imagem ou som | Não é arrumação, é escolha do usuário |

Os outros quatro círculos entre módulos também ficam, por estarem certos: a API pede a lista à biblioteca, que lê as vozes na API; a API pede a música ao anúncio, que usa a cor do Core; biblioteca e anúncio se chamam por comando; Skill e anúncio, pela pendência 77.

## 7. Se quiser parar no meio

Cada onda termina na `main`, com o seu ok, inteira: sem endereço duplo, sem atalho e com o conferidor em dia.

| Parar depois de | O que você já tem | O que falta |
|---|---|---|
| Onda 0 | Prova pronta. 72 usos errados caem para 67 | Tudo o mais |
| Onda 1 | O pior da API resolvido, e as ferramentas de mídia na casa delas. Sobram 44 | O recorte e o rosto continuam no anúncio |
| **Onda 2** | **O anúncio deixa de guardar ferramenta de todos. Sobram 31** | 3D, carrossel, biblioteca |
| Onda 3 | 3D e carrossel resolvidos. Sobram 9 | Biblioteca e navegador |
| Onda 4 e fecho | Zero | Nada deste plano |

Se for para parar cedo, a onda 2 é o melhor lugar. O item da etapa 10 sobre testes por pasta na API pode ser feito já depois da onda 1, porque só depende da etapa 2.

**Se uma etapa der errado,** o ramo dela é deixado de lado e a `main` não muda. Diferença no retrato para a etapa: ou se acha a causa, ou o lote volta. Nunca se grava um retrato novo por cima para fazer passar.

## 8. Lista de arquivos de cada etapa

«+» marca arquivo novo. Os da coordenação não aparecem.

**Etapa 1.** `scheduler/`: `jobqueue.py`, `whisper_lock.py`, `scheduler.py`, `job_memory.py`, `measure_window.py`; `scheduler/tests/`: `test_job_memory.py`, `test_measure_window.py`, `test_render_queue.py`. `scripts/`: `deliveries.py`, `dev_server.py`, `full_alone.py`, `run_log.py`, + `retrato_modulos.py`; `scripts/testrunner/`: `copies.py`, `lanes.py`, `outputs.py`, `timing.py`; `scripts/tests/`: `test_commit_checkout.py`, + `test_retrato_modulos.py`. `verticalad/scripts/comum/build_cache.py`, `verticalad/tests/montagem/test_build_turns.py`, `scene3d/bench/runner.py`.

**Etapa 2.** Em `backend/src/ClipForge.Api/`:
- raiz e `Models/`: `ClipForgeServices.cs`, `Entities.cs`, `NarrationEntities.cs`, + `CaptionStyles.cs`, + `ClipAppearance.cs`, + `PipelineTimings.cs`
- `Services/`: `EditRevisionService.cs`, `ClipEndpoints.cs`, `YoutubeDownloadService.cs`, `CaptionStyles.cs`, `ClipAppearance.cs`, `PipelineTimings.cs`, `JobQueue.cs`, `JobEndpoints.cs`, `TranscriptionJob.cs`, + `EditDocument.cs`, + `CutFontWarning.cs`, + `InstalledFonts.cs`, + `RequestClient.cs`
- `Services/Editing/`: `SequenceTextWarnings.cs`, `FontMetrics.cs`, `EditorActivityService.cs`, `SequenceAss.cs`, `SequenceAssemblyService.cs`, `SequenceEndpoints.cs`, `SequenceMontageService.cs`
- `Services/Narration/`, `Services/Scriptwriting/` e + `Services/NarrationVoices/`: os que usam `NarrationEngines` ou `NarrationVoiceProfileDocument`

E mais: em `ClipForge.Core/`, `Transcripts/ScriptSpelling.cs`, + `Transcripts/CaptionText.cs`, `Animation/AnimationDocumentValidation.CaptionFixes.cs`; em `ClipForge.Api.Tests/`, `MachineSchedulerProtocolTests.cs`, `NarrationServiceTests.cs`, `NarrationWorkerGpuTests.cs`, `TimelineServiceTests.cs` e o teste novo das rotas; `library/exporters/voices.py`. O compilador pode pedir um `using` em outros arquivos de `backend/`: pode, menos nos sete reservados.

**Etapa 3.**
- + `media/`: `__init__.py`, `media_tools.py`, `safe_write.py`, `media_cache.py`, `keys.py`, `checkout.py`
- `verticalad/scripts/comum/`: `adcolor.py`, `adlib.py`, `build_cache.py`, `face.py`, `media_cache.py`, `media_tools.py`, `migrate_edit.py`, `module_home.py`, `safe_write.py`, + `reuse_report.py` (o relatório do reaproveitamento)
- `legenda/`: `capface.py`, `safearea.py`; `trilha/music.py`
- `material/`: `bounds.py`, `gaze.py`, `ingest.py`, `paperedit.py`, `sample_ad.py`, `sheet.py`, `speakers.py`, `sync.py`, `takes.py`
- `montagem/`: `ad_delivery.py`, `ad_files.py`, `ad_sound.py`, `base_stage.py`, `build.py`, `build_stages.py`, `buildplan.py`, `cached_blocks.py`, `compose_stage.py`, `final_video.py`, `layer_plan.py`, `overlay_folder.py`, `pagetext.py`, `range_preview.py`, `scene3d_source.py`, `sfxfile.py`, `site_source.py`, `speed_ramp.py`, `take_plates.py`, `take_speech.py`, `ui_frames.py`, `words_stage.py`
- `recorte/`: `cover_frames.py`, `layer_matte.py`, `layout_test.py`, `matte.py`, `plate.py`; `revisao/`: `caption_options.py`, `color_preview.py`, `preview.py`, `review.py`
- `verticalad/tests/`: os 35 que importam as quatro peças, contando `conftest.py` e `plate_commands.py`
- `worker/matting/person.py`, `worker/reframing/detect.py`, `worker/tests/test_person_matting.py`, `scene3d/person/adlink.py`, `library/previews/verticalad_page.py`, e na API os quatro reservados às etapas 3 e 4

**Etapa 4.**
- + `media/matte.py`, + `media/face.py`, + `formats/zones.py`, + `scripts/tests/test_zones.py`
- `verticalad/scripts/`: `comum/face.py`, `comum/zones.py`, `legenda/capface.py`, `legenda/safearea.py`, `material/gaze.py`, `material/speakers.py`, `material/sync.py`, `material/takes.py`, `montagem/layer_plan.py`, `montagem/overlay_folder.py`, `montagem/scene3d_source.py`, `recorte/cover_frames.py`, `recorte/layer_matte.py`, `recorte/matte.py`, `revisao/preview.py`, `revisao/review.py`
- `verticalad/tests/`: os 17 que importam as três peças
- `scene3d/person/adlink.py`, `scene3d/lint/geometry.py`, `scene3d/tests/test_lint.py`, `animation/tests/captions.test.ts`, `animation/src/lint/math.ts` (só o comentário), os três do `worker` e os quatro da API, como na etapa 3

**Etapa 5.** + `scene3d/for_ad.py`, + `verticalad/scripts/montagem/for_scene3d.py`. `scene3d/`: `author/__init__.py`, `boards/run.py`, `checks/{caption,feet,matte}.py`, `person/{adlink,colour,composite,fit,footage,pilot,recording,stance,synthetic}.py`, `preview/moments.py`, `tests/{person_piece,test_author,test_boards,test_checks,test_e2e_skill,test_feet}.py`. `verticalad/`: `scripts/montagem/scene3d_source.py`, `scripts/montagem/scene_move.py`, `scripts/recorte/layer_matte.py`, `tests/montagem/test_scene3d_source.py`, `tests/montagem/test_scene_move.py`.

**Etapa 6.** + `carousel/`: `README.md`, `motion.cjs`, `svg.cjs`, `canvas.mjs`, `canvas.d.mts`, `package.json`, `package-lock.json`, `tests/test_motion_carousel.py`. Saem ou se ajustam: `verticalad/renderer/motion.cjs`, `verticalad/renderer/svg.cjs`, `verticalad/tests/revisao/test_motion_carousel.py`; `frontend/src/motion/`: `canvas.mjs`, `canvas.d.mts`, `MotionEditor.tsx`, `MotionPreview.tsx`, `MotionScenes.tsx`; `frontend/vite.config.ts`, `frontend/tests/folderBoundary.test.ts`; na API, os três reservados à etapa 6.

**Etapa 7.** Em `Services/`, os 12 arquivos soltos da tabela da etapa, + `Jobs/JobProgress.cs` e `YoutubeDownloadService.cs`; em `Production/`, `ProductionContracts.cs`, `ProductionArtifactStore.cs`, `ProductionEditorialHttp.cs`, `ProductionProjectService.cs`. Quem chama `GetHash` ou `IsIdentifier`: `NarrationService.cs`, `NarrationTests.cs`, `OpportunityRules.cs`, `OpportunityService.cs`, `VideoPlanService.cs`, `PublicationService.cs`, `RadarStore.cs`, `ResearchDossierService.cs`, `EnglishScriptService.cs`, `TimelineService.cs`, `VerticalAdEndpoints.cs`, `VerticalAdMusicService.cs`, `VisualAssetValidation.cs`. + `GlobalUsings.cs` na API e nos testes. Testes: `NarrationServiceTests.cs`, `TimelineServiceTests.cs`.

**Etapa 8.** `verticalad/scripts/montagem/sfxfile.py`, `verticalad/tests/montagem/test_sfx_file.py`, + `verticalad/scripts/revisao/library_page.py`, + `verticalad/scripts/revisao/library_samples.js`; `library/`: `__main__.py`, `paths.py`, `previews/verticalad.py`, `previews/verticalad_page.py`, `previews/verticalad_samples.js`, `tests/test_exporters.py`.

**Etapa 9.** + `media/`: `browsers.json`, `browser.cjs`, `browser.py`. `carousel/motion.cjs`, `carousel/svg.cjs`; `verticalad/renderer/`: `frames.js`, `site.cjs`, `capfit.js`, `determinism.cjs`; `verticalad/covers/cover.js`, `verticalad/scripts/montagem/ui_frames.py`, `skills/clipforge-motion-composer/scripts/ilustracao.py`, `MotionRenderingTests.cs`. `verticalad/tests/`: `conftest.py`, `quick_media.py` e os dez que têm a lista: `test_caption_fit.py`, `test_page_avoid.py`, `test_scenes.py`, `test_scenes_fitsafe.py`, `test_site_source.py`, `test_site_tools.py`, `test_cover.py`, `test_preview.py`, `test_probe.py`, `test_rhythm_beats.py`.

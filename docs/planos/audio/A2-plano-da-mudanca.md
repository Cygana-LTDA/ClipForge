# A2. Plano da mudança: todo o som num módulo só

**Feito em 29/12/2026.** Este arquivo fica como registro; o que vale hoje está em `docs/index.html#audio`. Em aberto, só a seção 3.2, que é do usuário.

Só leitura: nada foi movido, testado nem renderizado. Tamanhos: P (até um dia de trabalho de agente), M (alguns dias), G (o maior bloco). São estimativa minha, não medida.

**Decisão do usuário:** «O ideal é que mova tudo já, pra ficar no local correto e não bagunçar».
**Exigência principal:** «A ideia é deixar o sistema modular […] não posso deixar mais aparecer».

## Em dez linhas

1. Todo o código que **faz conta de som em Python** cabe em `audio/`. Som do pixel art, músicas, efeitos, gerador, análise, sincronia, mistura e narração mudam.
2. **«Tudo já» é possível sem deixar meio caminho:** uma branch só, com lotes como commits, que entra na `main` uma vez, com tudo mudado.
3. Uma regra decide cada peça: **quem conhece só som vai; quem conhece o documento do vídeo fica e chama o módulo.** Sem ela, `audio/` teria de importar o anúncio, e o espaguete só mudaria de endereço.
4. Por isso alguns arquivos são **divididos**, não movidos: `ad_sound.py`, `music.py`, `musicgen.py`, `speech.py`, `sfxfile.py`, `bgvoice.py`, `qc.py`, `voz.py`.
5. Sete peças seria erro mover inteiras (seção 2.1), com a prova de cada uma.
6. C# e React não vão para a pasta Python. Ganham **um lugar único cada**: `Services/Audio` + `Core/Audio`, e `frontend/src/audio`. Reescrever em Python não vale.
7. Mover não muda nenhum som. Unir cópias é outro passo; o que muda som aprovado está numa lista para ouvir (3.2).
8. Atalhos: **nenhum novo dentro do Git**. Só um antigo precisa de uma linha, e sai no lote 9.
9. A bagunça não volta com três coisas: lista de ligações permitidas, ordem interna sem círculo e detector de cópia nova (seção 7).
10. O começo (referência dos sons, esqueleto e fronteira) não depende das outras pesquisas.

## 1. Destino

### 1.1 A árvore

```text
audio/
  __init__.py        porta: funções prontas (medir, analisar, nivelar, misturar, gerar)
  oficina.py         porta de quem escreve som: base, compor, pista, notas
  __main__.py        porta por comando: python -m audio <comando>
  base/              sinal, WAV, FFmpeg, medidor, limitador, fita (blocos), erros
  analisar/          volume, batida e virada, sincronia, fala e silêncio, voz de fundo
  tratar/            receita de voz, lugar (sala, telefone), robô
  compor/            instrumentos, notas, partitura, contínuo, climas, peças, efeitos simples
  acervo/            sons/, musicas/, listas/, fichas e catálogo de faixas
  editar/            pista de efeitos, mistura voz+música+efeitos, corte, ajuste ao volume
  comandos/          o que __main__ chama
  narracao/          narração por IA: outro ambiente Python, isolada
  tests/             testes, fixtures e a referência dos sons
```

Nome `audio` na raiz: não achei outro pacote com esse nome. `scene3d/render/audio.py` é importado de forma relativa e não conflita.

### 1.2 Peça por peça: Python

«Prova» usa os códigos da seção 5. «Quem usa» conta arquivos de código fora dos testes.

**Do pixel art**

| Hoje | Vai para | Quem usa hoje | O que trava | Prova |
|---|---|---|---|---|
| `pixelstudio/som/base.py` (329) | `audio/base/sinal.py`, inteiro; dividir só no lote 8 | todo `som/`, os 11 arquivos de sons, `comandos/sons.py:17`, `comandos/voz.py:244`, trilha do HD | `sons.json`; medidor antigo até 3 min (`pixelstudio/som/base.py:208`, `pixelstudio/comandos/voz.py:205`) | R1 |
| `som/fita.py` (119) | `audio/base/fita.py` | `som/compor.py:29`, `compor_continuo.py:13`, `sons.py:17` | igual por blocos (`test_longo.py`) | R1 |
| `som/instrumentos.py` (625), `notas.py` (68), `pecas.py` (116) | `audio/compor/` | compor, 11 de sons, 3 músicas, HD | `sons.json` | R1 |
| `som/compor.py` (633), `compor_continuo.py` (194) | `audio/compor/partitura.py`, `continuo.py` | `sons.py`, HD | `sons.json`; processos paralelos importam pelo nome do módulo | R1 |
| `som/pista.py` (452) | `audio/editar/pista.py` | `compor.py:30`, `sons.py:17`, `voz.py:244`, HD | `sons.json` | R1 |
| `som/espaco.py` (166), `robo.py` (55) | `audio/tratar/lugar.py`, `robo.py` | `voz.py:225`, `:123` | `test_espaco.py`, `test_voz_lugar.py` | R2 |
| `acervo/sons/*.py` (11) e `listas/` (2) | `audio/acervo/sons/` | `acervo/__init__.py:7`, `pista.py:71`, HD | `sons.json`; ids gravados em `edit.json` (1.5) | R1 |
| `acervo/musicas/*.py` (3) | `audio/acervo/musicas/` | `sons.py:46-54`, HD | bloco `medido` das fichas; o texto `reuso.tema` cita o comando antigo | R1 |
| `comandos/sons.py` (132) | `audio/comandos/sons.py` | `verticalad/scripts/montagem/sfxfile.py:68`, README, Skill | nome do serviço na fila (1.6) | R1 |
| `comandos/voz.py` (395), **dividido** | `mixar`, `cortar`, `robo`, `le_som`, `volume` → `audio/`; `medir`, `versoes`, `falas_atual` ficam | `modelos/video.py:5`, `comandos/esqueleto.py`, histórias | `falas_atual` é importado por `video.py` de cada história | R2 |

**Do anúncio**

| Hoje | Vai para | Quem usa hoje | O que trava | Prova |
|---|---|---|---|---|
| `trilha/musicgen.py` (1.373), **dividido** | `audio/compor/climas.py`. Fica `edit_fit` (`:1170`), que lê `edit.json` | `music.py`, `trilha_clima.py`, `exemplo_carrossel.py` | notas de licença guardam o comando; WAV por semente | R3 |
| `trilha/music.py` (844), **dividido** | análise (`:104-489`) → `audio/analisar/batida.py`; catálogo (`:495-640`) → `audio/acervo/`. Fica `apply` (`:645-813`) | API (`VerticalAdMusicService.cs:362`), `musicgen.py`, `trilha_banco.py:57` | contrato do catálogo; a API chama este endereço | R4 |
| `trilha/track_catalog.py` (108) | `audio/acervo/catalogo.py` | `ad_sound`, `music`, `musicgen` | `clipforge.track-catalog` v1; lido também em C# | R4 |
| `montagem/ad_sound.py` (449), **dividido** | filtros e mistura (`:43-47`, `:70-81`, `:229-323`) → `audio/tratar/voz.py` e `audio/editar/mistura.py`. Ficam as etapas com `ed` e recibos | `ad_delivery`, `build`, `buildplan`, `compose_stage`, `review`, `music` | `SOUND_OF_ALWAYS` (`ad_sound.py:111`) é a impressão do **resultado**, não do arquivo: mover não a muda | R5 |
| `montagem/sfx.py` (125) | `audio/compor/efeitos_simples.py` | `ad_sound` | entra na mesma impressão | R5 |
| `montagem/sfxfile.py` (129), **dividido** | `read` (`:75`) → `audio/base/`. Fica quem lê a biblioteca e `ed` | `ad_sound` | trava de arquivo local (`:27`) vai junto | R5 |
| `montagem/bgvoice.py` (72), **dividido** | medida (`:27-51`) → `audio/analisar/`. Fica `caption_drops` (`:53`), que decide legenda | `words_stage`, `review` | — | R4 |
| `comum/speech.py` (163), **dividido** | WAV e envelope (`:20-88`) → `audio/base/` e `analisar/`. Fica Whisper e texto (`:91-163`) | 14 arquivos, entre eles `scene3d/person/adlink.py:44` | `WAV_OF_ALWAYS` (`take_speech.py:194`), também por resultado | R5 |
| `material/sync.py` (397) | `audio/analisar/sincronia.py` | só comando e teste | contrato `clipforge.vertical-ad-sync` mantém o nome | R4 |
| `revisao/qc.py`, **dividido** | `momentary`, `voice_music_gap`, `render_buses` (`:384-436`) → `audio/analisar/` | `review` | relatório de revisão | R4 |

**Dos outros**

| Hoje | Vai para | Quem usa | O que trava | Prova |
|---|---|---|---|---|
| `skills/clipforge-motion-composer/scripts/trilha_banco.py` (163), **dividido** | medir, cortar e nivelar (`:61-128`) → `audio/`. Fica o comando fino do carrossel | Skill, `test_cards_ilustrados.py` | teto próprio de 0,89 (`:35`) vira parâmetro | R6 |
| `trilha_clima.py` (51) | apaga: já é atalho de `musicgen --mood-file` | Skill, 1 teste | trocar a instrução | R3 |
| `motion_base.py:871-893` | chama o medidor do módulo | carrossel | leitura igual | R4 |
| `word_timing.py:128` (compositor de animação) | leitura de volume → `audio/analisar/` | compositor | — | R4 |
| `worker/narration/` (≈1.550 linhas) e `voicebase/` (≈2.980) | `audio/narracao/`, inteiro | `NarrationWorker.cs:82`, `scripts/setup-narration.ps1:90`, `clone_audition.py:40`, `corpus.py:24`, `textmetrics.py:18` | `PipelineVersion` não sobe; a chave da tomada não usa o caminho (`NarrationRendering.cs:238`) | R7 |

### 1.3 Testes, fixtures, Skills e telas

- **Testes que mudam:** do pixel art, `test_sons.py`, `test_longo.py`, `test_espaco.py`, `test_voz_lugar.py` e `sons.json`. Do anúncio, 8 arquivos de `tests/trilha` (os de `apply` ficam), `test_sfx.py`, `test_sync.py`. Do `worker`, os 11 de narração e de voz.
- **Testes que ficam:** `test_hd_por_dentro.py` (é da história), `test_code_in_keys.py`, `test_voice_sync.py`, `test_build_music_endings.py`. Eles provam o anúncio montado e são a melhor rede contra erro na mudança.
- **Fixture partilhada:** `music-anchor` fica no anúncio, porque o C# a lê (`scripts/suite_map.py:298`).
- **Skills:** mudam os comandos em vertical-ad, story-animation, motion-composer, narration-producer, animation-engine (`references/audio.md`) e animation-benchmarks. Uma Skill nova de áudio é opcional e só faz sentido depois do módulo.
- **Telas:** seção 2.3.

### 1.4 A história do HD

Só `pixelstudio/historias/shiva-hd-por-dentro/trilha.py:8-11` importa som, entre as histórias versionadas. A trilha **fica com a história**: ela usa os tempos do desenho (`:7`). Mudam quatro linhas de import, com o WAV provado por hash antes e depois. O vídeo entregue não é tocado.

Fora do Git, usam `som` a pasta de trabalho do HD (12 arquivos), `demo-gato-sumiu` e a prova «lugar da voz». Parecem trabalhos encerrados. `cachorro-na-parede` **não** usa: a busca acusava `from sombras`.

### 1.5 Biblioteca

- `library/exporters/pixelstudio.py:22-29` pede a lista ao estúdio. Entra um `library/exporters/audio.py`, e `tracks.py` e `voices.py` seguem como estão.
- **Os ids não mudam.** `pixelstudio/sound/trovao` está gravado em `edit.json` e é aceito pelo contrato em C# (`VerticalAdEditContract.cs:1616`) e em Python (`adlib.py:304`). Id é nome, não endereço. Mantê-lo dispensa atalho.
- `sfxfile.py:58` compara `module == "pixelstudio"` e muda junto.

### 1.6 O que mais prende

- **Desenhos guardados do pixel art.** A chave inclui os bytes de cada arquivo de `acervo/` que o vídeo importou (`pixelstudio/motor/render_.py:113-133`), até `acervo/__init__.py`. Tirar `som` e `musica` da linha 7 dele faz cada história redesenhar **uma vez**, se alguém a renderizar de novo. A imagem não muda; gasta tempo de máquina. Recomendo aceitar e fazer isso quando nenhuma história estiver em produção.
- **Recorte da pessoa.** `PersonCutter.Files` e `ClipForge.Api.csproj:27` copiam arquivos do anúncio, com `adpaths.py`. Ele não pode passar a **importar** `audio`, ou o recorte quebra onde não há repositório. O teste `test_person_matting.py:101` pega.
- **Fila.** O som usa o serviço `pixelstudio-final` (`voz.py:222`, `sons.py:74`). O nome fica estranho em `audio/`, mas trocar perde o que a fila aprendeu de memória. Mantenho na mudança; renomear pede medir de novo.
- **AGENTS.md** tem 200 linhas, e o limite é 200 (`scripts/check_skills.py:31`). Cada linha nova exige tirar outra.

## 2. O que não vai para a mesma pasta

### 2.1 Mover inteiro seria erro

A decisão é do usuário. O motivo é sempre o mesmo: a peça conhece o documento do vídeo.

| Peça | Evidência | Proposta |
|---|---|---|
| Etapas de `ad_sound.py` | `stage_audio(ed…)`, `audio_inputs(ed…)`, `music_filter(ed…)` (`:154-223`, `:377`) leem `edit.json`, tempos e recibos | Ficam no anúncio e chamam a mistura do módulo |
| `take_speech.py` (271) | É cache de **palavras** do Whisper por tomada; só o corte do WAV é som | Fica |
| `music.py apply` | Usa `ad_delivery`, `ad_timing`, `ad_sound` (`:711-713`) e troca o som de um anúncio pronto | Fica no mesmo endereço; a API não muda |
| `speakers.py` (quem fala) | Junta voz com rosto e olhar (`face`, `gaze`, `ingest`, `:51-53`) | Fica; se a medida de altura da voz servir a outros, ela sai depois |
| `scene3d/render/audio.py` (127) | Importa o validador e o codificador do 3D (`:22`, `:24`); monta o rascunho por tomada | Fica; pede a receita de volume ao módulo |
| `AnimationAudioMixer.cs`, `NarrativeRenderer.cs` | Recebem a composição da animação ou da narrativa | Ficam; usam leitor e regra comuns de `Services/Audio` |
| `sonify.ts` e `AnimationSonify.cs` | O tom nasce dos dados do gráfico e tem par em TypeScript, com fixture comum | Ficam no motor de animação |

Também ficam `normalize_audio.py` (etapa da bancada de vozes) e `scene3d/person/synthetic.py:189` (gera material falso de teste).

### 2.2 C#

**Lugar certo:** `ClipForge.Core/Audio` para contas e `ClipForge.Api/Services/Audio` para processos e arquivos. É o molde de `Core/Color` e `Services/Editing/Color` (`docs/index.html#cor-codigo`).

| Vai | Não pode ir |
|---|---|
| Core: `AnimationDucking` e a conta da curva de ganho que hoje está em `SequenceMusic.cs` | `SequenceMusicSound`, `SequenceRenderSound`, `SequenceVoiceLevel`, `SequenceVoiceCleaning`, `SequenceVoiceReview`, `SequenceAudioRecovery`, `SequenceAudioFinishingReview`, `SequenceMusicService` |
| API: `SequenceVoiceFilters`, `SequenceVoiceCleaner`, `SequenceMusicAssets`, `SequenceVoiceNoise`, perfis e leitura de volume de `SequenceAudioLevel`, leitor de `loudnorm` do mixer da animação | São **pedaços** (`partial`) de `SequenceRenderPlan`, `SequenceReviewRenderer`, `SequenceReviewService` e `SequenceService`. Em C#, um pedaço tem de ficar no mesmo namespace do tipo. A cor vive com a mesma exceção |

Também ficam em `Core/Editing` as partes do documento: `VoiceFinish`, `MusicBed` e a operação `PutMusic`, que é uma `AssemblyOperation` (`SequenceMusic.cs:16-31`, `SequenceVoice.cs:19`). São o contrato da sequência. `AnimationDucking` recebe palavras da composição animada (`AnimationDucking.cs:27`); ao mudar, passa a receber só começo e fim em segundos, ou `Core/Audio` dependeria da animação.

`Services/Narration` (15 arquivos) já está numa pasta própria. É fila, banco e tomadas, não conta de som: fica e entra na lista de fronteira.

**Reescrever em Python? Não.**
- **Prévia:** voz e música entram no **mesmo** grafo do FFmpeg que a imagem. A regra do AGENTS.md exige prévia e vídeo final do mesmo documento. Em Python, cada prévia precisaria antes gerar um WAV.
- **Prazo de resposta:** a escuta A/B e a prévia passariam a abrir um processo Python a mais por pedido. **Não medi** quanto.
- **Garantias:** 51 arquivos em `Fixtures/sequence-record` prendem o texto dos comandos aprovados. Reescrever joga fora essa prova.
- **Ganho:** nenhum som melhora.

O caminho novo é outro: trabalho pesado (sincronizar, esticar, criar) roda em `audio/` e entrega um WAV com hash; a Edição toca o WAV. É também o que a frente B propõe.

### 2.3 Tela

**Lugar certo:** `frontend/src/audio/`, com subpastas pela dependência de cada uma. A ordem das pastas é conferida em `frontend/tests/folderBoundary.test.ts:12`.

| Hoje | Vai para | Pode usar |
|---|---|---|
| `sequence/sound/*` (6) | `audio/sequence` | `shared`, `sequence/base` |
| `production/narration/*` (6) | `audio/narration` | `shared`, `production/base` |
| `VerticalAdMusicPanel`, `verticalAdMusic`, `VerticalAdVoices`, `verticalAdSpeakers` | **ficam** em `verticalad` | importam `./verticalAdsApi`; mover criaria círculo entre as duas pastas |
| `motion/MotionAudio.tsx` (42) | **fica** | importa `./types` e `./NumberField` |
| player, medidor e forma de onda comuns | `audio/base`, só quando existirem | `shared` |

Mover as quatro do anúncio só é certo depois de levar `verticalAdsApi` para uma base. Isso é reforma do anúncio, não do som.

### 2.4 Narração

Pode ir para `audio/narracao/`, mas como **vizinha isolada**: roda em outro ambiente, com PyTorch, pesos e versão própria de numpy, fora do repositório. Ela não importa o resto de `audio/`, e o resto não a importa. `voicebase/_paths.py:11-12` conta as pastas acima dela; a profundidade continua a mesma. Ganho: endereço certo. Custo: comando da API, instalador, Skills e 11 testes.

## 3. Repetições: quem vence

### 3.1 Dá para unir sem mudar som

Depois da mudança, em commits separados, cada um com a prova da seção 5.

| Repetição | Vence | Por quê |
|---|---|---|
| Limitador e pico real (`base.py:233-241`, `musicgen.py:601-609`) | `base` | Um teste já exige código igual (`pixelstudio/tests/test_sons.py:82-90`). Unir aposenta o teste-vigia |
| Limitador inteiro × por blocos (`fita.py:99`) | ficam os dois | O segundo existe para música longa e dá o mesmo resultado |
| Ler a resposta do FFmpeg sobre volume (`voz.py:213`, `ad_sound.py:47`, `music.py:120`, `motion_base.py:871`, `trilha_banco.py:94`, `review.py:1319`) | um leitor em `audio/base`, com `loudnorm` e `ebur128` | Só interpreta texto. Conferir as casas decimais de cada um |
| Abrir áudio pelo FFmpeg | o que tem trava de arquivo local (`sfxfile.py:27`) | Fecha um buraco de segurança; as amostras são as mesmas |
| Ler WAV (`base.py:296`, `speech.py:36`, `musicgen.py:980`) | um leitor em `audio/base` | Só leitura |
| Leitor de volume em C# (`SequenceAudioLevel.cs:175`, `AnimationAudioMixer.cs:218`) | um em `Services/Audio` | Só interpreta texto |

### 3.2 Só unindo com mudança de som: o usuário ouve e decide

| Nº | Decisão | Hoje |
|---|---|---|
| 1 | Volume alvo | −16 (narrativa, narração, Edição vertical) e −14 (resto) |
| 2 | Teto de pico | −1 (animação), ≈−1 (carrossel), −1,5 (resto) |
| 3 | Estalo do AAC (`-aac_pns 0`) para todos | Só na Edição com música e numa história |
| 4 | Voz 30 ms atrasada nos anúncios sem `voiceSync` | `ad_sound.py:70-75` |
| 5 | Como a música desce na fala | Pelas palavras (Edição, animação), pelo volume da voz (anúncio), pelo tempo da fala (pixel art) |
| 6 | Receita da voz | Fixa no anúncio, ajustável na Edição |
| 7 | Efeito no centro 3 dB mais baixo no anúncio | `sfx.py:121` |
| 8 | Arredondar em vez de cortar a fração ao gravar | `sfx.py:125` |
| 9 | Duas tabelas de salas com nomes iguais | `pecas.py:6` e `espaco.py:20` |
| 10 | Abertura da música para a voz: 2.000 ou 2.100 Hz | `musicgen.py:422`, `compor.py:189` |
| 11 | Atraso do limitador sem compensação | `voz.py:279`, `trilha_banco.py:114` |
| 12 | Gerador mede força média, e não volume percebido | `musicgen.py:944` |

Qualquer uma vale só para vídeo novo, ou refaz os antigos; isso também é escolha dele. Até lá, cada valor viaja como **parâmetro com nome** e não como cópia de código.

## 4. Ordem em lotes

Uma branch. Cada lote é um commit que deixa tudo funcionando. A `main` recebe o conjunto de uma vez.

| Lote | O que faz | Depende | Prova | Tam. | O que pode dar errado |
|---|---|---|---|---|---|
| 0 | Grava a referência de todos os sons, duas vezes, no código de hoje | — | As duas passagens iguais | M | Algo que não repete: vai para a lista com folga |
| 1 | Esqueleto de `audio/`, suíte `audio`, regra em `suite_map`, lista de fronteira com as violações **de hoje** declaradas | 0 | `test_suite_map.py`; a fronteira acusa uma ligação inventada | P | Pasta sem regra reprova |
| 2 | Pixel art: `som/`, acervo de sons, `sons.py`, parte de `voz.py`, imports do HD, `acervo/__init__.py`, exportador da biblioteca | 1 | R1, R2; suítes `audio`, `pixelstudio`, `library`, `test_sfx_file` | **G** | Processos paralelos acharem o módulo; `pista` × acervo em círculo (7.3) |
| 3 | Anúncio: as divisões da tabela 1.2 | 2 | R3, R4, R5; as duas impressões continuam iguais; suíte `vertical-ad` | **G** | Recibo refazendo som antigo; `adpaths` puxar `audio` para o recorte |
| 4 | Carrossel, compositor de animação, bancada, 3D | 3 | R6; suítes deles | P | Skill com comando antigo |
| 5 | Narração | 1 | R7; suíte `worker`; uma narração curta de verdade, na fila | M | `appsettings` local com caminho antigo |
| 6 | C#: `Core/Audio` e `Services/Audio` | 1 | 51 comandos registrados iguais; `api` e `core` | M | Nome de tipo em JSON ou banco: conferir antes |
| 7 | Tela: `frontend/src/audio` | 6 | `folderBoundary`, suíte `frontend` | P | Ordem das pastas |
| 8 | Unir o que não muda som (3.1); dividir `sinal.py`; fechar a lista de fronteira | 2 a 7 | Tudo da seção 5 | M | União «igual» que muda o último bit: volta |
| 9 | Documentos, Skills, atalhos fora, `--full` único | todos | `check_skills.py`, `--full` | M | — |

Os lotes 5, 6 e 7 podem andar em paralelo com 2 e 3. O custo maior está em 2 e 3.

### 4.1 Atalhos

Atalho também é bagunça. O plano fica com o mínimo:

| Atalho | Motivo | Sai |
|---|---|---|
| `_movido.py` aprender o endereço de `musicgen`, `sync` e afins | Já existem 25 atalhos do anúncio para as outras máquinas; `new_address` só procura em `verticalad/scripts/*/` e `scheduler/` (`_movido.py:20`) | **Lote 9**, com os 25, se a pendência 77 estiver resolvida |

**Não proponho** atalho em `pixelstudio/som/`, `acervo/sons`, `comandos/sons.py` nem `worker/narration`. Dentro do Git, quem chama muda no mesmo lote. Fora do Git, os trabalhos parecem encerrados; se um for reaberto, trocam-se os imports. O chamador `apply` de `music.py` não é atalho: é a etapa do anúncio, no lugar dela.

**Precisa do usuário:** atualizar as outras máquinas (pendência 77) antes do lote 9. Se não der, os 25 ficam, com data.

### 4.2 Arquivos de apoio

- **`scripts/suite_map.py`:** suíte `audio` nova; a divisão de memória do `test_sons.py` (`:93-94`) muda de suíte; regras de `pixelstudio` (`:244`), `worker` (`:261`), `trilha` (`:278`), `library/index.py` (`:325`) e `scheduler.py` (`:326`); `AD_SUBJECTS` (`:123`). `audio/` passa a chamar `pixelstudio`, `vertical-ad` e `motion-composer`: sem focar por subpasta, cada mudança de som custaria as três suítes.
- **`scripts/test-time/existing.json`:** guarda testes pelo caminho. Teste movido conta como novo e pode reprovar pelo limite de tempo. Mudar as chaves junto.
- **`scheduler/job-resources.json`:** nada muda (1.6). É arquivo vivo, usado por todos.
- **`AGENTS.md`:** linha de `audio` no mapa, `worker` sem narração, linha da Skill. Trocar por linhas existentes.
- **`docs/index.html`:** `#arquitetura`, `#tela-pastas`, `#animacao-voz`, `#animacao-audio`, `#estudio-pixel`, `#biblioteca`, e uma âncora nova `#audio` no molde de `#cor-codigo`.

## 5. A prova

**Regra:** na mesma máquina, com o mesmo numpy e o mesmo FFmpeg, mover tem de dar **as mesmas amostras, bit a bit**. A folga de 0,25 dB de `sons.json` serve entre máquinas; para a mudança é frouxa demais.

| Cód. | O que grava | Peças | Tamanho e tempo |
|---|---|---|---|
| R1 | SHA-256 das amostras de cada som, pista e música; trilha do HD | 100 sons, 2 pistas, 3 músicas, 1 trilha | Hashes: KB. Tempo de referência medido antes: 10 min de música = 292 a 433 s |
| R2 | Voz sintética em cada lugar, robô, corte e uma mistura curta | 4 lugares, robô, 1 MP4 | Segundos |
| R3 | WAV de cada clima com semente fixa, mais um reajuste e um clima próprio | cerca de 5 | Poucos minutos (estimado) |
| R4 | JSON de análise: volume, batida, virada, sincronia, voz de fundo, sobre os WAV de R1 e R3 | cerca de 15 | Poucos minutos (estimado) |
| R5 | Texto de todos os comandos, WAV de cada efeito e a mistura do anúncio de teste | 1 anúncio | Dentro da suíte do anúncio: 230 s ao todo |
| R6 | Corte do carrossel sobre uma faixa de R3 | 1 | Segundos |
| R7 | Acabamento da narração sobre tomadas sintéticas, sem gerar voz | 2 a 3 | Segundos |
| R8 | Comandos da Edição e da animação | 51 registros já existentes, mais `score.json` | Já nas suítes |

**Como comparar:** um programa em `audio/tests` com `grava` e `confere`. Ele roda por processo, pelo comando antigo ou novo, e por isso serve dos dois lados. Hash diferente guarda os dois WAV e diz o primeiro instante que mudou. Guardar todos os WAV é opcional: um minuto estéreo em `f32` ocupa 23 MB.

**O que não repete hoje**
- Último bit de seno, exponencial e FFT entre processadores e versões do numpy (`pixelstudio/tests/test_sons.py:4`). Não comparar entre máquinas.
- Voz por IA na GPU. A prova usa tomadas prontas.
- AAC e `loudnorm` mudam com a versão do FFmpeg. Comparar o WAV antes do AAC, e registrar a versão.
- `Clips/_trilhas` não existe nesta máquina: música do usuário não entra na prova.

**Aprovados não se refazem.** Os vídeos entregues só têm o hash conferido, para provar que ninguém os tocou.

## 6. O que depende das outras frentes

| Já pode decidir | Espera |
|---|---|
| A regra «quem conhece o documento fica» | **Documento de mixagem** (frente B): onde moram curva, envio e grupos. Afeta `editar/` |
| Árvore, ordem interna, porta e testes de fronteira | **Escuta ao vivo** na tela: só então nasce `frontend/src/audio/base` |
| Lotes 0 a 7 | **IA local** (frente H): novos ambientes, vizinhos de `narracao/`. Baixar modelo é do usuário |
| Manter ids, serviço da fila e contratos | **Timbre** (F), **tratar** (C), **jogo** (G): pastas novas em `tratar/`, `compor/` e um `exportar/` |
| Uniões de 3.1 | **Lista de escuta** (3.2) e bibliotecas novas: do usuário |

As frentes B e G recomendam módulo pequeno, com instrumentos e narração onde estão. A decisão do usuário vence. O aviso delas que aproveito: o módulo não deve ter **outra linha do tempo, outra fila nem outro acervo**.

## 7. Como a bagunça não volta

As regras abaixo são **dados**, para o conferidor geral de fronteiras que outra frente propõe. O áudio não ganha mecanismo próprio. Ligações fora do áudio estão na auditoria dela.

### 7.1 As regras, em frases que um programa confere

1. **Porta.** De fora, só se importa `audio` e `audio.oficina`, ou se roda `python -m audio`. Importar `audio.base`, `audio.compor` ou outro interno reprova.
2. **Saída.** `audio/` importa a biblioteca padrão, numpy e a si mesmo. Exceção declarada: `audio/comandos` usa `scheduler`.
3. **Sem documento.** `audio/` não cita `edit.json`, história, sala 3D nem carrossel. Recebe caminhos, tempos e números.
4. **Quem chama está na lista**, arquivo por arquivo: `pixelstudio`, `verticalad`, `library`, `scene3d` e as Skills de carrossel e animação.
5. **Sem caminho escondido.** Fora de `audio/`, ninguém põe uma pasta interna dele no `sys.path` nem monta esse caminho em texto.
6. **Narração isolada.** `audio/narracao` e o resto de `audio/` não se importam.
7. **A lista só encolhe sozinha.** Ligação nova reprova até entrar nela, com motivo no commit. Ligação que acabou tem de sair. É a regra da cor (`ColorBoundaryTests.cs`).

Forma da lista (o formato final é do conferidor geral):

```text
modulo: audio
porta: audio, audio.oficina, comando "python -m audio"
usa: numpy, scheduler (só audio/comandos)
usado_por: pixelstudio/comandos/voz.py, verticalad/scripts/montagem/ad_sound.py, …
ordem: base < analisar < tratar < compor < acervo < editar < comandos
isolado: narracao
```

### 7.2 Os testes e o que pegariam hoje

**Python.** Lê imports com `ast`, no topo ou dentro de função, e textos que são caminho. `scripts/tests/test_ad_subjects.py:29` já faz isso e serve de base.

| Violação real de hoje | Onde |
|---|---|
| Carrossel põe a pasta do anúncio no caminho e importa `music` | `trilha_banco.py:30`, `:54-57` |
| Carrossel importa `musicgen` do mesmo jeito | `trilha_clima.py:24-27` |
| 3D pega a fala pelo anúncio | `scene3d/person/adlink.py:15`, `:44` |
| Bancada entra em `worker/narration` | `clone_audition.py:33`, `:40`; `corpus.py:24`; `textmetrics.py:18` |
| Trilha importa a montagem e a montagem importa a trilha: **círculo** | `music.py:687`, `:711-713` × `ad_sound.py:27` |
| Gerador de música abre `edit.json` | `musicgen.py:1175-1178` |
| Mistura do anúncio chama comando interno do estúdio | `sfxfile.py:68` |

**C#.** No molde de `ColorBoundaryTests`: duas listas, tipos do áudio usados fora e tipos de fora usados pelo áudio. Pega também o tipo escondido num `var`.

| Violação real de hoje | Onde |
|---|---|
| A música da Edição depende da pasta da animação | `Core/Editing/SequenceMusic.cs:66`, `:85`, `:103` usam `AnimationDucking` |
| O ducking depende de tipos da composição animada | `Core/Animation/AnimationDucking.cs:27`, `:37` |
| O guardador de músicas depende da revisão da Edição | `SequenceMusicAssets.cs:90` usa `SequenceReviewService` para abrir um arquivo conferido |
| Som depende do plano de render só por uma constante | `SequenceVoiceFilters.cs:61` e `SequenceMusicAssets.cs:128` usam `SequenceRenderPlan.SampleRate` |

A última some no próprio lote 6: a constante desce para `Core/Audio`. A penúltima entra na lista como ligação conhecida.

**Tela.** `folderBoundary.test.ts` já confere pasta e direção. **Não achei violação de som hoje.** A mudança acrescenta as pastas de `audio/` em `FOLDERS` e em `ONLY_TYPES`, porque `sequence/base` lê tipos do som (`sequenceAssembly.ts:8-9`).

### 7.3 Por dentro do módulo

```text
base < analisar < tratar < compor < acervo < editar < comandos        narracao (à parte)
```

Cada pasta só importa as da esquerda. `base` não importa nenhuma. Motivos:
- `tratar` mede antes de acertar volume; `analisar` nunca trata.
- Som do acervo é feito com `compor`. `compor` nunca procura no acervo.
- `editar` junta tudo: pede som ao acervo, trata e mistura.

**Dois círculos já existem hoje** e a mudança os desfaz:
1. `som/pista.py:54` importa o acervo, e os sons do acervo importam `som`. Como `pista` vai para `editar`, a seta passa a ter um sentido só. `compor.py:30` pega de `pista` a classe `Erro`: ela desce para `base`.
2. `compor.py:269` importa `compor_continuo`, que importa `compor` (`compor_continuo.py:12`). Ficam na mesma pasta e entram como exceção declarada; no lote 8, as contas comuns vão para um terceiro arquivo.

Um terceiro, entre comandos: `sons.py:68` busca `CURTO` em `voz.py`. O limite de 3 minutos vai para `base`.

### 7.4 Regra contra cópia nova

Procurar **o recurso**, não o nome da função. Nome genérico dá alarme falso: `def decode…` acha quadros de vídeo em vários arquivos (`capface.py:514`, `qc.py:240`, `scene3d/person/media.py:41`…).

| Marca procurada fora do lugar do áudio | Pega hoje | Alarme falso visto |
|---|---|---|
| Python: `loudnorm`, `ebur128`, `alimiter` num texto que não é comentário nem docstring | `motion_base.py:873`, `trilha_banco.py:95`, `review.py:1319`, `scene3d/render/audio.py:26`, `normalize_audio.py:34` | Mensagens de erro: exigir o texto como argumento do FFmpeg ou aceitar na lista |
| Python: `wave.open(` | `word_timing.py:130`, `sample_ad.py:95`, `synthetic.py:189`, `review.py:761` | Geradores de material falso: na lista |
| Python: `def` ou `class` com nome exato `limiter`, `Limitador`, `true_peak`, `lufs` | `musicgen.py:601`, `:609` | Nenhum na busca |
| C#: `loudnorm=`, `ebur128`, `alimiter=` em texto | mixer da animação, narrativa, nível e voz da Edição | Comentários: tirar antes, como a cor faz |
| C#: `"RIFF"` **junto de** `"WAVE"` | `AnimationAudioMixer.cs:260`, `SequenceVoiceCleaner.cs:153`, `SequenceMusicAssets.cs:139` | Só `RIFF` acusaria imagem WebP (`VisualAssetStorage.cs:141`, `AnimationAssetStore.cs:225`) |

- Pastas `tests/` ficam fora.
- Cada exceção tem arquivo, marca e motivo. Exceção sem uso reprova, para a lista encolher.
- **Limite honesto:** um limitador novo com outro nome e sem FFmpeg passa. Isso só a revisão vê. O pedido do agente de validação já pergunta por código repetido; basta citar o áudio na tabela dele.

## 8. O que não conferi

- Não rodei nada. A troca de nome de módulo com processos paralelos no Windows precisa de prova no lote 2.
- As Skills não foram lidas linha a linha.
- Se algum JSON ou banco grava nome de tipo C#; conferir antes do lote 6.
- Se a cópia de `adpaths.py` entra em alguma chave de recorte já guardado.
- Se os trabalhos de som fora do Git estão mesmo encerrados: só o usuário sabe.

# A. O que existe de áudio e se vale um módulo só para isso

Leitura do código em 28/12/2026 (commit `d7c50047`). Nada foi executado: nenhum teste, render ou medição de som. O que diz «divergem» vem de ler e comparar o código, não de ouvir. A parte 7 lista o que não foi conferido.

**Resposta curta.** Vale criar o módulo `audio/`, mas não mudar para ele o que já funciona. Ele começa com as contas repetidas (medir, abrir, gravar, limitar) e recebe tudo o que for novo nas seções 17, 18, 19 e 32. Os misturadores de hoje ficam onde estão, porque o som deles está aprovado e travado por teste. Tela, acervo e fila próprios, só quando um caso de uso pedir.

Abreviações de caminho usadas abaixo:

| Sigla | Pasta |
|---|---|
| `Editing/`, `Animation/`, `Timeline/` | `backend/src/ClipForge.Api/Services/…` |
| `Core/` | `backend/src/ClipForge.Core/` |
| `VA/` | `verticalad/scripts/` |
| `PS/` | `pixelstudio/` |
| `MC/` | `skills/clipforge-motion-composer/scripts/` |

---

## 1. Mapa: quem faz som hoje

| Lugar | O que faz para a pessoa | Linguagem | Linhas | Quem usa | Como se chega |
|---|---|---|---|---|---|
| **Edição: voz** (`Core/Editing/SequenceVoice.cs`, `Editing/SequenceVoiceFilters.cs`, `SequenceVoiceLevel.cs`, `SequenceVoiceCleaner.cs`) | Tira grave e barulho, dá corpo e clareza, segura o «s», comprime; limpador de voz opcional | C# + FFmpeg + DeepFilterNet | 117 + 117 + 320 + 179 | Edição | Tela: «Tratamento de voz» no trecho ou na faixa |
| **Edição: música** (`Core/Editing/SequenceMusic.cs`, `Editing/SequenceMusicAssets.cs`, `SequenceMusicSound.cs`) | Uma música sob a fala, com repetição, entrada e saída suaves; abaixa pelas palavras | C# + FFmpeg | 195 + 190 + 118 | Edição | Tela: «Música sob a fala» |
| **Edição: volume final** (`Editing/SequenceAudioLevel.cs`) | Mede o MP4, dá ganho ou leva ao alvo, com escuta A/B | C# + FFmpeg | 225 | Edição | Tela: revisão do MP4 exportado |
| **Edição: ruído avulso** (`Editing/SequenceAudioRecovery.cs`) | Escuta A/B de uma redução de ruído fixa | C# + FFmpeg | 119 | Edição | Tela e API |
| **Animação: mistura** (`Animation/AnimationAudioMixer.cs`, `Core/Animation/AnimationDucking.cs`) | Junta narração, música do catálogo e som dos dados; leva a −14 LUFS | C# + FFmpeg | 369 + 114 | Motor de animação | Documento da animação. Não achei seletor de música na tela dela |
| **Animação: som dos dados** (`Core/Animation/AnimationSonify.cs`, `animation/src/audio/sonify.ts`) | O gráfico vira um tom que sobe com o valor | C# e TypeScript | 409 + 99 | Motor de animação | Documento |
| **Narrativa** (`Timeline/NarrativeRenderer.cs`) | Põe a narração no volume; música só em revisões antigas | C# + FFmpeg | 298 (o arquivo todo) | Produção narrativa | Tela de produção |
| **Narração** (`worker/narration/`, `Services/Narration/`) | Cria voz (VoxCPM2, Qwen3, Kokoro), refaz trecho, põe chão de sala e respiração, acerta o volume | Python e C# | ~1.550 Python na raiz da pasta | Narrativa, animação | Tela: narração e teste de voz |
| **Base da voz** (`worker/narration/voicebase/`) | Importa e confere as gravações da voz do usuário; escuta às cegas | Python | ~2.980 | Clonagem de voz | `python -m worker.narration.voicebase …` |
| **Anúncio: som** (`VA/montagem/ad_sound.py`, `take_speech.py`, `sfx.py`, `sfxfile.py`, `bgvoice.py`) | Trata a voz, mistura música e efeitos, leva a −14 LUFS | Python + FFmpeg | 449 + 271 + 125 + 129 + 72 | Anúncio vertical | `edit.json` e `build.py` |
| **Anúncio: música** (`VA/trilha/music.py`, `musicgen.py`, `track_catalog.py`) | Acha andamento e virada, troca a música do vídeo pronto, cria música por código | Python (numpy) | 844 + 1.373 + 108 | Anúncio, carrossel, animação (catálogo) | `music.py scan` e `apply`, `musicgen.py`; tela: aba Trilha do anúncio |
| **Anúncio: sincronia** (`VA/material/sync.py`) | Alinha tomadas de várias câmeras pelo som | Python | 397 | Anúncio | `sync.py` |
| **Anúncio: conferência** (`VA/revisao/qc.py`, `review.py`) | Mede volume, pico e quanto a música fica sob a voz | Python + FFmpeg | parte de cada um | Anúncio | `review.py` |
| **Pixel art: som** (`PS/som/`, `PS/comandos/sons.py`) | 43 instrumentos, partitura, efeitos por código, sala com eco, lugar da voz, robô | Python (numpy) | ~2.760 + 132 | Histórias; efeitos também no anúncio | `sons.py ouvir, gerar, pista, compor, tema, medir` |
| **Pixel art: mistura** (`PS/comandos/voz.py`) | Corta falas, mistura voz, música e efeitos no vídeo | Python + FFmpeg | 395 | Histórias | `voz.py medir, cortar, robo, mixar` |
| **Carrossel** (`MC/trilha_banco.py`, `trilha_clima.py`, `motion_base.py`) | Corta a música na virada e a põe em −14 LUFS | Python + FFmpeg | 163 + 51 + parte | Carrossel | Scripts da Skill |
| **Cenário 3D** (`scene3d/render/audio.py`) | Som de rascunho por tomada | Python + FFmpeg | 127 | Cenário 3D | Prévia N2 |
| **Bancada de voz** (`skills/clipforge-animation-benchmarks/scripts/voice/normalize_audio.py`) | Iguala vozes para comparar | Python + FFmpeg | 117 | Testes de voz | Script |
| **Biblioteca** (`library/exporters/`) | Lista sons, músicas e vozes; não toca | Python | 69 + 58 + 69 | Todos | `python -m library`; tela Acervo |

Não existe em lugar nenhum (busca em `frontend/src`, `animation/src`, `verticalad`, `pixelstudio`, `skills`): gravar pelo app, som em tempo real no navegador (`getUserMedia`, `AudioContext`, `MediaRecorder`). Também não achei mudança de andamento sem mudar o tom (`atempo`, `rubberband`).

---

## 2. O que dá para fazer hoje, em palavras de usuário

✔ funciona · ◐ em parte · — falta

| Quero… | Edição | Anúncio | Pixel art | Animação | Narrativa | Carrossel |
|---|---|---|---|---|---|---|
| Gravar no app | — | — | — | — | — | — |
| Limpar barulho da voz | ✔ simples e limpador | ◐ redução fixa | — | — | — | — |
| Tratar a voz (grave, clareza, «s», compressão) | ✔ ajustável | ◐ receita fixa | ◐ lugar, ouvido, robô | ◐ só o «s» da narração | ◐ idem | — |
| Pôr música | ✔ uma por vídeo | ✔ | ✔ | ✔ | — aposentado (`Timeline/TimelineEndpoints.cs:39`) | ✔ |
| Música abaixar na fala | ✔ pelas palavras | ✔ pelo volume da voz | ✔ pelo tempo da fala | ✔ pelas palavras | ◐ só revisão antiga | — sem fala |
| Pôr efeitos sonoros | — | ✔ por código, arquivo ou biblioteca | ✔ 56 no acervo* | ◐ só o som dos dados | — | — |
| Mexer no volume ao longo do tempo | ✔ por pontos | ◐ por trecho | ✔ por fala e efeito | ◐ | — | — |
| Medir volume e pico | ✔ | ✔ | ✔ | ✔ | ◐ não confere o final | ✔ |
| Chegar ao volume das redes | ◐ depois de exportar | ✔ sozinho | ✔ sozinho | ✔ sozinho | ◐ −16, um passe | ✔ sozinho |
| Criar música | — | ✔ climas prontos | ✔ partitura | — | — | ◐ pelo anúncio |
| Criar efeito | — | ◐ tipos prontos | ✔ por código | — | — | — |
| Narrar | — | — | — | ✔ | ✔ | — |
| Achar batida e virada | — | ✔ | ◐ sabe a que ele mesmo compôs | — | — | ✔ pelo anúncio |
| Sincronizar câmeras pelo som | — | ✔ | — | — | — | — |
| Som antes ou depois da imagem (J e L) | — pendência 160 | não conferi | — | — | — | — |

\* Contagem do levantamento de 26/12 (`artifacts/sistemas-musica-2026-12/o-que-ja-existe.md`); não recontei.

**O que a tabela mostra:** quase todo verbo já existe em algum módulo, mas preso nele. Quem edita na Edição não acha a batida, não alinha câmeras e não põe efeito. Quem faz anúncio não tem o limpador de voz.

---

## 3. Repetições reais

Só entrou o que abri e comparei. **Gravidade:** alta = resultado diferente ou correção que não chegou aos outros; média = mesmo assunto com valores diferentes; baixa = código repetido sem efeito visto.

### 3.1 Alvo de volume e teto de pico (alta)

O mesmo usuário recebe vídeos em volumes diferentes conforme o módulo.

| Onde | Alvo | Teto | Como |
|---|---|---|---|
| Animação `Animation/AnimationAudioMixer.cs:53` | −14 | **−1** | `loudnorm`, 2 passes |
| Edição vertical `Editing/SequenceAudioLevel.cs:14` | **−16** ±1 | −1,5 | ganho + limitador, só depois de exportar |
| Edição «clips» e horizontal `:17`, `:20` | −14 ±1 | −1,5 | idem |
| Narrativa `Timeline/NarrativeRenderer.cs:169` | **−16** | −1,5 | `loudnorm`, **1 passe**, sem conferir a mistura final |
| Narração `worker/narration/narrate.py:26` | −16 | −1,5 | 2 passes + conferência |
| Anúncio `VA/montagem/ad_sound.py:35` | −14 | −1,5 | 2 passes |
| Conferência do anúncio `VA/revisao/review.py:1323` | −14 ±1 | aceita até **−0,8** | o texto da própria linha de aviso diz «≤ −1» |
| Pixel art, vídeo `PS/comandos/voz.py:25` | −14 | −1,5 | ganho + limitador, até 4 voltas |
| Carrossel `MC/trilha_banco.py:32`, `:35` | −14 | **≈ −1** | ganho + limitador |
| Cenário 3D, rascunho `scene3d/render/audio.py:26` | −20 | −1,5 | 1 passe por tomada |
| Gerador de música `VA/trilha/musicgen.py:944` | **RMS** −13,5 ou −12,5 dB | — | não usa LUFS |

Parte disso é escolha (voz isolada em −16 é etapa, não entrega). O problema é não haver uma tabela que diga qual número é de entrega e qual é de etapa.

### 3.2 Correção que não chegou aos outros: estalo do AAC (alta)

O codificador do FFmpeg pode criar um estalo de 1 ms acima do teto. A Edição corrigiu com `-aac_pns 0`, só quando há música (`Editing/SequenceMusicSound.cs:46`). Só mais um lugar usa a opção: a trilha de uma história (`PS/historias/shiva-hd-por-dentro/trilha.py:87`).

Continuam sem ela: Edição sem música, narrativa (`Timeline/NarrativeRenderer.cs:188`), corte simples (`Services/MediaService.cs:82`, `:150`), animação (`animation/render/lib/ffmpeg.mjs:48`), anúncio (`VA/montagem/ad_delivery.py:57`, `VA/trilha/music.py:700`), pixel art (`PS/comandos/voz.py:287`), Cenário 3D (`scene3d/render/audio.py:106`), carrossel (`verticalad/renderer/motion.cjs:45`). A pendência 119 registra a Edição e o pixel art, não os outros. **Não medi se o estalo acontece neles.**

A taxa também varia: 128k no rascunho da animação, 192k na Edição e narrativa, 256k no anúncio e pixel art, 320k na entrega da animação.

### 3.3 Atraso dos filtros, resolvido de três jeitos (alta)

- **Edição:** desconta as 1.200 amostras do redutor de ruído (`Editing/SequenceVoiceFilters.cs:27`), com teste que acusa mudança do FFmpeg.
- **Ruído avulso:** o mesmo desconto, refeito (`Editing/SequenceAudioRecovery.cs:37`).
- **Anúncio:** a voz sai 1.439 amostras (30 ms) depois da boca, e só volta ao lugar com `mix.voiceSync` ligado (`VA/montagem/ad_sound.py:70`). É opção porque mudaria os vídeos prontos.
- **Limitador sem compensar** (`latency=1` ausente): `PS/comandos/voz.py:279`, `MC/trilha_banco.py:114`, `normalize_audio.py:57`. São poucos milissegundos, e o som inteiro anda junto.

### 3.4 Limitador e pico real (alta como sintoma)

- `limiter` e `true_peak` são **cópia literal** em `VA/trilha/musicgen.py:601` e `PS/som/base.py:233`. O comentário explica: importar abriria a fila e as pastas do anúncio. Um teste compara a árvore de código das duas para elas não se afastarem (`PS/tests/test_sons.py:82`).
- Terceira forma, em pedaços, «bit a bit» igual: `PS/som/fita.py:99`.
- Fora isso, sete usos do `alimiter` do FFmpeg, com ataque, soltura e teto diferentes. Só alguns trabalham em 192 kHz para ver o pico entre amostras (`Editing/SequenceAudioLevel.cs:120`, `PS/comandos/voz.py:279`).

É a prova mais direta de que falta um lugar comum: a casa já precisou de um teste para vigiar uma cópia.

### 3.5 Medir volume (média)

Uma conta própria em numpy (`PS/som/base.py:191`, mais a versão em pedaços `:208`) e 14 leitores da saída do FFmpeg, em duas famílias:

- **`loudnorm` em JSON:** `AnimationAudioMixer.cs:218`, `SequenceAudioLevel.cs:170`, `narrate.py:115`, `voz.py:213`, `normalize_audio.py:34`, `ad_sound.py:287`.
- **Texto do `ebur128`:** `ad_sound.py:44`, `music.py:120`, `review.py:1319`, `qc.py:387`, `motion_base.py:873`, `trilha_banco.py:95`, `SequenceVoiceLevel.cs:315`, `SequenceMusicAssets.cs:125`.

O C# trata silêncio e número inválido. Em Python varia: `review.py:1321` pega o último número por expressão regular e quebra se não houver.

### 3.6 Música sob a fala (média; o motivo é artístico)

| Onde | Quem manda | Quanto desce | Desce / volta |
|---|---|---|---|
| Animação `Core/Animation/AnimationDucking.cs:21` | palavras | −12 dB | 120 / 350 ms |
| Edição `Core/Editing/SequenceMusic.cs:103` | palavras, **mesma regra da animação** | 1 a 40 dB | 120 / 350 ms |
| Anúncio `ad_sound.py:234` | volume da voz | depende da voz | 25 / 400 ms |
| Narrativa antiga `NarrativeRenderer.cs:178` | volume da voz | depende da voz | 8 / 170 ms |
| Pixel art `voz.py:336`, `:348`, `:351` | tempo da fala | −12 ou −10 dB | 180 / 450 ms |
| Pixel art, sob efeito `PS/som/pista.py:392` | presença do efeito | por efeito | 60 / 300 ms |

A Edição reusar a regra da animação é o **bom exemplo**: uma conta no Core, dois módulos.

O anúncio também achou um defeito do filtro `sidechaincompress`: os últimos 0,09 a 0,26 s podiam sair mudos (`ad_sound.py:237`). A narrativa usa o mesmo filtro com outro arranjo; não conferi se sofre disso.

### 3.7 Ler e gravar WAV (média)

Cerca de 14 lugares abrem ou gravam WAV por conta própria. O arredondamento difere:

| Onde | Como vira 16 ou 24 bits |
|---|---|
| `PS/som/base.py:262` | 16 bits, arredonda, com ruído de disfarce (dither) de semente fixa |
| `PS/comandos/voz.py:117` | 16 bits, arredonda, sem dither |
| `VA/montagem/sfx.py:125` | 16 bits, **corta a fração** em vez de arredondar, sem dither |
| `VA/trilha/musicgen.py:972` | 24 bits, com dither |
| `worker/narration/voicebase/analysis.py:73` | 24 bits |
| `worker/narration/audio_post.py:107` | recebe pronto em 16 bits, 24 kHz mono |

Mais dois em C#: `AnimationAudioMixer.cs:254` e `SequenceVoiceCleaner.cs:106`. A diferença está no último bit; não a medi nem ouvi.

### 3.8 Tratamento de voz (média)

Quatro receitas: fixa no anúncio (`ad_sound.py:79`), ajustável na Edição (`SequenceVoiceFilters.cs:71`), escuta avulsa (`SequenceAudioRecovery.cs:14`) e narração (`audio_post.py:30`). A Edição partiu dos valores do anúncio e diz isso no código (`Core/Editing/SequenceVoice.cs:49`). Todas nivelam a fala em −20 LUFS antes de tratar; o pixel art nivela o bloco em −19 dB **RMS** (`voz.py:152`).

### 3.9 Achar fala, silêncio e pontas (média)

Cada um com seu limiar: `VA/comum/speech.py:59` (−38 dB), `voz.py:65` (1,2% do pico ou −60 dB), `VA/material/sync.py:70` (envelope próprio), `audio_post.py` (−50 dB), `voicebase/analysis.py`, `word_timing.py`. «Silêncio» é −70 LUFS na animação (`AnimationAudioMixer.cs:57`) e −69 na Edição (`SequenceVoiceLevel.cs:232`, `SequenceMusicAssets.cs:23`).

### 3.10 Outras

| Assunto | Onde | Divergem? | Gravidade |
|---|---|---|---|
| Esquerda e direita | Edição: centro sem perda (`Editing/SequenceRenderSound.cs:90`). Anúncio: centro perde 3 dB, também em gravação estéreo (`sfx.py:121`). Pixel art: centro sem perda (`pista.py:344`) | Sim: o mesmo efeito soa 3 dB mais baixo no anúncio | média |
| Eco de sala | Uma conta (`PS/som/base.py:28`), **duas tabelas de lugares**: `PS/som/pecas.py:6` (10, efeitos) e `PS/som/espaco.py:20` (4, voz). Outro eco no gerador (`musicgen.py:564`) | Nomes e valores diferentes | média |
| Abrir espaço para a voz na música | `PS/som/compor.py:189` (centro 2.100 Hz) e `musicgen.py:422` (2.000 Hz) | Sim, pouco | baixa |
| Ruído filtrado | `base.py:18`, `musicgen.py:488`, `sfx.py:24`, `audio_post.py:154` | Sim | baixa |
| Abrir áudio pelo FFmpeg | Com trava de arquivo local: `SequenceMusicAssets.cs:96`, `sfxfile.py:27`. Sem: `voz.py:60`, `music.py:112` | Sim, em **segurança** | média |
| Voz mono em dois lados sem perder 3 dB | `AnimationAudioMixer.cs:171`, `SequenceMusicSound.cs:68`, `ad_sound.py:233` | Não | baixa |
| Entradas e saídas suaves | 4 ms, 5 ms, 10/20 ms, 50 ms, 0,8 s, 1 s | Sim, por escolha | baixa |

### 3.11 O que **não** está repetido

- **Andamento e virada:** só em `VA/trilha/music.py`. O carrossel o importa pelo caminho da pasta (`MC/trilha_banco.py:54`).
- **Alinhar pelo som:** só em `VA/material/sync.py`.
- **Partitura e instrumentos:** só em `PS/som/`.

Estes três são os melhores candidatos a virar capacidade comum: já existem, têm um dono só e outros módulos querem.

---

## 4. Dependências e travas

### Quem importa quem

```mermaid
flowchart LR
  CAR[Carrossel] -->|importa pela pasta| MUS[anúncio: music e musicgen]
  C3D[Cenário 3D] -->|importa pela pasta| SPE[anúncio: speech]
  AD[anúncio: efeitos] -->|outro processo| PS[pixel art: sons.py]
  AD -->|importa| LIB[library]
  PSB[pixel art: base.py] -.->|cópia vigiada por teste| MUS
  ED[Edição] -->|mesma conta no Core| DUC[AnimationDucking]
  AN[Animação] --> DUC
  API[API C#] -->|outro processo| MUS
  API -->|outro processo| NAR[worker/narration]
  API -->|outro processo| LIB
```

Referências: `MC/trilha_banco.py:54`, `MC/trilha_clima.py:27`, `scene3d/person/adlink.py:47`, `VA/montagem/sfxfile.py:42` e `:64`, `Core/Editing/SequenceMusic.cs:66`.

**O anúncio já é a biblioteca de áudio informal da casa.** Só que quem a usa carrega as pastas do anúncio e a fila junto.

### Contratos que carregam som

| Contrato | Versão | O que leva |
|---|---|---|
| `clipforge.sequence-document` | 5; 6 na horizontal | voz, música, volume por pontos |
| `clipforge.sequence-music-asset` | 1 | música autorizada, com hash e licença |
| `clipforge.sequence-audio-level` | 1 | medida e ajuste do MP4 |
| `clipforge.sequence-audio-recovery` | 1 | escuta de ruído |
| `clipforge.sequence-voice-comparison` | 1 | escuta do tratamento |
| `clipforge.clip-montage` | 1 | `voice`, `music`, `loudness` opcionais |
| `clipforge.animation-document` | 2 | narração, música, som dos dados |
| `clipforge.animation-render-input` | 3 | som final já misturado |
| `clipforge.timeline-document` | 1 | narração; `music` só em revisões antigas |
| `clipforge.motion-document` | 2 | trilha do carrossel |
| `clipforge.vertical-ad-edit` | 2 | `mix`, trilha, efeitos |
| `clipforge.vertical-ad-stems` | 1 | voz, efeitos e parâmetros da mistura |
| `clipforge.vertical-ad-sync` | 1 | alinhamento de câmeras |
| `clipforge.track-catalog` | 1 | músicas, licença, andamento, virada |
| `clipforge.speaker-map` | 1 | quem fala |
| `clipforge.narration-test` | 1 | teste de voz |
| `clipforge.library-item` | 1 | ficha de som, música e voz |

Versões conferidas em `docs/index.html#contratos`. Os arquivos do pixel art (`.falas.json`, lista de efeitos) não são contratos versionados, por decisão escrita em `#estudio-pixel`.

### O que está travado e quebraria se fosse movido

| Trava | Onde | O que prende |
|---|---|---|
| Impressão digital do código do som | `VA/montagem/ad_sound.py:111`, `take_speech.py:194`, `verticalad/tests/montagem/test_code_in_keys.py:82` | Qualquer filtro mudado refaz o som de todos os anúncios |
| Comandos do FFmpeg registrados inteiros | `backend/tests/ClipForge.Api.Tests/Fixtures/sequence-record/*.txt` | Texto do comando da Edição |
| Impressão de cada som e música | `PS/tests/sons.json`, folga de 0,25 dB (`PS/tests/test_sons.py:15`) | 56 sons e as músicas aprovadas |
| «Som já aprovado continua medido por `lufs`» | `PS/som/base.py:208`, `voz.py:205` | Medidor antigo até 3 minutos |
| Paridade do som dos dados | `animation/fixtures/sonify/score.json` | C# e TypeScript iguais |
| «Os bytes são os de antes» | `worker/narration/narrate.py:11` | Narração sem acabamento |
| SHA-256 do programa limpador | `Editing/SequenceVoiceCleaner.cs` | Voz limpa guardada |
| Aprovações do usuário | música sob a fala e limpador (24/12), vídeo do HD (28/12) | Som ouvido e aceito |

**Regra que sai daqui:** trocar a conta de um misturador que já entregou vídeo é mudança de som, e a aprovação é do usuário. O módulo novo não pode exigir isso para existir.

---

## 5. O que os precedentes ensinam

| Módulo | Como nasceu | Lição |
|---|---|---|
| `scheduler/` | 22/12, `f9e81510`: a fila morava na Skill do anúncio e já era de todos. Mudou de pasta **sem mudar protocolo, travas nem estado** | Move-se quando outros já usam, e sem mudar resultado. Não importa outros módulos |
| `formats/` | 24/12, `3f738604`: 87 linhas e um JSON. Cópias em C# e TypeScript, com teste de cada lado contra o arquivo | **Molde para a tabela de alvos de volume.** Só a biblioteca padrão do Python |
| `library/` | 23/12: lê o catálogo de cada módulo e não escreve em nenhum | **Molde para o acervo:** o módulo de áudio não precisa de um próprio |
| `scene3d/` | Módulo completo: contrato, validador, catálogo, aprovação, fila | Mostra o tamanho da opção (c). Fez sentido porque era tudo novo |
| `pixelstudio/` | Módulo completo com `som/` dentro | `som/` só importa a si mesmo e numpy: é o código de som mais fácil de reaproveitar |

**Como o C# chama Python.** Sempre em outro processo, nunca dentro dele:
- biblioteca: `python -m library app …`, resposta em JSON, limite de um minuto (`Services/Library/LibraryCatalog.cs:87`);
- música do anúncio: progresso linha a linha, última linha em JSON conferida, cancelamento mata a árvore (`Services/VerticalAds/VerticalAdMusicRunner.cs`);
- narração (`Services/Narration/NarrationWorker.cs:225`).

**Como uma conta do Core serve ao Python.** O anúncio pede as tabelas de cor a um programa pequeno, `backend/tools/ClipForge.Color` (`VA/comum/adcolor.py:8`). O Core não pode abrir arquivo nem processo, e um teste confere (`CoreBoundaryTests`).

**Como a prévia fica igual ao final com ferramenta externa.** O limpador de voz grava blocos fixos identificados por hash, e prévia, escuta e MP4 leem os mesmos blocos (`docs/index.html#tratamento-voz-limpador`). **É o modelo para ligar o módulo novo à Edição:** ele produz um WAV imutável, e a Edição só o toca.

---

## 6. Opções de desenho

### (a) Deixar espalhado e só estender

- **Muda de lugar:** nada. **Fica:** tudo.
- **Prós:** risco zero para o que está aprovado; começa já.
- **Contras:** cada item das seções 17, 18, 19 e 32 precisa escolher uma casa e fica preso nela. As divergências da parte 3 crescem. Não há casa natural para «analisar uma música» ou «editar um áudio sem vídeo».
- **Custo:** baixo no começo, alto depois. **Risco:** baixo agora.
- **Primeiro passo:** efeitos sonoros na Edição.
- **O que pode quebrar:** nada de imediato.

### (b) Biblioteca pequena, sem tela

- **Muda de lugar:** nada é apagado. Nascem versões comuns de medir, abrir, gravar, limitar e a tabela de alvos.
- **Fica:** todos os misturadores.
- **Prós:** correção num lugar só; molde pronto (`formats/`).
- **Contras:** sozinha, não entrega nada que o usuário veja.
- **Custo:** baixo. **Risco:** baixo, se ninguém for obrigado a trocar.
- **Primeiro passo:** `python -m audio medir arquivo` com volume, pico, silêncio e estalos.
- **O que pode quebrar:** nada, enquanto os módulos antigos não a usarem.

### (c) Módulo completo de uma vez (comandos, acervo, fila, tela)

- **Muda de lugar:** `PS/som/`, `VA/trilha/`, `sync.py`, misturadores.
- **Prós:** uma casa só, com tela de áudio.
- **Contras:** mexe em quase todas as travas da parte 4. Um segundo acervo repete a `library/`; uma segunda fila contraria a regra da fila única. A tela pede decisões do usuário que ainda não existem.
- **Custo:** alto. **Risco:** alto: som de peças aprovadas, caches e importações por pasta.
- **Primeiro passo:** só entrega depois da mudança.
- **O que pode quebrar:** histórias, anúncios, carrossel e a aba Trilha.

### (d) Módulo em degraus: novo entra, antigo fica ← recomendada

É a (b) como alicerce, mais uma regra: **capacidade nova de áudio nasce em `audio/`; a antiga só muda quando houver motivo e aprovação de ouvido.**

- **Muda de lugar:** nada no início. Depois, um de cada vez, o que tem um dono só e já é usado por outros: andamento e virada, alinhar pelo som.
- **Fica para sempre onde está:** tratamento de voz da Edição, mistura da animação, `mix` do anúncio, partituras do pixel art, narração.
- **Prós:** entrega cedo, não ameaça o aprovado, cresce conforme os casos pedidos.
- **Contras:** por um tempo haverá a conta nova e a antiga lado a lado. Exige disciplina para não virar a 15ª cópia.
- **Custo:** baixo no primeiro degrau, médio nos seguintes. **Risco:** baixo.
- **O que pode quebrar:** pouco no degrau 1. No degrau 3, os testes do carrossel e do anúncio.

### A fronteira concreta de (d)

```
audio/
  README.md
  __main__.py        comandos; o único que conhece a fila
  alvos.json         volume e pico por destino, dizendo se é entrega ou etapa
  base/              abrir (só arquivo local), gravar, medir, limitar, achar fala e silêncio
  analisar/          andamento, batida, tom, conferência          (seção 19)
  editar/            cortar, juntar, repetir, esticar             (seção 17)
  tratar/            limpar, equalizar, comprimir, finalizar      (seção 18)
  compor/            formato de música e ponte para os instrumentos do pixel art (seção 32)
  fixtures/ tests/
```

| Item | Proposta |
|---|---|
| Comandos | `medir`, `analisar`, `aplicar receita.json entrada saida`, `comparar`; `app` para a API, em JSON |
| Contratos novos | `clipforge.audio-targets` v1 (a tabela) e `clipforge.audio-recipe` v1 (entrada por SHA-256, lista ordenada de operações, semente, versão das ferramentas) |
| Saída | Sempre arquivo novo, com recibo; o original nunca muda |
| Quem chama | API por processo; anúncio, pixel art, carrossel e 3D por `import audio`, com a raiz no fim do `sys.path`, como `formats` |
| Quem ele chama | FFmpeg e numpy. Nenhum outro módulo. O `__main__` pede vez ao `scheduler/` quando o trabalho é longo |
| Pixel art | Os instrumentos continuam em `PS/som/`; o módulo os pede por processo, como o anúncio já faz (`sfxfile.py:64`) |
| Acervo | O da `library/`, com um exportador novo se o módulo passar a ter itens |
| C# | Guarda uma cópia de `alvos.json` no Core, com teste de paridade |
| Edição | Recebe do módulo um WAV com hash e o toca. Continua dona do documento e da prévia |
| Bibliotecas | Só numpy no começo. scipy, librosa e soundfile só aparecem nos requisitos da narração por GPU (`worker/narration/requirements-gpu.txt`), outro ambiente. Instalar mais é decisão do usuário |

```mermaid
flowchart TD
  U[Pedido de áudio] --> Q{Já funciona no módulo onde a pessoa está?}
  Q -->|sim| F[Fica onde está]
  Q -->|não| N{É tempo real ou desenho de tela?}
  N -->|sim| T[Frontend; decisão do usuário]
  N -->|não| A[Nasce em audio/]
  A --> W[Gera WAV novo com recibo]
  W --> E[Edição, animação, anúncio ou pixel art só tocam]
```

### Degraus

1. **Medir e alvos.** `base/`, `alvos.json`, `python -m audio medir`. Já entrega: um comando que diz se qualquer arquivo da casa está no volume das redes, com pico e estalo. Também permite decidir a pendência 119 com vídeos reais.
2. **Analisar.** Andamento, batida, tom, trechos. Serve à Edição (cortar na batida) e ao catálogo.
3. **Receita.** `aplicar`, com as operações das seções 17 e 18 que faltam. Aqui `music.py` e `sync.py` podem passar a usar a base nova, com prova de resultado igual.
4. **Compor.** Formato de música que uma pessoa ou agente escreve, tocado pelos instrumentos do pixel art.
5. **Tela.** Só depois de o usuário escolher como quer trabalhar: por painel, linha do tempo ou instrumento ao vivo.

### O que me faria mudar de ideia

- **Para (c):** o usuário querer compor ou mixar numa tela própria, ou tocar ao vivo. Aí o motor de tempo real no navegador vira o centro, e ele não existe hoje.
- **Para (a):** o usuário só querer dois ou três itens, todos dentro da Edição.
- **Para mover `PS/som/`:** um segundo módulo precisar dos instrumentos com frequência a ponto de o processo separado pesar.
- **Contra tudo isso:** o degrau 1 não mudar nenhuma decisão. Nesse caso, pare nele.

---

## 7. O que não conferi

- Não medi nem ouvi nenhum som. Não sei se o estalo do AAC aparece fora da Edição, nem se a diferença de arredondamento do WAV se ouve.
- Não comparei o resultado do medidor em numpy com o do FFmpeg no mesmo arquivo.
- As contagens de sons (56) e instrumentos (43) vêm do levantamento de 26/12.
- Narração: li os scripts de som, não o comportamento dos modelos de voz.
- `Clips/_trilhas` não existe nesta máquina (pendência 67), então não vi o catálogo real de músicas.
- Os custos são estimativas de tamanho, não de prazo.

**Pendências de som já registradas** em `docs/pendencias.md`: 106 (corte pula uma amostra), 107 e 108 (pontos de partida da voz), 119 (estalo), 160 (J e L), 254 (música que emenda no começo), 255 (música some sem aviso em `compor.py`), 258 (versões de som num comando), 67 (onde estão as trilhas), 73 (volume da narração com várias vozes), 97 (som de um clipe por ouvir).

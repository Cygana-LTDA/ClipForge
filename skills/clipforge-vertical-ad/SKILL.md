---
name: clipforge-vertical-ad
description: Edita anúncios e vídeos verticais 9:16 com pessoa gravada, do bruto ao MP4, com trechos, plano aprovado, legenda, interface animada, trilha, cor, revisão e capa, no estilo aprovado do canal. Use para montar, refazer ou ajustar um vídeo desses; não para cortes de candidatos do ClipForge nem para publicar.
metadata:
  version: "1.29.0"
  requests: "monta um anúncio com essa gravação; faz um vídeo em pé comigo falando e a interface do lado; refaz a abertura do anúncio; põe a legenda e a tela final; faz a capa do vídeo; o que falta ouvir nesse anúncio?"
  creates: "yes"
  why-own-skill: "Não é capítulo de clipforge-editorial-editing: o anúncio é um edit.json montado por outro programa, fora do banco do ClipForge."
  contract: "clipforge.vertical-ad-edit/v2 (also reads v1)"
---

# Anúncio vertical com pessoa gravada

O vídeo inteiro é descrito por um `edit.json` e um `timeline.js`; os scripts geram base, áudio,
legenda, interface e composição a partir deles, sem passar pelo banco do ClipForge.

Este arquivo é o índice. Leia sempre [references/pitfalls.md](references/pitfalls.md) (erros que já
custaram refação) e [references/limites-do-programa.md](references/limites-do-programa.md) (áreas
seguras, som, e o que o programa ainda exige ou põe sozinho). O resto é sob demanda, pela tabela
[O sistema sabe fazer](#o-sistema-sabe-fazer). Cada script tem `--help`; as opções descritas nas references são as que
já mudaram uma entrega.

## Você escolhe

Gancho, estrutura, ritmo, duração, legenda, elementos na tela, efeitos, trilha, cor, capa e final vêm
da ficha do canal. Sem estilo aprovado, construa um com o usuário pelo [passo comum](../../canais/README.md)
depois de ver o material (passo 1) e antes do plano (passo 4). O teste pequeno aqui é uma prancha do
`preview.py` ou um trecho de 3 a 5 s com `build.py --range`. **Mostre a legenda e a trilha antes de
escolher:** sem os campos, todo vídeo sai com a mesma legenda branca de 3 palavras e sem música.
`caption_options.py` desenha oito legendas no quadro do vídeo
([opções, inclusive antes de o bruto chegar](references/legenda.md#posição-e-estilo-da-legenda)); as trilhas estão em
[trilha.md](references/trilha.md).

Também é escolha: abrir com título, com uma fala, com a ação ou sem nada escrito; mostrar interface animada,
gravação de tela, B-roll ou só a pessoa; terminar com tela final, com a fala ou em loop. Exemplos, só para abrir
ideias: um relato parado, sem efeito nem música; um passo a passo com a tela ao lado; uma esquete a dois; um
react de site. Antes de desenhar um elemento ou pedir um material, procure na [biblioteca](../clipforge-asset-library/SKILL.md).

Título de abertura e tela final do template têm desenho de anúncio. Num post orgânico calmo, veja antes as
[saídas](references/limites-do-programa.md#post-orgânico-sem-cara-de-anúncio).

O pedido é da Lotus ou de um braço dela? Leia também o perfil [references/style.md](references/style.md),
que o usuário pode aceitar, ajustar ou trocar. Em qualquer outro caso, não o use.
`examples/irisac-003/` e `examples/scenes-demo/` mostram o **formato** dos arquivos, não o estilo de
um vídeo novo.

Para títulos na área segura, enquadramento ou ganho entre voz e fundo numa sequência já montada
na área Edição, use a
[Skill de edição editorial](../clipforge-editorial-editing/SKILL.md#aplique-acabamento-à-sequência).

## O programa exige

- **Plano aprovado antes do render.** Nada de render completo antes de o usuário aprovar o plano
  (passo 4). Esquete de diálogo: a montagem no papel também espera o ok.
- **Trilha, se houver, só licenciada ou gerada e aprovada.** Música só com licença confirmada pelo usuário
  ou gerada por código (`python -m audio clima`) e aprovada por ele **depois de ouvir**. Pergunte antes de baixar
  qualquer faixa. Efeito sonoro é sintetizado pelo programa ou é arquivo com dono e licença.
- **Whisper primeiro, máquina depois.** Todo comando que carrega o Whisper passa pela fila do
  Whisper (`whisper_lock.py`) e só depois pede vaga ao agendador da máquina; render sempre pela
  fila ([fila-da-maquina.md](references/fila-da-maquina.md)). Ao cancelar à força, pare a árvore
  de processos inteira.
- **Só a fala do apresentador.** Nunca use o ditado de quem está fora de quadro; se uma frase
  do roteiro não foi gravada, use a versão que ele falou e avise. A legenda segue a fala real.
- **Não publique, não envie, não impulsione.** A aprovação do vídeo não autoriza publicação.
- **Não sobrescreva.** Não apague, mova ou sobrescreva nada em `data/`, `Clips/`, `videos/` ou
  `pacotes/`; entregas e faixas usam nomes novos, e a saída nunca é sobrescrita sem `--overwrite`.
- **Dados da interface são fictícios** e identificados («Simulação · dados fictícios»).
- **Marca do cliente.** Só o logo, as cores e a fonte do manual do cliente, nunca a paleta de
  outra marca.
- **Recorte RVM.** O modelo (GPL-3.0) nunca vai para o Git; `matte.py --download` só com o OK do
  usuário. O `opencv-python-headless` também só se instala com o OK dele.
- Não faça commit sem pedido explícito. O fluxo roda fora do ClipForge: não grava no SQLite nem
  altera transcrições ou revisões do app.

## Pré-requisitos

`.venv` do ClipForge (numpy, faster-whisper `medium`), FFmpeg e ffprobe no PATH, Chrome ou Edge
(`CHROME_PATH`), `npm install --prefix verticalad/renderer` uma vez por
máquina, kit de marca em `brands/<marca>/` (dentro desta Skill; `canais/` é na raiz do repositório; [cliente sem
manual](brands/README.md#novo-cliente)) e, só para recorte, o modelo RVM. Detector de rosto
opcional e detalhes: [references/pre-requisitos.md](references/pre-requisitos.md).

Trabalhe em `artifacts/vertical-ad/<slug>/` (ignorada pelo Git) e rode tudo da raiz do
repositório. Vários vídeos de uma vez: um agente por vídeo, um `BRIEF.md` comum e uma
transcrição por vez ([fila-da-maquina.md](references/fila-da-maquina.md)).

## Fluxo

Nos comandos, `$py = '.venv\Scripts\python.exe'` e `$va = 'verticalad/scripts'`.

1. **Material.** Localize bruto, roteiro, ficha do canal e referências. Compare o roteiro com o que foi
   gravado (o plano parte do material) e anote o conteúdo arriscado (telas e marcas de terceiros,
   pirataria, dados pessoais, palavrões). Zip de tomadas curtas: `ingest.py`; bruto longo:
   `sheet.py`; várias câmeras: `sync.py`; react de site e sala 3D entram como fontes.
   ```powershell
   & $py $va/material/ingest.py "<zip ou pasta>" --work artifacts/vertical-ad/<slug> --hotwords "<marca> <termos>" [--script <aba>.md]
   ```
2. **Quem fala.** Mapa de vozes; quem dita fora de quadro não entra no vídeo.
   ```powershell
   & $py scheduler/whisper_lock.py --media-seconds <duração> -- .venv\Scripts\python.exe $va/material/speakers.py "<bruto>" --work artifacts/vertical-ad/<slug> --hotwords "<marca>" --gaze
   ```
3. **Trechos.** Para cada frase do roteiro, uma fala completa que termine em fim de frase; o olhar
   para a câmera é escolha do estilo. Confira com `takes.py` (pela fila do Whisper) e ajuste as bordas com
   `bounds.py`. B-roll sem fala usa `"audio": "ambient"` ou `"mute"`. Esquete: montagem no papel
   com `paperedit.py` antes do primeiro render.
4. **Plano para aprovação.** Monte a tabela de [references/plan-template.md](references/plan-template.md)
   com o estilo combinado aplicado a este material. Defina a variante (`ad` ou `organic`) e os
   destinos (Reels, anúncio da Meta, TikTok, Shorts), que decidem a tela final e as áreas seguras.
   Diga o que falta (trilha, fonte, dados) e **espere a aprovação do usuário antes de renderizar**.
5. **Trilha.** Sem trilha, faixa licenciada ou faixa gerada por código: decida com o usuário.
   Faixa licenciada: sem o selo «Content ID Registered», com nota de licença em `Clips\_trilhas\`,
   e pergunte antes de baixar. Mande ouvir e só use depois da aprovação. Sem licença, sem trilha:
   omita `music` e o vídeo sai só com voz e, se houver, efeitos.
   ```powershell
   & $py $va/trilha/generate_track.py --mood <clima> --edit <edit.json> --work artifacts/vertical-ad/<slug> --drop-on "R1:<marca>" --seed 1 --register
   ```
   Com `--edit`, a faixa lê os tempos que a etapa `words` do passo 7 grava: rode essa etapa antes. O `--work` é
   [sempre a mesma pasta](references/build-e-previas.md#uma-pasta-só-em-todo---work).
6. **`edit.json` e `timeline.js`.** Todo caminho relativo, o `output` também, parte da pasta do `edit.json`. Parta do formato de um exemplo e escreva o que o plano pede:
   brutos (v2 para mais de um), trechos, coreografia ancorada em palavras (`word('R1','recado')`),
   variante e destinos. Num vídeo novo, declare `"defaults": "neutral"`: sem ele, o que faltar sai com a cor e o corte da Lotus
   ([limites](references/limites-do-programa.md#o-que-ele-põe-sozinho)). Escreva também `"color": "bt709"` em `overlay`
   (o MP4 sai com a cor pedida) e `"voiceSync": true` em `mix` (a voz sai no tempo da boca). São opcionais, e não entram em peça já aprovada sem pedido. O `zoom` centra no rosto; para mostrar mãos, use o
   `frame` do trecho. Zoom, virada, efeitos,
   glitch, palavra em pílula (`*`) e ganchos alternativos são opções. Use a biblioteca `Scenes.*` antes de escrever DOM à mão
   ([references/scenes.md](references/scenes.md)); as cores e as formas delas se escolhem por cena ou por vídeo. Confira a cor antes do render:
   ```powershell
   & $py $va/revisao/color_preview.py <edit.json> --work <work> [--ref R1:x,y,w,h]
   ```
7. **Build.** Antes de um build longo, `--plan` diz o que seria refeito, sem renderizar. Itere na
   interface com `--stages overlay` e `preview.py` (~12 quadros) e decida aberturas com
   `--range`; só então rode o build completo.
   ```powershell
   & $py scheduler/whisper_lock.py --audios <tomadas> -- .venv\Scripts\python.exe $va/montagem/build.py <edit.json> --work artifacts/vertical-ad/<slug> --stages words
   & $py $va/montagem/build.py <edit.json> --work artifacts/vertical-ad/<slug> --output <NNN>.mp4 --blocks --plan
   & $py $va/revisao/preview.py <edit.json> --work artifacts/vertical-ad/<slug> --sample 12
   & $py $va/montagem/build.py <edit.json> --work artifacts/vertical-ad/<slug> --stages overlay,base,audio,frames,compose
   ```
8. **Revisão como espectador.** Comece pelo resumo de QC e itere até passar; ouça os itens da
   fila de escuta.
   ```powershell
   & $py scheduler/whisper_lock.py --audios <tomadas> -- .venv\Scripts\python.exe $va/revisao/review.py <edit.json> --work artifacts/vertical-ad/<slug> --summary
   ```
9. **Capa**, se o destino pedir. Escolha o quadro com `cover_frames.py` e componha com
   `verticalad/covers/cover.js` e um `capa.json`, no estilo aprovado e só com cores do kit. Confira o corte 3:4 da grade
   do perfil com `--guias`.
10. **Entrega.** MP4 com número novo em `Clips\<Projeto>\` (`NNN - Título.mp4`) e a capa, sem
    sobrescrever nada; com ganchos, uma entrega por gancho (`NNN - Título - <id>.mp4`). Escreva
    uma nota curta com o que funcionou e o que deveria virar recurso do ClipForge. Relate os
    testes feitos e o que não foi verificado (por exemplo: áudio medido, não ouvido).

## O sistema sabe fazer

| Para | Leia |
|---|---|
| Áreas seguras, som e o que o programa exige, põe sozinho ou só avisa | [limites-do-programa.md](references/limites-do-programa.md) |
| Pedido da Lotus ou de um braço dela | [style.md](references/style.md) (perfil opcional) |
| Escrever o `edit.json`: campos, cor, variante, âncoras, `timeline.js` | [edit-json.md](references/edit-json.md) |
| Posição, tamanho e estilo da legenda, legenda sobre o rosto, trecho sem legenda, outro idioma | [legenda.md](references/legenda.md) |
| Vários brutos (v2), contraplano e rampa (`picture`), react de site, camadas, sala 3D | [edit-json-fontes.md](references/edit-json-fontes.md) |
| Ganchos, tarja, final da trilha, `music.py apply`, arquivos gerados | [edit-json-extras.md](references/edit-json-extras.md) |
| Vários vídeos em paralelo, fila do Whisper e da máquina, `--status`, log no PowerShell 5.1 | [fila-da-maquina.md](references/fila-da-maquina.md) |
| Zip de tomadas, roteiro × pasta, bruto longo, react de site, sala 3D, várias câmeras, conteúdo arriscado | [material.md](references/material.md) |
| Duas vozes, `--by pitch`, rosto, `--gaze` | [vozes.md](references/vozes.md) |
| Bordas dos trechos, B-roll, esquete de diálogo, `paperedit.py` | [trechos-e-esquete.md](references/trechos-e-esquete.md) |
| Trilha: geração por código, aprovação, reajuste, catálogo, `music.py apply` | [trilha.md](references/trilha.md) |
| Detalhes do passo 6: cor, pessoa recortada (`layout_test.py`), cenas | [montagem.md](references/montagem.md) |
| Ver o anúncio na tela Edição, decidir a escuta, trocar a trilha pela tela ou pela API | [tela-de-anuncios.md](references/tela-de-anuncios.md) |
| Build incremental, ganchos, `--blocks`, `--plan`, `preview.py`, `--range` | [build-e-previas.md](references/build-e-previas.md) |
| Resumo de QC, comparação com a referência, fila de escuta, legenda × rosto | [revisao.md](references/revisao.md) |
| Capa, foto HEIC, pessoa recortada sobre fundo | [capa.md](references/capa.md) |
| Cenas de interface `Scenes.*`, as cores e as formas delas | [scenes.md](references/scenes.md) |
| Sala do Cenário 3D (autoria) | Skill [`clipforge-scene3d`](../clipforge-scene3d/SKILL.md) |

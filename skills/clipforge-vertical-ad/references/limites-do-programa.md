# Limites do programa: o que é regra, o que ele põe sozinho e o que só avisa

Conteúdo: [Áreas seguras](#áreas-seguras-por-destino) · [O que ele exige](#o-que-ele-exige-hoje) · [O que ele põe sozinho](#o-que-ele-põe-sozinho) · [Post orgânico](#post-orgânico-sem-cara-de-anúncio) · [O que ele só avisa](#o-que-ele-só-avisa) · [Imagem e som](#imagem-e-som-que-todo-vídeo-recebe)

Leia antes de oferecer opções de estilo: conte ao usuário a limitação que afeta a escolha dele.

## Áreas seguras por destino

Regra em qualquer estilo. O `edit.json` declara `destinations` (sem o campo, valem os quatro). A prévia pinta as áreas cobertas dos destinos escolhidos e o `review.py` avisa quando legenda, card, botão ou texto da tela final ficam 0,2 s ou mais dentro delas. Em 1080×1920:

| Destino | Topo | Base | Laterais | Coluna de botões |
|---|---|---|---|---|
| `reels` (orgânico) | 220 | a partir de y 1500 | — | x ≥ 940, y 1000–1500 |
| `meta-ads` (anúncio de Reels) | 269 | a partir de y 1248 (672 px) | 65 | — |
| `tiktok` | 240 | a partir de y 1260 (660 px) | 120 | x ≥ 780 a partir de y 840 |
| `shorts` | 288 | a partir de y 1248 (672 px) | esquerda 48, direita 192 | — |

- **Área comum aos quatro:** x 120–780 × y 288–1248. Ponha ali o que precisa ser lido em todos os destinos.
- **Declare `destinations` em todo vídeo novo.** Com Meta, TikTok ou Shorts, o template usa o layout seguro: título de abertura em y 305, flash do logo em x 130 e tela final compacta (botão centrado em y 978; o `timeline.js` mira o cursor em `END_BTN_Y`). Sem o campo, vale o layout histórico, com título e tela final em áreas cobertas.
- **Só `reels` não é defeito:** o template mantém o desenho anterior (título em y 228, botão em y 1112) porque ele já cabe nas zonas do Reels; o layout seguro só entra com um dos outros três.
- **Pode ficar fora** só o que não precisa ser lido: elementos marcados com `data-safe="decor"` ou `"ignore"`.
- **Legenda:** no TikTok, um grupo com mais de ~480 px de largura sai da área; use grupos curtos ou `captions.fitSafe`. Ela não cobre rosto nem o detalhe de que a fala trata.

## O que ele exige hoje

| Exigência | Como lidar |
|---|---|
| `variant: "ad"` precisa do campo `endCard` | Com tela final, `{"seconds": x}`; sem ela, `"none"`. |
| `intro.seconds` é obrigatório | `0` começa direto no primeiro trecho. |
| Um kit em `brands/<marca>/` | Canal sem kit precisa de um antes ([brands/README.md](../brands/README.md)). |
| Os climas prontos da trilha por código são três | Outro clima: `--mood-file` com [um clima próprio](trilha.md), ou faixa licenciada. |

## O que ele põe sozinho

Sem o campo, sai a escolha dos primeiros vídeos aprovados. `"defaults": "neutral"` na raiz do `edit.json` tira de uma vez o `grade` da Lotus e o corte de `frame` do que faltar; use em todo vídeo novo que não siga o perfil dela. O resto se escolhe campo a campo:

| Campo ausente | O que sai | Para escolher |
|---|---|---|
| `grade` (ou `preset` dentro dele) | `lotus-dark`: escuro, contrastado, pele quente, vinheta | `"defaults": "neutral"` ou `"grade": "neutral"`, sem look; outro ponto de partida, [escrito no vídeo ou no kit](edit-json-extras.md#ponto-de-partida-de-cor-preset-como-objeto) |
| `endCard` em `organic` | tela final de 2,0 s | `"none"` ou `{"seconds": x}` |
| `frame` | escala 1,2, corte x 0 e y 220, rosto em [648, 690]: corta as laterais, o topo e as **mãos** | `"defaults": "neutral"` (quadro inteiro) ou os quatro campos de `frame`, medidos no bruto |
| `captions.style` | y 1180, 64 px, branco, negrito, centrado, com sombra; cada palavra salta | [as opções de legenda](legenda.md#posição-e-estilo-da-legenda) |
| `captions.maxWords` | grupos de até 3 palavras quando o trecho não tem `text` | o número, ou `\|` no `text` |
| `mix` | −14 LUFS, −1,5 dBTP, trilha em −11 dB, efeitos em −3 dB | os campos de `mix` |
| `colors` nas cenas `Scenes.*` | card escuro, texto branco e os tons dos vídeos aprovados | [`opts.colors` ou `Scenes.colors`](scenes.md#cores-das-cenas) |
| `scenes.shape` | letra, cantos, linhas e sombra dos vídeos aprovados | [cinco campos para todas as cenas](scenes.md#formas-das-cenas); outra forma, em `overlay.css` |
| palavra com `*` | pílula na cor `problem` do kit até `captions.problemUntil`, depois na `accentDeep` | `captions.style.keyword`: outra cor, canto reto ou só a cor do texto; sem `*`, nenhum destaque |

O template traz celular, card, glitch, chamada e tela final prontos, no desenho de um anúncio; o `timeline.js` decide o que se vê e esconde o resto com `S($(id), 0)` em todo quadro (`examples/scenes-demo/` mostra como). Outro desenho vai em `overlay.html` e `overlay.css`.

## Post orgânico sem cara de anúncio

As saídas que existem hoje, para misturar conforme o estilo escolhido:

| Parte | Saídas |
|---|---|
| Abertura | `"intro": {"seconds": 0}` e nenhum `CONTENT.hook`: começa na gravação, sem título. Com título: outro tamanho, peso ou lugar para `#hook` em `overlay.css` (com `!important`, que o template também usa), sem `*` para não ter pílula. |
| Final | `"endCard": "none"`: acaba no último trecho. Ou `{"seconds": x}` só com logo e frase: esconda `eBtn`, `eRipple`, `eChev` e `cursor`. |
| Desenho próprio | `overlay.html` e `overlay.css`, com o `timeline.js` mostrando os seus elementos no lugar dos do template. |

Vazio não esconde: sem `CONTENT.endButton`, o botão aparece sem texto. Confira num quadro do `preview.py`.

## O que ele só avisa

O `review.py` mede com os números do perfil da Lotus. São avisos, não bloqueiam. Se o estilo aprovado pede outra coisa, escreva o número dele em `review` no `edit.json`, por exemplo `"review": {"rhythm": {"minGap": 0.4, "maxGap": 12}, "glitchMax": 6, "musicUnderVoiceDb": 14}`:

- **ritmo:** entradas de interface a menos de 1,2 s em média, ou mais de 4 s sem evento visual (`review.rhythm`; `"off"` só mede);
- **glitch:** mais de duas janelas (`review.glitchMax`, ou `"off"`);
- **trilha:** menos de 18 dB abaixo da voz (`review.musicUnderVoiceDb`, de 6 a 60). Aqui a clareza da fala é proteção, por isso não há `"off"`: antes de baixar o número, ouça e peça que o usuário ouça;
- **cor:** dominante no branco acima de 8 níveis e trecho que destoa da mediana.

## Imagem e som que todo vídeo recebe

- **HDR do iPhone:** o bruto HLG/Dolby Vision vira SDR com `zscale` + `tonemap=hable` (npl 100) antes do `grade`. Sem isso a imagem fica cinza. A conversão da Edição é opção: [camada `hdr` ou `log`](edit-json-extras.md#ajuste-de-cor-da-edição-no-grade).
- **Voz:** cada trecho é igualado a −20 LUFS; depois passa-alta de 85 Hz, `afftdn`, EQ (−2 dB em 220 Hz, +2,5 dB em 3,2 kHz), gate suave, compressor e limitador. Dois desses filtros atrasam a voz em 30 ms; `"mix": {"voiceSync": true}` desconta.
- **Trilha:** abaixa sozinha sob a voz (sidechain). Com `musicDb` −11, fica ~19–21 dB abaixo dela.
- **Mixagem:** loudnorm em duas passagens; depois do AAC, o pico fica em torno de −1 dBFS.
- **Efeitos:** só os que o `edit.json` lista: sintetizados pelo programa, ou uma gravação com dono e licença.
- **Dados:** a interface usa dados fictícios coerentes e diz isso na tela («Simulação · dados fictícios»).

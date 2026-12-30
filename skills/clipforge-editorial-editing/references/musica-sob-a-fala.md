# Música sob a fala

Uma música por sequência, por baixo da gravação. É opção, nunca padrão: sem pedido, a sequência só tem o som da própria gravação. A escuta, a prévia e o MP4 saem com a mesma música, e a voz não muda. [Regra completa](../../../docs/index.html#musica-sequencia)

## Só arquivo que o usuário autorizou

O ClipForge não busca nem baixa música, e você também não. O usuário diz qual é o arquivo local (WAV, FLAC, MP3 ou M4A), quem fez, a licença e a autorização. Registre o que ele disse, com as palavras dele. Nunca preencha licença ou autorização por conta própria: sem uma delas, o arquivo é recusado.

## Na tela

Em **Editar**, abra **Som → Música de fundo**:

1. Arquivo novo: **Importar arquivo autorizado**. O original não é alterado, e o projeto guarda uma cópia.
2. Escolha a **Música** e ouça ali mesmo.
3. Acerte onde ela começa e termina no vídeo (a tela sugere do ponto do vídeo até o fim), a partir de que segundo da música, o volume, a entrada e a saída suaves.
4. Se o usuário quiser, marque **Baixar a música quando alguém fala** e **Repetir a música se ela acabar antes**.
5. **Pôr a música**. Ela grava na hora, toca no vídeo do centro e aparece na linha do tempo, na faixa **Música**. Ali, arraste o meio para mudar onde ela começa e as bordas para aparar. Aparar o começo não tira o resto do lugar, a não ser que ela repita: a repetição volta para o ponto novo e, se faltava menos de 1 segundo para a emenda, a música recomeça do ponto de entrada. A tela avisa; escute.

Com música no vídeo, **Trocar a música** substitui tudo o que foi escolhido antes. **Tirar a música** remove. Os números que a tela mostra ao abrir são só um ponto de partida.

## Pela API

Importe com `POST /music-assets`, ouça de novo em `/music-assets/{assetId}/content`, use o `id` devolvido em `put-music` e retire com `delete-music`. [Rotas e exemplo](../../../docs/index.html#api-musica-sequencia) No clipe num pedido só, é o campo `music`, em segundos. [Campos](../../../docs/index.html#api-montagem-clipe)

## Baixar sob a fala

`duckDb` diz quantos dB a música desce enquanto alguém fala. Ela segue as palavras da transcrição, então acompanha cortes e trechos movidos. O usuário aprovou de ouvido 12 dB com a música em −6 dB (24/12). É a oferta da tela, não a regra de todo vídeo: uma gravação mais alta ou uma música mais cheia pede outro número.

Um trecho com som e sem transcrição recusa a redução. Use **Legendar pela fala** nele, ou deixe só o volume.

## Efeito sonoro numa sequência

A sequência não tem faixa de efeito. O único lugar que aceita som de fora é o da música, e nele cabe um arquivo. Dá para pôr ali um WAV só de efeitos, com perdas. Conte-as ao usuário e só faça com o sim dele:

- **Ocupa o lugar da música.** Para ter os dois, o arquivo já precisa chegar somado, e nenhum comando do ClipForge grava essa soma: `pista` grava só os efeitos, e `mixar` grava um MP4. Somar é um passo de FFmpeg, fora do programa, e depois disso não se muda um sem o outro.
- **O tempo é o do vídeo, não o da fala.** Cortar, mover ou inserir um trecho antes do efeito o deixa fora do lugar, e nada avisa. Faça isso por último; mudou a montagem, refaça o WAV e troque a música.
- **A redução e o volume pegam tudo.** Com `duckDb`, o efeito que cai sobre a fala desce junto. `gainDb` é um só; o volume de cada efeito vai na lista.
- **Repetir repete os efeitos.** Faça o arquivo com a duração do vídeo e deixe `loop` desligado.

Como fazer, com a montagem fechada:

1. Leia `durationFrames` da versão e divida por 30: é a duração em segundos. Ache na prévia o segundo de cada efeito.
2. Escreva `tempos.json`, com o vídeo como um plano só, e `lista.json`. `em` é quando o som começa; a ficha dele diz quanto depois vem o ataque:

   ```json
   {"dur": 12.0, "planos": [{"plano": 1, "ini": 0, "dur": 12.0}], "falas": []}
   ```
   ```json
   [{"som": "patinho:triste", "plano": 1, "em": 3.2}]
   ```
3. `python -m audio pista lista.json tempos.json efeitos.wav`. Os sons que existem: [Som e música](../../clipforge-sound-and-music/SKILL.md).
4. Importe o WAV e use `put-music` de 0 a `durationFrames`, com `fromSeconds` 0, sem `duckDb` nem `loop`. Ouça o trecho antes de entregar.

Quem precisa de vários efeitos presos à imagem ou à fala tem isso, sem essas perdas, no [anúncio vertical](../../clipforge-vertical-ad/SKILL.md) e na [história](../../clipforge-story-animation/references/voz-e-som.md#3-trilha-e-efeitos).

## Quando algo é recusado

| Aviso | O que fazer |
|---|---|
| A música é mais curta que o trecho | encurtar o trecho, mudar o ponto de entrada ou, se o usuário quiser, repetir |
| O trecho não tem transcrição | legendar por palavra ou tirar a redução |
| A música precisa caber na sequência | um corte encurtou o vídeo: ajuste ou retire a música nas mesmas mudanças |
| A música mudou desde a autorização, ou sumiu | importar de novo o arquivo que o usuário confirmar |

## Antes de entregar

1. Em **Escutar o som**, ouça **Todo o som** e depois só a faixa **Música**. Confira o começo e o fim de cada fala.
2. A música muda o volume do conjunto. Exporte e rode o [nível do MP4](revisao-do-audio.md#nível-do-mp4-e-escuta-ab).
3. Medir não aprova: quem diz se a fala continua clara é o usuário.

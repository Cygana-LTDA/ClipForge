# Música sob a fala

Uma música por sequência, por baixo da gravação. É opção, nunca padrão: sem pedido, a sequência só tem o som da própria gravação. A escuta, a prévia e o MP4 saem com a mesma música, e a voz não muda. [Regra completa](../../../docs/index.html#musica-sequencia)

## Só arquivo que o usuário autorizou

O ClipForge não busca nem baixa música, e você também não. O usuário diz qual é o arquivo local (WAV, FLAC, MP3 ou M4A), quem fez, a licença e a autorização. Registre o que ele disse, com as palavras dele. Nunca preencha licença ou autorização por conta própria: sem uma delas, o arquivo é recusado.

## Na tela

Em **Edição → Sequência → Montagem**, abra **Música sob a fala**:

1. Arquivo novo: **Importar arquivo autorizado**. O original não é alterado, e o projeto guarda uma cópia.
2. Escolha a **Música** e ouça ali mesmo.
3. Acerte onde ela começa e termina no vídeo, a partir de que segundo da música, o volume, a entrada e a saída suaves.
4. Se o usuário quiser, marque **Baixar a música quando alguém fala** e **Repetir a música se ela acabar antes**.
5. **Pôr a música no lote**, **Simular lote** e **Aplicar lote**. Ela aparece na linha do tempo, na faixa **Música**.

**Trocar a música no lote** substitui tudo o que foi escolhido antes. **Tirar a música no lote** remove. Os números que a tela mostra ao abrir são só um ponto de partida.

## Pela API

Importe com `POST /music-assets`, ouça de novo em `/music-assets/{assetId}/content`, use o `id` devolvido em `put-music` e retire com `delete-music`. [Rotas e exemplo](../../../docs/index.html#api-musica-sequencia) No clipe num pedido só, é o campo `music`, em segundos. [Campos](../../../docs/index.html#api-montagem-clipe)

## Baixar sob a fala

`duckDb` diz quantos dB a música desce enquanto alguém fala. Ela segue as palavras da transcrição, então acompanha cortes e trechos movidos. O usuário aprovou de ouvido 12 dB com a música em −6 dB (24/12). É a oferta da tela, não a regra de todo vídeo: uma gravação mais alta ou uma música mais cheia pede outro número.

Um trecho com som e sem transcrição recusa a redução. Use **Legendar por palavra** nele, ou deixe só o volume.

## Quando algo é recusado

| Aviso | O que fazer |
|---|---|
| A música é mais curta que o trecho | encurtar o trecho, mudar o ponto de entrada ou, se o usuário quiser, repetir |
| O trecho não tem transcrição | legendar por palavra ou tirar a redução |
| A música precisa caber na sequência | um corte encurtou o vídeo: ajuste ou retire a música no mesmo lote |
| A música mudou desde a autorização, ou sumiu | importar de novo o arquivo que o usuário confirmar |

## Antes de entregar

1. Ouça **Áudio** com a **Mixagem completa** e depois só a faixa **Música**. Confira o começo e o fim de cada fala.
2. A música muda o volume do conjunto. Exporte e rode o [nível do MP4](revisao-do-audio.md#nível-do-mp4-e-escuta-ab).
3. Medir não aprova: quem diz se a fala continua clara é o usuário.

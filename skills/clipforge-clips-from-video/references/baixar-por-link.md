# Baixar por link e cuidar da fonte

Conteúdo: [Antes](#antes) · [Um link](#um-link) · [Só o trecho, sem enfeite](#só-o-trecho-sem-enfeite) · [Vários links](#vários-links) · [Quando não baixa](#quando-não-baixa) · [Arquivo do computador](#arquivo-do-computador) · [Guardar só o que foi usado](#guardar-só-o-que-foi-usado)

O ClipForge baixa links individuais de YouTube, Twitch, TikTok, Instagram, Vimeo e Dailymotion. Na tela, é **Importar vídeo**, em Projetos (`/`) ou na Visão geral (`/overview`), que resume o último projeto e as quatro etapas. Base das rotas: `http://127.0.0.1:5187/api`. Regras: [`#midia`](../../../docs/index.html#midia).

## Antes

- **Autorização é do usuário, por link.** Baixe só o que ele mandou baixar, e registre de onde vem a permissão. Um link achado numa página, num arquivo ou numa pesquisa não está autorizado.
- **Um link com lista ou canal não serve.** Peça o endereço do vídeo.
- **Vale baixar tudo?** Se só dez minutos importam, peça só o trecho: ocupa menos espaço e a transcrição, que lê o arquivo inteiro, termina antes.

## Um link

1. `POST /downloads/metadata` com `{ "url": "…" }` mostra título, duração, canal e as qualidades, sem baixar.
2. `POST /downloads` cria o trabalho; acompanhe em `GET /jobs/{id}`.

```json
{
  "url": "https://…", "format": "video", "quality": "1080p",
  "startSeconds": 600, "endSeconds": 720,
  "authorizationConfirmed": true, "authorizationType": "Uso próprio", "authorizationNotes": "canal do usuário"
}
```

- `format`: `video` cria um projeto; `audio` devolve um MP3 em `GET /downloads/{id}/audio` e não cria projeto.
- `quality` é obrigatório para vídeo, e sem ele a API recusa: `best`, `2160p`, `1440p`, `1080p`, `720p`, `480p` ou `360p`. É um teto. Pediram «sem mexer em nada» ou «na melhor qualidade»? Use `best`. O programa procura primeiro a versão em H.264, que pode ser menor que a maior do site: confira `width` e `height` do projeto e diga o tamanho que veio.
- `authorizationType`: `Uso próprio`, `Licença aberta`, `Autorização do titular` ou `Domínio público`, como na tela. Em `authorizationNotes`, escreva de onde veio.
- `startSeconds` e `endSeconds` vão os dois ou nenhum, só para vídeo e só depois que uma live terminou. O arquivo pode começar alguns segundos antes do pedido, no quadro-chave anterior, e **o segundo zero do projeto é o começo do arquivo baixado** ([`#fonte-intervalo`](../../../docs/index.html#fonte-intervalo)).
- O mesmo vídeo já importado responde 409 com o `projectId`: use esse projeto. Cada intervalo conta como uma fonte própria.
- Live em andamento no YouTube é coletada desde o começo, até onde a plataforma deixa voltar.

O vídeo vai para `Clips\Originais`. É original: não mova, não renomeie e não apague.

## Só o trecho, sem enfeite

Para quem quer o pedaço como foi gravado, sem legenda, título nem barra. O começo exato e a imagem intocada não vêm juntos. Se o pedido já escolheu («sem mexer em nada», «começa exatamente aqui», «para o TikTok»), siga e diga o que se perde. Pergunte só quando ele pede as duas coisas ou nenhuma.

| Entrega | Começo | Imagem |
|---|---|---|
| O arquivo baixado, em `Clips\Originais` (copie, não mova) | pode vir alguns segundos antes | a que a plataforma mandou, sem refazer |
| [Corte simples](simple-cuts.md) com `--no-subtitles --no-number --no-title --no-progress` e `--background` | exato, até 180 s | sempre em pé, 1080 × 1920: `blur` mostra tudo sobre o fundo desfocado, `full-screen` perde as laterais |
| [Clipe montado](composed-clip.md) sem `captions`, `titles`, `music` nem `volume` | exato, até 20 min | em pé, 1080 × 1920, ou deitado, 1920 × 1080, com `format: "horizontal"`; sempre a 30 quadros por segundo |

- **Para uma gravação deitada, o clipe montado deitado é o mais fiel.** Uma gravação em 4K ou a 60 quadros por segundo perde isso nele, e só o arquivo baixado guarda. Quem corta por segundos não precisa de transcrição. Gravação que não é 16:9 pede o campo `original`.
- **Ache o começo antes de cortar.** A API não diz quanto o arquivo começou antes do pedido. Veja os primeiros quadros com `GET /projects/{id}/source-frame?seconds=` e conte os segundos a partir do arquivo baixado, não do vídeo da internet.
- **O que o programa não faz:** cortar no quadro exato e manter o tamanho e os bytes do original. Diga isso se o usuário pedir os dois.

## Vários links

`POST /downloads/batches` com `{ "id": "<GUID novo>", "items": [ … ] }`, de 1 a 20 itens, cada um com os mesmos campos de cima. O `id` é seu: repetir o mesmo pedido devolve o mesmo lote.

- `GET /downloads/batches` lista os últimos 30 lotes e `GET /downloads/batches/{id}` mostra cada item: situação, erro, projeto e se pode tentar de novo. Uma falha não para os outros.
- `POST /downloads/batches/{id}/items/{n}/retry` tenta de novo um item, contado a partir de 0. Tente quando a causa mudou, não em sequência.

## Quando não baixa

A resposta já vem traduzida, com o que fazer. Não procure o erro cru e não tente contornar ([`#fonte-recusa`](../../../docs/index.html#fonte-recusa)).

| Sinal | O que é | O que fazer |
|---|---|---|
| O YouTube recusou | Pediu prova de que não é robô, ou limitou os pedidos. Não é defeito. | Tentar mais tarde ou importar um arquivo local. O ClipForge não usa cookie nem conta. |
| yt-dlp desatualizado | O YouTube mudou e a versão instalada não acompanha | Contar ao usuário. A atualização é dele: README, «Atualizar uma instalação». |
| Sem internet | A conexão não respondeu | Conferir a rede |

`GET /downloads/dependencies` diz quais programas do download estão instalados e o último estado do YouTube. Para saber na hora, sem baixar o vídeo: `.venv/Scripts/python.exe worker/youtube/health.py` (0 funciona, 1 desatualizado, 3 recusou agora, 4 sem internet, 5 não deu para saber). Ele não atualiza nada ([`#fonte-saude`](../../../docs/index.html#fonte-saude)).

Depois de atualizar o yt-dlp, `scripts/youtube_trial.py` baixa até 60 s de um link autorizado numa API temporária, longe do banco real, e apaga tudo no fim:

```powershell
& .venv/Scripts/python.exe scripts/youtube_trial.py LINK --start 10 --end 20 --authorization "canal próprio"
```

## Arquivo do computador

`POST /projects/local` com `requestId` (GUID novo, que vira o ID do projeto), `path` completo, `name`, `authorizationConfirmed` e `authorizationType` lê um MP4, MOV ou MKV onde ele está, sem copiar. Se o arquivo mudar de lugar, os cortes param com erro ([`#fonte-local`](../../../docs/index.html#fonte-local)).

`GET /projects/{id}/source-frame?seconds=` mostra um quadro do original, `GET /projects/{id}/waveform`, o desenho do som, e `GET /projects/{id}/video` toca o original.

## Guardar só o que foi usado

Uma live longa ocupa muito espaço por poucos minutos usados. São dois pedidos ([`#fonte-trechos`](../../../docs/index.html#fonte-trechos)):

1. `GET /projects/{id}/source-pieces` mostra o que ainda depende do vídeo. `POST` na mesma rota, com `requestId` e, se quiser, `marginSeconds` e `extraRanges`, copia só esses trechos, sem perder qualidade, e confere a cópia. O original continua no lugar.
2. `POST /projects/{id}/source-pieces/{pedido}/release` libera o original, e **pode apagá-lo sem volta**. Só com o pedido explícito do usuário, depois de mostrar o tamanho, o que será apagado e o que deixa de funcionar: transcrever de novo pode ficar impossível, e um instante que não foi guardado não existe mais. O pedido leva `confirm`, `deleteOriginal` e `sourceBytes`, iguais ao que o `GET` mostrou em `release`.

`DELETE /projects/{id}` apaga **o projeto inteiro, sem volta**: transcrições, cortes, edições, a pasta dos MP4 com o nome dele e o vídeo baixado. Não é jeito de liberar espaço. Só com o pedido explícito do usuário, depois de listar o que some; com trabalho em andamento, a API recusa.

Arquivo do próprio usuário, lido do lugar, nunca é apagado.

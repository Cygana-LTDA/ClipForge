# A sala no anúncio vertical

Conteúdo:

- [`attach`: a cena vira fonte do `edit.json`](#attach-a-cena-vira-fonte-do-editjson)
- [O build](#o-build)
- [Entrega N7](#entrega-n7)
- [Narração sem gravação](#narração-sem-gravação)
- [Trocar o cenário ou a voz depois](#trocar-o-cenário-ou-a-voz-depois)

## `attach`: a cena vira fonte do `edit.json`

```powershell
& $py -m scene3d.author attach --document cena/scene.json --edit edit.json --source SALA --profile N6
```

- Escreve `sources.SALA = {"kind": "scene3d", "document": "cena/scene.json", "profile": "N6"}`
  (contrato `clipforge.vertical-ad-edit` v2, [edit-json.md](../../clipforge-vertical-ad/references/edit-json-fontes.md#fonte-scene3d-sourcesidkind-scene3d)).
  Uma fonte de mesmo id que era outra coisa (o MP4 declarado à mão na F2, como
  `"kind": "screen"`) é substituída, e a saída diz isso.
- Cada take que a cena cobre ganha `picture: {"source": "SALA", "start": <início
  dele na cena>}` e `frame` cheio (`scale` 1, sem corte; o `face` fica). A camada
  da pessoa (`takes[].layers` com `matte`) não muda.
- Valida a cena contra o edit e o edit resultante pelo `adlib.load_edit` do
  anúncio antes de gravar; o edit anterior vai para `revisoes/`.

## O build

```powershell
& $py verticalad/scripts/montagem/build.py edit.json --work <work>
```

Antes da primeira etapa de render da execução (`base`, `frames` ou `compose`), o build:

1. valida a cena contra **este** edit e confere que cada take coberto mostra o
   próprio lugar na cena (em tempo real: sem `freeze` nem rampa);
2. recorta antes os `matte: "auto"` dos takes cobertos (a sombra da pessoa na
   sala vem desse alfa);
3. chama `python -m scene3d.render --profile <perfil> --range 0:<fim> --edit
   edit.json --words <work>/words.json`, que entra na fila da máquina e reaproveita
   o cache por take do Cenário 3D;
4. confere o manifesto, o SHA-256 e o número de quadros e deixa o vídeo em
   `<cache de mídia>/scene3d/<hash>.mp4`, trocado só quando o render muda.

Com um móvel na frente da pessoa (`props[].front`), o build lê a máscara que o mesmo render
gravou e repõe a sala por cima da pessoa; o `edit.json` não muda. No perfil `N2` não há máscara.

Com `cast[].relight`, o build escurece a pessoa pela medida que o mesmo render gravou no manifesto
(`relight[]`), e a sombra de contato enfraquece junto; o `edit.json` não muda.

`build.py --plan` mostra a sala como «confere no build». O `--range` do build
também renderiza a sala antes da prévia. Um gancho (`hooks[]`) usa o mesmo
vídeo da versão principal, que vai até o último quadro que qualquer versão
mostra. Um gancho que mostra a sala num take coberto precisa cortar os mesmos
segundos do bruto que a versão principal (a sala segue as palavras dela); senão
o build para com erro.

Perfis da fonte: `N2` (animatic, para o ritmo com legenda e trilha), `N6`
(rascunho da peça; é o que o usuário aprova) e `N7` (entrega). A sala do N6 sai
em 540×960 e é ampliada pela normalização da fonte: serve para julgar a peça, não
para publicar.

## Entrega N7

1. A aprovação da peça precisa valer para todas as salas
   (`scene3d.approval status`).
2. `attach … --profile N7` troca só o perfil da fonte (o take do edit não muda,
   então a aprovação continua valendo).
3. O build renderiza a sala em Cycles 1080×1920 (cerca de 25 min por take de 8 s
   na RX), um pedaço por take, cedendo a vez na fila entre os pedaços. O render
   recusa rodar (`approval.*`) se alguma sala diferir da aprovada.

A entrega aprovada continua sem autorização para publicar.

## Narração sem gravação

Quando ainda não há gravação de áudio, a fala sai do **clone da voz do usuário**,
a voz padrão em pt-BR (`voxcpm2:clone-user`), pela cadeia de narração de
produção: `composer.py narrate` da Skill
[`clipforge-animation-composer`](../../clipforge-animation-composer/references/narration.md)
numa raiz de dados descartável (`--scratch-approve` só nela; na raiz real, as
aprovações são do usuário no `/production`). A transcrição Whisper do pipeline
desse WAV é a autoridade de tempo: os índices das palavras saem dela, nunca do
texto do roteiro. A referência da voz fica só em `voices/`, fora do Git; os pesos
vêm do cache local, sem download.

Enquanto não há vídeo da pessoa, o piloto usa uma pessoa sintética de
propósito (uma figura de desenho que ninguém confunde com o usuário) com a voz
da narração:

```powershell
& $py -m scene3d.person.pilot --out <pasta> --audio narration.wav --transcript transcript.json --prepare-only
```

Ele monta na pasta o `edit.json` com o take medido pela transcrição (até a
última palavra ouvida + 0,45 s), a gravação sintética com a voz, o recorte e o
`words.json`, e enche o cache de palavras do anúncio com a mesma transcrição
(o build não transcreve de novo com outro modelo, `--no-whisper`). O `edit.json`
novo já traz `overlay.color` (a interface sai com a cor pedida); se a pasta já tem
um `edit.json`, vale a escolha dele, com ou sem o campo. Daí em
diante o fluxo é o mesmo: `author new`, pranchas, `attach` e build. O texto da
narração é provisório até o usuário aprovar; não o copie para a documentação.

Com um vídeo da pessoa, o mesmo comando a põe na sala, com o recorte que já existir:

```powershell
& $py -m scene3d.person.pilot --out <pasta> --recording video.mp4 --matte <recorte> --start 1 --end 8 --words synthetic
& $py -m scene3d.person fit --document <pasta>/scene.json --take R1
```

Use `--edit` e `--document` para o anúncio e a cena do usuário (o edit anterior fica em
`revisoes/`). `--words synthetic` serve só para ver a sala antes da voz: a aprovação e a entrega
recusam esses tempos (`docs/index.html#cenario-3d-gravacao`).

O que só a gravação real responde: a borda do recorte (cabelo, mãos, halo), a
luz e a cor da pessoa casando com a sala, se ela «senta» na sala, e a legenda
sobre o rosto em movimento.

## Trocar o cenário ou a voz depois

A peça não prende nem o cenário nem a voz; os dois trocam sem refazer o resto.

- **Cenário.** Objetos novos entram primeiro no catálogo
  (`scene3d/library/library.json`, CC0 ou CC BY com o crédito, com SHA-256) e são baixados só com
  `python -m scene3d.library fetch --download` e o OK do usuário. Na cena, a troca
  é `author set` na sala (kit, `props`, visual): grava uma revisão, muda o
  `takeHash` só daquela sala e o build refaz só os takes dela; a aprovação dessa
  sala cai e precisa da frase do usuário de novo.
- **Voz.** Os eventos apontam para palavras do `text` do take no `edit.json`, não
  para tempos: uma narração nova (outro motor, mais amostras da voz) com o mesmo
  texto só troca o áudio e a transcrição. Refaça o espaço de trabalho com
  `scene3d.person.pilot --prepare-only` (ou a gravação real) e o `words.json`; o
  documento continua válido e os tempos saem da transcrição nova. Se o texto do
  take mudar, reancore cada evento com `author event --word`: o validador só
  recusa índice fora do texto (`ref.word_out_of_range`); um índice que ainda
  existe passaria a cair noutra palavra.

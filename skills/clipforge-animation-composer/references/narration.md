# Narração e transcrição: da narrativa aprovada aos índices de palavras

Conteúdo:

- [Escolher a voz](#escolher-a-voz)
- [Cadeia de produção](#cadeia-de-produção)
- [Ler a transcrição](#ler-a-transcrição)
- [Escolher `wordStart` e `wordEnd` por cena](#escolher-wordstart-e-wordend-por-cena)

A animação não tem tempo próprio: o tempo de cada cena vem das palavras da
**transcrição imutável** da narração publicada (Whisper do pipeline). O roteiro
escrito não é autoridade temporal. Esta referência liga a narrativa aprovada ao
`audio.narration` do documento.

## Escolher a voz

A voz é do canal: use a da ficha ou combine uma com o usuário antes de narrar.

```powershell
& $py $c voices --language pt-BR --api http://127.0.0.1:5187
```

1. Mostre as vozes da lista e ofereça uma amostra curta da mesma frase em duas ou
   três delas (Skill [`clipforge-narration-producer`](../../clipforge-narration-producer/SKILL.md)).
2. Grave a escolha no `narrative.json`: `"voice": { "modelId": "…", "voice": "…" }`,
   com `style` se a voz aceitar.
3. **A voz do próprio usuário** (`voxcpm2:clone-user`, `qwen:clone-user`) é o clone
   de uma pessoa. Só entra quando ele pede, para um vídeo dele. O `narrate` exige
   então `--owner-voice "a frase dele"` e guarda a frase em `ids.json`. Nunca a
   ofereça a outro canal ou cliente, nem como sugestão.

Sem `voice`, o `narrate` para e mostra a lista sempre que a voz padrão do idioma for
a do usuário, como é em pt-BR. Em inglês, a padrão é Kokoro `am_michael`. Quem chama
a API direto precisa do mesmo cuidado: perfil sem `modelId` e `voice` usa a padrão.

## Cadeia de produção

A narração vive num **projeto de produção** (`/api/production-projects`), com
portões de aprovação, e o documento de animação a cita. A cadeia, em ordem:

| Etapa | Rota (sob `/api/production-projects`) | Portão |
|---|---|---|
| Briefing (`language` `pt-BR` ou `en`) | `POST /` com `{ brief }` | aprovar a revisão do briefing |
| Pesquisa com fontes e afirmações `verified` (cada afirmação com trecho de evidência) | `POST /{id}/research/imports` (`clipforge.research-import` v1) | aprovar a revisão da pesquisa |
| Roteiro | `POST /{id}/script/imports/apply` (`clipforge.script-import` **v2**; v1 só inglês) | aprovar a revisão do roteiro |
| Perfil de voz | `POST /{id}/narration/profiles` com `language` (`pt-br`, `en-us` ou `en-gb`), `modelId` e `voice` escolhidos | — |
| Job de narração | `POST /{id}/narration/jobs` | — |
| Transcrição | automática depois do job; `GET /{id}/narration` até `currentRevision.transcript.status = completed` | — |

Quando o usuário pede a voz dele: a referência fica na pasta `voices/` da raiz do
repositório, **ignorada pelo Git** (nunca commite, mova ou apague):
`voices/pt-BR/clone-reference.24k.wav` e `voices/pt-BR/clone-reference.txt`
(transcrição exata, UTF-8). Sem `Narration:Gpu:CloneReferenceWav`/`…Text`
configurados, a API usa essa convenção; não defina variáveis de ambiente para
isso. A referência vigente é a **v3** aprovada pelo usuário (cópia byte a byte de
`artifacts/animation-f0/voice/clone-reference/user-reference-v3.24k.wav` e
`user-reference-v3.text.txt`, metadados em `reference-v3.json`). O venv e os pesos
ficam em `%USERPROFILE%\.cache\clipforge\` (o repositório está no OneDrive), e a
API acha o venv sozinha quando o repositório não tem `.venv-narration`.
Narrações feitas com a referência anterior (v2) continuam válidas; diga no
relatório qual referência cada uma usou. O
idioma do perfil precisa ser o do roteiro aprovado (`narration_language_mismatch`
caso contrário). Se a API responder `narration_default_unavailable` ou
`narration_voice_unavailable`, leia `GET /api/narration-models` (`unavailableVoices`
explica o motivo), avise o usuário e **pare**: não troque de voz sozinho.

Detalhes de perfis, seeds, regeneração por parágrafo, erros e auditoria estão
na Skill [`clipforge-narration-producer`](../../clipforge-narration-producer/SKILL.md);
roteiro e pesquisa, em `clipforge-english-scriptwriter` e
`clipforge-research-dossier`. Na **raiz de dados real**, os portões são do
usuário (ele aprova em `/production/{id}`): entregue-lhe a narrativa e os IDs e
espere. Quem tem delegação explícita, ou trabalha numa raiz descartável, pode
usar o auxiliar:

```powershell
& $py $c narrate narrative.json --out work --api http://127.0.0.1:5187 --scratch-approve [--seed 2]
```

O comando cria a produção a partir do `narrative.json` (uma seção do roteiro
por cena, em estrutura livre, e um parágrafo por frase; o roteiro aceita até 80
seções e 400 parágrafos, a conta de um vídeo de 20 minutos, e o que passa é recusado), **aprova briefing, pesquisa e roteiro por
conta própria** (daí o `--scratch-approve`), cria o perfil e o job, espera a
transcrição e grava em `--out`:

- `narration.wav`, `transcript.json` (índice, texto, `startSeconds`,
  `endSeconds`), `ids.json`;
- `speech-check.json`: por parágrafo do roteiro, o que o Whisper ouviu e quantas
  palavras bateram. O comando lista os que ficaram abaixo de 80%: ouça esses antes de
  montar. É aviso, não reprovação, e número por extenso ou em algarismos conta igual;
- `audio-narration.json`: o bloco `audio.narration` do documento (os dois IDs
  e o `transcriptContentHash`), tirado do `basis.narration` do pacote de
  intercâmbio (`POST /projects/{id}/package`), sem ler nada do disco da API;
- `composer-state.json`: o projeto de animação criado (`projectId`) e a API.

A aprovação da **narração** (ouvir trechos e o áudio completo) continua sendo
do usuário: ele é quem ouve a voz. A peça pode ser montada e renderizada antes
disso, mas diga no relatório que a audição está pendente.

### Raiz de dados descartável (provas e testes)

Para não tocar `data/`, rode a API com outra raiz (`--Storage:DataRoot=…` na
linha de comando; `Worker__PythonExecutable` só no processo, se preciso). Os
caminhos relativos de `Narration:WorkerScript`, do worker e da pasta `voices/`
contam a partir da **pasta que contém a raiz de dados**: numa raiz descartável,
crie junções `worker` e `voices` ao lado dela apontando para o `worker/` e o
`voices/` do repositório (sem `worker` o catálogo de narração vem vazio e o
perfil dá `narration_default_unavailable`; sem `voices` a voz clonada aparece em
`unavailableVoices` com os caminhos procurados) e remova as junções no fim
(`rmdir`, ou `(Get-Item …).Delete()` no PowerShell; nunca apague o alvo). O venv
de `%USERPROFILE%\.cache\clipforge\narration\venv-narration` é achado sem
configuração. A narração usa a GPU:
respeite o lock de trabalho pesado da máquina.

## Ler a transcrição

```powershell
& $py $c words work/transcript.json
```

```
  35  Ela                       8.96-9.08    s   quadros  268-273
  36  atravessa                 9.08-9.66    s   quadros  272-290
  37  150                       9.66-10.48   s   quadros  289-315
```

- `quadros A-B`: início (piso) e fim (teto, no mínimo início + 1) pela regra do
  contrato; são os quadros em que a palavra ocupa o documento.
- O Whisper escreve o que ouviu: “oito” pode virar “8”, uma palavra pode
  sumir (“veria” sem o “o”) e nomes próprios podem sair errados. Leia a
  transcrição inteira contra a narrativa. Palavra errada que muda o sentido ou o
  nome de uma marca: mude o texto da narração e gere outra revisão (outra
  `--seed` também ajuda); a legenda mostra a transcrição, e o documento não
  corrige palavra.

## Escolher `wordStart` e `wordEnd` por cena

```powershell
& $py $c align narrative.json work/transcript.json --json work/align.json
```

O comando casa o texto de cada cena com as palavras ouvidas (comparação de
sequência, sem acento e sem pontuação, com «dois mil e vinte» igual a «2020») e **propõe** `wordStart` e `wordEnd`:

```
Escalada — mito do ao vivo: wordStart 16 wordEnd 34 (3.16-8.48 s, quadros 94-255) casadas 17/19
    ouvido: Parece ao vivo, mas não é. A luz leva cerca de 8 minutos e 20 segundos para chegar aqui.
```

- Confira o `ouvido:` de cada cena e os avisos (`wordEnd` que não termina em
  fim de frase, menos de 80% das palavras casadas). A proposta nunca substitui a
  leitura.
- `wordStart` é o primeiro índice depois do `wordEnd` da cena anterior; a pausa
  entre cenas fica com a cena anterior (o fim da cena é o fim da palavra
  `wordEnd`; o início da próxima é esse mesmo quadro, e não pode passar do início
  da primeira palavra dela: `scene.timing.starts_after_first_word`).
- **Pausa de verdade.** O Whisper estica a última palavra até perto da seguinte. Com o
  `narration.wav` ao lado da transcrição (ou `--audio`), o `align` mede no áudio quando a
  voz para, o tamanho da pausa e até quantos `tailFrames` cabem. Ponha
  `"tailFrames": n` no `timing` da cena para a imagem ficar na tela durante a pausa;
  sem ele, a cena seguinte entra logo, como antes.
- **Última cena**: o áudio tem silêncio depois da última palavra. Use
  `durationFrames` na última cena (o `align` imprime o valor: fim do áudio + 12
  quadros menos o quadro de fim da cena anterior) para não cortar o áudio
  (`audio.narration.trailing_cut`) e para sobrar uma pausa final curta.
- Para posicionar eventos dentro da cena (`stampAt`, `revealAt`, os `at` de
  anotações), converta o início da palavra em quadros (`words`) e subtraia o
  quadro de início da cena: esses valores são contados **desde o início da cena**.
  Palavras-chave de legenda são índices absolutos da transcrição.

# API local do motor de animação

Conteúdo:

- [Antes de chamar](#antes-de-chamar)
- [O que a rota não diz](#o-que-a-rota-não-diz)
- [Intercâmbio com GPT/Claude (pacote e importação)](#intercâmbio-com-gptclaude-pacote-e-importação)
- [Render](#render)
- [Onde ficam os arquivos](#onde-ficam-os-arquivos)

Tudo fica em `http://127.0.0.1:5187/api/animation`. Para que serve cada rota, o que ela recebe e responde:
[como achar uma rota](../../rotas-da-api.md), com `^/api/animation`. A ordem do trabalho está no [`SKILL.md`](../SKILL.md).

## Antes de chamar

O erro já traz o que fazer: `hint` é o comando quando falta algo na máquina (`environment.*`), e `issues` é a lista do Core sem
alteração, com o caminho de cada campo. O catálogo dos códigos está em `docs/index.html#animacao-validacao` e as correções em
[`document-contract.md`](document-contract.md). Num render, leia também `next` e `failure`.

- **Uma revisão é gravada uma vez e não muda.** Trocar a atual só move o ponteiro.
- **Ao gravar, diga de onde você partiu.** `expectedCurrentRevisionId` omitido não confere nada, e uma mudança de outra pessoa
  deixa de ser a atual sem aviso. `none` no endereço, ou `null` no corpo, exige projeto sem revisão.
- **Voltar a uma revisão** (`PUT /projects/{id}/current`) recebe `{ "revisionId": "…", "expectedCurrentRevisionId": "…" }`.
- **A falta de espaço em disco** (`environment.disk_space`) só é conferida na horizontal.

A máquina se configura no `appsettings`, seção `Animation`, e mudar isso é decisão do usuário: `Node`, `Ffmpeg`, `Ffprobe`,
`BrowserCacheDirectory`, `GpuMode` (`auto`, `gpu`, `software`; padrão `auto`), `GpuNameHint` e `PreferHardwareEncoder` (padrão
`true`; `false` força `libx264`).

## O que a rota não diz

- **Catálogo velho.** O manifesto pode estar atrás de `animation/src`, e então um elemento que já existe sai como desconhecido. O
  aviso vem em `buildNotice` na validação, no cabeçalho `X-ClipForge-Build: stale` do manifesto e, no ambiente, como
  `environment.build_stale` com `ok: true`. Rode `npm run build` em `animation/`.
- **Validar com arquivos do projeto.** Sem `projectId=<uuid>`, nenhum asset existe, e toda prop `asset` dá `props.asset.not_found`.
  `includeComposition=true` devolve a composição resolvida, a mesma que o renderer recebe.
- **Importar um arquivo.** O corpo é o arquivo cru, e o tipo vem da extensão em `fileName`. Os mesmos bytes devolvem o asset que já
  existe. Tipos aceitos e tamanhos: `docs/index.html#animacao-assets`; num Lottie recusado, [`elements-lottie.md`](elements-lottie.md).
- **Trilhas.** Sem o catálogo na máquina, a lista vem vazia com resposta 200: leia `notice` e `searched`.
- **Quadros.** Vão de 0 a `durationFrames − 1`. `at=0,45,89` aceita de 1 a 32 por pedido, e `samples`, da folha de contato, de 0 a 24.
  Os pedidos de quadro não entram na fila de jobs e esperam um pelo outro.
- **PNG e vídeo não têm o mesmo hash.** Um quadro avulso e o mesmo quadro no vídeo vêm de históricos diferentes: compare olhando.
- **Lint.** Sem resultado guardado, a resposta é 202 com um job. Siga-o como um render e, no fim, peça o lint de novo para ler o
  resultado. Códigos e correções em [`lint.md`](lint.md).

## Intercâmbio com GPT/Claude (pacote e importação)

Para quem escreve o documento fora do ClipForge: a API exporta um pacote, e o autor devolve um arquivo. A ordem, os comandos e o que
conferir estão em [Autor externo](../../clipforge-animation-composer/references/exchange.md); os campos do pacote e os códigos
`import.*`, em `docs/index.html#animacao-intercambio`. A resposta do autor tem só estes campos:

```json
{
  "contract": "clipforge.animation-import",
  "version": 1,
  "basis": { "…": "copiado do pacote sem alterar" },
  "document": { "contract": "clipforge.animation-document", "version": 2, "…": "…" }
}
```

- `document.audio.narration` é exatamente `basis.narration`; sem narração no pacote, o documento não declara uma. A marca é a de
  `basis.brand`, e o formato, o do projeto.
- Pacote velho (`animation.import_stale`) não se conserta: exporte outro.

## Render

`profile` aceita três valores:

| `profile` | Para | Cuidado |
|---|---|---|
| `draft` | ver a peça | sai mesmo com erros de lint |
| `delivery` | entregar | só com lint sem erros; sem resultado guardado, o job roda o lint primeiro (`stage: "lint"`) |
| `overlay` | um trecho com alpha e sem áudio para a sequência da Edição | exige `startFrame` e `endFrame`, que os outros recusam ([`overlay.md`](overlay.md)) |

- O documento e a máquina são conferidos antes: com um dos dois errado, nenhum job é criado.
- Repetir o pedido devolve o mesmo job enquanto ele espera, roda ou tem o MP4 no lugar.
- Espere com `/renders/{jobId}/wait?timeoutSeconds=20` (de 1 a 30) em vez de perguntar sem parar. Ele volta antes se algo mudar.
- `stage` passa por `audio`, quando há som, `preparing`, `capture`, `concat`, `mux` e `probing`.
- Dois renders da mesma revisão, perfil e ambiente têm a mesma lista em `/renders/{jobId}/frame-hashes`: é a prova de que nada mudou.

## Onde ficam os arquivos

Tudo em `data/animation/`, só para leitura. O mapa geral está em `docs/index.html#dados`; o que ajuda a investigar:

- `projects/{id}/revisions/{rev}/document.json` tem os bytes recebidos; `projects/{id}/imports/{sha256}.json` é o recibo de cada
  importação aplicada, que torna a repetição segura.
- `renders/{jobId}/` tem `request.json`, `render-input.json`, `animation.mp4`, `result.json`, `frame-hashes.json`, `lint.json` quando o
  job rodou o lint e, em falha, `failure.json`. `work/` só existe durante o render.
- `scratch/{id}/` é a pasta curta de cada pedido de quadros, apagada no fim: os perfis do Chromium precisam caber no limite de 260
  caracteres do Windows.
- `projects/{id}/assets/{asset}/` tem `asset.json`, `content.<ext>` e `frames-v1/`, os quadros do Player. `assets/.incoming/` só guarda
  envios em andamento.

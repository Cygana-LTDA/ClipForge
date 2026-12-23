# Animação Lottie (`media.lottie`)

Toca um Lottie (JSON do After Effects, exportado com o Bodymovin) dentro de uma
caixa, um quadro da animação por quadro do vídeo. Use para um ícone ou ilustração
animada que já existe em Lottie. O que o motor desenha com as cores e o gesto da
marca (traço, ícone, gráfico, texto) continua nos elementos próprios: um Lottie tem
as cores do arquivo, não os tokens do kit.

## Importar

`POST /projects/{id}/assets?fileName=visto.json` com o arquivo cru, até 2 MiB. O
asset tem `kind: "lottie"` e `lottie: { width, height, frameRate, frames }`;
duração em segundos = `frames / frameRate`. A licença do arquivo é
responsabilidade de quem importa: nada é baixado de biblioteca de Lottie.

O documento precisa ser **v2**. Numa v1, o asset dá `props.asset.kind_not_allowed`:
mude `version` para 2, o resto continua igual.

## Props

| Prop | Padrão | O que faz |
|---|---|---|
| `asset` | obrigatória | Asset do tipo `lottie`. |
| `x`, `y`, `width`, `height` | tela cheia | A caixa, sem fundo; o que passa dela é cortado. |
| `fit` | `contain` | `contain` mostra tudo, centralizado; `cover` enche a caixa. |
| `speed` | 1 | 1 é o tempo real do arquivo, seja qual for a taxa dele (24, 30 ou 60 qps). |
| `startSeconds` | 0 | Ponto da animação no primeiro quadro da camada. |
| `loop` | `false` | Desligado, segura o último quadro inteiro; ligado, recomeça. |

Exemplo com os dois arquivos escritos à mão em `examples/assets/`:
`animation/examples/media-lottie-demo.json`. Para salvá-lo num projeto, com os
arquivos importados e os `assetId` trocados pelos da API:
`npm run import:example -- examples/media-lottie-demo.json --name "<projeto>"`, em `animation/`.

O texto dentro do Lottie é desenho: o lint de layout **não** mede tamanho, contraste
nem área segura dele, e avisa isso com `lint.lottie.text_unmeasured`. Prefira pôr o texto num elemento de texto por cima.

## O que é aceito

O player é o `lottie_light` 5.13.0 (SVG, sem expressões), dentro do bundle. O
validador (`src/validate/lottie.ts` e `AnimationLottie` no Core) recusa o que ele
ignoraria, trocaria ou buscaria na rede em silêncio. Na importação a resposta é 422
`animation.asset_invalid` com `issues` (`code` e `path`, ponteiro dentro do
arquivo); o renderer confere de novo e sai com `render.lottie_invalid` (saída 2).

| Código | Causa | Como corrigir no After Effects |
|---|---|---|
| `lottie.expression` | Expressão (texto em `x`) | Converter em quadros-chave antes de exportar. |
| `lottie.feature_unsupported` | Efeito (`ef`) ou estilo de camada (`sy`), 3D, mesclar caminhos (`mm`), torção, camada de áudio, câmera ou dados, modo de mesclagem acima de 15, máscara fora de somar, subtrair e interseção, texto em ordem aleatória, slots | Converter em formas ou remover. |
| `lottie.image_external` | Imagem em arquivo separado, de um site ou em SVG | Exportar com as imagens embutidas (PNG, JPEG ou WebP em base64). |
| `lottie.font_not_embedded` | Texto sem o desenho dos glifos (`chars`) | Ligar «Glyphs» no Bodymovin ou converter o texto em formas. |
| `lottie.reference_invalid` | Camada, precomposição ou imagem que não existe, ou ciclo | Exportar de novo. |
| `lottie.version_unsupported` | Formato anterior à 4.8 | Exportar com o Bodymovin 5 ou mais novo. |
| `lottie.range_invalid` | Tamanho (1 a 8192), taxa (1 a 120 qps) ou duração (até 600 s) | Ajustar a composição. |
| `lottie.limit_exceeded` | Mais de 2000 camadas com as precomposições expandidas | Simplificar. |
| `lottie.structure_invalid`, `json.*` | O arquivo não tem a estrutura de um Lottie | Exportar de novo. |

Os controles de expressão (Slider Control e parecidos) também são efeitos: apague-os
depois de converter as expressões.

## Como funciona

- O boot leva a animação já lida em `assets[id].data`; a página nunca abre o arquivo.
- O elemento põe o player no quadro dentro do commit do React, então o quadro é
  função só de `(composição, quadro)`, em qualquer ordem. O adaptador `lottie`
  confirma o quadro e espera as imagens embutidas antes da captura. O relógio do
  player nunca é ligado.
- Falha do player é erro (`runtime.asset_load_failed` ou `runtime.render_failed`),
  nunca um quadro com camada faltando.
- Regra nova do validador entra nos dois lados e em `fixtures/lottie/cases.json`.
  Trocar a versão do `lottie-web` muda o `runtime.js` e, com ele, a chave dos
  caches de quadros; regrave a suíte golden `media-lottie` e rode `tests/lottie.test.ts`,
  que confere as listas aceitas contra o código do player.

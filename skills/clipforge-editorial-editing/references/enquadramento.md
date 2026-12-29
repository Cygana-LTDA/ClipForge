# Enquadramento e zoom

Decida plano a plano o que o público precisa enxergar. Se o estilo aprovado usa outro enquadramento, siga o estilo; a tabela traz opções comuns.

| O que importa no trecho | Uma opção |
|---|---|
| Expressão, reação ou ênfase da pessoa | Aproxime o rosto. Comece o movimento na palavra ou expressão que motiva a aproximação e dê tempo para ler a reação. |
| Ação, menu, interface, objeto ou resultado | Dê a tela à ação. Enquadre o detalhe referido com escala que permita entendê-lo no celular. |
| A fala comenta algo visível ou a reação e a ação acontecem juntas | Mantenha rosto e tela visíveis ao mesmo tempo. Em 9:16, experimente empilhar os dois planos ocupando toda a largura. Dê mais área à ação quando ela precisa ser lida. |

Zoom é opcional: nenhum, discreto ou marcado, conforme o estilo. Em conteúdo de tela, use o quadro original para decidir se o detalhe tolera crop. Para a webcam já embutida, remova a borda do layout da transmissão quando houver resolução suficiente. Se aproximar demais comprometer nitidez ou cortar o rosto, abra o plano.

Mídia em quadro cheio, moldura ou fundo desfocado também são escolha. O programa parte da imagem inteira sobre o fundo desfocado, então quem não escolhe recebe isso: em **Compor e tratar imagem**, **Fundo** aceita também preto e transparente, e **Encaixe** ou o recorte da fonte enchem a tela. Em qualquer uma, reserve área para as legendas sem cobrir rosto, carro, UI ou outro detalhe que a fala pede para ver. Confira a versão exportada em tamanho de celular, principalmente o primeiro plano, todas as mudanças de layout e o momento do desfecho. Verifique o zoom em reprodução e inspecione frames antes e depois das emendas para perceber saltos.

## Revise o reenquadramento assistido

1. Em **Prévia e QC → Reenquadramento assistido 9:16**, escolha início e fim da janela incluindo cada item inteiro. Um pedido cobre até 900 quadros. Para um detalhe fixo, selecione **Faixa a analisar**, **Item a analisar** e **Usar uma região fixa**. Meça esquerda, topo, largura e altura em porcentagem do original já orientado.
2. Em **Execuções desta versão**, abra o resultado e cada tomada. Use **Quadro de evidência** para alternar entre os quadros, incluindo os extremos observados. Compare **Origem**, **Enquadramento atual** e **Proposta** quando disponíveis. A origem marca a caixa nos quadros com observação. O sinal facial é heurístico e pode localizar um elemento errado, principalmente sob luz de cor quente ou com mais de uma pessoa.
3. Em **Revisão manual**, confira o motivo e preserve os ajustes existentes. Ao confirmar uma troca de plano dentro de um item, use **Dividir trecho**, simule, confira a emenda e reanalise os itens resultantes. Em baixa confiança, confira a imagem no original e mantenha ou edite o enquadramento manualmente em **Compor e tratar imagem**. Uma região fixa é adequada para um detalhe que permanece na mesma parte da tomada.
4. Quando a proposta resolver o problema, use **Adicionar enquadramento ao lote**, **Simular lote** e, após conferir, **Aplicar lote**. Revise a saída em movimento, nos extremos e nos dois lados de cada corte. Execute **Legibilidade de legendas** na versão resultante, no mesmo perfil, e confira contraste contra o fundo, colisões com o rosto e letreiros incorporados ao vídeo.
5. Pela API, envie `mode: "reframing"` a `/reviews` na revisão pretendida. Leia o manifesto em `/artifact` e abra os PNGs em `/reframing/frames/{frame}/{side}` no job. Inclua a operação `finish-video` escolhida no envelope v1 com a mesma revisão-base. Simule antes de gravar. [Contrato e evidências](../../../docs/index.html#api-reenquadramento-sequencia)

Para medir o tempo de correção, use duas cópias da mesma revisão e alterne a ordem dos fluxos em tomadas comparáveis. Cronometre da primeira ação na interface ao fim da simulação com o enquadramento conferido. No manual, use **Compor e tratar imagem**. No assistido, registre à parte o tempo do job com cache vazio e com cache reutilizado. Só compare correções que mantiverem visíveis o rosto ou detalhe, o texto e as emendas. Registre hardware, janela, tempo por rodada, número de ajustes e qual fluxo começou em cada tomada. A leitura de qualidade em Reel autorizado pode usar exportações com rótulos neutros e ordem alternada.

## Siga uma pessoa com o recorte

É uma opção: a proposta parada continua sendo a que sai sem pedir. Na sequência deitada, siga [a pessoa na tela deitada](pessoa-na-tela-deitada.md).

1. No mesmo modo **Reenquadramento assistido**, marque **Propor um recorte de tela cheia que segue a pessoa** (`followPerson: true` na API).
2. Com uma pessoa só na imagem, basta isso. Com mais de uma, fundo cor de pele ou rosto virado, selecione o item e marque também **Indicar uma região** (`reframeRegion`): cabeça e tronco de quem seguir, como estão no **primeiro quadro do item**.
3. Leia `review` na proposta. Cada trecho traz os quadros e o motivo: `person-lost` (não foi vista), `more-than-one`, `fast-move` (rápido demais) ou `person-outside` (mais de 15% dela fica fora). Veja esses quadros e conte à pessoa antes de aplicar.
4. Se vier `confidence-loss`, a pessoa foi vista em menos da metade da tomada. Divida o trecho onde ela some e tente de novo, ou escreva os pontos.
5. Aplique a operação devolvida e assista ao resultado em movimento. [Regras](../../../docs/index.html#seguir-pessoa)

Na tela, **Compor e tratar imagem → Recorte da fonte → Enquadramento que se move na fonte** mostra o original com a janela por cima: arraste a janela em cada quadro que importa e confira ao lado o que vai aparecer. Em **Indicar uma região**, arraste de um canto ao outro em volta de quem seguir. Os campos numéricos continuam valendo.

Para escrever ou corrigir os pontos pela API, `finish-video` aceita `settings.framing` no lugar de `crop`: uma janela de tamanho fixo (`size`, `aspect`) que percorre a imagem original por até 64 `points` (`frame`, `x`, `y`, `curve`). O centro é fração da imagem original, e `aspect` 0.5625 enche a tela 9:16; na deitada, 1.7778. Dividir e aparar mantêm o movimento. [Regras](../../../docs/index.html#enquadramento-fonte)

## Aplique um preset de zoom na sequência

1. Em **Montagem**, escolha **Aplicar preset de zoom** e selecione o trecho. Use **Aproximar** ou **Afastar** para uma alteração gradual breve, **Punch-in** para uma ênfase imediata com retorno ou **Zoom progressivo** para uma aproximação linear com duração editável.
2. Fixe o primeiro quadro ou a palavra que motiva o movimento. Consulte a transcrição vinculada e use o índice exato quando a escolha acompanhar a fala. Meça o centro e o tamanho da região de interesse no quadro vertical da composição. Informe o fator relativo ao enquadramento atual e indique em qual quadro ele deve voltar ao enquadramento de base, quando houver retorno.
3. Adicione ao lote, simule e use **Gerar quadros do zoom**. Compare os números de quadros e avalie a região de interesse antes, durante e depois. Quando já existir animação de posição ou escala na janela, revise as chaves diretamente em **Compor e tratar imagem** ou escolha uma janela estável. Após aplicar, use o mesmo editor para ajustar as chaves geradas. Valide no MP4 o movimento contínuo, as emendas e a coincidência com fala e legendas.
4. Pela API, consulte `capabilities.zoom`. Envie a operação `zoom` no mesmo envelope a `/operations/preview`, confira `zoomPreviews` e peça o PNG em `/operations/preview/zoom/{operationIndex}`. Aplique o envelope revisado em `/operations/apply`. Registre a revisão, o índice da palavra ou o quadro, a região de interesse e os quadros conferidos. [Formato da operação e da prévia](../../../docs/index.html#api-zoom-sequencia)

## Dê ritmo a um movimento

Sem pedido, o movimento usa as curvas simples. Quando a pessoa quiser escolher como ele acelera e freia, mostre um trecho curto com duas opções e deixe que ela decida: ritmo não é padrão nem regra de estilo.

- **Acelerar, seguir e frear**, `speed(a,b)`: `a` é até quando acelera e `b`, a partir de quando freia, em frações do tempo do movimento. `speed(0.2,0.6)` freia devagar; `speed(0.5,1)` sai acelerando e não freia.
- **Curva livre**, `bezier(x1,y1,x2,y2)`: os quatro números das curvas do navegador.
- **Passar do ponto e voltar**, `elastic(n,força)`, e **cair e quicar**, `bounce(n,altura)`: de 1 a 4 vezes, com o segundo número de 0 a 0,5. Dão humor à imagem: use só quando a pessoa pedir.

Escreva a curva no campo `curve` da chave de **onde o movimento parte**. Vale na imagem, no enquadramento, na rampa do zoom e nos títulos; no som e na transição, só as simples. Na tela, «Ver e arrastar a curva» mostra o desenho para arrastar e escreve o mesmo texto. Um trecho aceita até 2 minutos de movimento com ritmo. [Regras e limites](../../../docs/index.html#ritmo-edicao)

### Repetir e tremer

Só a pedido, na posição, no giro e na escala da imagem, em `settings.live` do `finish-video`:

```json
"settings": { "fit": "fill", "keys": { "scaleX": [ { "frame": 0, "value": 1.05 } ], "scaleY": [ { "frame": 0, "value": 1.05 } ] },
  "live": { "x": { "wobble": { "amount": 8, "hz": 0.5, "smooth": 0.9, "seed": 11 } }, "y": { "wobble": { "amount": 6, "hz": 0.4, "smooth": 0.9, "seed": 11 } } } }
```

- `wobble` treme de leve, e a mesma `seed` dá sempre o mesmo movimento. Em tela cheia precisa de folga na escala; a recusa diz quanto. `repeat` repete as chaves daquele parâmetro.
- Confira a legenda por cima e mostre um trecho em vídeo antes de aplicar. Título não repete nem treme. [Campos e limites](../../../docs/index.html#ritmo-edicao-vivo)

## Escolha a transparência exata ou rápida

Fade, opacidade, dissolução e dip têm dois jeitos de desenho. A escolha é do projeto e de cada trecho, e o trecho vence. Sem escolha, sai a exata.

| Opção | Quando ajuda |
|---|---|
| **Rápida** | Muitos trechos somem, aparecem ou se misturam, a transparência dura muito ou vem uma série de exportações para revisar. Nos testes, 10 s caíram de 44–91 s para 5–18 s. |
| **Exata** | A versão precisa sair igual, ponto a ponto, a uma que já foi aprovada, ou a transparência é tão curta que o tempo não pesa. |

A cor difere em no máximo 1 ponto de 255. Diga isso e o ganho à pessoa quando a exportação demorar, e siga o que o roteiro pedir. Em **Montagem**, use **Transparência exata ou rápida**. Pela API:

```json
{ "op": "fast-fade", "segmentId": null, "fast": true }
```

`segmentId: null` é o projeto inteiro; `fast: null` retira a escolha. [Regras e tempos](../../../docs/index.html#transparencia-rapida)

## Insira B-roll com fala contínua

1. Em **Montagem → B-roll com fala contínua**, selecione um asset local autorizado ou abra **Importar arquivo autorizado**. Registre título, autoria, licença ou permissão, data e autorização. Confira as restrições antes de confirmar os créditos da inserção.
2. Escolha as bordas na grade de 30 fps, com início inclusivo e fim exclusivo. Para revisar um trecho ligado à fala, consulte a janela da transcrição fixada. O asset começa do primeiro quadro. Confira o recorte central, letreiros, rostos e o contraste das legendas que continuam acima do B-roll.
3. Use **Adicionar B-roll ao lote**, **Simular lote** e **Gerar quadros do B-roll**. Confira cada lado da entrada e da saída. Aplique quando autorizado e gere o **Trecho em vídeo** para avaliar o movimento. Abra **Preparar escuta da fala no B-roll** para gerar o WAV no intervalo. Se a aprovação depender da igualdade das amostras, compare os WAV gerados na mesma janela da base e da revisão com B-roll.
4. Para trocar arquivo, mover ou ajustar a duração, escolha a inserção existente e confirme de novo seus créditos. Depois de alterar a montagem subjacente, confira se as posições absolutas do B-roll ainda correspondem à fala pretendida. Ao reabrir a versão anterior, confira os mesmos créditos, bordas, assinatura e artefato no histórico.
5. Pela API, importe com `POST /broll-assets`, veja o arquivo em `/broll-assets/{assetId}/content` e use `put-broll` no envelope v1, com a revisão-base esperada. Consulte a prancha em `/operations/preview/broll/{insertionId}` com o mesmo lote. Na revisão aplicada, o pacote compacto lista as inserções na janela e o manifesto da variante guarda os créditos fixados. [Contrato, composição e dependências](../../../docs/index.html#api-broll-sequencia)

## Sobreponha gráficos do motor de animação

1. Prepare o gráfico no **Estúdio de animação** e salve a revisão. Para entrar na sequência, o trecho usa só elementos com alpha no manifesto, como a pílula, o chip, o número em destaque e a linha de chamada ([lista](../../clipforge-animation-engine/references/overlay.md#antes-de-começar)). Todo template pinta o fundo e é recusado. O trecho também não tem narração, música nem Sonify: o overlay é mudo e não altera a mixagem da sequência. A animação precisa ter o formato da sequência, vertical ou deitado; se for outro, ela é recusada em vez de esticada ou cortada.
2. Em **Montagem → Gráficos do motor de animação (overlay)**, escolha o projeto, a revisão e o trecho de quadros da animação, com fim exclusivo. Use **Renderizar overlay do trecho** e acompanhe a fila, o progresso e o cancelamento. Um trecho recusado mostra o código e o caminho do elemento sem alpha.
3. Com o overlay pronto, escolha o quadro inicial na sequência e a opacidade. Os quadros da animação entram um a um na grade de 30 fps da sequência; mover ou aparar trechos depois não move o gráfico. Use **Adicionar gráfico ao lote**, **Simular lote** e **Gerar quadros do gráfico** para conferir o quadro anterior, o primeiro, o último e o posterior. O gráfico fica acima do vídeo e do B-roll e abaixo de legendas e títulos: confira se não cobre a legenda nem rostos.
4. Para trocar o trecho ou a posição, escolha o item existente e renderize o overlay do novo trecho antes de readicioná-lo. **Remover gráfico no lote** retira o item; sem gráficos, a revisão volta ao formato anterior.
5. Pela API, peça `{"profile":"overlay","startFrame":…,"endFrame":…}` em `/api/animation/projects/{id}/revisions/{rev}/renders`, espere `completed` e envie `put-graphics` no envelope v1 com os mesmos projeto, revisão e trecho. Consulte a prancha em `/operations/preview/graphics/{itemId}` com o mesmo lote. [Modo overlay, códigos e composição](../../../docs/index.html#animacao-overlay) · [Operação](../../../docs/index.html#api-graficos-sequencia)

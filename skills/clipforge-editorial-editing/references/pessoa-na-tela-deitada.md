# A pessoa na tela deitada

A análise só propõe. Mostre a proposta, simule e aplique a operação `finish-video` como ela veio. Na tela, fica em **Prévia e QC**, modo **Reenquadramento assistido 16:9**: só o tamanho é obrigatório, e os outros valores aparecem antes de enviar.

1. Pergunte o que a pessoa quer ver: o plano inteiro, a pessoa mais perto, parada ou seguida. A janela é sempre 16:9 e enche a tela.
2. Mande `personFraming` no pedido `reframing`. Só `size` é obrigatório (1 é a maior janela que cabe; 0,5, metade dela). `amount` diz quanto seguir, `slack` a folga antes de a câmera andar e `speed` a velocidade. Pontos de partida e limites vêm em `capabilities.formats.personFraming`. Os valores usados voltam no relatório: conte quais foram.
3. Para dar espaço no sentido do olhar, informe `facing`: o programa só percebe o movimento.
4. Com duas ou mais pessoas, ou com alguém de lado, de mão no rosto ou com muita pele à mostra, marque uma região: `reframeRegion` com `trackId` e `itemId`, em volta da cabeça e dos ombros no primeiro quadro do item. Em volta de uma, com `followPerson`, para seguir; em volta de todas, sem seguir, para manter o grupo. Se vier `internal-cut`, a própria gravação troca de plano ali: divida o item nesse quadro.
5. Analise juntos os itens da mesma tomada: a câmera atravessa o corte. Um por vez, o relatório marca `seam-jump` onde a emenda pula.
6. Se vier recusa, leia `message`. `person-too-large` diz o `size` que serve. Num original em pé, a tela deitada mostra só 32% da altura: cabem cabeça e ombros, não o corpo.
7. Olhe `enlargement` e assista ao trecho: acima de 2 vezes, confira a nitidez no tamanho em que será visto.

```json
{ "schema": "clipforge.sequence-review", "version": 1, "requestId": "…", "mode": "reframing", "startFrame": 0, "endFrame": 300,
  "followPerson": true, "personFraming": { "size": 0.6, "amount": 1, "slack": 0.08, "speed": 0.4 } }
```

[Campos, limites e motivos](../../../docs/index.html#pessoa-deitada)

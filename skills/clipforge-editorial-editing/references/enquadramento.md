# Enquadramento e zoom

Decida plano a plano o que o público precisa enxergar para acompanhar a fala, a ação ou a reação.

| O que importa no trecho | Enquadramento |
|---|---|
| Expressão, reação ou ênfase da pessoa | Aproxime o rosto. Comece o movimento na palavra ou expressão que motiva a aproximação e dê tempo para ler a reação. |
| Ação, menu, interface, objeto ou resultado | Dê a tela à ação. Enquadre o detalhe referido com escala que permita entendê-lo no celular. |
| A fala comenta algo visível ou a reação e a ação acontecem juntas | Mantenha rosto e tela visíveis ao mesmo tempo. Em 9:16, experimente empilhar os dois planos ocupando toda a largura. Dê mais área à ação quando ela precisa ser lida. |

Use um zoom curto e discreto quando ele direcionar o olhar. Uma fala longa pode ficar no mesmo enquadramento. Volte para a ação quando ela entregar a informação. Em conteúdo de tela, use o quadro original para decidir se o detalhe tolera crop. Para a webcam já embutida, remova a borda do layout da transmissão quando houver resolução suficiente. Se aproximar demais comprometer nitidez ou cortar o rosto, abra o plano.

Preencha o quadro com a mídia quando o material permitir. Se o usuário rejeitou fundos vazios ou molduras, componha com a própria imagem. Reserve área para as legendas sem cobrir rosto, carro, UI ou outro detalhe que a fala pede para ver. Confira a versão exportada em tamanho de celular, principalmente o primeiro plano, todas as mudanças de layout e o momento do desfecho. Verifique o zoom em reprodução e inspecione frames antes e depois das emendas para perceber saltos.

## Aplique um preset de zoom na sequência

1. Em **Montagem**, escolha **Aplicar preset de zoom** e selecione o trecho. Use **Aproximar** ou **Afastar** para uma alteração gradual breve, **Punch-in** para uma ênfase imediata com retorno ou **Zoom progressivo** para uma aproximação linear com duração editável.
2. Fixe o primeiro quadro ou a palavra que motiva o movimento. Consulte a transcrição vinculada e use o índice exato quando a escolha acompanhar a fala. Meça o centro e o tamanho da região de interesse no quadro vertical da composição. Informe o fator relativo ao enquadramento atual e indique em qual quadro ele deve voltar ao enquadramento de base, quando houver retorno.
3. Adicione ao lote, simule e use **Gerar quadros do zoom**. Compare os números de quadros e avalie a região de interesse antes, durante e depois. Quando já existir animação de posição ou escala na janela, revise as chaves diretamente em **Compor e tratar imagem** ou escolha uma janela estável. Após aplicar, use o mesmo editor para ajustar as chaves geradas. Valide no MP4 o movimento contínuo, as emendas e a coincidência com fala e legendas.
4. Pela API, consulte `capabilities.zoom`. Envie a operação `zoom` no mesmo envelope a `/operations/preview`, confira `zoomPreviews` e peça o PNG em `/operations/preview/zoom/{operationIndex}`. Aplique o envelope revisado em `/operations/apply`. Registre a revisão, o índice da palavra ou o quadro, a região de interesse e os quadros conferidos. [Formato da operação e da prévia](../../../docs/index.html#api-zoom-sequencia)

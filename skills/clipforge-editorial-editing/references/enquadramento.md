# Enquadramento e zoom

Decida plano a plano o que o público precisa enxergar para acompanhar a fala, a ação ou a reação.

| O que importa no trecho | Enquadramento |
|---|---|
| Expressão, reação ou ênfase da pessoa | Aproxime o rosto. Comece o movimento na palavra ou expressão que motiva a aproximação e dê tempo para ler a reação. |
| Ação, menu, interface, objeto ou resultado | Dê a tela à ação. Enquadre o detalhe referido com escala que permita entendê-lo no celular. |
| A fala comenta algo visível ou a reação e a ação acontecem juntas | Mantenha rosto e tela visíveis ao mesmo tempo. Em 9:16, experimente empilhar os dois planos ocupando toda a largura. Dê mais área à ação quando ela precisa ser lida. |

Use um zoom curto e discreto quando ele direcionar o olhar. Uma fala longa pode ficar no mesmo enquadramento. Volte para a ação quando ela entregar a informação. Em conteúdo de tela, use o quadro original para decidir se o detalhe tolera crop. Para a webcam já embutida, remova a borda do layout da transmissão quando houver resolução suficiente. Se aproximar demais comprometer nitidez ou cortar o rosto, abra o plano.

Preencha o quadro com a mídia quando o material permitir. Se o usuário rejeitou fundos vazios ou molduras, componha com a própria imagem. Reserve área para as legendas sem cobrir rosto, carro, UI ou outro detalhe que a fala pede para ver. Confira a versão exportada em tamanho de celular, principalmente o primeiro plano, todas as mudanças de layout e o momento do desfecho. Verifique o zoom em reprodução e inspecione frames antes e depois das emendas para perceber saltos.

## Revise o reenquadramento assistido

1. Em **Prévia e QC → Reenquadramento assistido 9:16**, escolha início e fim da janela incluindo cada item inteiro. Um pedido cobre até 900 quadros. Para um detalhe fixo, selecione **Faixa a analisar**, **Item a analisar** e **Usar uma região fixa**. Meça esquerda, topo, largura e altura em porcentagem do original já orientado.
2. Em **Execuções desta versão**, abra o resultado e cada tomada. Use **Quadro de evidência** para alternar entre os quadros, incluindo os extremos observados. Compare **Origem**, **Enquadramento atual** e **Proposta** quando disponíveis. A origem marca a caixa nos quadros com observação. O sinal facial é heurístico e pode localizar um elemento errado, principalmente sob luz de cor quente ou com mais de uma pessoa.
3. Em **Revisão manual**, confira o motivo e preserve os ajustes existentes. Ao confirmar uma troca de plano dentro de um item, use **Dividir trecho**, simule, confira a emenda e reanalise os itens resultantes. Em baixa confiança, confira a imagem no original e mantenha ou edite o enquadramento manualmente em **Compor e tratar imagem**. Uma região fixa é adequada para um detalhe que permanece na mesma parte da tomada.
4. Quando a proposta resolver o problema, use **Adicionar enquadramento ao lote**, **Simular lote** e, após conferir, **Aplicar lote**. Revise a saída em movimento, nos extremos e nos dois lados de cada corte. Execute **Legibilidade de legendas** na versão resultante, no mesmo perfil, e confira contraste contra o fundo, colisões com o rosto e letreiros incorporados ao vídeo.
5. Pela API, envie `mode: "reframing"` a `/reviews` na revisão pretendida. Leia o manifesto em `/artifact` e abra os PNGs em `/reframing/frames/{frame}/{side}` no job. Inclua a operação `finish-video` escolhida no envelope v1 com a mesma revisão-base. Simule antes de gravar. [Contrato e evidências](../../../docs/index.html#api-reenquadramento-sequencia)

Para medir o tempo de correção, use duas cópias da mesma revisão e alterne a ordem dos fluxos em tomadas comparáveis. Cronometre da primeira ação na interface ao fim da simulação com o enquadramento conferido. No manual, use **Compor e tratar imagem**. No assistido, registre à parte o tempo do job com cache vazio e com cache reutilizado. Só compare correções que mantiverem visíveis o rosto ou detalhe, o texto e as emendas. Registre hardware, janela, tempo por rodada, número de ajustes e qual fluxo começou em cada tomada. A leitura de qualidade em Reel autorizado pode usar exportações com rótulos neutros e ordem alternada.

## Aplique um preset de zoom na sequência

1. Em **Montagem**, escolha **Aplicar preset de zoom** e selecione o trecho. Use **Aproximar** ou **Afastar** para uma alteração gradual breve, **Punch-in** para uma ênfase imediata com retorno ou **Zoom progressivo** para uma aproximação linear com duração editável.
2. Fixe o primeiro quadro ou a palavra que motiva o movimento. Consulte a transcrição vinculada e use o índice exato quando a escolha acompanhar a fala. Meça o centro e o tamanho da região de interesse no quadro vertical da composição. Informe o fator relativo ao enquadramento atual e indique em qual quadro ele deve voltar ao enquadramento de base, quando houver retorno.
3. Adicione ao lote, simule e use **Gerar quadros do zoom**. Compare os números de quadros e avalie a região de interesse antes, durante e depois. Quando já existir animação de posição ou escala na janela, revise as chaves diretamente em **Compor e tratar imagem** ou escolha uma janela estável. Após aplicar, use o mesmo editor para ajustar as chaves geradas. Valide no MP4 o movimento contínuo, as emendas e a coincidência com fala e legendas.
4. Pela API, consulte `capabilities.zoom`. Envie a operação `zoom` no mesmo envelope a `/operations/preview`, confira `zoomPreviews` e peça o PNG em `/operations/preview/zoom/{operationIndex}`. Aplique o envelope revisado em `/operations/apply`. Registre a revisão, o índice da palavra ou o quadro, a região de interesse e os quadros conferidos. [Formato da operação e da prévia](../../../docs/index.html#api-zoom-sequencia)

## Insira B-roll com fala contínua

1. Em **Montagem → B-roll com fala contínua**, selecione um asset local autorizado ou abra **Importar arquivo autorizado**. Registre título, autoria, licença ou permissão, data e autorização. Confira as restrições antes de confirmar os créditos da inserção.
2. Escolha as bordas na grade de 30 fps, com início inclusivo e fim exclusivo. Para revisar um trecho ligado à fala, consulte a janela da transcrição fixada. O asset começa do primeiro quadro. Confira o recorte central, letreiros, rostos e o contraste das legendas que continuam acima do B-roll.
3. Use **Adicionar B-roll ao lote**, **Simular lote** e **Gerar quadros do B-roll**. Confira cada lado da entrada e da saída. Aplique quando autorizado e gere o **Trecho em vídeo** para avaliar o movimento. Abra **Preparar escuta da fala no B-roll** para gerar o WAV no intervalo. Se a aprovação depender da igualdade das amostras, compare os WAV gerados na mesma janela da base e da revisão com B-roll.
4. Para trocar arquivo, mover ou ajustar a duração, escolha a inserção existente e confirme de novo seus créditos. Depois de alterar a montagem subjacente, confira se as posições absolutas do B-roll ainda correspondem à fala pretendida. Ao reabrir a versão anterior, confira os mesmos créditos, bordas, assinatura e artefato no histórico.
5. Pela API, importe em `/broll-assets` e use `put-broll` no envelope v1, com a revisão-base esperada. Consulte a prancha em `/operations/preview/broll/{insertionId}` com o mesmo lote. Na revisão aplicada, o pacote compacto lista as inserções na janela e o manifesto da variante guarda os créditos fixados. [Contrato, composição e dependências](../../../docs/index.html#api-broll-sequencia)

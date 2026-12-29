# Revisão do áudio exportado

Revise o arquivo correspondente à edição entregue. Comece pela primeira fala, pelas emendas, pela fala que resolve o gancho e pelos últimos segundos. Ouça um pouco antes e depois de cada corte para perceber sílabas cortadas, cliques, saltos de volume, sobreposição e mudanças abruptas de ambiência. Compare com a origem quando houver dúvida.

## Nível do MP4 e escuta A/B

1. Em **Revisar**, abra a exportação da versão pretendida e escolha **Medir o volume deste vídeo**, ou use **Volume do vídeo pronto**. Confira o perfil de entrega indicado. Se o pedido tiver alvo, tolerância ou teto próprios, escolha **Outros valores** em **Alvo** e informe os valores solicitados.
2. Escolha **Só medir**, **Aumentar ou baixar, e comparar** ou **Acertar para o alvo, e comparar**. Um ajuste usa até 30 segundos para escuta. Mude a janela para ouvir outra região de fala. A leitura de loudness e pico cobre toda a exportação.
3. Compare os dois WAV no mesmo ponto e confira clareza, ambiência e distorção. Use a leitura **MP4 ajustado, medido após AAC** para validar o alvo e o teto. Caso a leitura fique fora de um limite, registre qual foi e considere o nível e a dinâmica na mixagem. Baixe o MP4 ajustado quando a versão passar nas verificações solicitadas. A saída ajustada é uma variante local vinculada à exportação.
4. Pela API, use `mode: "audio-level"` com `audioLevel.exportJobId` e `audioLevel.adjustment`. Após o job concluir, leia `/artifact` e, para ajustes, consulte `/audio-level/before`, `/audio-level/after` e `/audio-level/mp4`. Registre perfil, revisão, SHA-256 do MP4, leitura inicial e leitura medida depois do ajuste. [Contrato e rotas](../../../docs/index.html#api-nivel-audio-sequencia)

Os perfis prontos estão em `capabilities.audioLevel.profiles`. O `clips` mira −14 LUFS; use-o só se for o pedido, mandando os valores em `profile`. Depois de `normalize`, leia `limit`: `true-peak` quer dizer que o pico impediu o alvo. Conte isso à pessoa e só use `limiter: true` se ela aceitar.

## Encurte pausas pela fala indexada

1. Em **Tirar pausas**, procure na versão pretendida, abra um silêncio e use **Escutar com a pausa mais curta**. Se faltar uma borda da busca, reanalise uma janela com contexto dos dois lados. A proposta exige duas palavras consecutivas da transcrição já vinculada ao trecho. Se o vínculo ou uma das bordas estiver indisponível, revise o trecho manualmente.
2. Confira as palavras à esquerda e à direita e escute **Pausa original** e **Pausa encurtada**. Procure perda de consoante, respiração, salto de ambiência e corte de sílaba. Se a pausa cumprir uma função expressiva, preserve-a inteira ou aumente **Silêncio que sobra de cada lado** e ouça outra proposta. Para ruído constante, use **Testar com menos ruído** no mesmo silêncio.
3. Depois de conferir a emenda, marque a confirmação da escuta e use **Encurtar esta pausa**. Ela entra como uma mudança só. Confira o tempo removido e os cues que cruzavam a pausa. Quando autorizado, aplique a montagem, exporte a nova revisão e repita a verificação de nível e da emenda.
4. Pela API, envie `mode: "pause-cut"` com `pause.perceptionJobId`, `pause.alertId` e `pause.marginFrames`. Leia o manifesto em `/artifact`, os índices das palavras e os WAV em `/pause-cut/before` e `/pause-cut/after`. Para aplicar, simule e envie as operações retornadas com a revisão atual esperada. Ao receber 409, reavalie a pausa na nova revisão-base. [Contrato e rotas](../../../docs/index.html#api-encurtamento-pausa-sequencia)

## Escuta A/B na sequência

1. Na versão pretendida, abra **Revisar** e escolha **Menos ruído: escutar**. Use uma janela de até 30 segundos com ruído exposto e fala ativa. Se o problema estiver numa contribuição específica, isole a faixa ou o item antes de executar.
2. Escute **Como está** e **Com menos ruído** nos mesmos pontos. Confira ambiência, consoantes, emendas e ruídos que variam com a fala. Se o ruído for tonal ou a fala perder clareza, registre o limite do tratamento. O **Link deste resultado** retoma os dois WAV. A comparação é uma escuta local da versão. Para mudanças editoriais, use as operações de montagem e mixagem da sequência.
3. Pela API, agende `mode: "audio-recovery"` em `clipforge.sequence-review` v1. Após `completed`, leia `/artifact` e os WAV em `/audio-recovery/before` e `/audio-recovery/after` na rota do job. Registre janela, revisão, assinatura e hashes do manifesto. Para refazer uma comparação indisponível, reenvie a mesma janela com outro UUID. [Contrato e rotas](../../../docs/index.html#api-recuperacao-audio-sequencia)

## Corrija no ponto em que o problema acontece

- Preserve a fala inteira e use margem de áudio dos trechos originais para suavizar a emenda quando necessário. Uma transição curta pode suavizar ruído de fundo. Em fala ativa, primeiro procure uma borda melhor para não sobrepor duas palavras.
- Se a fala-chave ficou baixa, ajuste o trecho e confira a transição com as falas vizinhas. Se necessário, reduza trilha ou efeitos em volta dela. Valide picos e escute o resultado para detectar ganho excessivo ou respiração do limitador.
- Prefira o plano de saída com áudio e imagem do mesmo trecho contínuo quando ele entrega o final. Em montagens que deliberadamente adiantam ou prolongam áudio, confira que a sobreposição faz sentido, que as falas não competem e que a imagem não cria uma falsa relação com o diálogo.
- Deixe a última frase terminar e preserve a ambiência ou use um fade após a fala quando couber. Confirme que a faixa de áudio alcança o ponto final pretendido do vídeo.

## Registre o que foi conferido

1. **Reprodução** — escute o export com fones ou alto-falante quando possível. Confira voz e ação sincronizadas, fala-chave compreensível e final natural.
2. **Validação de arquivo** — confirme decodificação, início e duração de ambas as faixas e níveis de áudio. O pico e a duração ajudam a localizar problemas, mas não medem a naturalidade da emenda.
3. **Conferência de fala** — quando útil, retranscreva apenas as passagens críticas do export local para detectar possíveis perdas de palavras. Se a escuta estiver indisponível, descreva o que foi possível conferir e deixe a avaliação auditiva em aberto.

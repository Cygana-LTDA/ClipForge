# Revisão do áudio exportado

Revise o arquivo correspondente à edição entregue. Comece pela primeira fala, pelas emendas, pela fala que resolve o gancho e pelos últimos segundos. Ouça um pouco antes e depois de cada corte para perceber sílabas cortadas, cliques, saltos de volume, sobreposição e mudanças abruptas de ambiência. Compare com a origem quando houver dúvida.

## Escuta A/B na sequência

1. Na versão pretendida, abra **Prévia e QC** e escolha **Redução de ruído (A/B)**. Use uma janela de até 30 segundos com ruído exposto e fala ativa. Se o problema estiver numa contribuição específica, isole a faixa ou o item antes de executar.
2. Escute **Antes da redução** e **Com redução de ruído** nos mesmos pontos. Confira ambiência, consoantes, emendas e ruídos que variam com a fala. Se o ruído for tonal ou a fala perder clareza, registre o limite do tratamento. O **Link da comparação** retoma os dois WAV. A comparação é uma escuta local da versão. Para mudanças editoriais, use as operações de montagem e mixagem da sequência.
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

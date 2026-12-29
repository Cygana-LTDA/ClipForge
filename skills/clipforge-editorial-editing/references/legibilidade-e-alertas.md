# Legibilidade das legendas e alertas de percepção

São duas medidas da prévia. Elas apontam onde olhar; quem decide é quem vê e ouve.

## Confira a legibilidade das legendas

1. Em **Prévia e QC**, escolha **Legibilidade de legendas** e execute a janela do trecho. A área dos controles é uma estimativa local. Ajuste o perfil para a superfície de exibição escolhida quando necessário. Use janelas menores se houver amostras omitidas.
2. Abra um aviso e compare a caixa em pixels, a velocidade de leitura e o quadro indicado. Leia o cue em voz baixa no idioma da edição para escolher uma quebra por sentido. Confira se há título sobreposto, texto tocando a borda ou entrando na área dos controles. Na prévia, procure choques com gráficos, letreiros e legendas já incorporados ao vídeo-fonte.
3. Edite a quebra ou âncora sugerida, preserve palavras e pontuação e use **Adicionar sugestão ao lote**. Para ajustar manualmente, use **Montagem → Ajustar quebra ou posição da legenda**. Em **Simular lote**, gere a comparação no quadro do aviso e inspecione os outros quadros afetados. Se o cue ainda estiver rápido, registre o aviso e revise o ritmo com a fala indexada. A proposta de layout conserva o intervalo do cue.
4. Quando autorizado, aplique o lote e execute legibilidade novamente na versão gravada, no mesmo perfil. Confira o MP4 nos quadros avaliados. Pela API, envie `mode: "text-legibility"` a `/reviews` e leia `/artifact`. Inclua a operação `layout-caption` proposta no lote, simule e renderize a comparação em `/operations/preview/caption/{operationIndex}`. Registre revisão, janela, perfil, assinatura e avisos restantes. [Medição de legibilidade e prévia pela API](../../../docs/index.html#api-legibilidade-sequencia)

## Revise os alertas de percepção

1. Abra a versão pretendida e, em **Prévia e QC**, escolha **Percepção assistida**. Execute uma janela de até 900 quadros. Sobreponha pelo menos um quadro entre janelas ao investigar cortes na fronteira. Se o total exceder o limite de alertas, execute janelas menores.
2. Abra um link em **Alertas priorizados**. Leia o método e a anotação, compare os quadros e expanda **Origem da evidência**. Para silêncio, use **Preparar escuta do intervalo** e gere o WAV. Flashes, transições e lacunas são contextos de revisão. Para editar pela fala, consulte a transcrição vinculada pelos índices de palavras.
3. Quando autorizado a registrar a decisão, escolha **Confirmar alerta**, **Descartar alerta** ou **Marcar como pendente**, inclua a nota necessária e use **Registrar decisão**. Confirme o registro em **Histórico de decisões** e guarde o link do alerta para retomar a mesma revisão.
4. Pela API, agende `mode: "perception"` com `clipforge.sequence-review` v1. Em `completed`, consulte `/alerts` na rota do job, cada `/alerts/{alertId}` e seus `/frames/{frame}`. Compare os hashes com o manifesto. Para decidir, envie `clipforge.sequence-alert-decision` v1 a `/alerts/{alertId}/decisions` com UUID, versão esperada e decisão. Leia o alerta novamente para conferir o histórico. Um 409 pede nova leitura antes de outro registro. A janela, o método, a revisão, a assinatura e as evidências identificam a análise retomada. [Contratos e métodos](../../../docs/index.html#api-percepcao-sequencia)

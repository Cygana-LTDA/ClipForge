# Marco 0C: ferramentas, resultado aceito e gate de saída

O piloto usa um corte vertical para testar capacidades de edição que o modo narrativo e a Sequência de Edição reaproveitam. Roda num projeto isolado, com mídia autorizada e gerada localmente.

## Ferramentas prototipadas, em ordem

| Ordem | Ferramenta | Referência e aplicação |
|---|---|---|
| 1 | Timeline com faixas e edição por API | OpenCut Classic como referência de interface; OpenTimelineIO para modelar faixas, trechos, lacunas e transições. Dois trechos da fonte, com faixas independentes para fala, B-roll, música e gráficos. |
| 2 | Enquadramento com keyframes e revisão visual | libopenshot como referência para animar posição e escala. Folha de contato com quadros logo antes e depois de cortes e mudanças de enquadramento, para conferir rosto, texto e legendas. |
| 3 | Mixagem de voz e música | MLT como referência de composição e filtros. Medir o nível da voz e testar a redução automática da música durante a fala com FFmpeg. |
| 4 | Busca e biblioteca de B-roll | Pexels e Pixabay por cena, orientação e duração. No piloto vale um asset local autorizado com os metadados de proveniência; as APIs dos fornecedores pertencem à Skill `clipforge-visual-asset-curator`. |

Remotion fica como opção posterior para composições gráficas reutilizáveis, condicionada à licença e à paridade com a saída final. A API de edição e o modo headless anunciados para a reescrita do OpenCut ficam fora das dependências do piloto. A escolha de engine do modo narrativo está registrada na Skill `clipforge-long-form-design-spike`.

## Resultado aceito (2026-11-28)

**Validação técnica concluída em sandbox.** Uma API ASP.NET isolada criou uma sequência de 121 quadros a 30 fps em 360x640, com dois trechos ancorados na revisão de palavras, B-roll com proveniência local, gráfico, keyframes de posição e escala e música atenuada durante a fala. Prévia, folha de contato de 22 quadros e MP4 final foram verificados para cada revisão. Repetição e reinício recuperaram a mesma revisão e as mesmas saídas.

Contra uma composição de referência independente, a diferença máxima do marcador entre prévia e final foi 0,29 pixel na amostra redimensionada para 144x256. O áudio coincidiu com as palavras nas janelas de medição e o ducking reduziu a música em 15,76 dB durante a fala. Ajustar o primeiro trecho preservou as demais decisões de edição. Na revisão visual, o B-roll ficou próximo do rosto em alguns quadros. A composição original levou 469 ms e a folha de contato, 62 ms.

A prova usou B-roll sintético próprio. Tempo ativo e intervenções de um editor humano sobre um corte real, e as buscas autenticadas em Pexels e Pixabay, não foram medidos.

## Gate de saída

- Um corte vertical com dois trechos, uma inserção de B-roll, duas mudanças de enquadramento e uma faixa musical reduzida durante a fala.
- Operações aplicadas e revisadas pela API, com seleção pela revisão correta da transcrição quando os trechos são definidos por palavras.
- Prévia, folha de contato e MP4 final gerados da mesma revisão, com ordem dos trechos, duração, enquadramento e sincronismo das legendas conferidos.
- Comparação com um corte de referência, registrando tempo ativo de edição, intervenções manuais e problemas de imagem ou áudio que a revisão revelou.
- Ajuste de um único trecho pela API, com as demais decisões de edição preservadas.

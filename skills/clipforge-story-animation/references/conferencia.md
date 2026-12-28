# Conferência: antes de mostrar ao usuário

`video.py confere` acha parte dos erros. O resto só aparece **olhando** as imagens em zoom.

## Quadros parados (portão 2)

- [ ] Protagonista novo (ou cada um do elenco principal) já aprovado antes dos quadros, com a frase do usuário guardada.
- [ ] A história se entende só pelas imagens, na ordem; se é narrada, pelas imagens com o texto embaixo.
- [ ] Nenhum rosto cortado, coberto por móvel ou por legenda.
- [ ] Cada lugar tem frente, meio e fundo, e não se confunde com outro.
- [ ] Na horizontal, quem está de corpo inteiro mostra os pés, e a lente é a do lugar ou uma escolha ([lentes](horizontal.md#as-duas-lentes)).
- [ ] Tudo com o mesmo tamanho de pixel; nenhum pedaço liso.
- [ ] A lista do que é novo confere com `reuso.md`.

## Vídeo mudo (portão 3)

- [ ] `confere` sem aviso inexplicado. Pessoa cortada pela borda de propósito leva a marca do plano, para sobrar só o que importa.
- [ ] Avisos novos resolvidos ou declarados: corpo que desliza (`Ator(desliza_ok=True)`), efeito sobre rosto (`Efeito(rosto_ok=True)`), letra de placa pequena demais (`Plano(letra_ok=True)`, só quando a placa é cenário), e qualquer outro com `Plano(de_proposito=['pedaço do aviso'])`.
- [ ] Passagens, abertura e final são os do roteiro, e não o que o programa faz quando ninguém escolhe.
- [ ] Todas as falas aparecem, com o texto do roteiro.
- [ ] `movimento <planos>` olhado nos planos de ação: é a única folha com todos os desenhos.
- [ ] Pés no chão e sem patinar; mão segurando o objeto, não ao lado dele.
- [ ] Ninguém atravessa móvel, aparece do nada ou muda de lado no corte.
- [ ] Texto da história lido em 1 s com a imagem no tamanho de um celular.
- [ ] Pausas onde o roteiro as pôs; nenhum trecho parado sem motivo.
- [ ] Duração com folga para a voz.
- [ ] A folha foi tirada do **MP4 pronto**, não só da prévia.
- [ ] Nenhum nome de pessoa, dado de cliente ou marca de terceiro na imagem.

## Vídeo final (portão 4)

- [ ] Cada fala começa com a boca e com a legenda.
- [ ] A voz se entende por cima da trilha; nenhuma palavra cortada.
- [ ] A história funciona com o som ligado **e** desligado, ou o usuário sabe que ela depende do som.
- [ ] A imagem é a mesma do vídeo mudo aprovado, fora os tempos.

## Diga o que não viu

Folha de quadros não é assistir. Quem confere por imagens diz isso ao usuário, e pede que ele repare no ritmo, na fluidez e na leitura no celular.
`video.py previa numeros=1` gera um MP4 pequeno, bom de mandar e abrir no telefone, com o plano e o segundo no canto para ele dizer onde mexer; `mega=8` limita o tamanho e `som=` põe um áudio de rascunho.

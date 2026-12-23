# Contexto: o canal e o vídeo

O contexto tem duas partes. A **ficha do canal** é permanente e vale para todos os vídeos dele. O **`contexto.md`** da
história vale para um vídeo só. Roteiro sem as duas é palpite.

## De onde tirar

1. **Ficha pronta**: o lugar está em [`canais/README.md`](../../../canais/README.md#a-ficha). Confira se as fontes que ela cita mudaram.
2. **Fonte do canal**: a base que a ficha aponta, sempre só para leitura. Atualize a cópia local antes (`git pull --ff-only`, com a árvore limpa); se não der, diga ao
   usuário que está usando a versão antiga.
3. **Radar**: `radar/config/<modo>.json` (Lotus, Clipes e Canal Dark) traz objetivo, região e idioma. Campo vazio é lacuna, não resposta.
4. **O usuário**, para o que faltar. Junte tudo numa mensagem só, com no máximo cinco perguntas, cada uma com um palpite seu para ele só confirmar.

## Canal novo: o que perguntar

- Quem assiste e o que essa pessoa quer sentir ou entender?
- Que tipo de vídeo: história solta, série, anúncio, explicação encenada, história real?
- Onde vai passar e com que duração?
- Existe elenco ou apresentador fixo? Pode ter fala?
- Tem uma referência de visual, um vídeo que gosta e um que não quer parecer?

Mostre ao usuário o que você entendeu e siga o [passo comum](../../../canais/README.md#construir-o-estilo): referências, opções diferentes, escolha, teste pequeno e ficha.

## Estilo ou história

O passo comum pede opções, e o roteiro também. São perguntas diferentes:

| Escolha | Decide | Vale para | Onde fica |
|---|---|---|---|
| **Estilo** (passo 1) | Como o canal conta: encenado ou narrado, ritmo, luz, passagens, texto na tela, som, jeito de abrir e de acabar | Os vídeos deste tipo, até o usuário mudar | Ficha do canal |
| **História** (passo 2) | O que acontece, com quem, onde e o que se diz | Este vídeo | `roteiro.md` |

- Canal com estilo aprovado: vá direto às ideias de história.
- Canal novo e tema dado: cada opção de estilo pode usar o mesmo tema como exemplo; diga que é exemplo.
- Vídeo solto, sem canal que continue: uma pergunta só, com opções que juntam as duas coisas. A resposta vale para o estilo, e o portão 1 mostra o roteiro escrito.
- A ficha guarda o que se escolheu e o que ficou aberto. Campo aberto é decidido história a história.

## O que muda conforme o tipo

| Tipo | O que o roteiro prioriza | Cuidado |
|---|---|---|
| Marca ou serviço | Um problema que o público reconhece, e a marca ajuda sem ser o assunto | Nada de promessa que o serviço não faz |
| História solta ou série | Personagem que volta, final que puxa o próximo | Contar em uma frase o que já aconteceu |
| Caso real ou curiosidade | Fatos com fonte e data; o que é encenado fica claro | Não inventar fala de pessoa real |
| Clipe de jogo ou criador | A situação e a reação, não a marca do jogo | Direitos sobre personagem e imagem de terceiros |

## O que já foi contado

Liste as histórias vizinhas do canal, na ficha e na fonte dele, e diga em uma linha por que a nova é diferente. Lista incompleta: diga ao usuário o que
não pôde ser comparado.

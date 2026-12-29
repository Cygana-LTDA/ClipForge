# Escrever para a voz e classificar cada parágrafo

Conteúdo: [Números e contas](#números-e-contas) · [Ficção](#ficção) · [Hipótese e cena imaginada](#hipótese-e-cena-imaginada)

## Números e contas

A narração passa números para extenso antes de falar. **Sinais de conta, não:** eles chegam à voz como símbolo e podem sumir ou sair errados.

| No texto | Escreva assim | Motivo |
|---|---|---|
| Quantidade, ano, dinheiro, porcentagem | `1.250 pessoas`, `1998`, `R$ 1.250,50`, `30%` (em inglês, `1,250`, `$1,250.50`) | A narração lê certo, inclusive o feminino em português. |
| Conta | `7 vezes 0 dá 0`, `10 dividido por 2 é 5`; em inglês, `7 times 0 is 0` | `×`, `x`, `÷`, `/` e `=` não são lidos como operação. |
| Negativo | `menos 5`; em inglês, `minus 5` | O sinal `-` fica grudado no número. |
| Fração | `meia xícara`, `um terço`; em inglês, `half a cup` | `1/2` vira «um/dois». |
| Potência e raiz | `3 ao quadrado`, `raiz de 9` | `²` e `√` ficam como símbolo. |
| Intervalo | `de 20 a 30` | O traço não é lido. |

- Na tela a conta pode aparecer com os sinais. Isso é texto do visual, não do roteiro.
- Conta longa: uma operação por frase, com `pauseAfterMilliseconds` antes do resultado. A pausa dá tempo de acompanhar.
- Letra de fórmula (`x`, `n`) e nome próprio que a voz possa errar vão no `glossary`, com a pronúncia.
- Leia em voz alta. Se você precisou parar para decidir como se diz, a voz também vai errar.

## Ficção

O tipo do parágrafo diz ao revisor o que ele precisa conferir. Fato inventado **não** é `factual`, mesmo dito com toda a certeza pelo narrador, e não ganha afirmação `verified` no dossiê.

| O parágrafo diz | `kind` | `claimIds` |
|---|---|---|
| Algo que aconteceu só na história (personagem, lugar, data ou número inventado) | `dramatization` | vazio, ou afirmações `creative` se o dossiê as tiver |
| Algo verdadeiro no mundo real, dentro da história | `factual` | pelo menos uma afirmação `verified` com evidência |
| Fala do narrador que não afirma nada («boa noite», «escolha a sua») | `editorial` | vazio |

- Frase que mistura os dois se divide em dois parágrafos.
- O público precisa saber que é ficção. Onde e como é escolha do usuário: título, abertura, fim ou descrição. Uma vez basta; não precisa repetir em cada parágrafo.
- Lugar, empresa ou pessoa real em acontecimento inventado: pergunte ao usuário antes de escrever.
- Peça toda inventada ainda passa por briefing e dossiê aprovados. O dossiê pode ter só afirmações `creative`.

## Hipótese e cena imaginada

Num vídeo sobre fatos, a frase falada avisa: «uma hipótese é…», «imagine que…». Aí o público não confunde com fato, e o `kind` (`hypothesis` ou `dramatization`) combina com o que ele ouve.

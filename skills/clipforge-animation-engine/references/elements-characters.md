# Personagens

O motor tem uma personagem, em pixel art: `pixel-person`, a cliente em cadeira de rodas (`character.client`). História
contada só com personagens é da Skill [`clipforge-story-animation`](../../clipforge-story-animation/SKILL.md), que tem o
próprio elenco, também em pixel art.

## A cliente em pixel art

Exemplos, em `animation/examples/`: `clients-demo.json` (os quatro estados, dos dois lados),
`reception-counter-person-demo.json` (no balcão do IRISAC), `support-desk-person-demo.json` (na mesa da Pixel) e
`team-room-demo.json` (entrando numa sala). A cadeira faz parte dela; nunca é o problema nem a piada.

Em peça nova, use a v3, que diz o idioma da fala em `lang` (exemplo: `english-speech-demo.json`). O desenho é o mesmo
nas três versões.

| Prop | O que faz |
|---|---|
| `mood` | Como começa: `worried`, `listening` ou `relieved`. O quadro 0 já é a pose pronta. |
| `lang` | Obrigatória da v3 em diante: `pt-BR` ou `en`, o idioma da narração. A boca conta as sílabas nele: em inglês, *fine* e *make* abrem uma vez. |
| `lines` | Trechos que ele fala: primeira e última palavra. A boca abre uma vez por sílaba e fecha entre as palavras; a mão marca o começo de cada uma. |
| `moods` | Troca de estado numa palavra. A fala tem prioridade. |
| `rim` | Luz de borda, vinda da esquerda: destaca o contorno em qualquer fundo. |
| `graphite` | Sem efeito na `pixel-person`; fica aceita para os documentos que já a usam. |
| `x`, `y`, `height`, `faces`, `shadow` | Lugar, altura do lugar, lado e sombra. Hospedado, valem o lugar e a altura da cena. |

## Personagens retirados

Em 23/12/2026 o usuário mandou apagar os personagens que não são pixel art: `character.team` (os principais das marcas),
`character.eye` (o olho da Cygana) e os outros sete de `character.client`. Um documento que cite um deles é recusado com
o nome do retirado e o que usar no lugar; o motor não troca sozinho. Não os redesenhe nem crie outro fora do pixel art.

## Dentro de uma cena em perspectiva

Ponha o personagem como camada comum e passe o id dela na prop `person` da cena: a cena decide o lugar, o tamanho, a sombra
e para onde a mão vai. Como dar esse lugar numa cena nova: [`elements-perspective.md`](elements-perspective.md#personagem-na-cena).

## Mudar o desenho

A personagem é um arquivo em `animation/src/elements/character/client/cast/`, com as quatro poses (`worried`, `talking`,
`listening`, `relieved`) e a função que desenha num palco de 400 × 480, chão em y 440, virada para a direita. O canvas é o
da CPU (`willReadFrequently`), para o quadro se repetir. Tudo depende só da pose e do tempo da camada. O desenho dela está
aprovado: mudança entra como versão nova.

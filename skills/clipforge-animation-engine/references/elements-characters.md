# Personagens

Conteúdo:

- [Clientes](#clientes)
- [O olho da Cygana](#o-olho-da-cygana-charactereye)
- [Crédito do pinguim](#crédito-do-pinguim)
- [Dentro de uma cena em perspectiva](#dentro-de-uma-cena-em-perspectiva)
- [Mudar o desenho](#mudar-o-desenho)
- [Personagens principais](#personagens-principais)

## Clientes

`character.client` é a turma de clientes: oito personagens, cada um com desenho, traço e ritmo próprios. A mistura de
estilos é de propósito; não uniformize. Exemplos, em `animation/examples/`: `clients-demo.json` (os oito),
`support-desk-person-demo.json` (a lagartixa na mesa da Pixel), `reception-counter-person-demo.json` (a pessoa em cadeira
de rodas no balcão do IRISAC) e `network-room-person-demo.json` (a pessoa desenhada a caneta na sala da AtomX).

| `who` | Quem é | Cuidado |
|---|---|---|
| `gecko` | Lagartixa elástica | Em fundo vermelho, `graphite`. |
| `pen-sketch` | Pessoa desenhada a caneta | Já vem com recorte de papel branco. |
| `pixel-person` | Pessoa de pixel, em cadeira de rodas | A cadeira faz parte dela; nunca é o problema nem a piada. |
| `armadillo` | Tatu de massinha, casco grafite; enrola quando se preocupa | Só na v2. Precisa de WebGL. Em fundo escuro, `rim: fg`. Não volte ao casco laranja ou azul, ao capacete nem às orelhas altas: lembram o Fuleco. |
| `multimeter` | Multímetro vivo | O visor nunca mostra número. |
| `fuzzy` | Bicho de fios | Nunca chame de sujeira. |
| `anteater` | Tamanduá de xilogravura | Em fundo escuro, use `rim`. |
| `penguin` | O pinguim do Linux | Crédito obrigatório, abaixo. |

Em peça nova, use a v3, que diz o idioma da fala em `lang` (exemplo: `english-speech-demo.json`). O desenho é o da v2. A v1 desenha
os mesmos sete e recusa `armadillo`: o tatu dela lembrava o Fuleco, e o usuário mandou trocar. Um documento antigo com ele
passa a ser recusado em `/props/who`; mude a versão da camada para 2.

A luz de borda vem da esquerda. Na sala da AtomX, com o tatu virado para a esquerda, ela não alcança o casco, que some na
parede: prefira outro cliente ali. Em fundo claro ele não precisa de `rim`.

| Prop | O que faz |
|---|---|
| `mood` | Como começa: `worried`, `listening` ou `relieved`. O quadro 0 já é a pose pronta. |
| `lang` | Obrigatória da v3 em diante: `pt-BR` ou `en`, o idioma da narração. A boca conta as sílabas nele: em inglês, *fine* e *make* abrem uma vez. |
| `lines` | Trechos que ele fala: primeira e última palavra. A boca abre uma vez por sílaba e fecha entre as palavras; a mão marca o começo de cada uma. |
| `moods` | Troca de estado numa palavra. A fala tem prioridade. |
| `rim`, `graphite` | Luz de borda, e vermelho trocado por grafite para fundo vermelho. |
| `x`, `y`, `height`, `faces`, `shadow` | Lugar, altura do mais alto da turma, lado e sombra. Hospedado, valem o lugar e a altura da cena. |

## O olho da Cygana (`character.eye`)

O personagem da Cygana, não um cliente: o olho do símbolo só em linhas, com dois braços, flutuando sobre a sombra. Exemplos:
`animation/examples/eye-demo.json` (as poses) e `animation/examples/light-studio-person-demo.json` (na cena).

| Prop | O que faz |
|---|---|
| `pose` | Como começa: `neutral`, `listening`, `explaining`, `pointing`, `doubt`, `discovery`, `satisfied`, `drawing` ou `tired`. |
| `poses` | Troca de pose numa palavra. |
| `lines` | Trechos que ele fala. Sem boca: o anel cresce e as mãos marcam as palavras. Com `pose`, a da fala tem prioridade. |
| `color`, `rim` | Cor da linha e luz de borda. |
| `x`, `y`, `height`, `faces`, `shadow` | Lugar, altura do chão aos cílios, lado e sombra. Hospedado, valem o lugar e a altura da cena. |

- O desenho foi aprovado pelo usuário em 22/12/2026 e não muda: centro vazado, nada branco dentro, sem pernas. Ele não
  substitui o logotipo.
- Em fundo escuro, use `rim: accentHi`: o vermelho sozinho fica perto de 3:1 no preto.
- Com `reach` da cena, ele voa até o que está longe e encosta com a ponta do dedo.

## Crédito do pinguim

Toda peça com `penguin` leva na descrição: **«Tux, por Larry Ewing e The GIMP»**. É a condição de uso da imagem.
Se o texto ou a fala citar Linux, escreva Linux® na primeira vez e acrescente: «Linux® é marca registrada de Linus
Torvalds nos Estados Unidos e em outros países.» Não dê a entender apoio do projeto Linux nem batize serviço com a palavra.

## Dentro de uma cena em perspectiva

Ponha o personagem como camada comum e passe o id dela na prop `person` da cena: a cena decide o lugar, o tamanho, a sombra
e para onde a mão vai. Como dar esse lugar numa cena nova: [`elements-perspective.md`](elements-perspective.md#personagem-na-cena).

## Mudar o desenho

Cada personagem é um arquivo em `animation/src/elements/character/client/cast/`, com as quatro poses (`worried`, `talking`,
`listening`, `relieved`) e a função que desenha num palco de 400 × 480, chão em y 440, virado para a direita. O canvas é o
da CPU (`willReadFrequently`), para o quadro se repetir. Tudo depende só da pose e do tempo da camada.

## Personagens principais

`character.team` é o personagem principal de cada marca do grupo, no mesmo lugar de cena que um cliente (`person`). São
desenhos, e quem fala por eles é a marca. Exemplos: `team-demo.json` (os cinco, dos dois lados) e, na cena da marca,
`support-desk-team-demo.json` (Pixel), `repair-bench-team-demo.json` (Shiva Labs), `network-room-team-demo.json`
(AtomX), `reception-counter-team-demo.json` (IRISAC) e `meeting-table-team-demo.json` (Lotus Squad).

| `who` | Marca | Movimento | `rim` na superfície da marca |
|---|---|---|---|
| `lotus` | Lotus Squad | Lento, assenta | Branco |
| `pixel` | Pixel | Rápido, em ângulo reto | Branco |
| `atomx` | AtomX | Velocidade constante | Claro (`#DDDDDD`); em fundo claro, escuro |
| `shiva` | Shiva Labs | Três toques curtos | Nenhum em fundo claro; em fundo escuro, branco obrigatório |
| `irisac` | IRISAC | Suave, passa um pouco e volta | Rosa da marca |

| Prop | O que faz |
|---|---|
| `mood`, `moods` | `neutral`, `smile`, `doubt`, `discovery`, `focused` ou `listening`. Falando vem de `lines`. |
| `lang` | Obrigatória da v2 em diante, igual à do cliente. O desenho é o da v1. |
| `lines`, `x`, `y`, `height`, `faces`, `rim`, `shadow` | Iguais às do cliente. |
| `tool` | A ferramenta da marca na mão. Ligue só quando a cena não tem o objeto: a mão que segura não alcança nada. |
| `light` | `left`, a luz das cenas em perspectiva, ou `right`. |

- **Vira de verdade.** A figura é feita de volumes que giram: `faces: left` mostra o outro lado dela, sem espelhar.
- **Mão que alcança.** Com o ponto ao alcance do braço, a ponta do indicador toca nele. Longe demais, ela aponta.
- **Mãos na fala.** Cada frase troca os braços, na primeira palavra: gesto aberto, braço solto, mão à frente e mão no
  bolso ou na cintura (`speech`, no arquivo do personagem). A frase começa depois de `.`, `?` ou `!`, com maiúscula. Frase
  curta demais para a troca terminar fica com a mão de antes.
- **Legenda.** Vale o lugar que a cena dá; ao lado da cintura, só em post. `assertTeamOffCaption`
  (`animation/tests/helpers/person-caption.ts`) confere a mão e o corpo em todos os quadros.
- **Desenho.** Um arquivo por personagem em `animation/src/elements/character/team/cast/`: volumes, roupa e poses, todas
  viradas para a direita. O rosto é o aprovado pelo usuário: não redesenhe. Na mão que aponta, o polegar fica dobrado; para
  fora, o indicador parece o dedo do meio.

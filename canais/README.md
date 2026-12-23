# Construir e guardar o estilo de um canal

As Skills ensinam a usar o sistema. O estilo (gancho, estrutura, ritmo, duração, legenda, trilha, imagem, capa e final) vem
do canal e do usuário, e é construído antes de produzir. Toda Skill que cria passa por este passo; ele só está escrito aqui. As que escolhem, narram ou
empacotam algo que já tem estilo não criam: usam a ficha do canal ou fazem uma pergunta.

Conteúdo: [Por onde começar](#por-onde-começar) · [Construir o estilo](#construir-o-estilo) · [A ficha](#a-ficha) · [O que não é estilo](#o-que-não-é-estilo)

## Por onde começar

| Situação | O que fazer |
|---|---|
| O pedido é só operar (renderizar estes tempos, corrigir uma cena, trocar uma palavra) | Não construa estilo. Mantenha o da peça e pergunte só a opção que muda o resultado e que ninguém disse. |
| A Skill só escolhe trechos, narra um roteiro pronto ou escreve título, descrição e capa para o pacote | Use a ficha do canal. Sem ela, uma pergunta só, com um palpite. Não passe pelos seis passos. |
| A ficha do canal tem estilo aprovado para este tipo de vídeo | Ofereça em uma linha, com a data: seguir, ajustar ou fazer outro. Se o usuário já pediu «o de sempre», vá direto à produção. |
| O usuário já trouxe o estilo decidido | Escreva o que entendeu e vá ao [teste pequeno](#construir-o-estilo) (passo 5). |
| Não há estilo aprovado, ou o pedido é diferente | Construa, do passo 1. |
| «Faça do seu jeito» | A escolha é dele: diga em uma linha o que escolheu e por quê, e mostre o teste pequeno. |

**Canal ainda sem nome:** os passos são os mesmos; use um id provisório na ficha e na pasta, escreva «nome não definido» e deixe para depois só o que mostra o nome (logotipo, assinatura, tela final).

A ficha é um ponto de partida, nunca uma obrigação. O perfil da Lotus e os exemplos das Skills só entram quando o pedido for da
Lotus ou o usuário os citar; não os ofereça como padrão a outro canal.

## Construir o estilo

1. **Contexto.** Público, objetivo, destino, idioma, material que existe e o que o usuário já recusou. Leia a ficha e o pedido
   antes de perguntar. O que faltar vai numa mensagem só, com até cinco perguntas e um palpite em cada uma.
2. **Referências.** Peça ao usuário o que ele gosta e o que não quer parecer; complete com a ficha, o Radar ou pesquisa permitida.
   Para cada uma, escreva o que aproveitar e o que deixar. Referência dá direção: não se copia a arte nem se baixa o arquivo
   sem autorização. Sem referência, diga isso.
3. **Opções.** De duas a quatro, **diferentes de verdade**: mudam pelo menos duas coisas entre estrutura, ritmo, imagem, texto na
   tela e som. A mesma ideia em outra cor não é outra opção. Para cada uma: como abre, o que se vê e ouve, como termina, quanto
   trabalho dá e o que o sistema ainda não faz. Pode recomendar uma, com o motivo.
4. **Escolha.** É do usuário, inclusive misturar opções. Guarde a frase dele como foi escrita. Sem resposta, entregue as opções e
   pare aqui.
5. **Teste pequeno.** O mais barato que mostra o estilo: um quadro, um card, um parágrafo lido, de 3 a 5 segundos. Cada Skill diz
   qual é o seu. Não aprovou: volte à opção, não aumente o teste.
6. **Ficha.** Com o teste aprovado, escreva a ficha e siga para a produção.

Aprovar o estilo não aprova a peça nem a publicação: os portões de cada Skill continuam. Silêncio e «ok» de outro agente não
aprovam nada.

## A ficha

Uma por canal, com um estilo por tipo de vídeo. Copie [`_modelo.md`](_modelo.md).

**Onde mora:** fora das Skills, num lugar só.

1. No repositório que cuida do canal, se houver (o hub criativo, o da marca). Pergunte o arquivo ao usuário, uma vez.
2. Senão, em `canais/<canal>.md`, na raiz do ClipForge. O Git ignora essas fichas, porque o repositório é público: numa worktree,
   grave no checkout principal, ou a ficha some com ela.

A da Lotus está em [`lotus.md`](lotus.md), até o repositório dela assumir.

**O que guarda:** as escolhas de cada estilo, os valores que o programa precisa receber, a frase literal que aprovou e a data, e o
que foi recusado. Campo sem resposta fica «não definido»; não complete por conta própria.

**Como muda:** estilo novo é entrada nova, com data; o anterior fica marcado como substituído. Uma correção numa peça só vira regra
do canal se o usuário disser.

**O que não entra:** nome, foto, voz ou traço de pessoa, dado de cliente, senha.

## O que não é estilo

Continua valendo com qualquer ficha: comando e contrato, área segura do destino, leitura mínima na tela, licença, segurança,
aprovação do usuário e o tempo vindo da transcrição. Quando o programa ainda obriga uma escolha, a Skill diz «hoje o programa
exige isto»; conte ao usuário antes de ele escolher, em vez de apresentar a limitação como estilo.

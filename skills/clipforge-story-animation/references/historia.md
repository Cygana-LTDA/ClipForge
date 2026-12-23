# História: do contexto ao roteiro

As estruturas possíveis e o ritmo da voz estão no
[método de narrativa](../../clipforge-animation-composer/references/narrative-method.md); como descrever elenco, plano e continuidade, em
[roteiro com personagens](../../clipforge-animation-composer/references/character-script.md). Aqui fica o que é próprio de uma história com personagens, **encenada, narrada ou
as duas**. Gênero, estrutura, ritmo e fecho são os do estilo aprovado; o que vem abaixo são opções e perguntas.

Conteúdo: [Escolher a ideia](#escolher-a-ideia) · [Estrutura](#estrutura) · [Quem conta](#quem-conta) · [Abrir e terminar](#abrir-e-terminar) · [Série](#série) · [Falas](#falas) · [Tamanho](#tamanho) · [O que o roteiro entrega](#o-que-o-roteiro-entrega) · [Teste antes de mostrar](#teste-antes-de-mostrar)

## Escolher a ideia

Pense em várias, diferentes entre si, e guarde por que as outras caíram. Mostre as melhores ao usuário. O que pode sustentar uma ideia:

- uma pergunta que fica aberta («quem está imprimindo, se não tem ninguém no escritório?»);
- um gênero emprestado aplicado a uma situação comum: faroeste por causa de Wi-Fi, plantão médico para um computador;
- uma imagem que mostra a situação sem explicar;
- um personagem de quem se quer saber mais, ou um lugar com clima;
- uma repetição que muda aos poucos, um segredo que só o público sabe, um pequeno gesto de carinho.

A graça é da situação, nunca da pessoa.

## Estrutura

| Opção | Como anda |
|---|---|
| Problema e solução | O problema aparece, piora, alguém age, e se vê o que mudou |
| Mistério | Pistas uma a uma, resposta no fim |
| Esquete | Uma situação, uma regra absurda, escalada até a piada |
| Dia comum | Pequenos momentos em ordem, sem vilão; o clima é o assunto |
| Encontro | Dois personagens querem coisas diferentes |
| Lista ou viagem | Lugares ou pessoas em sequência, ligados por um objeto ou por uma pergunta |
| Episódio de série | Avança um passo de algo maior ([série](#série)) |

Se a história tem solução, mostre-a como ação na tela.

## Quem conta

| Forma | Como é | No estúdio |
|---|---|---|
| Encenada | Os personagens falam entre si | `quem` da fala é o id do ator: a boca acompanha |
| Narrador de fora | Uma voz conta; na tela, as pessoas agem | `quem` é `narrador`: nenhuma boca mexe |
| Personagem que lembra | Ele narra o que se vê, e às vezes aparece falando | Um `quem` para a voz de fora e o id dele para quando fala em cena |
| Narrada com falas | O narrador liga as cenas, e a frase decisiva é dita em cena | Os dois tipos na mesma lista |
| Sem fala | Gesto, som e texto | Lista de falas vazia; `dur=` em cada plano |

Na narrada:

- A voz diz o que a imagem não mostra (o tempo, o motivo, o pensamento). Se a frase descreve o que já se vê, corte uma das duas.
- Uma frase pode atravessar vários planos: `falas=['x-f01#1/3']`, `#2/3`, `#3/3`. O corte cai entre palavras; prenda a ação à palavra que a chama.
- Deixe respiro entre as frases, para a cena acontecer sozinha.
- O tempo final vem da transcrição da voz pronta, não do texto. Voz e ritmo: [método de narrativa](../../clipforge-animation-composer/references/narrative-method.md#4-ritmo-da-voz) e [voz e som](voz-e-som.md).
- A legenda pode dizer quem fala: `legenda=dict(nome='Narrador')`. Só ajuda quando há mais de uma voz.

## Abrir e terminar

Duas decisões do roteiro. Escreva por que servem a esta história; nenhuma é a normal.

| Abrir com | Bom quando |
|---|---|
| A ação já no meio | A situação se entende sem explicação |
| Um detalhe (mão, objeto, som) | A curiosidade vem de não ver tudo |
| O lugar vazio, e alguém chega | O clima importa mais que a pressa |
| Uma fala no escuro, ou voz antes da imagem | A história é ouvida tanto quanto vista |
| Um rosto reagindo ao que ainda não se vê | O que importa é a pessoa |
| Uma frase escrita na tela | O tema precisa ser entendido na hora, sem som |

| Terminar com | Bom quando |
|---|---|
| A ação que resolve, e corta | O público completa o resto |
| A reação de quem viu | A piada ou a emoção está no outro |
| Alguém que sai, uma luz que apaga, a câmera que se afasta | O fim é de clima |
| Algo novo que entra em cena | Há continuação, ou uma segunda leitura |
| A imagem do começo, mudada | O assunto é a mudança, e o público lembra do começo |
| Uma frase, o nome do canal ou um pedido | O destino precisa dizer quem fez ou o que fazer |

A **capa** é outra decisão: pode ser um quadro do meio ou uma imagem feita para isso, se o destino deixa escolher. Onde o destino usa o primeiro quadro, combine com o usuário o que ele mostra; não precisa ter texto.

## Série

- **O que volta** (elenco, lugar, jeito de abrir, uma frase) e **o que muda** em cada episódio: escreva os dois na ficha do canal, com o que cada episódio já contou.
- **Tipo:** cada episódio fecha sozinho, ou um continua o outro. No segundo, escreva antes o fim da história inteira.
- **Retomada:** uma frase, uma imagem do anterior, um objeto que ficou, ou nenhuma. Teste: quem nunca viu entende este episódio?
- **O que fica aberto** no fim, se ficar, é decidido no roteiro do episódio seguinte também.
- Aprove o plano da série uma vez, em uma linha por episódio, antes ou junto do roteiro do primeiro ([mensagens](contexto.md#o-que-aprovar-e-em-que-mensagem)). Cada episódio continua com os quatro portões.

## Falas

- Leia cada fala em voz alta. Frase longa não cabe na legenda nem na boca. Quem não fala faz alguma coisa.
- História sem fala também vale: diga isso no roteiro, e o áudio fica com som e trilha.
- Cada fala tem **id fixo** (`<nome>-f01`), quem fala, texto, duração estimada e intenção. O id é a chave de tudo depois: boca, legenda, voz e mixagem.
- O silêncio também é escrito: marque a pausa.

## Tamanho

- A duração é do estilo. Como referência de trabalho já feito: 45 s levaram de 10 a 14 falas, 60 a 75 palavras e 20 a 30 planos de 1,5 a 4 s. Ritmo mais
  calmo leva menos.
- Se a duração é fixa, deixe folga: a montagem costuma crescer, e a voz real costuma ser mais lenta que a estimativa. Se é livre, deixe a história decidir.
- Deixe pronto o «se ficar longo»: que planos saem primeiro.

## O que o roteiro entrega

1. A história em uma linha, quem a conta, como abre e como termina, com o motivo.
2. Por que combina com o canal, com a fonte.
3. Elenco: id, papel, jeito e quem faz a voz.
4. Lugares: pronto ou novo, luz e cor dominante.
5. **Ações por personagem e objetos que importam**, marcando o que não existe no acervo. É o item que mais economiza trabalho: gesto descoberto na animação vira remendo.
6. Tabela de planos: tempo, lugar, câmera, ação, fala, expressão, texto na tela, som, saída.
7. Falas em ordem e o `.falas.json`.
8. Cuidados e «se ficar longo».

## Teste antes de mostrar

- Encenada: conte só pelas ações, sem ler as falas. Deu para entender? Narrada: leia só a voz, depois veja só as imagens; cada uma acrescenta algo? Se depende do som, o usuário sabe e concordou?
- Compare abertura, passagens e final com os do último vídeo do canal. Se são iguais, foi escolha?
- Tire a marca ou o canal. A história ainda é boa?
- Alguma cena só existe para explicar?
- Cada fala cabe no plano em que é dita?

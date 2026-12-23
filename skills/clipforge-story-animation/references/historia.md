# História: do contexto ao roteiro

As estruturas possíveis e o ritmo da voz estão no
[método de narrativa](../../clipforge-animation-composer/references/narrative-method.md); como descrever elenco, plano e continuidade, em
[roteiro com personagens](../../clipforge-animation-composer/references/character-script.md). Aqui fica o que é próprio de uma história **encenada, sem
narrador**. Gênero, estrutura, ritmo e fecho são os do estilo aprovado; o que vem abaixo são opções e perguntas.

Conteúdo: [Escolher a ideia](#escolher-a-ideia) · [Estrutura](#estrutura) · [Falas](#falas) · [Tamanho](#tamanho) · [O que o roteiro entrega](#o-que-o-roteiro-entrega) · [Teste antes de mostrar](#teste-antes-de-mostrar)

## Escolher a ideia

Pense em várias, diferentes entre si, e guarde por que as outras caíram. Mostre as melhores ao usuário. O que pode sustentar uma ideia:

- uma pergunta que segura até o fim («quem está imprimindo, se não tem ninguém no escritório?»);
- um gênero emprestado aplicado a uma situação comum: faroeste por causa de Wi-Fi, plantão médico para um computador;
- uma imagem que mostra a situação sem explicar;
- um personagem de quem se quer saber mais, ou um lugar com clima;
- uma repetição que muda aos poucos, um segredo que só o público sabe, um pequeno gesto de carinho.

A graça é da situação, nunca da pessoa.

## Estrutura

| Opção | Como anda |
|---|---|
| Problema e solução | O problema aparece, piora, alguém age, o quadro do começo volta com outro sentido |
| Mistério | Pistas uma a uma, resposta no fim |
| Esquete | Uma situação, uma regra absurda, escalada até a piada |
| Dia comum | Pequenos momentos em ordem, sem vilão; o clima é o assunto |
| Encontro | Dois personagens querem coisas diferentes |
| Episódio de série | Retoma em uma frase, avança um passo, deixa algo aberto |

**Quadro repetido é recurso:** a mesma câmera em dois momentos mostra o que mudou sem texto. Se a história tem solução, mostre-a como ação na tela.

## Falas

- Leia cada fala em voz alta. Frase longa não cabe na legenda nem na boca. Quem não fala faz alguma coisa.
- História sem fala também vale: diga isso no roteiro, e o áudio fica com som e trilha.
- Cada fala tem **id fixo** (`<nome>-f01`), quem fala, texto, duração estimada e intenção. O id é a chave de tudo depois: boca, legenda, voz e mixagem.
- O silêncio também é escrito: marque a pausa.

## Tamanho

- A duração é do estilo. Como referência de trabalho já feito: 45 s levaram de 10 a 14 falas, 60 a 75 palavras e 20 a 30 planos de 1,5 a 4 s. Ritmo mais
  calmo leva menos.
- Deixe folga na duração pedida (uns 15%). A montagem sempre cresce, e a voz real costuma ser mais lenta que a estimativa.
- Deixe pronto o «se ficar longo»: que planos saem primeiro.

## O que o roteiro entrega

1. A história em uma linha e o que faz alguém ficar até o fim.
2. Por que combina com o canal, com a fonte.
3. Elenco: id, papel, jeito.
4. Lugares: pronto ou novo, luz e cor dominante.
5. **Ações por personagem e objetos que importam**, marcando o que não existe no acervo. É o item que mais economiza trabalho: gesto descoberto na animação vira remendo.
6. Tabela de planos: tempo, lugar, câmera, ação, fala, expressão, texto na tela, som, saída.
7. Falas em ordem e o `.falas.json`.
8. Cuidados e «se ficar longo».

## Teste antes de mostrar

- Conte a história só pelas ações, sem ler as falas. Deu para entender? Se ela depende do som, o usuário sabe e concordou?
- Tire a marca ou o canal. A história ainda é boa?
- Alguma cena só existe para explicar?
- Cada fala cabe no plano em que é dita?

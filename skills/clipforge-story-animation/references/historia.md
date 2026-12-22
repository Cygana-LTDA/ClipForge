# História: do contexto ao roteiro

O arco (conflito, escalada, ação, solução, fecho) e o ritmo da voz estão no
[método de narrativa](../../clipforge-animation-composer/references/narrative-method.md); como descrever elenco, plano e continuidade, em
[roteiro com personagens](../../clipforge-animation-composer/references/character-script.md). Aqui fica o que é próprio de uma história **encenada, sem
narrador**, que precisa funcionar também sem som.

Conteúdo: [Escolher a ideia](#escolher-a-ideia) · [Estrutura](#estrutura) · [Falas](#falas) · [Tamanho](#tamanho) · [O que o roteiro entrega](#o-que-o-roteiro-entrega) · [Teste antes de mostrar](#teste-antes-de-mostrar)

## Escolher a ideia

Pense em pelo menos cinco e guarde por que as outras caíram. Boa ideia tem:

- **uma pergunta que segura até o fim** («quem está imprimindo, se não tem ninguém no escritório?»);
- **um gênero emprestado** aplicado a uma situação comum: faroeste por causa de Wi-Fi, plantão médico para um computador;
- **uma imagem forte no primeiro quadro**, que mostra o problema sem explicar;
- **uma virada que o público não adivinha**, e um final que muda o sentido do começo;
- **carinho com quem tem o problema**: a graça é da situação, nunca da pessoa.

Descarte ideia parada num lugar só, que depende de som para ser entendida ou que qualquer canal contaria igual.

## Estrutura

- **0 a 3 s:** problema visível e alguém reagindo.
- **Até a metade:** piora em degraus, uma informação nova por plano.
- **Virada:** uma pausa antes dela. É o momento mais lento do vídeo.
- **Solução:** alguém **faz** alguma coisa na tela. Mostre antes como era o certo, para o público perceber o que mudou.
- **Fecho:** piada ou carinho em até 3 s, de preferência repetindo o quadro do começo com outro sentido. A marca ou o canal assina aqui.

**Quadro repetido é recurso:** a mesma câmera no erro e na solução explica a história sem texto.

## Falas

- Frase curta, de conversa, até 12 palavras; uma ideia por fala. Leia em voz alta.
- Duas a três vozes por vídeo. Quem não fala reage.
- Cada fala tem **id fixo** (`<nome>-f01`), quem fala, texto, duração estimada e intenção. O id é a chave de tudo depois: boca, legenda, voz e mixagem.
- O silêncio também é escrito: marque a pausa da piada.

## Tamanho

- De 10 a 14 falas, 60 a 75 palavras, 20 a 30 planos de 1,5 a 4 s cabem em 45 s.
- Escreva para **uns 85% da duração pedida**. A montagem sempre cresce, e a voz real costuma ser mais lenta que a estimativa.
- Deixe pronto o «se ficar longo»: que planos saem primeiro.

## O que o roteiro entrega

1. A história em uma linha e a pergunta que segura.
2. Por que combina com o canal, com a fonte.
3. Elenco: id, papel, jeito.
4. Lugares: pronto ou novo, luz e cor dominante.
5. **Ações por personagem e objetos que importam**, marcando o que não existe no acervo. É o item que mais economiza trabalho: gesto descoberto na animação vira remendo.
6. Tabela de planos: tempo, lugar, câmera, ação, fala, expressão, texto na tela, som, saída.
7. Falas em ordem e o `.falas.json`.
8. Cuidados e «se ficar longo».

## Teste antes de mostrar

- Conte a história só pelas ações, sem ler as falas. Deu para entender?
- Tire a marca ou o canal. A história ainda é boa?
- Alguma cena só existe para explicar? Corte ou transforme em ação.
- Cada fala cabe no plano em que é dita?

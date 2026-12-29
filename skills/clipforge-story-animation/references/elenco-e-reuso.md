# Elenco e reuso: usar, adaptar ou fazer novo

Reusar economiza, mas repetir demais cansa e apaga a identidade do canal. A escolha depende do contexto e é feita item por item, **antes** de desenhar.

## Como decidir

| Escolha | Quando compensa | Exemplo |
|---|---|---|
| **Usar como está** | Cabe na história e no canal, ou repetir ajuda | Personagem fixo; sala que o público já conhece |
| **Adaptar** | A base serve e só mudam roupa, cor, luz, hora do dia ou objetos | A mesma rua, agora de madrugada |
| **Fazer novo** | É o centro da história, volta em outros vídeos, ou o antigo pareceria repetido ou de outra marca | O lugar onde a virada acontece |

Pese, nesta ordem: **importância na história**, **tempo de tela**, **identidade do canal**, **chance de usar de novo**, **trabalho**. Fundo que aparece um segundo não merece peça nova; o
objeto da virada merece, mesmo que dê trabalho.

- Personagem principal de um canal não aparece em outro.
- Para o fundo de um canal novo, prefira o acervo marcado como `livre`.
- Não use o mesmo lugar em dois vídeos seguidos do canal sem mudar luz, câmera ou arrumação, a não ser que seja de propósito.
- Se mais da metade dos itens for nova, avise o usuário no portão 2 e diga o que dá para trocar.

- `acervo.py exemplo <id>` escreve a chamada pronta de qualquer item, com o nome de cada argumento. A ordem muda de um móvel para outro: chame pelo nome.
- `traz('<id>')`, no alto do arquivo do vídeo, usa uma peça do acervo sem saber em que arquivo ela mora. `acervo.py listar --novos` mostra o que esta história acrescentou (os sons: `python -m audio listar --novos`), e `--tipo tecnica`, os jeitos de fazer com luz e sombra.

`reuso.md` traz uma linha por item: `item | escolha | id no acervo | motivo | trabalho (pequeno, médio, grande)`.

## Quem conduz a história

| Situação | O que fazer |
|---|---|
| **Protagonista fixo do canal** | É o «principal do canal», abaixo. |
| **Antologia:** cada episódio com gente diferente | Não há principal, e a ficha diz isso. O que se repete (lugar, objeto, narrador, jeito de contar) é escolha do estilo. Quem conduz um episódio pode vir do acervo; se for desenhado para ele, vale a regra do principal: referência do usuário (uma pode servir à série toda, se ele disser) e primeira parte do portão 2. |
| **Elenco de dois ou três** | Todos são principais. Mande as folhas na mesma mensagem, com os nomes, e pergunte por todos; quem não for aprovado volta sozinho. Uma referência pode servir ao elenco inteiro, se o usuário disser. |
| **Canal novo, ainda sem referência** | Um personagem `livre` do acervo pode fazer o teste e conduzir a história, porque já está desenhado. Mostre a folha dele e guarde o sim. Ele só vira o principal do canal se o usuário o escolher para isso; avise que outros canais também podem usá-lo. Desenhar um principal novo continua esperando a referência. |

**O gato** tem corpo só de lado (sentado, quase de frente) e close só de frente, e `acervo.py vistas` o recusa. Mostre-o com `acervo.py folha <saida.png> --busca gato` e, se o roteiro pedir, um quadro com o close; diga que não há costas nem 3/4 e planeje os planos assim.

## Personagem novo

- **Apoio** (cliente, vizinho, gente de fundo): pode ser criado direto e mostrado no portão 2.
- **Principal do canal:** só com referência do usuário. É a **primeira parte do portão 2**: depois do roteiro aprovado e antes dos quadros, mande a folha dele sozinho (`acervo.py vistas <id> saida.png`; com
  `--de ambientes.py` se ele ainda mora na pasta da história) e guarde a frase na linha «protagonista» das aprovações. Aprovado uma vez, vale para os próximos vídeos, até mudar.
- **De apoio a fixo:** quem agradou pode voltar. Pergunte ao usuário, guarde a frase na ficha do canal e, se virar o principal, mostre as quatro vistas dele como a de qualquer protagonista. Se a figura é `livre`
  no acervo, outro canal também pode usá-la: para ser só deste, faça uma variação com id próprio.
- **Criança:** corpo e close próprios, no acervo. Quando contracena com adulto, confira a altura do olhar e o que cabe no quadro. A voz dela é decidida antes do roteiro ([voz](voz-e-som.md#1-conseguir-as-falas)).
- Cada pessoa precisa ser reconhecida pela **silhueta e por duas cores**, já no plano aberto. Varie idade, corpo, tom de pele, cabelo e roupa.
- Corpo inteiro, close e cores saem da mesma tabela. Compare os dois lado a lado antes de filmar.
- Rosto de pessoa real só com o aceite dela, sempre desenhado, nunca com pedaço de foto.

Como criar no código: `pixelstudio/GENTE.md` («Criar algo novo») e `pixelstudio/ROSTO.md`.

## Estilo novo

O estúdio só desenha pixel art. Se o contexto pedir outro estilo:

1. peça a referência e diga que a base (corpo, rosto, lugares, câmera) terá de ser feita de novo;
2. faça **um** personagem em **um** lugar e mostre; não faça o elenco inteiro antes do sim;
3. não misture: foto com desenho, dois tamanhos de pixel ou letra lisa com pixel deixam a figura estranha. O ambiente segue o mesmo estilo do personagem.

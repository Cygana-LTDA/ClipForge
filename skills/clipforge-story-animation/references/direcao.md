# Direção: câmera, ritmo e legenda

Conteúdo: [Ritmo](#ritmo) · [De um plano ao outro](#de-um-plano-ao-outro) · [Câmera](#câmera) · [Personagens](#personagens) · [Legenda e texto](#legenda-e-texto) · [Som ausente](#sem-som) · [As voltas](#as-voltas) · [Armadilhas](#armadilhas)

## Ritmo

O ritmo é o do estilo aprovado. Ferramentas:

- Plano curto acelera, plano longo dá tempo de olhar; o contraste entre os dois é o que se sente.
- A fala pode passar por cima do corte quando a reação importa mais que quem fala.
- Trecho parado de propósito se escreve no roteiro; o `confere` pode avisar, e o aviso se explica no relatório.
- A primeira imagem e a capa são duas decisões ([história](historia.md#abrir-e-terminar)). Em destino que usa o quadro 0 de capa, olhe esse quadro sozinho e combine com o usuário.

## De um plano ao outro

Sem `entra=`, o programa corta seco. É só o que acontece quando ninguém escolhe: decida cada passagem pelo que ela diz.

| O que a passagem diz | Opções |
|---|---|
| Mesmo momento, outro olhar | Corte seco; corte no meio de um gesto que continua no plano seguinte |
| A fala ou o som puxa a próxima cena | Fala por cima do corte (`falas=['x-f08#1/2']`); som do lugar seguinte entrando antes |
| Passou tempo, mudou o lugar | `fusao`, `escurece`, `iris`, `porta`, `empurra`; um plano sem gente; a luz da mesma sala mudando |
| Ligação entre duas coisas | Forma, cor ou posição igual nos dois planos; objeto que sai de um e entra no outro |
| Pressa, susto, piada | `chicote`, `blocos`, `clarao`, `linha`; vários planos curtos |
| Nada interrompe | Um plano longo com a câmera andando; pessoas entram e saem; tela dividida (`quadros=[...]`) |

Uma história pode usar uma só ou misturar; o que confunde é a mesma passagem com dois sentidos. As passagens com nome estão em `acervo.py listar --busca transicao`; outra sua é `efeitos.TRANSICOES['nome']=f`.
Escreva a escolha na coluna «Saída» do roteiro: o rascunho do vídeo já a lê.

## Câmera

- Dê ao movimento um começo e um fim. Plano parado também é escolha.
- Movimento com ritmo próprio é opção, só quando a cena pede: curva no quadro-chave (quique, passar do ponto, frear), `Caminho` para andar por uma linha com paradas, `Tremor` com semente e outra chegada no texto que cai ([Movimento](../../../pixelstudio/README.md#movimento-opção)). Olhe em movimento antes de aprovar.
- Movimentos com nome, da prova P1 (aprovada pelo usuário em 25/12/2026). São exemplos para copiar e ajustar, não padrão; posições e tempos são os da prova:
  - **chega com quique** (celular que cai): `Sobre(img, [(1.0,(40,122)), (1.9,(40,170),'bounce(2,0.25)')])`
  - **entra freando** (sinal de certo): `Sobre(img, [(4.4,(-20,132)), (5.4,(96,132),'speed(0.1,0.3)')])`
  - **título que passa do ponto** (PRONTO!): `Texto('PRONTO!', 40,142, ini=2.6, fim=4.4, entra='cai', curva='elastic(1,0.2)', dura=.75)`
  - **buquê que balança**: `Sobre(img, Tremor((150,127), quanto=2, hz=1, semente=7, ini=0))`
  - **anda e para**: `Ator(quem, pos=Caminho([(-1.0,4.3), (.05,4.9), (1.0,4.4)], ini=0, fim=5.0, paradas={1:1.0}, mundo=True))`
- O estúdio faz aberto, médio, close, detalhe, por cima do ombro, câmera baixa e câmera alta. Variar ou repetir é linguagem: decida.
- Nos planos médios, suba a linha do horizonte: teto demais esvazia o quadro.
- Gesto pequeno não se lê no plano aberto. Para objeto entregue, dedo apontando ou cartão na mão, há close, mão no close (`Close(..., mao='queixo')`, com meio segundo de `sobe` para o braço se ler), mão grande na frente da câmera e, no corpo inteiro, `mostra=True`, que ergue e aumenta o objeto.

## Personagens

- Dê a cada pessoa em cena algo para fazer, mesmo que seja esperar.
- Cada pessoa entra em cena por algum lugar; não aparece de repente.
- Na emenda entre planos, confira lado, objeto na mão e direção do olhar.
- Bigode, óculos e capuz escondem expressão: ajude com o corpo, com a mão ou com `bigode='caido'`. O corpo e o close aceitam as mesmas expressões.

## Legenda e texto

- Medo, segredo ou ameaça pela luz, se a história pedir: sombra projetada (`sombras=`) e close com `luz_de='baixo'` ou `'dir'`; exemplos em `acervo.py folha <saida.png> --tipo tecnica`.
- Decida onde a legenda cabe **antes** de posicionar o ator. É o que mais obriga a refazer.
- Nunca sobre rosto nem sobre a mão que importa; a altura fica estável entre planos seguidos.
- `legenda='auto'`, no plano ou no vídeo todo, escolhe a linha que não cobre rosto, mão (também a do close), placa, tela, cartaz nem texto, e fica na do plano anterior quando ela serve. É opção: quem prefere uma altura fixa põe o número.
- Texto que cai e passa por um rosto: `entra='cai_livre'` desce só o que couber. Poeira forte sem virar fila de bolas: `Efeito('poeira', ponto, forca=2, cheia=True)`.
- Na vertical, as linhas 0 a 25 e de 265 para baixo (de 320) ficam sem nada essencial: a interface da rede cobre. Na horizontal, as margens e os lugares são outros ([tela deitada](horizontal.md#textos)).
- Texto que conta a história precisa ser lido no tempo em que fica na tela, em letra grande: conte 1 s para umas cinco palavras.

## Sem som

Muita gente assiste sem som: por isso o portão 3 é o vídeo mudo. Se o estilo aprovado depende do som, avise o usuário do que se perde. Som que importa ganha desenho: «TOC TOC», ponto de exclamação, onda no telefone. Não conte com um miado para explicar a virada.

História que nunca terá voz: `Video(..., legenda=dict(muda=True, y='auto'))` tira a palavra acesa, põe o nome em cada fala e dá a cada tela o tempo de ler. É opção.

## As voltas

1. **Todos os planos em pé**, com atores, tempo e legenda, mesmo feios. Olhe a folha do vídeo inteiro.
2. **Crítica:** onde o público deste canal sairia? Que plano não se entende? Refaça esses primeiro.
3. **Acabamento:** pés, mãos, emendas, objetos, legenda. Olhe as ações desenho a desenho (`movimento <planos>`); `confere <planos>` olha só o que mudou.

## Armadilhas

- Pessoa vista de cima: `vista='cima'` serve a toda ação, com a câmera olhando o chão; `rosto=1` ergue a cabeça e mostra expressão e fala. Deitada: ações `deitado` e `deitado_brucos`; no close, `deitado='dir'`. A altura da cama vai em `y=`.
- Abraço em objeto: `abracar_objeto` (algo que se carrega) e `abracar_movel` (algo maior, parado; de lado parece apoio) e `abracar_em_volta` (de lado, com os dedos da outra mão na borda de lá). Entre duas pessoas, `abracar`.
- Braço que desce entre duas ações seguidas: `(1.2, ('levantar_objeto', 'emenda'))` continua de onde a mão estava.
- Pessoa fora da luz da cena: `Ator(luz=...)` ou o efeito `contraluz`. Confira pele e roupa depois.
- Exemplos de cada um em `pixelstudio/GENTE.md` e `ROSTO.md`. Todo desenho novo se olha em movimento antes de aprovar.
- Objeto que aparece ou cai sozinho parece erro: mostre a mão que o põe.
- Se houver cartão no fim, dê tempo de ler: conte 1 s depois do texto completo.

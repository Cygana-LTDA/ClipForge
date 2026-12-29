# E — Compor música (seção 32, 136 itens)

Pesquisa de 28/12/2026. Li o código do repositório no commit `d7c50047`, sem rodar nada dele. A única conta que rodei foi um programa meu, curto, sobre encaixe de andamento (B5). «Trecho», aqui, é um padrão de compassos que se repete; «parte» é um instrumento. Esforços são estimativas, sem teste.

## 1. Resposta em 10 linhas

1. **Construa primeiro um documento de música em JSON versionado** (B1). Ele guarda notas, partes, trechos, acordes, andamento, marcos, curvas e semente.
2. Com ele pronto, **68 dos 136 itens viram só uma função pequena sobre o documento**, sem som, tela ou biblioteca. Outros 18 ficam resolvidos em parte.
3. **Quem toca já existe:** os sintetizadores do pixel art. A ponte entra no lugar da função `agenda()`, que hoje entrega a lista de notas em segundos.
4. **Escreva em casa** escala, acorde, condução de vozes, ritmo euclidiano, balanço e humanização. São contas de 10 a 80 linhas, e as bibliotecas trazem formato próprio junto. Use de fora só a troca de arquivos: `mido` (MIDI) e, para ler MusicXML, `music21`.
5. **Segundo passo: semente por nota e som em cache por pedaço** (B6). Hoje mudar uma nota altera o sorteio das notas seguintes, então não dá para refazer só um pedaço.
6. **Tela: comece pela escuta com desenho das notas**, em que a pessoa aponta («compasso 7, flauta») e o agente corrige. A grade de arrastar fica para se fizer falta. Quem decide é o usuário.
7. **Do som para as notas:** assobio com pYIN, que já está instalado e não usa modelo. Piano ou violão, com Basic Pitch (0,23 MB, Apache). ADTOF, SOME e GAME têm pesos não comerciais.
8. **Imagem:** um andamento único só acerta bem 2 ou 3 marcos. A partir de 4, é preciso andamento por trechos.
9. **Surpresa:** já há voz cantada sintética com português e uso comercial permitido (CHiAKi, com crédito). Falta ouvir.
10. **Não vale:** escrever em partitura, sincronizar com outros programas ao vivo, formato de cartucho, edição a dois pela internet, solver para acordes simples, sintetizador novo no navegador só para a prévia.

## 2. Blocos de construção

### B1. O documento de música

**O que é.** Um arquivo que descreve a música inteira. Pixel art, anúncio, Edição e tela leem o mesmo arquivo.

**O que os formatos de fora ensinam**

| Formato | Copiar como ideia | Por que não é o nosso formato | Licença |
|---|---|---|---|
| MIDI | Tempo em frações inteiras da semínima; mapa de andamento separado das notas | Não guarda trecho, acorde, chance nem rampa (só degraus) | livre para usar; é só arquivo |
| MusicXML 4.0 | Compasso, tom, sílaba na nota, cifra | Feito para o papel, verboso; versão de 2021 | acordo aberto da W3C |
| MNX | O mesmo grupo, agora em JSON e centrado no sentido musical | Ainda «rascunho, sem padrão estável» | sem licença declarada no GitHub |
| DAWproject 1.0 | Batidas e segundos juntos; trecho dentro de trecho; curva por nota; pontos de esticar o áudio | XML para troca; os autores dizem que não é para ser formato nativo | MIT |
| ABC | Melodia legível em uma linha | Fraco em automação e bateria | formato aberto |
| Mini-notação (Tidal, Strudel) | `[ ]` divide, `< >` reveza, `(3,8)` espalha, `?` sorteia | A ideia serve; o **código** é GPL-3 (Tidal) e AGPL-3 (Strudel) | não copiar código |
| music21 | Cifra, grau, TinyNotation | É um conjunto de objetos em Python, não um arquivo | BSD-3 |
| NoteSequence (Magenta) | Lista plana de notas, com seções e grupos de seções | Repositório arquivado; sem trecho reusável | Apache-2.0 |

**Desenho proposto** (nome provisório `clipforge.music-score` v1):

```json
{ "schema": "clipforge.music-score", "version": 1, "id": "vila", "semente": 7, "ppq": 960,
  "andamento": [{"em": 0, "bpm": 96}, {"em": 30720, "bpm": 96, "ate": 34560, "vai_a": 72}],
  "compassos": [{"em": 0, "tempos": 4, "figura": 4}],
  "tons": [{"em": 0, "tonica": "D", "escala": "maior"}],
  "acordes": [{"em": 0, "cifra": "D"}, {"em": 3840, "cifra": "Bm7"}],
  "marcos": [{"id": "titulo", "ancora": {"plano": 7, "em": 0.4}, "peso": 3}],
  "partes": [{"id": "flauta", "instrumento": "flauta", "nivel_db": -6, "lugar": [0.2, 2.0]}],
  "trechos": [{"id": "tema", "tam": 7680, "notas": {"flauta": [
      {"id": "n1", "em": 0, "dur": 960, "alt": 69, "forca": 0.6, "jeito": "ligada", "silaba": "Vi-"},
      {"id": "n2", "em": 960, "dur": 480, "alt": 71, "chance": 0.7, "volta": "4/4"}]}}],
  "arranjos": {"principal": [{"nome": "Tema", "trecho": "tema", "voltas": 2, "energia": 0.5}]},
  "audios": [], "deriva_de": null }
```

Regras que fazem diferença:
- **Tempo em inteiros** (960 por semínima). Divide certo em tercina e quintina, sem erro de arredondamento.
- **Toda nota tem `id`.** Dele saem o sorteio próprio, a chave do cache e o endereço para a pessoa apontar.
- **O escrito é diferente do tocado.** `expandir(documento, tempos do vídeo)` resolve voltas, chance, balanço e marcos, e devolve notas em segundos. O motor só vê o resultado.
- **Gerador deixa recibo.** Guarda o nome, os parâmetros, a semente e também as notas que saíram. Mudar o gerador depois não muda a música aprovada.
- **Entrada estranha é recusada**, nunca consertada em silêncio, como nos outros contratos.

**Formas de fazer**

| Forma | Prós | Contras |
|---|---|---|
| **a) JSON próprio (recomendada)** | Cabe tudo o que usamos; a API e a tela leem; dá para comparar versões | Mais um contrato para manter |
| b) Partitura em Python, como hoje | Pronta, curta, expressiva | Só roda no pixel art; é código, não dado; a tela não edita |
| c) MIDI ou MusicXML como base | Abre em qualquer programa | Perde trecho, chance, marco, semente e curva |

O agente pode continuar escrevendo linhas curtas (`mel`, `bat`). Elas viram JSON na entrada.

**O que já existe.** `som/notas.py` (texto → notas, blocos, marcos), `compor.agenda()`, `compor.escolhe()` e os climas do `musicgen.py`. As músicas aprovadas ficam em Python, onde estão.

**Quantos itens viram função.** Contei item por item, na coluna de observação da tabela: **N = 68** (só função sobre o documento), **N+ = 18** (a função resolve uma parte), **sem marca = 50** (motor, tela, gravação, modelo ou formato). A contagem é minha e depende dessa definição. «Função» não quer dizer «soa bem»: os geradores do B4 precisam de ouvido.

**Riscos.** Formato grande demais cedo: comece com notas, partes, trechos, arranjo, andamento, acordes e marcos. Some o resto quando um caso pedir.

**Como provar.** (1) Uma música aprovada, convertida para o documento, gera a mesma lista de notas do `agenda()` de hoje. (2) `expandir` duas vezes dá o mesmo resultado. (3) Sair para MIDI e voltar preserva altura, início e duração.

#### Fluxo

##### Fluxo 1 — Escrever uma música nova
- Caso de uso: ainda não existe nenhuma nota desta música.
- Itens: E002, E025, E031, E057, E066, E084, E134
- P1. A pessoa já tem uma melodia ou batida em mente? → sim: P2 / não: P3
- P2. Ela consegue cantar, assobiar ou batucar? → sim: OPÇÃO A / não: OPÇÃO B
- P3. Existe uma música aprovada parecida? → sim: OPÇÃO C / não: OPÇÃO D
- OPÇÃO A: gravar e virar notas | fluxo 17 | ISC (librosa) | M | sim | sai com erros a corrigir
- OPÇÃO B: descrever ao agente, que escreve em texto | mini-linguagem | próprio | P | sim | a pessoa só confere de ouvido
- OPÇÃO C: partir do documento dela e variar | cópia + semente | próprio | P | sim | fica com ar de família
- OPÇÃO D (recomendada): ficha do agente e 3 rascunhos | documento + geradores | próprio | M | sim | exige escolher de ouvido

### B2. Mexer nas notas

**O que é.** Funções que recebem o documento e uma seleção, e devolvem outro documento. Transpor, cortar, dar força, balançar, sortear.

**Formas de fazer**
- **a) Biblioteca própria de funções puras (recomendada).** Python, sem dependência. Cada função tem nome, parâmetros e teste. O agente as chama por comando; a tela, depois, pela API.
- b) `isobar` (MIT, 08/2025) tem muitas dessas peças prontas, inclusive euclidiano e Markov. Gira em torno de um relógio tocando ao vivo, e não de um documento.
- c) `musicpy` (LGPL-2.1) e `mingus` (GPL-3, última versão em 2020): não compensam a licença nem a conversão.

**Quatro peças de base servem a quase todas:** selecionar por regra, mudar um campo, trocar notas de lugar e sortear por nota.

**O que já existe.** `balanca()` (balanço), `rasga` (dedilhado), acento de quatro em quatro, erro humano fixo.

**Riscos.** A mesma função feita duas vezes, em Python e em TypeScript. Deixe a conta só em Python: a tela pede e recebe o documento novo.

**Como provar.** Propriedades simples: inverter duas vezes volta ao começo; transpor +3 e −3 idem; cortar e juntar idem; mesma semente, mesmo resultado; tirar uma nota não muda o sorteio das outras.

#### Fluxo

##### Fluxo 2 — Mudar notas que já existem
- Caso de uso: a música está quase boa e algumas notas incomodam.
- Itens: E005, E006, E007, E009, E010, E011, E012, E013, E014, E015, E016, E017, E018, E033, E081, E103
- P1. A música existe em notas, e não só em áudio? → sim: P2 / não: P4
- P2. É uma nota ou outra, em lugar conhecido? → sim: OPÇÃO A / não: P3
- P3. Dá para dizer a regra («só os pratos fracos»)? → sim: OPÇÃO B / não: OPÇÃO C
- P4. A gravação tem um instrumento só? → sim: OPÇÃO D / não: OPÇÃO E
- OPÇÃO A: mudar pelo endereço (compasso, tempo, parte) | função + id | próprio | P | sim | nada
- OPÇÃO B (recomendada): regra que acha e muda | `onde` + `muda` | próprio | P | sim | nada
- OPÇÃO C: três variações para escolher | semente | próprio | P | sim | pede três escutas
- OPÇÃO D: virar notas e depois mudar | fluxo 17 | Apache ou ISC | M | sim | o som original se perde
- OPÇÃO E: mexer no áudio (volume, corte, tom) | frentes B e C | FFmpeg GPL, à parte | M | sim | não muda uma nota só

##### Fluxo 3 — Dar balanço e jeito de gente
- Caso de uso: as notas estão certas, mas o ritmo soa duro ou torto.
- Itens: E020, E022, E023, E024
- P1. As notas vieram de alguém tocando? → sim: P2 / não: P3
- P2. O problema é estar fora do tempo? → sim: OPÇÃO A / não: OPÇÃO B
- P3. Há uma levada de referência em notas? → sim: OPÇÃO C / não: OPÇÃO D
- OPÇÃO A: puxar para a grade só em parte | quantização de 0 a 100% | próprio | P | sim | em 100% fica robótico
- OPÇÃO B: ajustar só acento e força | pesos por casa | próprio | P | sim | nada
- OPÇÃO C: copiar tempo e força da referência | molde de jeito, com dose | próprio | M | sim | precisa de batida parecida
- OPÇÃO D (recomendada): balanço + erro humano por parte | `balanca` + semente | próprio | P | sim | é regra, não pessoa

##### Fluxo 4 — Fazer a volta não se repetir igual
- Caso de uso: uma volta curta toca por muito tempo e cansa.
- Itens: E028, E029, E030, E032, E034, E036, E037, E072, E099
- P1. O momento da mudança precisa ser sempre o mesmo? → sim: OPÇÃO A / não: P2
- P2. Mudam as notas, e não só força ou brilho? → sim: P3 / não: OPÇÃO B
- P3. Há vários trechos aprovados que combinam? → sim: OPÇÃO C / não: OPÇÃO D
- OPÇÃO A: regra de volta («só na 4ª») | campos `volta` e `a_cada` | próprio | P | sim | a surpresa acaba
- OPÇÃO B: curva lenta de tamanho próprio | onda ou acaso suave | próprio | P | sim | mudança discreta
- OPÇÃO C (recomendada): grafo de trechos com sorteio | Markov + semente | próprio | P | sim | exige trechos aprovados
- OPÇÃO D: chance por nota e voltas desiguais | `chance`, `grupo`, `tam` | próprio | P | sim | pode sortear uma volta fraca

### B3. Escala, acorde e vozes

**O que é.** Uma tabela de escalas e uma de acordes, mais três contas: encaixar nota, ler cifra ou grau, e conduzir vozes.

**Formas de fazer**
- **a) Escrever (recomendada).** Escala é um conjunto de até 12 números. Cifra é cerca de 30 tipos numa tabela. Condução de vozes é testar inversões e ficar com o menor movimento somado.
- b) `music21` (BSD-3, v10.5.3 de 22/12/2026, Python 3.11+). Completo em análise: graus, choques entre vozes, tom. Pesa 20 MB e traz o seu mundo de objetos. Serve como **conferente nos testes** e leitor de MusicXML.
- c) `Tonal.js` (MIT, 6.20.1 de 23/12/2026). Bom e pequeno, só se a tela precisar escrever cifra sem pedir ao servidor.
- d) Solver de restrições. O artigo Diatony (IJCAI 2024) gera progressões a 4 vozes com regras rígidas, usando Gecode. O OR-Tools (Apache-2.0) faria papel parecido, com 24 MB. Só compensa para coral com muitas regras ao mesmo tempo. Para repetir o resultado, fixe a semente e o modo intercalado, que a documentação descreve como determinístico; limite por tempo de relógio quebra isso.

**O que já existe.** `Harmony` no `musicgen.py`: escala, grau, sétima, cadência e acorde fechado que anda pouco. `tom()` no pixel art descobre o tom pelas notas.

**Riscos.** Remapear uma melodia pronta para outro acorde é regra cega: pode trocar justamente a nota que marcava o tema. Trave as notas do motivo e ouça.

**Como provar.** Comparar 200 cifras e graus com o `music21`, só no teste. Movimento médio das vozes menor que o do acorde sempre em posição fundamental.

#### Fluxo

##### Fluxo 5 — Escolher ou trocar os acordes
- Caso de uso: a música precisa de base, ou a base de agora não combina.
- Itens: E038, E039, E040, E042, E043, E044, E045, E046, E047, E048, E049, E051
- P1. Já existe uma melodia que deve ficar? → sim: P2 / não: P3
- P2. Os acordes novos já estão escolhidos? → sim: OPÇÃO A / não: OPÇÃO B
- P3. A pessoa sabe dizer os acordes? → sim: OPÇÃO C / não: P4
- P4. É coral com regras clássicas a 4 vozes? → sim: OPÇÃO D / não: OPÇÃO E
- OPÇÃO A: trocar a linha de acordes e ajustar as partes | remapeamento | próprio | M | sim | nota travada pode chocar
- OPÇÃO B: achar acordes que cabem na melodia | Viterbi | próprio | M | sim | escolhas comuns
- OPÇÃO C: escrever por cifra ou grau | tabela de acordes | próprio | P | sim | nada
- OPÇÃO D: resolver com restrições | OR-Tools | Apache-2.0 | M | sim | correto, mas não emociona
- OPÇÃO E (recomendada): 5 sequências por clima para ouvir | tabela + semente | próprio | P | sim | limitada ao repertório

### B4. Ideias por regra, com semente

**O que é.** Programas que propõem ritmo, melodia, acompanhamento, variação e continuação.

**Qualidade honesta**

| Gerador | O que esperar |
|---|---|
| Bateria por casas, euclidiano, arpejo, baixo que segue acordes | Bom para fundo, se a tabela do estilo for boa |
| Variação de tema aprovado | Bom quando as notas que marcam o tema ficam travadas |
| Sequência de acordes por função | Correta e comum; raramente surpreende |
| Melodia do zero por regra ou Markov | Correta na frase, fraca na música inteira. Precisa gerar muitas e escolher poucas |
| «Banda» por estilo | Depende de escrever e aprovar cada estilo |

O estudo de Yin e colegas (2023, 50 ouvintes) comparou geradores em 30 segundos de música clássica. O melhor modelo de rede neural empatou com um método de Markov, e **os dois ficaram bem atrás de músicas de gente**. Trabalhos de Markov apontam a falta de forma longa como limite. Por isso a forma (repetir, variar, fechar) deve vir do arranjo escrito, não do sorteio.

**Formas de fazer**
- **a) O agente escreve, o programa confere e varia (recomendada).** O agente propõe tema e forma. As contas checam escala, extensão, choque e repetição, e geram as variações.
- b) Só regra com semente. Barato, repetível, mais comum. Bom para ritmo e acompanhamento.
- c) Modelo de IA. Fica com a frente H, sobretudo quando a música só existe em áudio.

**O que já existe.** Três climas do anúncio, com arranjo parecido; variação por semente, tom e duração.

**Riscos.** Dez ideias iguais. Meça a distância entre elas (contorno e ritmo) e jogue fora as gêmeas. Outro risco é um gosto fixo da casa: estilo é opção do usuário, nunca padrão.

**Como provar.** Escuta cega: 5 pedidos, 3 propostas de cada caminho. Conta quantas o usuário guarda.

#### Fluxo

##### Fluxo 6 — Criar uma ideia, uma parte ou uma variação
- Caso de uso: falta material novo: tema, batida, acompanhamento ou versão.
- Itens: E026, E027, E035, E052, E053, E054, E055, E056, E058, E059, E060, E061, E063, E064, E065, E069
- P1. A música de partida só existe em áudio? → sim: P2 / não: P3
- P2. O usuário aceita um modelo de IA para isso? → sim: OPÇÃO A / não: OPÇÃO B
- P3. Já existe um tema aprovado? → sim: P4 / não: OPÇÃO C
- P4. O tema continua igual e só faltam outras partes? → sim: OPÇÃO D / não: OPÇÃO E
- OPÇÃO A: refazer, estender ou somar parte com IA | frente H (ACE-Step) | ver frente H | G | testar | resultado menos previsível
- OPÇÃO B: medir batida e acordes e compor por cima | fluxos 17 e 18 | próprio | G | sim | acerto varia com a gravação
- OPÇÃO C: agente propõe temas, conta filtra | documento + regras | próprio | M | sim | depende de escuta
- OPÇÃO D (recomendada): regras por estilo que seguem os acordes | geradores | próprio | M por estilo | sim | soa a programa, não a banda
- OPÇÃO E (recomendada): variar com notas travadas | mutação + semente | próprio | P | sim | muda pouco de propósito

### B5. Montagem, andamento e imagem

**O que é.** Trechos com nome, arranjos de vários tamanhos, mapa de andamento e pontos da cena que a música deve acertar.

**O algoritmo do encaixe**
1. Cada marco tem um segundo e um peso.
2. **Andamento único:** varrer velocidade (de 0,05 em 0,05 BPM) e fase; somar o erro de cada marco até a batida, vezes o peso; mostrar as melhores com o erro de cada marco. É a ideia do Dorico, que mostra o erro médio em quadros, separando marcos importantes dos outros.
3. **Mapa por trechos:** entre dois marcos vizinhos, escolher um número inteiro de batidas; o andamento local sai da divisão. Programação dinâmica minimiza três coisas: distância do andamento desejado, salto entre trechos e marco importante fora do tempo forte. Um marco leve pode ser abandonado, pagando o seu peso.
4. **O que sobrar** vira um acento solto no segundo exato, sem mexer no andamento.

**Quanto isso acerta** (minha simulação: marcos ao acaso em 30 s, 90 a 130 BPM; 40 sorteios por linha na segunda coluna; na terceira, até 400, mas só 24 serviram com 12 marcos; um quadro a 30 fps dura 33 ms):

| Marcos | Andamento único: erro do pior marco (mediana) | Por trechos: maior desvio de andamento (mediana) |
|---:|---:|---:|
| 2 | 2 ms | — |
| 3 | 18 ms | — |
| 4 | 68 ms | — |
| 5 | 99 ms | 4,7% |
| 8 | 162 ms | 10,1% |
| 12 | 198 ms | 16,5% |

Ou seja: até 3 marcos, andamento único. Entre 4 e 8, trechos. Acima disso, dê peso e deixe alguns de fora. Cortes reais costumam ser mais regulares que o acaso, então o resultado real tende a ser melhor.

**Formas de fazer**
- **a) Documento com mapa e marcos (recomendada).** Vale para música nossa.
- b) Música só em áudio: tirar ou repetir compassos inteiros, e esticar pouco o que sobrar (frente B).
- c) Mover o corte do vídeo para a batida. Na Edição, às vezes é o mais simples.

**O que já existe.** `escolhe()` põe blocos entre dois marcos e ajusta a velocidade; `bpm_for_cuts()` acha um andamento único, mas só aceita se **todos** os cortes caírem a 1 ms; `quadro()` prende ao desenho em que a ação aparece. Falta peso, rampa e desistência de marco.

**Riscos.** Mudança de andamento audível demais: limite por música e aviso. Troca de fala: use âncora de fala, não segundo fixo.

**Como provar.** Os tempos reais dos vídeos aprovados como teste; `estica()` já inventa durações de fala para esse fim.

#### Fluxo

##### Fluxo 7 — Fazer a música cair com a imagem
- Caso de uso: há momentos da cena que pedem batida ou acorde.
- Itens: E076, E085, E086, E087, E091, E092, E093, E094, E095
- P1. A música é nossa, em notas? → sim: P2 / não: P4
- P2. São no máximo 3 momentos que não podem errar? → sim: OPÇÃO A / não: P3
- P3. O andamento pode mudar um pouco no caminho? → sim: OPÇÃO B / não: OPÇÃO C
- P4. O corte do vídeo ainda pode mudar? → sim: OPÇÃO D / não: OPÇÃO E
- OPÇÃO A: um andamento só, achado por busca | varredura com pesos | próprio | P | sim | erro cresce com mais marcos
- OPÇÃO B (recomendada): andamento por trechos | programação dinâmica | próprio | M | sim | desvio de até 5 a 10%
- OPÇÃO C: andamento fixo e acento no segundo exato | nota de destaque | próprio | P | sim | acento fora da batida
- OPÇÃO D: levar o corte até a batida | Edição + batidas (frente D) | próprio | P | sim | muda a montagem
- OPÇÃO E: escolher o início e esticar pouco o áudio | FFmpeg `rubberband` | GPL, à parte | M | sim | acerta só 1 ou 2 pontos

##### Fluxo 8 — Outra duração ou outra versão
- Caso de uso: a música aprovada precisa de 15, 30 e 60 segundos.
- Itens: E068, E074, E075, E077, E078, E097
- P1. A música é nossa, em notas? → sim: P2 / não: OPÇÃO D
- P2. A diferença é menor que um bloco? → sim: OPÇÃO A / não: P3
- P3. A pessoa quer dizer quais blocos ficam? → sim: OPÇÃO B / não: OPÇÃO C
- OPÇÃO A: ajustar um pouco o andamento | mapa de andamento | próprio | P | sim | muda a pressa
- OPÇÃO B: arranjo com nome, escolhido por ela | `arranjos` | próprio | P | sim | nada
- OPÇÃO C (recomendada): tirar e repetir blocos por prioridade | peso por bloco | próprio | P | sim | conferir a emenda
- OPÇÃO D: emendar compassos parecidos do áudio | frentes B e D | FFmpeg GPL, à parte | M | sim | emenda pode aparecer

##### Fluxo 9 — O corte do vídeo mudou
- Caso de uso: a montagem foi alterada depois de a música estar pronta.
- Itens: E096
- P1. A música é nossa, em notas? → sim: P2 / não: P3
- P2. Os marcos estão presos a planos ou falas? → sim: OPÇÃO A / não: OPÇÃO B
- P3. O pedaço tirado tem compassos inteiros? → sim: OPÇÃO C / não: OPÇÃO D
- OPÇÃO A (recomendada): recalcular com os tempos novos | `expandir` de novo | próprio | P | sim | nada
- OPÇÃO B: comparar cortes e mover os marcos | lista velha e nova | próprio | M | sim | plano novo pede decisão
- OPÇÃO C: tirar os mesmos compassos do áudio | frente B | FFmpeg GPL, à parte | P | sim | conferir a emenda
- OPÇÃO D: emendar no compasso e esticar a sobra | `rubberband` | GPL, à parte | M | sim | leve perda de som

##### Fluxo 10 — Reusar um trecho
- Caso de uso: um motivo ou batida deve voltar aqui ou em outra música.
- Itens: E067, E079, E080, E082, E119
- P1. O trecho volta dentro da mesma música? → sim: P2 / não: P3
- P2. Corrigir um deve corrigir todos? → sim: OPÇÃO A / não: OPÇÃO B
- P3. Ele ainda vai mudar de tom ou instrumento? → sim: OPÇÃO C / não: OPÇÃO D
- OPÇÃO A (recomendada): apontar para o mesmo trecho | id do trecho | próprio | P | sim | nada
- OPÇÃO B: cópia solta | novo id | próprio | P | sim | correção não se espalha
- OPÇÃO C (recomendada): guardar as notas na biblioteca | `library/` | próprio | M | sim | só de música aprovada
- OPÇÃO D: guardar o som pronto e tocar como áudio | WAV + hash | próprio | P | sim | não muda mais por nota

### B6. Tocar o documento

**O que é.** A ponte entre notas e som: um registro único de instrumentos, som guardado por pedaço e curvas dentro da nota.

**O que impede hoje de refazer só um pedaço** (lido no código):
1. `agenda()` sorteia o erro humano em fila, com um gerador para todos os instrumentos. Uma nota a mais muda todas as seguintes. **Correção:** semente = música + `id` da nota + volta.
2. `toca()` usa um sorteio em fila por instrumento. Mesma correção.
3. O nível de cada faixa é medido na faixa inteira, e o volume final e o limitador, na música inteira. Mudar uma nota mexe um pouco em tudo. **Correção:** depois da aprovação, congelar esses ganhos no documento.
4. Arco e sopro ligam notas vizinhas. Ali o pedaço é a frase, não a nota.

Isso muda o som das partituras atuais, então vale **só para documentos novos**.

**Formas de fazer**

| Forma | Prós | Contras |
|---|---|---|
| **a) Render por pedaço no Python, com cache (recomendada)** | Prévia e final são o mesmo som; usa os instrumentos aprovados | Não é instantâneo |
| b) Rascunho no navegador com Tone.js (MIT) | Resposta imediata | Outro timbre: a pessoa aprova uma coisa e recebe outra |
| c) SpessaSynth (Apache-2.0) | Bom tocador de MIDI, ao vivo e em arquivo | Precisa de banco de sons, que a regra da casa evita |
| d) Motor próprio em WebAssembly, no navegador e no servidor | Imediato e igual nos dois lados | Reescrever os sintetizadores. É assunto da frente B |

**Prévia igual ao final.** Na (a) é igual por construção. Na (b), mesmo portando a conta, não há garantia: a norma do JavaScript deixa `sin` e parentes como «aproximação da implementação». Na (d), a lista oficial de pontos não determinísticos do WebAssembly se resume a casos conhecidos, como o NaN e as instruções SIMD «relaxadas», que dá para evitar.

**Um motor para todos os instrumentos.** Os dois motores já chamam os mesmos sintetizadores de `instrumentos.py`. Falta um registro: nome → função, se trabalha por nota ou por frase, se passa pela sala. Resolve a E083.

**Curvas.** Arco, sopro e chip calculam altura e força ao longo do tempo, então aceitam curva por nota. Corda dedilhada e percussão, não: ali se muda o som pronto da nota.

**Riscos.** O tempo citado de 10 a 14 s para um tema de 20 s é de 26/12, um dia depois de uma mudança que deixou a composição três vezes mais rápida. Não sei se a medida já incluía essa mudança.

**Como provar.** Mesma música inteira e por pedaços: diferença abaixo de −90 dBFS. Trocar uma nota: só os pedaços dela mudam.

#### Fluxo

##### Fluxo 11 — Ouvir logo o que mudou
- Caso de uso: a pessoa mudou uma nota e quer ouvir sem esperar.
- Itens: E062, E083, E105
- P1. Esperar cerca de 2 segundos serve? → sim: P2 / não: P3
- P2. A música usa o documento novo? → sim: OPÇÃO A / não: OPÇÃO B
- P3. Um timbre provisório atrapalha a escolha? → sim: OPÇÃO C / não: OPÇÃO D
- OPÇÃO A (recomendada): render por pedaço com cache | Python + numpy | próprio | M | testar | não é instantâneo
- OPÇÃO B: refazer só o trecho e ouvir isolado | motor de hoje | próprio | P | sim | sorteio e nível mudam no fim
- OPÇÃO C: motor próprio no navegador | WebAssembly (frente B) | próprio | G | testar | reescrever instrumentos
- OPÇÃO D: rascunho no navegador | Tone.js | MIT | M | sim | não é o som final

##### Fluxo 12 — Mudar o som dentro da nota
- Caso de uso: a nota deve deslizar, tremer, crescer ou trocar de jeito.
- Itens: E019, E050, E100, E101, E102, E104
- P1. A mudança acontece dentro da nota? → sim: P2 / não: P3
- P2. É arco, sopro ou chip? → sim: OPÇÃO A / não: OPÇÃO B
- P3. O instrumento já sabe tocar desse jeito? → sim: OPÇÃO C / não: P4
- P4. O usuário aceita usar gravações de instrumento? → sim: OPÇÃO D / não: OPÇÃO E
- OPÇÃO A (recomendada): curva por nota | altura, força e brilho | próprio | M | sim | nada
- OPÇÃO B: curva sobre o som pronto da nota | reamostrar e ganho | próprio | P | sim | brilho muda junto com a altura
- OPÇÃO C (recomendada): escolher pelo campo `jeito` ou afinação | tabela | próprio | P | sim | nada
- OPÇÃO D: gravações de cada jeito | frente F | depende da gravação | G | sim | peso em disco e licença
- OPÇÃO E: criar o jeito no sintetizador | frente F | próprio | M | sim | pede aprovação de ouvido

### B7. Tela e escuta

**A questão.** Um usuário só, que não é músico e trabalha com agentes, precisa de grade de notas?

| Caminho | Serve bem a | Custo | Limite |
|---|---|---|---|
| a) Sem tela: agente escreve, pessoa ouve o arquivo | Pedidos grandes: «mais triste», «sem bateria» | zero | Difícil apontar «aquela nota» |
| **b) Escuta com desenho (recomendada para começar)** | Apontar, comparar A e B, ligar e desligar partes | M, 2 a 4 dias | Não arrasta nota |
| c) Grade completa de edição | Quem quer mexer com a mão | M a G, 1 a 3 semanas com desfazer, seleção e teclado | Pouco uso, se o agente resolve |

Na (b), a pessoa clica num ponto e a tela copia o endereço: música, compasso, tempo, parte e `id` da nota. O agente recebe isso. Se ela começar a pedir muitas mudanças de uma nota só, é sinal de que a (c) vale.

**Bibliotecas prontas para grade**

| Biblioteca | Licença | Estado | Serve? |
|---|---|---|---|
| Signal | MIT | ativo em 12/2026 | Editor MIDI completo em React, em 15 pacotes internos. Bom para aprender; pesado para embutir |
| webaudio-pianoroll | Apache-2.0 | última mudança em 04/2024 | Um arquivo só. Sem trechos, chance nem segunda parte |
| react-piano-roll | MIT | 2019 | Parada |
| openDAW, GridSound | AGPL-3 | ativos | Só referência: dentro do nosso código, a licença alcança o conjunto |
| wavesurfer.js | BSD-3 | 8.1.7, 12/2026 | Forma de onda, não notas |

Fazer a própria em SVG sai melhor: o documento é nosso, e a parte difícil (arrastar, selecionar, desfazer) não vem pronta com os nossos campos.

**Disparar blocos sem motor ao vivo.** O navegador agenda um som pronto com precisão de amostra (`start(quando)`). Basta renderizar cada trecho antes e agendar a troca no próximo compasso. Atende botões de acorde, grade de trechos e cenas, **com o som final**.

**Riscos.** Cauda da sala: cada bloco precisa sair com a sua, somada à seguinte. Memória: 20 blocos de 10 s, estéreo, em 32 bits, somam uns 77 MB.

**Como provar.** Usar a tela (b) numa música real e contar quantos pedidos o agente acertou de primeira, com e sem o endereço da nota.

#### Fluxo

##### Fluxo 13 — Preciso de uma tela para as notas?
- Caso de uso: a pessoa quer ver a música, ou mexer nela sem escrever código.
- Itens: E001, E003, E008, E135
- P1. A imagem das notas vai aparecer num vídeo? → sim: OPÇÃO A / não: P2
- P2. Basta dizer o que mudar, em palavras? → sim: OPÇÃO B / não: P3
- P3. O difícil é só apontar o lugar? → sim: OPÇÃO C / não: OPÇÃO D
- OPÇÃO A: notas como peça de animação | motor de animação | próprio | P | sim | não edita
- OPÇÃO B: sem tela, pedido ao agente | documento | próprio | P | sim | difícil citar uma nota
- OPÇÃO C (recomendada): escuta com desenho e endereço | React + SVG | próprio | M | sim | não arrasta nota
- OPÇÃO D: grade completa | React + SVG | próprio | G | sim | manutenção de um editor

##### Fluxo 14 — Experimentar combinações na hora
- Caso de uso: descobrir que acordes ou camadas funcionam juntos.
- Itens: E041, E070, E071, E073
- P1. É preciso reagir na hora ao clique? → sim: P2 / não: OPÇÃO A
- P2. Os blocos já estão escritos? → sim: P3 / não: OPÇÃO B
- P3. A troca pode esperar o próximo compasso? → sim: OPÇÃO C / não: OPÇÃO D
- OPÇÃO A: ouvir um arquivo com todas as combinações | render em lote | próprio | P | sim | não é interativo
- OPÇÃO B: botões de acorde prontos em cache | Web Audio | próprio | M | sim | só os acordes preparados
- OPÇÃO C (recomendada): grade de blocos prontos, com cliques gravados | Web Audio | próprio | M | sim | não muda notas
- OPÇÃO D: trocar na hora com passagem curta | Web Audio | próprio | P | sim | pode quebrar o ritmo

### B8. Tocar e gravar

**O que é.** Notas de um teclado e som de microfone, no tempo da música.

**Notas.** O Web MIDI funciona no Chrome e pede permissão desde a versão 124. Exige endereço seguro, e `localhost` conta como seguro. O evento traz a hora em que chegou, então **a gravação fica certa mesmo com atraso no som**. O atraso só atrapalha quem ouve enquanto toca.

**Som.** Para tocar junto e gravar, o ideal é um programa só cuidar da saída e da entrada:
- **a) `sounddevice` (PortAudio, MIT, 0.5.6 de 08/2026), recomendada.** `playrec` toca a guia e grava ao mesmo tempo. Depois se desconta um atraso medido uma vez por aparelho.
- b) Navegador (`getUserMedia`). Mais fácil de pôr na tela. Uma palestra do Soundtrap na W3C (2021) falava em cerca de 30 ms de ida e volta no melhor caso, e que falta informação confiável para alinhar.
- c) FFmpeg grava microfone, mas não toca a guia no mesmo relógio.

**Não vale a pena:** ouvir o próprio microfone com efeito enquanto grava, porque o atraso incomoda. Fone e voz direta resolvem. Microfone sempre ligado para «capturar o que passou» também não, por privacidade.

**Riscos.** Som da guia vazando no microfone: fone obrigatório. Gravação é original, então cada tentativa é um arquivo que nunca muda.

**Como provar.** Ligar a saída na entrada, tocar 20 cliques e medir o atraso e a variação. Alvo: variação abaixo de 2 ms.

#### Fluxo

##### Fluxo 15 — Tocar para escrever notas
- Caso de uso: alguém quer pôr notas tocando, e não escrevendo.
- Itens: E004, E088, E089, E110
- P1. Só falta saber a velocidade? → sim: OPÇÃO A / não: P2
- P2. Há um teclado musical ligado ao computador? → sim: P3 / não: P4
- P3. A pessoa toca no ritmo? → sim: OPÇÃO B / não: OPÇÃO C
- P4. Ela toca um instrumento comum ou canta? → sim: OPÇÃO D / não: OPÇÃO C
- OPÇÃO A: bater o dedo num botão | mediana dos toques | próprio | P | sim | nada
- OPÇÃO B (recomendada): gravar com clique e contagem | Web MIDI | próprio | M | testar | atraso para quem ouve
- OPÇÃO C: uma nota por vez, música parada | teclado do computador | próprio | P | sim | exige a grade
- OPÇÃO D: gravar o som e virar notas | fluxo 17 | ISC ou Apache | M | sim | erros a corrigir

##### Fluxo 16 — Gravar voz, palma ou instrumento
- Caso de uso: gravar algo real junto da música.
- Itens: E106, E107, E108, E109, E112
- P1. Precisa tocar junto com a música? → sim: P2 / não: OPÇÃO A
- P2. Já existe uma gravação, com um erro num ponto? → sim: P3 / não: OPÇÃO B
- P3. Outra tentativa já acertou esse ponto? → sim: OPÇÃO C / não: OPÇÃO D
- OPÇÃO A: gravar no celular e importar | arquivo | — | P | sim | alinhar depois
- OPÇÃO B (recomendada): tocar a guia e gravar junto, por camadas | `sounddevice` | MIT | M | testar | calibrar o atraso
- OPÇÃO C (recomendada): montar com o melhor de cada tentativa | lista + emenda | próprio | M | sim | escolha é de ouvido
- OPÇÃO D: regravar só o trecho | `sounddevice` + emenda | MIT | P | testar | timbre pode mudar

### B9. Do som para as notas

**Ferramentas, com as duas licenças**

| Ferramenta | Para quê | Código | Pesos | Tamanho | Roda aqui |
|---|---|---|---|---|---|
| **pYIN** (librosa 0.11, já na narração) | Uma voz só | ISC | não tem | — | sim, CPU |
| **Basic Pitch** 0.4.0 | Um instrumento, várias notas | Apache-2.0 | no mesmo repositório, Apache-2.0 | ONNX de 0,23 MB; 16.782 parâmetros | sim, com adaptação (abaixo) |
| PESTO 2.0.1 | Uma voz só | LGPL-3 | junto do código; treino com MIR-1K | 0,12 a 0,53 MB | sim, PyTorch |
| CREPE / torchcrepe | Uma voz só | MIT | convertidos do original, MIT | pacote de 72 MB | sim, PyTorch |
| RMVPE | Voz sobre música | Apache-2.0 | sem termo próprio; treino com MIR-1K | cerca de 340 MB (versão yxlllc) | sim |
| SOME, GAME | Canto → notas | MIT | **CC BY-NC-SA: não comercial** | 45 a 435 MB | não usar |
| **dettato** 2.0.1 | Mistura inteira + bateria | Apache-2.0 | Apache-2.0, com ressalva | 113 MB nos quatro | testar no ROCm; CPU lenta |
| ADTOF | Bateria | **CC BY-NC-SA** | **idem** | — | não usar |
| STRUM | Bateria para jogos de ritmo | MIT | MIT; treino com partidas da comunidade | vários modelos | não recomendo |
| MuScriptor | Mistura inteira | MIT | **CC BY-NC (segundo a busca)** | grande | não usar |

**Dois avisos sobre os melhores candidatos**
- **Basic Pitch não se instala no Python 3.12 pelo caminho oficial.** Do 3.11 em diante ele pede TensorFlow abaixo de 2.15.1. Saída: usar só o arquivo ONNX com o `onnxruntime`, que já temos, e escrever o preparo e a leitura do resultado (umas 200 linhas). No artigo, um arquivo longo pediu 951 MB e 24 s num notebook de 2017.
- **dettato é novo (11/2026) e de um autor só.** Os números são dele: F1 de 59 no conjunto, contra 45 do MuScriptor. O próprio autor avisa que parte do treino do **separador de instrumentos** e da **bateria de orquestra** usou dados não comerciais. O modelo de notas, o reparador e a bateria comum dizem ter usado material sintético ou aberto. Dá para usar só esses três. CPU: 15 s de som levaram 87 s num notebook.

**De altura para notas.** pYIN dá a altura a cada instante. Faltam: cortar onde há silêncio ou salto, tirar a mediana, ignorar vibrato, prender à escala e à grade. É conta nossa.

**Som no tempo.** O `rubberband` do FFmpeg já instalado estica, muda o tom, preserva formantes e aceita mudar `tempo` no meio. As frentes B, C e D cobrem o motor e os ataques. O que é daqui: guardar no documento os pares «segundo do áudio ↔ batida».

**Riscos.** Esperar nota perfeita. Trate o resultado como rascunho, mostre o que ficou duvidoso e ofereça ouvir as notas por cima da gravação.

**Como provar.** 10 assobios e 5 batuques gravados pelo usuário, com as notas certas anotadas. Alvo sugerido: 8 de 10 melodias reconhecíveis sem correção.

#### Fluxo

##### Fluxo 17 — Uma gravação vira notas
- Caso de uso: há um assobio, um violão, um batuque ou uma música pronta.
- Itens: E113, E114, E115, E120
- P1. É só percussão? → sim: P2 / não: P3
- P2. São até três sons bem diferentes? → sim: OPÇÃO A / não: OPÇÃO B
- P3. Soa uma nota por vez (voz, assobio, flauta)? → sim: OPÇÃO C / não: P4
- P4. É um instrumento só? → sim: OPÇÃO D / não: OPÇÃO E
- OPÇÃO A (recomendada): ataques e 3 faixas de frequência | numpy | próprio | M | sim | confunde sons parecidos
- OPÇÃO B: modelo de bateria comum | dettato-drums | Apache-2.0, código e pesos | M | testar | precisa de 40 kHz ou mais
- OPÇÃO C (recomendada): altura e corte em notas | pYIN (librosa) | ISC | M | sim | canto cheio de vibrato
- OPÇÃO D (recomendada): modelo pequeno em CPU | Basic Pitch ONNX | Apache-2.0, código e pesos | M | sim | sobram e faltam notas
- OPÇÃO E: modelo para mistura inteira | dettato | Apache-2.0, com ressalva | M | testar | resultado é rascunho

##### Fluxo 18 — Uma gravação entra no tempo da música
- Caso de uso: um áudio pronto está fora do andamento da trilha.
- Itens: E021, E090, E116, E117, E118
- P1. A gravação é que deve mandar no tempo? → sim: OPÇÃO A / não: P2
- P2. São batidas separadas (percussão)? → sim: P3 / não: P4
- P3. A ordem das batidas também vai mudar? → sim: OPÇÃO B / não: OPÇÃO C
- P4. O andamento dela é firme? → sim: OPÇÃO D / não: OPÇÃO E
- OPÇÃO A: tirar dela o mapa de andamento | Beat This! (frente D) | MIT, código e pesos | M | testar | erra em ritmo livre
- OPÇÃO B: fatiar e tocar as fatias como notas | ataques + documento | próprio | P | sim | corta caudas longas
- OPÇÃO C (recomendada): mover cada batida, sem esticar | cortes nos ataques | próprio | M | sim | pequenos vazios
- OPÇÃO D (recomendada): esticar por igual | FFmpeg `rubberband` | GPL, à parte | P | sim | perde nitidez se esticar muito
- OPÇÃO E: esticar entre pares som e batida | `rubberband` por pedaço | GPL, à parte | M | sim | exige conferir os pares

##### Fluxo 19 — Uma nota cantada saiu desafinada
- Caso de uso: a tomada é boa, mas uma ou outra nota escapou.
- Itens: E111
- P1. Outra tentativa tem essa nota certa? → sim: OPÇÃO A / não: P2
- P2. Dá para regravar o trecho? → sim: OPÇÃO B / não: P3
- P3. O erro é menor que um semitom? → sim: OPÇÃO C / não: OPÇÃO D
- OPÇÃO A (recomendada): trocar pelo trecho bom | montagem (fluxo 16) | próprio | P | sim | nada
- OPÇÃO B: regravar só ali | fluxo 16 | MIT | P | testar | timbre pode mudar
- OPÇÃO C: corrigir a altura da nota | pYIN + `rubberband` | ISC e GPL, à parte | M | testar | pode soar artificial
- OPÇÃO D: reconstruir a voz com outra altura | WORLD (pyworld) | MIT (pyworld) e BSD (WORLD) | G | testar | som mais sintético

### B10. Letra e canto

**Letra** é um campo na nota. Ao expandir, cada sílaba ganha o seu segundo, e as legendas que já existem fazem o resto.

**Cantor sintético: mapa**

| Peça | O que é | Licença | Estado |
|---|---|---|---|
| OpenUtau | Editor; lê MusicXML e tem pronúncia em português, também para DiffSinger | MIT | 0.1.576, 10/2026 |
| DiffSinger (OpenVPI) | O motor que canta | Apache-2.0; proíbe voz de pessoa sem consentimento | 2.5.1, 01/2026 |
| NNSVS | Motor mais antigo | MIT | parado desde 10/2023 |
| **CHiAKi 1.8.3** | Voz em 28 línguas, português entre as treinadas | Termos próprios: **anúncio e venda permitidos, com crédito**; não pode ser vendida sozinha | 23/12/2026; 451 MB |
| Albus Korde (LUNAI) | Voz | Não comercial sem autorização escrita | referência |

A licença muda **de voz para voz**, não de programa. A página da CHiAKi põe português no grupo «em treino: quase tudo certo, pode falhar»; não diz se é o do Brasil. A versão dela do OpenUtau tem linha de comando e semente, mas avisa que duas renderizações podem diferir «por um fio». Para nós: gere uma vez e guarde o WAV com hash. No Windows, esse comando só foi conferido até abrir.

**Canção inteira gerada por IA** é da frente H. **Voz do próprio usuário cantando** exigiria treinar um modelo e consentimento: fora deste mapa.

**Riscos.** Sotaque; crédito esquecido na publicação (guarde na ficha da faixa, junto da licença).

**Como provar.** Um refrão de 8 compassos em português, ouvido pelo usuário antes de qualquer integração.

#### Fluxo

##### Fluxo 20 — A música tem letra
- Caso de uso: há letra para cantar ou para mostrar na tela.
- Itens: E121, E122, E123, E124
- P1. Alguém vai cantar de verdade? → sim: P2 / não: P3
- P2. A melodia está no documento? → sim: OPÇÃO A / não: OPÇÃO B
- P3. Basta uma melodia guia, sem palavras? → sim: OPÇÃO C / não: OPÇÃO D
- OPÇÃO A (recomendada): sílaba na nota e legenda pelos tempos dela | documento | próprio | P | sim | cantor livre sai do tempo
- OPÇÃO B: tempos tirados da voz gravada | Whisper | já instalado | P | testar | canto confunde o reconhecimento
- OPÇÃO C: instrumento toca a linha da voz | motor atual | próprio | P | sim | ninguém ouve a letra
- OPÇÃO D: cantor sintético | OpenUtau + CHiAKi | MIT; voz com termos próprios | M | testar | sotaque e crédito obrigatório

### B11. Partitura e troca de arquivos

**Notas para fora**
- **MIDI:** `mido` (MIT, 1.3.3, repositório ativo em 11/2026). Pequeno e basta. `pretty_midi` e `symusic` (MIT) servem a quem processa muitos arquivos; `symusic` é o mais ativo (0.6.0, 04/2026).
- **MusicXML:** escrever o básico é nosso, porque o documento já está em batidas e compassos. Para **ler**, `music21` (BSD-3) ou `partitura` (Apache-2.0, 1.9.1, 12/2026).
- **DAWproject:** ZIP com XML. Vão notas, andamento e **uma faixa WAV por instrumento**, porque os nossos timbres não existem lá. Leitores, segundo a Wikipédia: Bitwig, Fender Studio Pro, Cubase 14, Nuendo, Waveform. `dawproject-py` (MIT) existe, mas é porte pequeno.

**Desenhar partitura**

| Ferramenta | Licença | Como entra | Bom para |
|---|---|---|---|
| **Verovio 6.5.0** | LGPL-3 | biblioteca Python ou JS, 6 MB | SVG a partir de MusicXML ou ABC, com o tempo de cada nota |
| MuseScore 4.7 | GPL-3 | programa à parte (`-o`, `-j`, `-P`) | PDF bonito, folhas por músico, vídeo |
| LilyPond 2.26 | GPL-3 | programa à parte (`--pdf`, `--svg`) | Melhor gravação; exige outra linguagem |
| OpenSheetMusicDisplay 3.0 | BSD-3 | navegador | Ver MusicXML na tela |
| VexFlow 5 | MIT | navegador | Desenhar peça por peça |
| abcjs 6.7 | MIT | navegador | Texto ABC |
| alphaTab 1.10 | MPL-2.0 | navegador | Tablatura de violão |

**GPL e LGPL na prática.** Chamar MuseScore ou LilyPond como outro programa, como já fazemos com o FFmpeg, não põe a GPL no nosso código. Embutir, sim. Verovio (LGPL) pode ser usado como biblioteca separada, sem alterar. MPL-2.0 obriga a publicar mudanças nos arquivos dela. Isto é leitura de engenharia, não parecer jurídico.

**Riscos.** Partitura legível pede decisões que o som não tem: nota arredondada, enarmonia, clave. Escreva sempre a partir do **escrito**, antes do balanço e do erro humano.

**Como provar.** Ida e volta por MIDI e MusicXML com notas iguais; abrir no MuseScore e no Cubase de um músico real.

#### Fluxo

##### Fluxo 21 — Alguém precisa ler a música
- Caso de uso: um músico vai tocar, ou o vídeo vai mostrar a partitura.
- Itens: E125, E126, E127, E128, E129
- P1. É para aparecer num vídeo? → sim: OPÇÃO A / não: P2
- P2. É para violão ou baixo, por números? → sim: OPÇÃO B / não: P3
- P3. O músico vai editar no programa dele? → sim: OPÇÃO C / não: OPÇÃO D
- OPÇÃO A: notas andando com o som | Verovio + animação | LGPL-3, à parte | M | sim | trabalho de desenho
- OPÇÃO B: tablatura com posição calculada | conta + alphaTab | MPL-2.0 | M | sim | digitação pode ser incômoda
- OPÇÃO C (recomendada): enviar MusicXML por parte | escritor próprio | próprio | M | sim | ele ajusta o visual
- OPÇÃO D: PDF e folhas prontas | MuseScore, à parte | GPL-3 | P | sim | instalar programa

##### Fluxo 22 — Levar a música a outro programa, ou trazer
- Caso de uso: outra pessoa vai continuar a música fora daqui.
- Itens: E098, E130, E131, E132, E133, E136
- P1. Os dois programas precisam tocar juntos, ao vivo? → sim: OPÇÃO A / não: P2
- P2. É outra pessoa usando este mesmo sistema? → sim: OPÇÃO B / não: P3
- P3. Ela precisa ouvir os nossos timbres? → sim: OPÇÃO C / não: P4
- P4. Ela trabalha com partitura? → sim: OPÇÃO D / não: OPÇÃO E
- OPÇÃO A: não fazer; exportar e abrir lá | — | — | X | não | sincronia ao vivo
- OPÇÃO B: enviar o próprio documento | JSON | próprio | P | sim | sem edição ao mesmo tempo
- OPÇÃO C (recomendada): notas e faixas de som juntas | DAWproject | MIT | M | sim | timbre vai como áudio
- OPÇÃO D: MusicXML | escritor próprio, `music21` lê | próprio e BSD-3 | M | sim | perde chance e curvas
- OPÇÃO E (recomendada): MIDI | `mido` | MIT | P | sim | vai sem som

## 3. Tabela de cobertura

Marcas na observação: **N** = só função sobre o documento; **N+** = a função resolve uma parte; sem marca = pede motor, tela, gravação, modelo ou formato de arquivo. A marca não garante qualidade musical.

| código | item | forma recomendada | alternativa | bloco | esforço | observação |
|---|---|---|---|---|---|---|
| E001 | Grade de notas | SVG próprio em React sobre o documento: arrastar, esticar, apagar | desenho só para olhar e apontar; o agente muda | B7 | M | Reusar o Signal (MIT) custa mais: 15 pacotes internos, preso ao MIDI |
| E002 | Música como texto | Ampliar `mel` e `bat`: grupo `[ ]`, rodízio `< >`, `(3,8)`, `?` | ABC (abcjs lê e desenha) | B1 | P | N. Texto entra, notas saem. Sintaxe nossa, sem código do Strudel |
| E003 | Escrever com a música parada | Cursor que anda na grade; tecla vira nota | frase de texto (E002) | B7 | P | Depois da E001 |
| E004 | Teclado do computador ou MIDI | Web MIDI no Chrome; notas com hora do evento | gravar o áudio e transcrever (E114) | B8 | M | Pede permissão desde o Chrome 124; atraso só medindo |
| E005 | Cortar, juntar, completar | `dividir`, `juntar`, `ligar_ate_a_proxima` | — | B2 | P | N |
| E006 | Achar notas por regra | `onde(parte, forca, dur, alt, fora_da_escala)` devolve ids | — | B2 | P | N. É a base de todas as outras funções |
| E007 | Calar sem apagar | Campo `cala: true`, ignorado ao expandir | — | B2 | P | N |
| E008 | Ver outra parte ao fundo | Segunda parte desenhada apagada na grade | — | B7 | P | Depois da E001 |
| E009 | Editar vários trechos | A mesma função aplicada a uma lista de trechos | seleção múltipla na grade | B2 | P | N |
| E010 | Força de cada nota | `rampa(de, ate, curva)`, `limitar`, `escalar` | — | B2 | P | N. O número já existe |
| E011 | Transpor, inverter, reverter | `alt+n`; `2*eixo-alt`; `fim-em-dur` | — | B2 | P | N |
| E012 | Esticar ou apertar notas | Multiplicar `em` e `dur`, ou ajustar a um tempo dado | mudar o andamento do trecho (E085) | B2 | P | N. Conta com fração exata |
| E013 | Mudar muitos valores | `muda(campo, soma, vezes, min, max, rampa)` | — | B2 | P | N |
| E014 | Embaralhar o que existe | Permutar só altura, só ritmo ou só força, com semente | — | B2 | P | N |
| E015 | Enfeites de nota | Apojatura, flam, trinado: notas curtas antes da principal | — | B2 | P | N |
| E016 | Ligar duas notas | Notas de passagem pela escala no espaço livre | — | B2 | P | N |
| E017 | Dedilhar o acorde | Trazer `rasga` (ms entre cordas) para o documento | — | B2 | P | N. Já existe no pixel art; falta no anúncio |
| E018 | Jeito de tocar a nota | Campo `jeito`; tabela única com duração e força de cada um | opções soltas por instrumento, como hoje | B2 | P | N+. Tempo e força são conta; o timbre é do instrumento |
| E019 | Trocar o jeito na escrita | Tabela `jeito` → função do instrumento (arco, pizzicato) | gravações de cada jeito (decisão do usuário) | B6 | M | Só há os jeitos que o sintetizador sabe |
| E020 | Pôr notas no tempo | `em += quanto*(grade-em)`, de 0 a 100% | — | B2 | P | N |
| E021 | Pôr o áudio no tempo | Achar ataques, mapa som→batida, esticar com `rubberband` | cortar nos ataques e emendar (percussão) | B9 | M | Melhor em percussão; voz e acorde pedem ouvido |
| E022 | Balanço | `balanca()` já existe; vira campo por trecho e com curva | — | B2 | P | N |
| E023 | Copiar o jeito de tocar | Guardar desvio de tempo e força por casa; aplicar com dose | extrair de notas do acervo | B2 | M | N+. De notas é P; de gravação depende dos ataques |
| E024 | Acento que se repete | Lista de pesos por casa, repetida | — | B2 | P | N. Hoje o peso é fixo |
| E025 | Bateria por quadradinhos | Texto `x..o` (existe) para todos; tela de casas depois | só pedir ao agente | B1 | P | N+. A tela soma 1 a 2 dias |
| E026 | Gerador de ritmo | Peso por casa + densidade + semente, por estilo | variar um padrão aprovado | B4 | P | N. O bom gosto está na tabela do estilo |
| E027 | Batidas por igual | Algoritmo de Bjorklund, cerca de 10 linhas | — | B4 | P | N |
| E028 | Chance de cada nota | Campo `chance`; sorteio por semente + id + volta | — | B2 | P | N |
| E029 | Nota só em certas voltas | Campo `volta: "4/4"` ou `"1"` | — | B2 | P | N |
| E030 | Sortear uma do grupo | Campo `grupo`; um sorteio por volta | — | B2 | P | N |
| E031 | Sorteio que se repete | Semente no documento e sorteio **por nota**, não em fila | semente única em fila, como hoje | B1 | P | N. Hoje mudar uma nota muda o sorteio das seguintes |
| E032 | Acaso suave | Ruído de valor com semente, interpolado | — | B2 | P | N |
| E033 | Nota que se repete | `repique(vezes, acelera, decai)` | — | B2 | P | N |
| E034 | Mudar de vez em quando | `a_cada(n, funcao)` ao expandir as voltas | — | B2 | P | N |
| E035 | Virada no fim do ciclo | Subir a densidade no último compasso; viradas por estilo | virada escrita e guardada | B4 | P | N |
| E036 | Voltas de tamanhos diferentes | Cada faixa do trecho com o seu `tam` | — | B2 | P | N |
| E037 | Curva que controla um valor | `onda(forma, periodo, fase)` aplicada a um campo | — | B2 | P | N+. Em campo da nota é conta; em filtro, motor |
| E038 | Só notas da escala | Conjunto de 12 alturas; `encaixar` na mais próxima | só avisar, sem mudar | B3 | P | N |
| E039 | Subir por degraus | Somar no índice da escala, não no semitom | — | B3 | P | N |
| E040 | Acordes prontos | Ler cifra (`Am7`, `C/E`) por tabela de cerca de 30 tipos | Tonal.js (MIT) só na tela | B3 | P | N |
| E041 | Botões de acorde | Cada botão toca um acorde já renderizado | lista de sequências para ouvir | B7 | M | Sem motor ao vivo: o som é o nosso, pronto em cache |
| E042 | Linha de acordes que manda | Faixa `acordes`; notas escritas por função no acorde | remapear notas prontas ao acorde novo | B3 | M | N. Remapear nota pronta às vezes soa mal: ouvir |
| E043 | Descobrir os acordes | Notas: comparar com modelos. Áudio: croma + modelos | ChordMini (MIT; dados não abertos) | B3 | M | N+. A parte de áudio é da frente D |
| E044 | Descobrir o tom | Notas: já existe (`tom()`). Áudio: croma + mesmos perfis | — | B3 | P | N+. Frente D cobre o áudio |
| E045 | Sugerir o próximo acorde | Tabela de função (tônica, saída, tensão) com peso de ousadia | — | B3 | P | N |
| E046 | Sequência de acordes | Sequências por clima + troca de acordes com semente | OR-Tools, só se houver muitas regras | B3 | P | N. Entrega 5; a pessoa escolhe de ouvido |
| E047 | Acordes para a melodia | Viterbi: nota do acorde no tempo forte + passagem provável | agente propõe, conta confere | B3 | M | N |
| E048 | Passagem suave | Testar inversões e escolher o menor movimento (DP) | fechar em uma oitava, como no anúncio | B3 | P | N |
| E049 | Choque entre vozes | Regras: quintas e oitavas seguidas, cruzamento | music21 `voiceLeading` (BSD) | B3 | P | N. Aviso, nunca bloqueio |
| E050 | Outras afinações | Tabela de 12 (ou mais) valores em cents por parte | — | B6 | P | N+. `midi()` já aceita número quebrado |
| E051 | Acordes por graus | `ii–V–I` ↔ cifra, dado o tom | — | B3 | P | N |
| E052 | Gerador de melodia | Contorno + ritmo + escala + repetição de motivo; gera 200, filtra 10 | agente compõe, conta confere | B4 | M | N. Regra sozinha sai correta e sem graça |
| E053 | Acorde vira melodia | `arpejo(ordem, oitavas, passo, porta)` | — | B4 | P | N |
| E054 | Variar o que existe | Mudar só notas fracas; travar as que marcam o tema | agente escreve a variação | B4 | P | N. Limite de distância mantém o tema |
| E055 | Frases que sabem o que vem | Grafo de trechos com pesos e semente | — | B4 | P | N. Usa só frases aprovadas |
| E056 | Músicos virtuais | Um arquivo de regras por estilo e instrumento | agente escreve a parte de cada um | B4 | G | N. Cada estilo é M e pede aprovação de ouvido |
| E057 | Ideias prontas | Modelos de documento por clima, com semente | pedir ao agente | B4 | M | N. Vale o que for aprovado |
| E058 | Continuar a frase | Motivo: repetir, sequenciar, variar, fechar em cadência | modelo de IA simbólica (frente H) | B4 | M | N |
| E059 | Misturar duas ideias | Casar notas por posição, trocar em N passos pelas mais fortes | — | B4 | M | N. Só bom entre temas de mesmo tamanho e tom |
| E060 | Mudar o estilo | Música nossa: trocar instrumentos, ritmo e acompanhamento | áudio pronto: modelo de IA (frente H) | B4 | M | N+ |
| E061 | Refazer só um pedaço | Regerar um trecho com outra semente; o resto fica | áudio pronto: IA e emenda no compasso | B4 | P | N+. «Igual» exige ganhos congelados (B6) |
| E062 | Mudar uma nota sem refazer | Cache por nota ou frase, chave = conteúdo + versão | por instrumento e trecho | B6 | M | Exige semente por nota. Medido: hoje 1,9 a 5,2 s; reaproveitando, 0,3 a 1,9 s |
| E063 | Esticar além do fim | Música nossa: pôr blocos antes da cadência | áudio pronto: emendar compassos ou IA | B4 | P | N+ |
| E064 | Juntar instrumento | Gerar parte que segue acordes e batidas do documento | áudio pronto: medir batida e acordes, depois escrever | B4 | M | N+ |
| E065 | Bateria de outro ritmo | Grave → bumbo, agudo → prato, forte → caixa | de fala: tempos das palavras já existentes | B4 | P | N |
| E066 | Pedido curto vira completo | O agente preenche uma ficha; a pessoa confere antes | formulário com padrões | B1 | P | Skill, sem código novo de música |
| E067 | Padrão que muda num lugar | Arranjo aponta para o trecho pelo id; soltar = copiar | — | B5 | P | N |
| E068 | Partes com nome | Lista `arranjo` com nome, trecho e voltas | tela de blocos para arrastar | B5 | P | N. A tela soma 2 a 3 dias |
| E069 | Força de cada bloco | `energia` 0 a 1 → partes ativas, densidade, força | ligar e desligar partes à mão | B4 | M | N. A tabela energia→arranjo é por estilo |
| E070 | Grade para disparar | Laços já renderizados; `AudioBufferSourceNode.start(quando)` | ouvir combinações em arquivo | B7 | M | Não pede sintetizador ao vivo |
| E071 | Trechos que entram juntos | `cena` = lista de trecho por parte | — | B7 | P | N |
| E072 | O que toca depois | Regra por trecho: próximo, sorteado, de novo; simular 1 h | — | B2 | P | N |
| E073 | Improviso vira música | Guardar cada clique com a batida; vira `arranjo` | — | B7 | P | Depois da E070 |
| E074 | Rascunho ao lado | Cópia do documento com `deriva_de` | — | B5 | P | N |
| E075 | Abrir ou tirar tempo | `inserir_tempo`, `tirar_tempo`, `repetir_tempo` em tudo | — | B5 | P | N. Leva notas, acordes, andamento e marcos |
| E076 | Marcas na música | Lista `marcos` com nome, batida e peso | — | B5 | P | N. Exporta como marcador MIDI (frente G) |
| E077 | Vários arranjos | `arranjos: {curta, longa, sem_melodia}` | arquivos separados | B5 | P | N |
| E078 | Versões de uma faixa | `versoes` da parte e qual está ativa | — | B5 | P | N |
| E079 | Projeto dentro do projeto | Item que aponta outro documento por id e hash | colar o áudio pronto | B5 | M | N+. O motor toca o filho e guarda |
| E080 | Juntar partes de outro | Copiar, renomear ids, converter tempo e tom | — | B5 | P | N |
| E081 | Separar e juntar vozes | Acorde → uma nota por parte, e o contrário | — | B2 | P | N |
| E082 | Biblioteca de frases | Trecho com ficha na `library/`, com dono e licença | copiar de músicas do acervo | B5 | M | Só trechos de músicas aprovadas |
| E083 | Qualquer instrumento junto | Um registro único: nome → função, sala e tipo | dois motores e soma no fim | B6 | M | Os dois motores já usam os mesmos sintetizadores |
| E084 | Compor sem vídeo | Documento com duração própria; vídeo é opcional | — | B1 | P | N |
| E085 | Velocidade que muda | `andamento` com rampas; batida→segundo por integral | trechos fixos, como hoje | B5 | P | N |
| E086 | Trocar o compasso | Lista `compassos`; muda acento e contagem | — | B5 | P | N |
| E087 | Desacelerar com expressão | Rampa local de andamento só nas partes marcadas | desvio de tempo por nota | B5 | P | N |
| E088 | Bater o dedo | Mediana dos intervalos dos toques | — | B8 | P | Tela mínima: um botão |
| E089 | Clique para tocar junto | Parte `clique` gerada dos compassos, com contagem | — | B8 | P | N. O som sai pelo mesmo motor |
| E090 | Música que segue o músico | Rastrear batidas → `andamento` do documento | bater o dedo por cima | B9 | M | Beat This! (MIT, pesos também); erra em ritmo livre |
| E091 | Compor vendo o vídeo | Tocador: vídeo, marcos e música em cache | abrir o MP4 de rascunho | B7 | M | Escrever junto só com a grade |
| E092 | Lista de onde entra música | Ficha: começo, fim, função, silêncio | tabela no roteiro | B5 | P | Formulário do agente; a pessoa aprova |
| E093 | Pontos a acertar | `marcos` com segundo ou âncora de plano/fala, e `peso` | — | B5 | P | N. Âncoras já existem no pixel art |
| E094 | Velocidade que faz cair | Varrer andamento e fase; minimizar erro com pesos | mapa por trechos quando há 4 ou mais marcos | B5 | P | N |
| E095 | Pontos dos cortes | Cortes da Edição (já sabidos) ou `scdet` do FFmpeg | — | B5 | P | Vídeo pronto tem falso corte: conferir |
| E096 | Refazer o encaixe | Música nossa: recalcular com os marcos novos | áudio: tirar compassos inteiros e emendar | B5 | M | N+ |
| E097 | Tamanho exato do final | Voltas, segundos ou cauda inteira ao expandir | — | B5 | P | N. Laço e cauda: frente G |
| E098 | Andar com outros programas | — | exportar MIDI ou DAWproject | B11 | X | Só informação: depende de tocar ao vivo em rede |
| E099 | Mudança presa ao trecho | `curvas` do trecho com `tam` próprio | — | B2 | P | N+. O motor precisa aceitar a curva pedida |
| E100 | Expressão em cada nota | `curva` da nota: altura (cents), força, brilho | curva do instrumento todo | B6 | M | Arco, sopro e chip já trabalham por curvas |
| E101 | Escorregar | `porta` (existe) para todos; em corda, reamostrar a nota | — | B6 | P | Percussão fica de fora |
| E102 | Tremer a nota | `vib` (existe) + `trem` de volume em todos | — | B6 | P | N+ |
| E103 | Efeito escrito na nota | `corta`, `atrasa`, `repica` são conta; `inverte` é motor | — | B2 | P | N+ |
| E104 | Limite do videogame | Perfil: vozes, faixa e formas; avisa ou descarta nota | exportar para FamiStudio e ouvir lá | B6 | P | N+. Fidelidade ao chip real: X |
| E105 | Ouvir enquanto muda | Render por pedaço e troca do áudio na volta seguinte | motor no navegador em WASM (frente B) | B6 | M | Até 2 s é possível (medido em protótipo) |
| E106 | Gravar várias faixas | `sounddevice.playrec`: toca e grava no mesmo relógio | navegador (`getUserMedia`) | B8 | M | Calibrar o atraso uma vez por aparelho |
| E107 | Gravar em camadas | O mesmo, em laço; cada volta vira um arquivo | — | B8 | M | A pessoa se ouve direto, sem retorno pelo programa |
| E108 | Gravar só o pedaço | Tocar 2 compassos antes, gravar no trecho, emendar | gravar tudo de novo e escolher | B8 | P | Depois da E106 |
| E109 | Montar a melhor tentativa | Lista «trecho X vem da tentativa N», emenda de 10 a 30 ms | ouvir e dizer ao agente | B8 | M | Sem tela é P |
| E110 | Salvar o já tocado | Memória dos últimos minutos de notas, com a tela aberta | gravar tudo e apagar | B8 | P | Só de MIDI. Microfone sempre ligado: não |
| E111 | Afinar o canto | pYIN → notas → `rubberband` com formante preservado | WORLD (pyworld, MIT) | B9 | G | Correção pequena é M; ouvir decide |
| E112 | Ligar edições de faixas | Campo `grupo` nos áudios; corte vale para todos | — | B8 | P | É regra da Edição (frente B), não de notas |
| E113 | Assobio vira notas | pYIN (já instalado) + separar notas + escala | Basic Pitch em ONNX | B9 | M | Uma voz só. GAME e SOME têm pesos não comerciais |
| E114 | Acordes de uma gravação | Basic Pitch (Apache, 0,23 MB, CPU) | dettato (Apache, 81 MB nota e reparo) | B9 | M | Baixar pede autorização; sempre revisar |
| E115 | Ritmo de uma gravação | Ataques + 3 faixas de frequência (batuque simples) | dettato-drums (Apache) | B9 | M | ADTOF: não comercial |
| E116 | Cortar em pedaços | Ataques → fatias → instrumento de áudio do documento | cortar na grade | B9 | P | As fatias entram como parte da música |
| E117 | Áudio segue a velocidade | Pares som↔batida; `rubberband` por pedaço | FFmpeg com `tempo` mudando por comando | B9 | M | Até uns 10% costuma passar; ouvir |
| E118 | Modo de esticar | Predefinições: percussão, voz, fundo | — | B9 | P | Opções do `rubberband` do FFmpeg; frente C |
| E119 | Trocar nota pelo som | Parte vira arquivo com hash e volta como áudio | — | B5 | P | Usa o cache do B6 |
| E120 | Banda para uma voz | E113 → E047 → E056 | ACE-Step base (frente H) | B9 | M | Só depois das três prontas |
| E121 | Letra presa às notas | Campo `silaba` na nota | — | B10 | P | N |
| E122 | Letra que acende | Hora da sílaba sai das notas; legenda que já existe | Whisper no canto gravado | B10 | P | Whisper em canto: testar |
| E123 | Cantor virtual | OpenUtau por comando + voz CHiAKi, em português | DiffSinger direto por ONNX | B10 | M | Baixar ~450 MB; crédito obrigatório; ouvir antes |
| E124 | Ajustar a voz cantada | Curvas do OpenUtau (altura, sopro, tensão) | — | B10 | M | Só depois da E123 aprovada |
| E125 | Partitura | Documento → MusicXML → Verovio (SVG) | MuseScore (GPL, à parte) | B11 | M | Só ver. Escrever em partitura: X aqui |
| E126 | Folha de cada músico | Um MusicXML por parte | MuseScore `-P` ou `-j` | B11 | P | Depois da E125 |
| E127 | Números para violão | Menor caminho entre posições da mão (DP) + alphaTab | TablEdit ou Guitar Pro fora daqui | B11 | M | N+. alphaTab é MPL-2.0 |
| E128 | Partitura em vídeo | Verovio: SVG + tempos por nota, no motor de animação | MuseScore `--score-video` | B11 | M | O áudio continua sendo o nosso |
| E129 | Revisor de partitura | Regras: compasso fecha, extensão, sinal repetido | agente lê o PDF | B11 | P | N |
| E130 | Arquivo MIDI | mido (MIT), entrada e saída | pretty_midi ou symusic (MIT) | B11 | P | Perde trechos, chance, `jeito` e curvas finas |
| E131 | MusicXML | Escrever o básico; music21 (BSD) para ler | partitura (Apache) | B11 | M | music21: 20 MB, ativo, Python 3.12 serve |
| E132 | Projeto para outro programa | Escrever DAWproject (ZIP + XML): notas + faixas em WAV | WAVs alinhados + MIDI | B11 | M | Cubase, Bitwig, Fender Studio Pro leem |
| E133 | Tocar em videogame antigo | — | exportar MIDI e abrir no FamiStudio | B11 | X | Só informação: um formato por aparelho |
| E134 | Música inteira em texto | O documento JSON versionado | Python, como hoje | B1 | M | O coração. Tudo acima depende dele |
| E135 | Ver a música tocar | Lista de notas em segundos no motor de animação | — | B7 | P | Só dados; o desenho é uma peça da animação |
| E136 | Projeto na internet | Arquivo de texto numa pasta que a pessoa já sincroniza | — | B11 | X | Edição a dois pede servidor, contra a regra local |

Soma: N 68, N+ 18, sem marca 50. Esforço: P 89, M 42, G 2, X 3.

## 4. O que este assunto diz sobre ter ou não um módulo de áudio

**Compor justifica uma pasta própria dentro do módulo, e ela quase não usa som.** O documento, as funções, a harmonia, os geradores e o encaixe são dados e contas. Podem ser testados sem gerar um WAV.

| Precisa ser comum | Com quem |
|---|---|
| O documento de música e o `expandir` | pixel art, anúncio, Edição, jogo (frente G) |
| Marcos, andamento e pontos «segundo ↔ batida» | frente D (medir) e Edição (cortar na batida) |
| Cache por conteúdo e WAV com hash | frentes B e C |
| Gravar e montar tentativas | frente B; serve à narração também |
| Ficha com licença, dono e semente | `library/` |

| Melhor deixar onde está | Por quê |
|---|---|
| Sintetizadores (`pixelstudio/som`) | Aprovados e travados por teste. O módulo os chama |
| Partituras aprovadas em Python | Converter não traz ganho; servem de prova do formato novo |
| `musicgen.py` | Os climas podem ganhar um conversor para o documento. O gerador antigo continua para refazer faixas entregues |
| Desenho das notas | Tela no `frontend`, vídeo no motor de animação |

Isso combina com a opção em degraus da frente A. Ajuste sugerido: o degrau «compor» pode andar **em paralelo** ao de medir, porque quase não depende dele.

**Ordem sugerida**
1. Documento, validador, `expandir` e saída para o motor atual e para MIDI (M).
2. Funções de notas e harmonia (M para o conjunto, muitas P juntas).
3. Semente por nota, registro único de instrumentos e cache (M).
4. Encaixe com pesos e arranjos de 15, 30 e 60 s (M).
5. Escuta com desenho e endereço da nota (M).
6. Assobio para notas (M). Depois, conforme o uso: gravação, estilos, partitura, canto.

## 5. Perguntas em aberto

**Só um teste responde**

| Pergunta | Teste curto |
|---|---|
| Mudar uma nota e ouvir em até 2 s é possível? | Medir por etapa um tema de 20 s: notas, sala, volume final |
| Prévia por pedaços é igual à música inteira? | Subtrair as duas; alvo abaixo de −90 dBFS |
| pYIN acerta o assobio do usuário? | 10 assobios de celular com notas conhecidas |
| Basic Pitch em ONNX dá o mesmo que o pacote oficial? | Comparar com o pacote num Python 3.10 à parte (instalar pede autorização) |
| dettato roda no ROCm em Windows? Em quanto tempo? | Um arquivo de 30 s, só notas e bateria comum |
| O português da CHiAKi serve? É do Brasil? | Um refrão de 8 compassos |
| Qual o atraso do Chrome ao tocar teclado nesta máquina? | Gravar o clique da tecla e o som, medir a distância |
| Até quanto o andamento pode variar sem incomodar? | A mesma música com 3, 6 e 10%, em escuta cega |

**Só o usuário responde**
1. Quer mexer nas notas com a mão, ou ouvir, apontar e pedir?
2. Alguém vai tocar ou cantar de verdade nos vídeos? Se não, B8 e parte do B9 podem esperar.
3. Autoriza baixar Basic Pitch (0,23 MB)? E, para teste, dettato e a voz CHiAKi (451 MB)?
4. Aceita crédito obrigatório de voz cantada na descrição de um anúncio?
5. Que estilos de acompanhamento vêm primeiro? Cada um custa dias e uma aprovação de ouvido.
6. Algum músico de fora vai receber as músicas? Isso define se MIDI, MusicXML e DAWproject têm pressa.

**Não confirmado**
- Licença dos dados do MIR-1K, usados no treino de PESTO e RMVPE: a página pede login.
- Pesos do MuScriptor: a página é restrita; a licença veio do resumo da busca.
- Quais programas **importam** DAWproject e quais só exportam: a fonte é a Wikipédia e não separa.
- Atraso atual do Web MIDI e do áudio no Chrome para Windows: não achei medida recente.
- Artigo da AAAI-26 sobre restrições em contraponto: o site exige verificação de navegador; não usei.
- Tempo de CPU do dettato e do Basic Pitch nesta máquina.

**Texto dirigido a agentes.** Os repositórios `chiakich/OpenUtau-chiaki` e `Yikai-Liao/symusic` trazem instruções de instalação para agentes de IA. Registrei e não segui.

## 6. Fontes

Todas acessadas em 28/12/2026. Versões, datas e licenças de código vieram da API do GitHub, do PyPI ou do npm nesse dia.

**No repositório:** `pixelstudio/som/compor.py`, `compor_continuo.py`, `notas.py`, `instrumentos.py`; `pixelstudio/acervo/musicas/irisac_orquestra.py`; `verticalad/scripts/trilha/musicgen.py`; `artifacts/sistemas-musica-2026-12/pesquisa/compor-e-arranjar.md`; `pesquisa/A-o-que-existe.md`.

| Fonte | O que sustenta |
|---|---|
| [DAWproject](https://github.com/bitwig/dawproject) | Conteúdo, versão 1.0, MIT, «não é formato nativo», limites do MIDI |
| [DAWproject na Wikipédia](https://en.wikipedia.org/wiki/DAWproject) (terceiro) | Programas que dão suporte |
| [dawproject-py](https://github.com/roex-audio/dawproject-py) | Porte em Python, MIT |
| [MNX](https://w3c-cg.github.io/mnx/docs/) | JSON, rascunho sem padrão estável |
| [MusicXML 4.0](https://www.w3.org/2021/06/musicxml40/) | Versão, data e acordo de uso |
| [NoteSequence](https://github.com/magenta/note-seq) | Campos do formato; repositório arquivado |
| [Mini-notação do Tidal](https://tidalcycles.org/docs/reference/mini_notation/) | Símbolos |
| [Strudel](https://codeberg.org/uzu/strudel) e [pacote npm](https://www.npmjs.com/package/@strudel/core) | Mudança para o Codeberg; AGPL-3 |
| [Tidal](https://github.com/tidalcycles/Tidal) | GPL-3; arquivado no GitHub |
| [mido](https://pypi.org/project/mido/), [pretty_midi](https://pypi.org/project/pretty-midi/), [symusic](https://github.com/Yikai-Liao/symusic) | Versões, MIT |
| [music21](https://github.com/cuthbertLab/music21), [partitura](https://pypi.org/project/partitura/) | BSD-3 e Apache-2.0; versões de 12/2026 |
| [isobar](https://github.com/ideoforms/isobar), [musicpy](https://pypi.org/project/musicpy/), [mingus](https://pypi.org/project/mingus/) | MIT, LGPL-2.1, GPL-3; linha do tempo ao vivo do isobar |
| [Tonal](https://www.npmjs.com/package/tonal), [Tone.js](https://github.com/Tonejs/Tone.js) | MIT; versões |
| [Diatony, IJCAI 2024](https://www.ijcai.org/proceedings/2024/858) | Quatro vozes por restrições, com Gecode |
| [Parâmetros do CP-SAT](https://github.com/google/or-tools/blob/stable/ortools/sat/sat_parameters.proto) | Busca intercalada determinística |
| [Yin e outros, 2023](https://doi.org/10.1007/s10994-023-06309-w) | Empate entre rede neural e Markov; distância para gente (li o resumo) |
| [Collins e Laney, 2017](https://doi.org/10.5920/JCMS.2017.03) | Forma longa como problema próprio (li só o resumo da busca) |
| [Toussaint, 2005](https://cgm.cs.mcgill.ca/~godfried/publications/banff.pdf) | Ritmo euclidiano, E(3,8) (pelo resumo da busca) |
| [Find Tempo, Dorico 5.1](https://www.steinberg.help/r/dorico-pro/5.1/en/dorico/topics/write_mode/write_mode_notations_input/write_mode_markers_find_tempo_dialog_r.html) | Busca de andamento, erro em quadros (aberta pelo navegador) |
| [Signal](https://github.com/ryohey/signal) | MIT, React, pacotes internos |
| [webaudio-pianoroll](https://github.com/g200kg/webaudio-pianoroll), [openDAW](https://github.com/andremichelle/openDAW), [GridSound](https://github.com/gridsound/daw) | Licenças e estado |
| [SpessaSynth](https://github.com/spessasus/spessasynth_core) | Tempo real e arquivo; usa bancos de som |
| [Web Audio](https://www.w3.org/TR/webaudio-1.0/) | Agendar sons com precisão de amostra |
| [Norma do JavaScript, `Math`](https://tc39.es/ecma262/multipage/numbers-and-dates.html) | Funções «aproximadas pela implementação» |
| [Não determinismo do WebAssembly](https://github.com/WebAssembly/design/blob/main/Nondeterminism.md) | NaN e SIMD relaxado |
| [Permissão do Web MIDI](https://developer.chrome.com/blog/web-midi-permission-prompt), [Web MIDI na MDN](https://developer.mozilla.org/en-US/docs/Web/API/Web_MIDI_API), [contexto seguro](https://developer.mozilla.org/en-US/docs/Web/Security/Secure_Contexts) | Chrome 124; `localhost` |
| [Atraso em estúdios no navegador, W3C 2021](https://w3.org/2021/03/media-production-workshop/talks/ulf-hammarqvist-audio-latency.html) | Cerca de 30 ms no melhor caso; dificuldade de alinhar |
| [sounddevice](https://python-sounddevice.readthedocs.io/en/0.5.6/usage.html) | Tocar e gravar juntos |
| [Basic Pitch](https://github.com/spotify/basic-pitch) e [artigo](https://ar5iv.labs.arxiv.org/html/2203.09893) | Licença, tamanho, dependências por versão do Python, memória e tempo |
| [PESTO](https://github.com/SonyCSLParis/pesto), [torchcrepe](https://github.com/maxrmorrison/torchcrepe), [RMVPE](https://github.com/Dream-High/RMVPE), [versão yxlllc](https://github.com/yxlllc/RMVPE) | Licenças, tamanhos, dados de treino |
| [SOME](https://github.com/openvpi/SOME/releases), [GAME](https://github.com/openvpi/GAME/releases/tag/v1.0.0) | Pesos CC BY-NC-SA |
| [ADTOF](https://github.com/MZehren/ADTOF) | CC BY-NC-SA em tudo |
| [dettato](https://github.com/kobimusic/dettato), [bateria](https://huggingface.co/kobimusic/dettato-drums), [separador](https://huggingface.co/kobimusic/dettato-grouper) | Licença, dados de treino, números do autor, velocidade |
| [STRUM](https://huggingface.co/opria123/strum) | MIT; origem dos dados |
| [ChordMini](https://github.com/ptnghia-j/ChordMini) | MIT; dados anotados não abertos |
| [Beat This!](https://github.com/CPJKU/beat_this) | Código e pesos MIT, com aviso sobre os dados |
| [WORLD](https://github.com/mmorise/World), [pyworld](https://github.com/JeremyCCHsu/Python-Wrapper-for-World-Vocoder) | Reconstruir voz com outra altura |
| [OpenUtau](https://github.com/openutau/OpenUtau), [DiffSinger](https://github.com/openvpi/DiffSinger), [NNSVS](https://github.com/nnsvs/nnsvs) | Licenças, estado, pronúncia em português |
| [CHiAKi: voz e termos](https://huggingface.co/chiakic/chiaki-diffsinger), [página](https://chiaki.ch/en/character/chiaki), [comando](https://github.com/chiakich/OpenUtau-chiaki/blob/master/OpenUtau.Cli/README.md) | Uso comercial, crédito, línguas, semente |
| [Albus Korde, citado em etudes](https://github.com/taygetea/etudes) (terceiro) | Exemplo de voz não comercial |
| [Verovio](https://github.com/rism-digital/verovio) e [métodos](https://book.verovio.org/toolkit-reference/toolkit-methods.html) | LGPL-3, entradas, SVG e tempos por nota |
| [MuseScore por comando](https://handbook.musescore.org/appendix/command-line-usage) e [opção de vídeo no código](https://github.com/musescore/MuseScore/blob/master/src/app/internal/commandlineparser.cpp) | Exportar, partes, vídeo; GPL-3 |
| [LilyPond, uso](https://github.com/lilypond/lilypond/blob/master/Documentation/en/usage/running.itely) | PDF, PNG e SVG; GPL-3 |
| [OSMD](https://github.com/opensheetmusicdisplay/opensheetmusicdisplay), [VexFlow](https://github.com/vexflow/vexflow), [abcjs](https://github.com/paulrosen/abcjs), [alphaTab](https://github.com/CoderLine/alphaTab) | Licenças e função |

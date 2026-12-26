# Cor: plano de implementação

Correção e estilização de cor na Edição e no anúncio vertical: as 45 funções das seções 10 e 11 de
`docs/funcionalidades_edicao_casos_de_uso.md`. Quando uma etapa for feita, apague-a aqui no mesmo commit; quando não sobrar
nenhuma, apague o arquivo.

Pedido do usuário (26/12/2026), literal: «Cada ponto acima é uma funcionalidade que eu quero que exista no sistema. Algumas coisas
já tem parcial, quero finalizar.» e «monta o plano de implementação com suas recomendações».

As opções comparadas, com o que cada uma ganha e perde, estão em `artifacts/cor-2026-12/fluxograma/index.html`. Fórmulas, fontes e
medidas estão em `artifacts/cor-2026-12/research_notes/` e `medidas/`, fora do Git e só nesta máquina.

## O que fica decidido

| Assunto | Escolha |
|---|---|
| Motor | Conta própria em C# (`ClipForge.Core/Color`), gravada numa tabela de cor (LUT 3D) de 65 pontos que o FFmpeg aplica |
| Prévia | WebGL2 com a mesma tabela. A página nunca refaz a conta |
| Cor animada | Os controles são interpolados e cada quadro ganha a sua tabela |
| Organização | Lista de camadas em ordem, com máscara, força e modo de mistura. Sem quadro de nós |
| HDR | A gravação HDR vira vídeo comum. Entregar em HDR fica de fora |
| Log | Fórmulas publicadas. O programa sugere e a pessoa confirma, nunca em silêncio |
| Anúncio vertical | A cor nova é opcional. Anúncio sem ela sai com os mesmos filtros de hoje |
| Estilos | São opções com força de 0 a 100%. O programa não escolhe nenhum |

## Regras para todas as etapas

- **Nada antigo muda.** Documento sem o campo novo conserva os bytes, o texto do filtro e a assinatura do resultado. Cada etapa tem
  um teste que prova isso.
- **Os números são a fonte.** O documento guarda controles com nome e a versão da conta (`mathVersion`). A tabela é cache e pode ser
  apagada. Mudar uma fórmula cria outra versão, e a antiga continua disponível.
- **Uma conta só.** O C# gera a tabela. Edição, prévia e anúncio só a aplicam.
- **Precisão até o fim.** A conversão de volta para 8 bits acontece depois da cor, sempre pelo filtro `scale`. O `zscale` muda o
  resultado conforme o número de threads.
- **Valor inválido é recusado**, com mensagem em português. Nunca é ajustado em silêncio.
- **Legenda, título e gráfico não recebem cor.**
- **O agente faz o que a tela faz.** Cada controle aparece em `capabilities`, e a API devolve quadros de antes e depois.

## As etapas

Cada entrega termina em algo que o usuário vê e aprova.

| Entrega | Etapa | Funções prontas | Tamanho | Depende de |
|---|---|---|---|---|
| **A. Correção na Edição** | 1. Motor e contrato | nenhuma ainda | grande | nada |
| | 2. Render e cor animada | 17, pela API | médio | 1 |
| | 3. Tela e prévia ao vivo | +1 = 18 | grande | 2 |
| **B. Entrada e estilos** | 4. HDR e Log | +4 = 22 | médio | 3 e gravações do usuário |
| | 5. Camadas e LUTs | +5 = 27 | médio | 3 |
| | 6. Estilos | +9 = 36 | médio | 5 |
| **C. Anúncio vertical** | 7. O mesmo motor no anúncio | as mesmas 36 | médio | 4 e 6 |
| **D. Onde e automático** | 8. Máscaras | +4 = 40 | grande | 5 |
| | 9. Automático | +2 = 42 | médio | 8 |
| **E. Película e fechamento** | 10. Halo e grão | +2 = 44 | médio | 6 |
| | 11. Color Warper | +1 = 45 | médio | 3 |

As etapas 4 e 5 podem andar juntas depois que o contrato da etapa 1 estiver pronto. A 7 e a 8 também. As outras seguem a ordem.
Se as gravações HDR e Log demorarem, a 5 e a 6 passam na frente, e a 7 entra sem a parte de HDR.

### 1. Motor e contrato

**Funções preparadas (17):** Highlights, Shadows, Whites, Blacks, White Balance, Vibrance, Gamma, Lift, Gain, Offset, RGB Curves,
Luma Curve, Hue vs. Hue, Hue vs. Saturation, Hue vs. Luma, Luma vs. Saturation e Saturation vs. Saturation.

- **Contrato `clipforge.grade` v1**, campo opcional `grade` do acabamento de imagem. Já nasce como lista de camadas, mesmo que a
  tela mostre uma só até a etapa 5. Assim a mudança mais cara não acontece depois.
  - No documento: `version`, `mathVersion` e `layers`.
  - Em cada camada: `id` estável, `type`, `enabled`, `strength`, valores, curvas e quadros-chave.
  - `mask`, `blend`, `input` e `stage` têm lugar previsto. São recusados até a etapa que os implementa.
- **Conta:** exposição e branco em luz linear, com temperatura e matiz por adaptação cromática; Lift, Gamma e Gain pela fórmula de
  vídeo do OpenColorIO; curvas que não passam do ponto marcado (PCHIP); vibrance e curvas de matiz em OKLab, com perda gradual
  de força perto do cinza.
- **Gerador da tabela** e gravador de `.cube`, sem arquivo nem FFmpeg dentro do Core.
- **Confira antes de codificar:** reler na fonte primária cada fórmula das notas, porque parte veio de resumos.

**Arquivos:** `backend/src/ClipForge.Core/Color/` (novo), `Editing/SequenceFinishing.cs`, testes do Core, `docs/index.html#contratos`.

**Pronto quando:**
- controles neutros devolvem a imagem com erro menor que 0,1 nível em 255;
- a tabela difere da conta exata em até 1 nível em 99% das cores de teste;
- as contas batem com valores de referência gravados;
- documentos antigos conservam os bytes.

### 2. Render e cor animada

As 17 funções passam a sair no MP4 da Edição, pela API.

- **Lugar da cor:** o mesmo do `eq` de hoje, antes do fundo desfocado e do encaixe (`FinishVideo`). O trecho sem outro acabamento
  também precisa aceitar a cor (`VideoLayer`).
- **Convivência:** brilho, contraste e saturação antigos continuam como estão. Um trecho usa os antigos ou `grade`; os dois juntos
  são recusados.
- **Cache** da tabela pelo hash dos números e da versão da conta. O hash entra na assinatura do resultado e dos pedaços da
  exportação longa.
- **Cor animada: prove primeiro.** Falta escolher como entregar uma tabela por quadro ao FFmpeg com vários trechos: arquivo
  temporário ou canal do Windows. O `haldclut` só acerta em ponto flutuante ou em RGB de 16 bits empacotado.
- Quadros parados repetem a mesma tabela.

**Arquivos:** `SequenceFinishFilters.cs`, `SequenceRenderPlan.cs`, `SequencePieces.cs`, `SequenceReviewMemory.cs`, um serviço novo
para o cache, `SequenceEndpoints.cs`.

**Pronto quando:**
- a exportação perde no máximo 20% de velocidade sem máscara (medido em teste: 6% em 1080 e 16% em 4K);
- um teste real com o FFmpeg pega o defeito do `haldclut`;
- trecho cortado, aparado e dividido conserva a animação;
- a memória declarada à fila cobre o caso animado;
- dois renders da mesma revisão saem com os mesmos quadros.

### 3. Tela e prévia ao vivo

**Função nova:** Color Wheels.

- **Painel Cor** na Edição: luz e tons, branco com conta-gotas, três rodas, curvas. Cada controle tem campo numérico, zerar e
  teclado. A aparência é a escura já escolhida.
- **Prévia:** o servidor entrega um quadro ou um vídeo leve do trecho sem cor, sempre com etiqueta BT.709. A página aplica a tabela
  com a mesma interpolação do FFmpeg.
- **Antes e depois**, forma de onda e vetorscópio.
- **Sem WebGL2**, a tela avisa e usa o quadro feito pelo servidor.
- O render curto continua como conferência final.

**Arquivos:** `frontend/src/SequenceColor*.tsx` e `sequenceColor*.ts` (novos), `SequenceFinishFields.tsx`, rotas de prévia,
Skill `clipforge-editorial-editing`.

**Pronto quando:**
- a prévia difere do FFmpeg em até 2 níveis em 255;
- a imagem responde ao arrasto em até 100 ms nesta máquina;
- uma gravação real do usuário foi corrigida do começo ao fim na tela, com imagem de antes e depois para ele aprovar.

### 4. HDR e Log

**Funções:** Color Space Transform, Tone Mapping, Gamut Mapping e HDR Grading.

- **Leitura da cor do original** (`ffprobe`), guardada com a mídia. Hoje a Edição não trata HDR.
- **HDR:** conversão própria pela curva BT.2446 A com compressão suave da cor, dentro da tabela, e ajuste de luzes antes da conversão. Se a
  curva não ficar boa em gravação real, a saída é o filtro `scale` em modo perceptual.
- **Log:** Apple Log 1 e 2, S-Log3, V-Log, C-Log 2 e 3, D-Log, F-Log2, LogC3 e LogC4 e Blackmagic. Cada perfil só aparece como conferido depois
  de testado com um arquivo real. D-Log M não tem fórmula pública: pede a LUT do usuário.
- **Projeto antigo com gravação HDR:** nada muda sozinho. A tela mostra que a gravação é HDR e oferece a conversão.

**Pronto quando:** pele, céu e luz forte de uma gravação HDR real passam na comparação lado a lado com o usuário; o resultado não muda com
o número de threads; Log nunca é aplicado sem confirmação.

### 5. Camadas e LUTs

**Funções:** Layer-based Grading, Node-based Grading, LUTs, Technical LUTs e Creative LUTs.

- **Camadas:** ordenar, ligar, renomear, força, modo de mistura e leitura da imagem original (`input: base`), que cobre o uso comum
  dos nós. Camadas sem máscara viram uma tabela só.
- **Alcance:** cor do trecho e cor da sequência inteira.
- **Importar `.cube`:** leitor próprio, que recusa arquivo ruim dizendo a linha. O arquivo do usuário nunca vai direto ao FFmpeg.
  O registro segue o das músicas: hash, licença e autorização.
- **Técnica ou criativa:** a pessoa responde na importação. Conversão feita duas vezes gera aviso. Só a criativa tem força.
- **Exportar** o ajuste como `.cube`, com a lista do que não vai junto.

**Pronto quando:** LUTs com domínio diferente de 0 a 1, `NaN`, linhas a mais e linhas a menos têm teste; uma LUT fundida que erra mais
que o limite roda separada; camadas sem máscara custam o mesmo que uma.

### 6. Estilos

**Funções:** Cinematic Grading, Split Toning, Teal and Orange, Bleach Bypass, Sepia, Duotone, Color Isolation, Film Fade e Film
Emulation.

- Cada estilo é um tipo de camada, com poucos números editáveis e força.
- **Film Emulation** usa um modelo próprio de negativo e cópia. Sem nome de marca de filme, e descrito como «inspirado em película».
- **Estilos do usuário:** salvar um ajuste com nome e reaproveitar. Os aprovados entram na biblioteca.
- A proteção de pele por cor é uma ajuda. A confiável vem com a máscara, na etapa 8.

**Pronto quando:** cada estilo tem uma folha de antes e depois em gravações reais do usuário, com tons de pele diferentes, e ele aprovou;
com força 0 a imagem é a original.

### 7. O mesmo motor no anúncio vertical

- **Ponte:** um programa pequeno de linha de comando em C# recebe o ajuste e grava a tabela. O `build.py` roda sem a API, então não
  pode depender dela. Uma cópia da conta em Python criaria uma segunda verdade.
- **Contrato:** `grade` do `edit.json` aceita também um `clipforge.grade`. Os pontos de partida atuais, `lotus-dark` incluído,
  continuam iguais.
- **HDR novo** só quando o anúncio pedir.
- **Um lugar só decide:** prévia, folhas, recorte da pessoa, luz da sala 3D e QC usam hoje `grade_filter` e `TONEMAP_HDR`. Todos passam
  pela mesma escolha.

**Arquivos:** `backend/tools/ClipForge.Color` (novo), `verticalad/scripts/comum/adlib.py`, `montagem/build.py`, `material/sheet.py`,
`recorte/matte.py`, `scene3d/person/colour.py`, a leitura do `edit.json` no Core e a Skill `clipforge-vertical-ad`.

**Pronto quando:** um anúncio aprovado, refeito, sai com os mesmos comandos; o mesmo ajuste dá a mesma cor na Edição e no anúncio.

### 8. Máscaras

**Funções:** Power Windows, Color Qualifier, Selective Color Correction e Skin Tone Correction.

- **Janelas:** elipse, retângulo, polígono e degradê, com borda suave. O C# desenha uma vez, e o render e a prévia usam a mesma
  imagem. A janela fica presa à gravação, não à tela.
- **Seguir o rosto:** usa o detector que a Edição já tem e grava quadros-chave comuns, com as falhas marcadas.
- **Qualifier:** faixas de matiz, saturação e luz viram máscara, que é limpa e suavizada.
- **Pessoa:** leva o recorte do anúncio (RVM) para a Edição, como trabalho da fila. Nenhum modelo novo.
- **Pele:** primeiro o branco, depois um deslocamento pequeno e igual para a tomada. Nunca clareia nem escurece pele sozinho.

**Pronto quando:** janela, faixa de cor e pessoa combinam entre si (somar, tirar, cruzar); a prévia mostra a máscara; o custo por
máscara foi medido na exportação e aparece na estimativa.

### 9. Automático

**Funções:** Auto Color Correction e Color Match.

- Mede a tomada uma vez e propõe números nos controles. A pessoa aceita, muda ou descarta. Nada recalcula por quadro.
- **Match:** compara regiões iguais (pele com pele, parede com parede), marcadas à mão ou pelas máscaras. Avisa quando as tomadas
  não têm nada em comum para comparar.
- O aviso de cor destoante do anúncio passa a oferecer a correção.

**Pronto quando:** em pares reais do usuário, a diferença entre as regiões cai pelo menos pela metade, e uma tomada que já combinava
não piora.

### 10. Halo e grão

**Funções:** Halation e Film Grain.

- **Halo:** antes do estilo, em luz linear e tamanho reduzido. Não usa o desfoque padrão do FFmpeg, que sai em losango.
- **Grão:** placa própria com semente fixa, depois do estilo e antes das legendas. O ponto de partida é suave, por causa do tamanho
  do arquivo.
- A placa e o halo seguem o mesmo quadro na prévia e no render.

**Pronto quando:** o mesmo pedido dá os mesmos quadros com outro número de threads; o aumento do arquivo aparece antes de exportar.

### 11. Color Warper e fechamento

- **Color Warper:** malha circular de matiz e saturação que não deixa uma cor dobrar sobre outra.
- Revisão do conjunto por um agente que não escreveu o código e uma rodada `--full`.
- As duas listas de `docs/funcionalidades_edicao_casos_de_uso.md` perdem a marca de parcial.

**Pronto quando:** as 45 funções foram usadas na tela e pela API.

## Riscos

| Risco | Como tratar |
|---|---|
| Tabela por quadro com vários trechos no Windows | Primeira tarefa da etapa 2, antes do resto |
| Máscara pesar na exportação | Medir na etapa 8; máscara desenhada em tamanho reduzido quando a borda permite |
| Dois ajustes de cor no mesmo trecho (o antigo e `grade`) | Recusar os dois juntos; a tela nova só escreve `grade` |
| Notebook sem placa de vídeo boa | Medir a prévia nele na etapa 3; o quadro do servidor é a saída |
| FFmpeg mudar de versão | Os testes reais ficam na suíte e acusam a mudança |

## O que espera o usuário

| Quando | O quê |
|---|---|
| Antes da etapa 1 | O ok a este plano |
| Etapa 1, opcional | Autorizar baixar o OpenColorIO (cerca de 4 MB, licença BSD-3) só para conferir as contas nos testes |
| Etapa 4 | Uma gravação HDR do celular e, se usar, uma em Log. Os 61 vídeos desta máquina são todos comuns |
| Etapa 9 | Um par de tomadas ou câmeras com cores que não combinam |
| Fim de cada entrega | Ver o antes e depois e aprovar |

## O que fica de fora

- **Entregar em HDR.** Pede outra prévia, outro caminho para as legendas e uma tela HDR para aprovar.
- **Quadro de nós.** O documento pode virar grafo depois sem perder nada.
- **Cor em B-roll e em imagens inseridas.** O contrato delas é outro. Entra se o usuário pedir.
- **Modelos novos** (MediaPipe, SAM 2.1) e redes neurais de Color Match.
- **LUTs de fabricante ou de pacote** dentro do programa.
- **Detalhe local em Highlights e Shadows** (máscara guiada). Entra se a curva global não bastar em gravação real.

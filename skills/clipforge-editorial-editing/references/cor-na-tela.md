# Cor na tela

Use quando o usuário quiser corrigir a cor de um trecho ou da sequência inteira, converter uma gravação HDR ou Log, ou usar estilos e LUTs. As contas e os limites estão em [Ajuste de cor](../../../docs/index.html#cor); o painel, em [Painel Cor na Edição](../../../docs/index.html#cor-tela).

Conteúdo: abrir o painel · HDR ou Log · ordem que ajuda · só uma parte da imagem · automático · halo e grão · cor que muda no tempo · avisos · estilos e LUTs · copiar · exportar · conferir.

**O estilo é do usuário.** Mostre opções lado a lado e espere a escolha. Nunca aplique um estilo por conta própria nem diga que um deles é o certo.

## Abra o painel

Na área **Cor**, escolha o trecho, ou **Abrir a cor do vídeo** para uma cor por cima de todos. A do vídeo não alcança legendas, títulos, gráficos nem B-roll. A imagem é a da gravação, antes do recorte e do encaixe. Nada muda no vídeo até **Gravar nova versão**. Com outras mudanças esperando, o botão é **Juntar às mudanças**, e quem grava é **Aplicar**.

## Gravação HDR ou Log

Quando o arquivo pede conversão, um aviso aparece no alto da aba **Ajuste**, com o motivo. Em Log, pergunte ao usuário qual perfil estava ligado na câmera e escolha esse. **Converter os N trechos** põe a conversão em todos os da mesma gravação. Converta antes de qualquer outro ajuste. Se o arquivo é Log e não avisou, abra **A gravação é Log?**.

## Uma ordem que ajuda

1. **Branco.** Com o **Conta-gotas do branco**, aponte algo que devia ser cinza ou branco na cena. Pele, céu e luz estourada não servem: a tela recusa ou a cor vira.
2. **Luz.** Exposição, contraste, altas-luzes e sombras. Olhe a forma de onda e o aviso de luzes e sombras cortadas. O que já veio estourado na gravação não volta.
3. **Rodas e curvas.** Para o que os controles simples não resolvem. Toda roda e toda curva tem campos numéricos.
4. **Estilo**, se o usuário pedir: **Adicionar camada**. A **força** diminui o efeito, e **Ler a imagem original** faz a camada ignorar as de cima, menos a conversão.

Compare com **Dividir** e com **Sem a cor**, e veja o trecho inteiro em **Ver em movimento**: uma cor boa num quadro pode ser ruim no seguinte.

## Mudar só uma parte da imagem

Na camada, abra **Onde esta camada age (Mask)**. O resto da imagem fica como está. Só na cor de um trecho: a da sequência inteira não aceita. Para outra parte da imagem, use outra camada.

| O usuário quer mudar | Escolha |
|---|---|
| O rosto | **Rosto, seguido sozinho**. Com mais de um rosto, ponha uma **Janela redonda** no certo e use **Seguir o rosto desta janela** |
| Uma roupa ou objeto de cor própria | **Faixa de cor** e aponte a cor na imagem. Se pegar algo parecido em outro canto, **Juntar outra parte**, uma janela, com **Cruzar** |
| O fundo | **Pessoa recortada** com **Pelo avesso** |
| Uma placa, uma tela, o céu | **Janela reta**, **Janela de pontos** ou **Passagem suave** |

1. Desenhe a janela na imagem; depois arraste-a, ou use as setas nas alças.
2. Abra **Ver a máscara**: branco é onde a camada age. Só então mexa na cor.
3. Depois de seguir um rosto, confira alguns quadros. Vá a cada intervalo de **O rosto não foi visto** e, se precisar, mova a janela ali: isso grava um quadro-chave.
4. Confira a borda em **Ver como sai no vídeo**. A da prévia é aproximada.

Seguir o rosto e recortar a pessoa vão para a fila da máquina; a tela diz antes quanto levam, e dá para cancelar. O recorte é feito uma vez por trecho.

## Automático: o programa propõe, o usuário aceita

Em **Ajuste → Automático**. Converta HDR ou Log antes. Nada muda até **Aceitar**, que cria uma camada comum.

| Botão | Para quê | O que marcar |
|---|---|---|
| **Corrigir (Auto Color)** | Branco, luz e véu cinza, em um ou vários trechos | Opcional: algo branco ou cinza, se a luz for colorida |
| **Igualar (Color Match)** | Levar trechos à cor de outro, que o usuário diz que está certo. Com duas câmeras, escolha **Em outro projeto**, que é só lido | De duas a seis coisas paradas, vistas nos dois. **Com gente, marque também a pele**: sem isso o todo pode melhorar e o rosto piorar |
| **Acertar a pele** | Pele esverdeada ou amarelada | A pele; se houver, um branco e a **mesma pessoa** em outro trecho, deste projeto ou de outro. Diga onde ela pode mudar: na pessoa inteira, só no rosto ou numa janela já desenhada, que é a escolha certa com dois rostos |

Marque testa ou bochecha, sem sombra dura nem brilho. Diga **São pessoas diferentes** quando forem: a pele delas fica fora da conta.

Antes de aceitar, leia as notas ao usuário, olhe a pele em **Com a proposta** e **Como está**, e confira **Quanto mudou**. Um número pode ser mudado ali mesmo. **Desfazer** tira a proposta de todos os trechos de uma vez.

| Resposta | O que fazer |
|---|---|
| Nada a mudar | É uma boa resposta. Leia a nota: ela pode pedir uma marca |
| Não dá para comparar | Os enquadramentos são diferentes. Marque a mesma coisa nos dois |
| Falta converter | **Converter e medir de novo**, ou escolha a câmera em Log |
| A gravação pode ser Log | Pergunte ao usuário antes de aceitar; se for, converta |
| A proposta parou antes | Aproximar mais deixaria os pretos cinzentos, as sombras fechadas ou as luzes estouradas. Mostre a imagem; não aumente os números para compensar |
| Falta converter a gravação do outro projeto | Abra o projeto dela pelo aviso, converta, grave e use **Já gravei: ler de novo** |
| A do outro projeto parece Log | Pergunte ao usuário. Se for, converta lá; se não for, marque **Quem gravou disse que não é Log** |
| Não deu para medir | Leia o motivo e use **Medir de novo** |

## Halo e grão de filme

Em **Ajuste → Acabamento de filme**, no trecho ou na sequência inteira. São opção do usuário: não ligue por conta própria.

- **Halo** é um brilho avermelhado em volta das luzes fortes. O do trecho e o da sequência se somam.
- **Grão** é a textura do filme. Só vale um: o do trecho toma o lugar do da sequência, e **Este trecho sempre sem grão** tira os dois.
- A prévia ao vivo não mostra nenhum dos dois, nem parada nem em movimento, e a tela avisa. Pause e use **Ver como sai no vídeo**; para o grão, **Tamanho real**.
- O grão aumenta o arquivo. Leia o aviso ao usuário antes de gravar; em **Revisar**, **Exportar** mostra o tempo e o tamanho previstos.
- Se a cor for recusada com o halo ligado, uma camada lê a imagem original depois de uma correção. Desmarque **Ler a imagem original** nela ou desligue o halo.
- Um estilo salvo leva os dois junto, e pode ter só eles.

## Cor que muda ao longo do trecho

O losango ao lado do controle cria o primeiro quadro-chave. Vá a outro quadro e mude o valor: a tela grava outra chave ali.

## O que os avisos querem dizer

| Aviso | O que fazer |
|---|---|
| O trecho usa brilho, contraste ou saturação antigos | Os dois jeitos não andam juntos. Passar para o novo começa do zero e a cor não fica igual: confirme com o usuário |
| Cor recusada: a imagem mostra a última aceita | Leia o motivo no controle marcado. Na malha de cor, leve mais vizinhos junto ou volte à última aceita |
| Uma camada marcada como **recusada** | **Ir para a camada** mostra qual é. Uma LUT técnica não aceita mistura, imagem original, força nem máscara |
| Refinando a cor… | A imagem já serve para escolher; a conversão exata chega em um instante |
| Sem prévia ao vivo | O computador ou o navegador está sem WebGL2. A cor continua certa, feita pelo servidor, só que mais devagar |
| Em movimento, o halo, o grão ou uma camada não aparece | A prévia ao vivo não desenha halo nem grão, nem, com o vídeo andando, a camada cuja máscara muda a cada quadro. Pause e use **Ver como sai no vídeo**, ou gere a prévia do trecho |
| O painel pergunta antes de gravar, juntar às mudanças ou fechar | Há proposta sem aceitar, medida em curso ou rosto sendo seguido, e isso fica de fora. Leia ao usuário e espere a resposta |
| Falta recortar a pessoa | **Recortar a pessoa**, na máscara da camada |
| É mais curto que a animação da cor | A cópia para esse trecho não cabe. Copie uma cor parada ou ajuste as chaves |

## Estilos e LUTs

Na aba **Estilos e LUTs**:

- **Guardar** salva o ajuste atual com o nome que o usuário der. **Somar às camadas** e **Trocar as camadas** copiam o estilo para cá; mudar o estilo depois não muda vídeo nenhum.
- **Importar um arquivo .cube** pergunta quem fez, a licença, a autorização, se é técnica ou criativa e o que ela espera e entrega. Responda com as palavras do usuário e use «Não sei» quando ele não souber.
- **Retirar** esconde da lista. Vídeo salvo não muda.

## Copie para outros trechos

Na aba **Copiar e exportar**, em **Copiar esta cor para outros trechos**, marque os trechos antes de gravar. A cor deles é trocada, não somada. Trechos gravados com outra luz pedem conferência um a um. Uma janela vai junto, no mesmo lugar da imagem: confira se ela cai no rosto ou no objeto certo.

## Leve a cor para outro programa

Em **Exportar .cube**, leia ao usuário o que fica de fora. Uma camada com janela ou pessoa não cabe no arquivo: desligue-a ou tire a máscara. Com LUT importada, só marque a confirmação da licença depois de ele dizer que ela deixa repassar.

## Confira antes de entregar

A prévia serve para escolher. Antes de entregar, use **Ver um instante** ou **Exportar**, em **Revisar**, e compare nos mesmos pontos.

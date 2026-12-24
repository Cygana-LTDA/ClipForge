# Tela deitada

Tudo o que vale na vertical vale aqui: portões, roteiro, elenco, lugares, efeitos e som. Esta página traz só o que muda. A API está em
`pixelstudio/README.md`, seção «Formato da tela».

## Escolher o formato

O formato segue o lugar onde o vídeo vai passar, e quem decide é o usuário. Em pé: Reels, Shorts, TikTok. Deitado: vídeo comum do YouTube, tela de TV ou de reunião, cena
para a produção narrativa. Se ele não disse, é vertical. Não vire regra do canal: a próxima história pergunta de novo.

- `novo.py ... --formato horizontal` abre a pasta; o `projeto.json` dela guarda a escolha.
- Pasta que já tem desenho ou vídeo não troca de formato. Para as duas versões, abra duas pastas: roteiro e falas se copiam; câmera, posições e textos se refazem.

## As duas lentes

Cada lugar já abre com a dele; o plano só diz a lente quando quer a outra.

| Lente | Onde é a de partida | Pessoa em pé a 3,6 m | Trocar num plano |
|---|---|---|---|
| **De perto** (`f=335`) | salas de marca e lugares fechados | uns 60% da altura | aberta: `camera=dict(f=252, hz=100)` |
| **Aberta** (`f=252`) | praia, ruas, galpão, pátio, terraço e padaria | uns 45% da altura | de perto: `camera=dict(f=335, hz=90)` |

A lente é escolha de cada plano. De perto num lugar aberto, podem sair de cena letreiro, telhado e copa. Para meio corpo, chegue com `z` (`camera=dict(z=1.5)`), sem trocar de lente.

## Encenar na largura

- Há espaço dos lados: três pessoas cabem de corpo inteiro. Quem anda atravessa a tela em mais tempo, e a câmera pode ir junto (`x=` com quadros-chave).
- O vazio dos lados também conta: preencha com ação, deixe vazio de propósito ou chegue mais perto.
- Virar a câmera (`giro` até uns 20°) e o contraplano (`giro=180, z=3.2`, em lotus, pixel, atomx e shiva) funcionam como na vertical. No contraplano, quem está a menos de uns 3,4 m da câmera perde os pés.

Casos em que algo sai cortado ou coberto:

| Situação | O que fazer |
|---|---|
| Pessoa na frente da mesa da `casa` ou do balcão da `floricultura` perde os pés | lente aberta naquele plano, ou a pessoa atrás do móvel |
| `casa` com a câmera em `z=0` e `x` perto de `.5`: a cortina da janela da frente cobre meia tela | `z=.3` ou mais |
| `atomx` com a câmera em `x=-.5` mostra o gaveteiro cortado na borda | outro `x`, ou `giro` |
| Enquadramentos fechados da sala da Cygana (`CAMERAS`) cortam os pés | são planos de meio corpo: para os pés, use os abertos |
| Efeito `aviao` cobre o rosto em plano médio | plano aberto, ou pessoa mais para o lado |

## Textos

O vídeo diz as mesmas coisas, e o estúdio calcula o lugar. Não copie `x`, `y` nem `larg` de uma história vertical.

- **Letra:** o dobro dos pixels, para ser lida num celular deitado.
- **Legenda:** embaixo, no meio, até duas linhas. Se ali estiver o rosto de quem aparece durante a fala, ela procura outra altura.
- **Balão:** ao lado do rosto, sem cobrir rosto, mão nem legenda; acompanha quem anda. Até uns 85 caracteres.
- **Close:** queixo acima da legenda; dois closes no mesmo plano dividem a largura.
- **Celular e papel:** celular deitado; papel comprido em duas colunas.

## O que é recusado

O comando para antes de desenhar e diz o que fazer: texto, balão, palavra, papel ou mensagem que não cabe; peça sem arranjo para a tela deitada; vídeo longo demais; pasta com dois
formatos. Encurte o texto ou divida em dois; não force o tamanho.

## Vídeo longo

- Até 20 minutos; a vertical não tem esse limite.
- Dez minutos de vídeo pedem cerca de 27 minutos de desenho. É estimativa, a partir de 3 minutos medidos com a máquina ocupada: diga isso ao usuário.
- Interrompido, o `final` continua de onde parou: rode o mesmo comando de novo.
- Mostre em partes antes do `final` (`previa <de> <até>`): refazer um plano custa só aquele plano.

## Cena para a produção narrativa

A cena entra num projeto da produção narrativa como material de vídeo, em 1920 × 1080, sem corte nem barra. Faça-a **sem som** (o `final` já sai mudo) e **sem legenda**
(`legenda=False` no plano): a voz e a legenda são da narrativa. O pé da imagem, onde a legenda dela entra, fica sem nada essencial.

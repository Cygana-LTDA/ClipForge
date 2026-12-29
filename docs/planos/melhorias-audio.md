# Áudio: o que vem primeiro

Escolha a dedo, pelo uso real. O usuário decidiu em 28/12/2026: «vamos escolher a dedo quais adicionar primeiro e priorizar essa
modularização do sistema de audio», e, sobre o resto da pesquisa, «todas serão feitos ainda, mas, dps conforme necessidade».

- **Este arquivo** é o plano: a mudança para um módulo só, seis funções depois dela e sete que esperam a vez.
- **A pesquisa inteira** está em `docs/planos/audio/` e continua valendo: 477 itens, com as formas de fazer cada um.
- **Para ler na tela:** `docs/planos/audio/prioridade.html` e `docs/planos/audio/pesquisa.html`. São retratos de 28/12/2026. Se divergirem, vale este arquivo.

Nada foi construído. Começar cada etapa depende do ok do usuário. Item feito sai daqui e de `docs/pendencias.md` no mesmo commit.
Tamanho é estimativa de trabalho de agente com testes, não medida: P até um dia, M alguns dias, G semanas.

## De onde saiu a escolha

Foram lidos os registros de produção da Lotus (cerca de 24 vídeos verticais, 5 carrosséis e 2 apresentações), do Content Creation (7 clipes,
2 aberturas, 4 peças prontas e 1 em produção) e os três vídeos em pixel art que já têm som. Uma função entrou na frente quando fez falta numa
peça de verdade, ou foi pedida pelo usuário, e ainda não existe onde a peça é feita.

- **Mais usado:** volume final certo, música embaixo da fala, escolher a música de ouvido.
- **O que mais faltou:** efeito sonoro na hora certa. Na Lotus, um programa de sons foi escrito fora do ClipForge e copiado de uma peça para outra.
- **Trabalho manual que se repetiu:** montar versões de som para comparar. Aconteceu em «Casa comigo?», «Não pisca» e «Como funciona um HD?».
- **Sem nenhum uso nem pedido achado:** compor nota por nota, criar timbre, som de jogo, tocar ao vivo, canto e música por IA.

Limite da conta: vem de notas e código, e ninguém ouviu nada. Pedido feito só em conversa, sem registro, não aparece.

## Primeiro: a mudança para o módulo

| Item | O que fazer | Pronto quando | Tam. |
|---|---|---|---|
| S1 | Conferidor de ligações do sistema inteiro. As ligações de hoje entram como dívida, e nenhuma nova passa. Regras em `docs/planos/modularidade-geral.md` | Uma ligação inventada reprova, e a lista de hoje passa | M |
| S2 | Mover todo o áudio para `audio/`, `Core/Audio`, `Services/Audio` e `frontend/src/audio`, em dez lotes: `docs/planos/audio/A2-plano-da-mudanca.md`. Uma branch, uma entrada na `main` | Todo som sai igual ao de antes, amostra por amostra, e o conferidor fecha a lista do áudio | G |

As funções abaixo nascem dentro do módulo. Fazer alguma antes da mudança criaria mais um lugar para mover.

## Depois: as seis escolhidas, nesta ordem

| Item | O que você passa a conseguir | Onde fez falta | Já existe em | Itens da pesquisa | Tam. |
|---|---|---|---|---|---|
| S3 | **Todo vídeo sair no mesmo volume, sem estouro.** Uma tabela só de alvos, e o arquivo pronto é medido e refeito se passar | Todas as peças com som, mais de 40. Hoje a Edição entrega em −16 ou −14, e só mede depois de exportar | Cada módulo, com valores próprios | C079, C080 | M |
| S4 | **Comparar versões de som e trocar só o som.** Um comando recebe o vídeo e as trilhas, iguala o volume, copia a imagem e guarda o sim ou o não | Três vídeos em pixel art, os carrosséis (3 a 5 prévias cada) e o DataSound, que refez 1.185 quadros iguais só para trocar o som | Anúncio, só para a música | G067, G089, G090, G093 | M |
| S5 | **Ouvir no Acervo antes de escolher.** Botão de tocar em cada som e música | A escolha é sempre de ouvido, e a tela só mostra o nome | — | G086 | P |
| S6 | **Pôr efeito sonoro na hora certa** na animação, na Edição e no carrossel, com uma família de sons de tela pronta | Seis peças: em quatro o som foi feito à mão por fora, e em duas ficou de fora. Está previsto em outras | Anúncio e pixel art | F075, e a faixa de efeitos, que não tem item | M por módulo |
| S7 | **O som entrar antes da imagem ou continuar depois dela,** com passagem suave (J e L), na Edição | Pedido do usuário, deixado em 25/12 para a próxima etapa | — | B004; J e L não têm item próprio | M |
| S8 | **Música do tamanho do vídeo, com a virada no ponto certo,** refeita quando o corte muda, na Edição e no carrossel | Um vídeo pediu três músicas por mudar de duração, e uma faixa curta encolheu os cards abaixo do tempo de leitura | Anúncio e pixel art | E093, E094, E096, E097 | M |

**Por que esta ordem.** S3 vale para todos os vídeos. S4 e S5 vêm cedo porque toda aprovação de som é de ouvido, e as outras funções vão usá-las
para mostrar o antes e o depois. S6 é a maior falta. S7 é o pedido do usuário que está esperando. S8 já funciona no anúncio, onde a música é mais usada.

### Regras e provas de cada uma

- **S3 muda o som de hoje.** Vale só para vídeo novo, e o usuário ouve o antes e o depois antes de valer. Resolve junto a pendência 119. Prova: medida no
  arquivo final, com fala e com música, em cada módulo.
- **S4 não toca na imagem.** Prova: a soma de verificação da imagem é a mesma antes e depois. Resolve a pendência 258.
- **S5** toca o arquivo do acervo, sem criar cópia. Som feito por código é gerado uma vez e guardado.
- **S6** prende o efeito a uma cena, a uma palavra ou a um segundo. Se o corte muda, o efeito vai junto. Sem o campo novo, o som sai idêntico ao de hoje.
  Prova: o ataque do som de 0 a 40 ms antes da imagem, medido no MP4. Resolve a parte de som da pendência 190.
- **S7** segue o que a pendência 160 já define, com o critério de pronto. A 106 se decide junto.
- **S8** refaz a música feita por código e nunca estica o áudio. Música pronta é cortada em compasso inteiro. A aprovação continua valendo quando só o comprimento
  muda? É pergunta para o usuário na hora de fazer.

### Consertos pequenos, no mesmo caminho

- **S9. A música some sem aviso** no pixel art quando o último trecho termina em «segue» (pendência 255). Já fez perder uma rodada de trilha. P.
- **S10. O carrossel recusou música do tamanho exato do vídeo,** segundo as notas da Lotus, que passaram a deixar 0,8 s de sobra. Pelo código, o tamanho
  exato passaria (`MotionStore.cs:128`); a causa pode ser o arredondamento da duração. Conferir, e entrar com a S8. P.

## Esperam a vez, com o sinal que chama cada uma

| Item | Função | Entra quando | Já existe em | Itens da pesquisa |
|---|---|---|---|---|
| S11 | Saber de onde veio a música e em que conta pode ser usada | Antes de publicar peça com música do banco | Em parte, no anúncio e na Edição | G098, G099, G100 |
| S12 | Juntar câmera, tela e microfone pelo som, na Edição | Na próxima gravação com câmera separada. Levar junto o ajuste fino contra eco de sala | Anúncio | B008, B009 |
| S13 | Voz difícil no anúncio: limpador, e cada fala no mesmo volume | Na próxima gravação com barulho ou alguém falando ao fundo | Edição | C012, C022, C026 |
| S14 | Som de lugar que some e volta, e silêncio marcado | Quando uma animação ou edição tiver cena em lugar. Usa a faixa da S6 | Pixel art | F072, B005, G035 |
| S15 | Vídeo que emenda no começo, com som sem buraco (pendência 254) | No próximo vídeo contínuo | À mão, no HD | D019 |
| S16 | Ouvir como sai no celular e em uma caixa só | Na próxima peça com som grave, ou no piloto de terror | — | C060, C089 |
| S17 | Cortes e imagem na batida, na Edição | Quando um vídeo da Edição pedir corte no ritmo | Carrossel e anúncio | D001, D002, D015 |

## O resto da pesquisa

Nada foi descartado além dos 14 itens que a própria pesquisa não recomenda. Quando um pedido precisar de uma função, procure em
`docs/planos/audio/pesquisa.html`, passe o item para uma das tabelas acima e siga o fluxograma dele.

| Grupo | O que chama |
|---|---|
| Efeitos de voz e de estilo, conserto de gravação, eco de sala | Uma gravação com o defeito, ou um roteiro que peça o efeito |
| Mesa de som completa, gravar pelo programa, ouvir enquanto mexe | A Edição virar o lugar principal da montagem |
| Compor nota por nota, acordes, partitura, canto | Uma peça que peça tema próprio além do que o pixel art já compõe |
| Criar timbre, instrumentos gravados, passos, clima, motores | Um roteiro que peça um som que o acervo não tem |
| Som de jogo e pacote para programa de jogo | Existir um jogo que use o ClipForge |
| Música e efeitos por IA | Decisão do usuário sobre licença e download |

**Já atendido, não refazer:** música embaixo da fala, tratamento e limpador de voz na Edição, lugar e distância da voz no pixel art, e gráfico que vira som.

**Não é daqui:** narração e vozes novas estão em `docs/planos/melhorias-voz-clonada.md` e em `docs/pendencias.md`.

## Caminhos das seis escolhidas

Cada caminho começa em P1. O texto segue a forma da pesquisa, e a página desenha o fluxograma a partir dele. As colunas da opção são: nome, como, licença,
tamanho, roda aqui e custo.

### S3. Volume igual em todo vídeo
`Caso de uso:` o vídeo está pronto e precisa sair no volume das redes.
`Itens:` C079, C080
- `P1. O arquivo vai direto para a rede social? → sim: P2 / não, é uma etapa: OPÇÃO C`
- `P2. Depois de comprimido, o pico passou do teto? → não: OPÇÃO A / sim: OPÇÃO B`
- `OPÇÃO A (recomendada): Um ganho só, pela tabela comum | mede a mistura e aplica o alvo do destino | nossa | P | sim | nada`
- `OPÇÃO B (recomendada quando estoura): Medir o MP4 e refazer | baixa o teto e comprime de novo, sem o recurso que cria o estalo | nossa | P | sim | mais uma passada de som`
- `OPÇÃO C: Volume de etapa | valor próprio, com nome próprio na mesma tabela | nossa | P | sim | nada`

### S4. Versões de som
`Caso de uso:` há mais de um som para o mesmo vídeo, ou só o som mudou.
`Itens:` G067, G089, G090, G093
- `P1. A imagem mudou? → não: P2 / sim: OPÇÃO D`
- `P2. É para escolher entre versões? → sim: P3 / não, só trocar: OPÇÃO A`
- `P3. A pessoa deve saber qual é qual? → sim: OPÇÃO B / não: OPÇÃO C`
- `OPÇÃO A (recomendada para trocar): Copiar a imagem e pôr o som novo | um comando do módulo, com nome novo | nossa | P | sim | nada`
- `OPÇÃO B (recomendada para escolher): Um MP4 por versão, no mesmo volume | com e sem música, se pedido; guarda a escolha e o motivo | nossa | M | sim | espaço em disco`
- `OPÇÃO C: Página que troca sem dizer o nome | botões A e B no mesmo instante do vídeo | nossa | P | sim | uma página a mais`
- `OPÇÃO D: Render normal | a imagem nova precisa ser feita | já temos | – | sim | tempo de render`

### S5. Ouvir no Acervo
`Caso de uso:` a pessoa quer escolher um som ou uma música de ouvido.
`Itens:` G086
- `P1. O som já existe em arquivo, sem depender de código? → sim: OPÇÃO A / não: OPÇÃO B`
- `OPÇÃO A (recomendada): Botão de tocar na ficha | toca o arquivo local, sem copiar | nossa | P | sim | nada`
- `OPÇÃO B (recomendada para som por código): Gerar uma vez e guardar | a primeira escuta espera, e as outras são na hora | nossa | P | sim | espaço em cache`

### S6. Efeito sonoro na hora certa
`Caso de uso:` algo acontece na tela e precisa de som.
`Itens:` F075
- `P1. O som já está no acervo? → sim: P2 / não: OPÇÃO D`
- `P2. Onde a peça é feita? → animação: OPÇÃO A / Edição: OPÇÃO B / carrossel: OPÇÃO C`
- `OPÇÃO A (recomendada para animação): Faixa de efeitos no documento | cada efeito preso a cena, palavra ou segundo | nossa | M | sim | versão nova do contrato`
- `OPÇÃO B (recomendada para Edição): Faixa de efeitos na sequência | anda com o corte e tem volume próprio | nossa | M | sim | versão nova do contrato e tela`
- `OPÇÃO C (recomendada para carrossel): Misturar antes num arquivo só | música e efeitos viram a trilha única que ele já aceita | nossa | P | sim | mudar efeito pede nova mistura`
- `OPÇÃO D: Criar e guardar no acervo | família de sons de tela por código, ou gravação com licença | nossa | P | sim | o usuário ouve e aprova`

### S7. O som antes ou depois da imagem
`Caso de uso:` dois trechos se encontram num corte e o som não deve mudar junto com a imagem.
`Itens:` B004
- `P1. Há gravação sobrando antes ou depois do corte? → sim: P2 / não: OPÇÃO D`
- `P2. O que o som deve fazer no corte? → entrar antes: OPÇÃO A / continuar: OPÇÃO B / cruzar: OPÇÃO C`
- `OPÇÃO A (recomendada): Som entra antes, corte em J | um campo na emenda: quanto antes | nossa | M | sim | conferir se repete palavra`
- `OPÇÃO B (recomendada): Som continua, corte em L | um campo na emenda: quanto depois | nossa | M | sim | conferir se repete palavra`
- `OPÇÃO C (recomendada): Passagem suave | os dois sons se cruzam sem buraco de volume | nossa | M | sim | exige sobra gravada`
- `OPÇÃO D: Recusar e explicar | mensagem com quanto falta; o corte fica como está | nossa | P | sim | nada`

### S8. Música do tamanho do vídeo
`Caso de uso:` a música precisa caber no vídeo e virar no momento certo.
`Itens:` E093, E094, E096, E097
- `P1. A música foi feita por código aqui? → sim: P2 / não, é pronta: P3`
- `P2. O corte mudou depois? → não: OPÇÃO A / sim: OPÇÃO B`
- `P3. Cortar em compasso inteiro resolve? → sim: OPÇÃO C / não: OPÇÃO D`
- `OPÇÃO A (recomendada): Marcar os pontos e achar o andamento | a virada cai no ponto mais importante | nossa | P | sim | nada`
- `OPÇÃO B (recomendada quando o corte muda): Refazer com os pontos novos | entram ou saem compassos, sem esticar o áudio | nossa | M | sim | ouvir de novo`
- `OPÇÃO C (recomendada para música pronta): Cortar em compasso e baixar no fim | o que o carrossel já faz, também na Edição | nossa | M | sim | depende de achar bem a batida`
- `OPÇÃO D: Escolher outra faixa | busca por duração e andamento no acervo | nossa | P | sim | nova escolha de ouvido`

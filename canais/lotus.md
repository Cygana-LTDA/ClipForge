# Canal: Lotus Squad e braços

- **Id:** `lotus` (a marca do vídeo é `lotus`, `pixel`, `atomx`, `shiva`, `irisac` ou `cygana`) · **Idioma:** pt-BR
- **Fonte:** repositório `lotus-brain` do usuário (peça o caminho se não o achar), só para leitura. Atualize com `git pull --ff-only` se a árvore estiver limpa.

Perfil opcional: leia só quando o pedido for da Lotus Squad ou de um braço dela. O que está aqui é ponto de partida, e o usuário pode
pedir outra coisa.

## O que ler na fonte

| Assunto | Onde |
|---|---|
| Marca, tom de voz e slogans | `wiki/marca/lotus-squad.md` |
| Serviço e limites da marca do vídeo | `wiki/servicos/<braço>.md` |
| Pautas e campanhas | `marketing/`, inclusive `referencias-de-video-curto.md` |
| O que funciona em vídeo curto | `wiki/marketing/formatos-de-video-curto.md`, `viralizacao-de-video-vertical.md` |

A base tem material comercial e fichas de cliente: use só o que é de marca e marketing, e não traga dado de cliente para cá.

## Para quem

Donos e equipes de empresas que dependem de tecnologia e não querem ouvir tecniquês. A história mostra um problema do dia a dia deles; a marca ajuda, sem ser
o assunto.

## Tom

Próximo, seguro e humano. Humor de situação, com carinho por quem tem o problema.

| Marca | Jeito | Slogan |
|---|---|---|
| Lotus Squad | Junta todo mundo numa conversa só | Tecnologia com propósito |
| Pixel | Calma, um passo por vez | Pequenos detalhes, grandes soluções |
| AtomX | Precisa e caprichosa | O X da questão |
| Shiva Labs | Transparente e cuidadosa | Cuidado dos deuses |
| IRISAC | Direto, prático, humano | Conecte você ao seu cliente |

## Regras do canal

- **Imagem gerada por IA:** proibida nos anúncios (confirmado pelo usuário em 22/12/2026).
- **Cor:** pílula laranja ou âmbar com texto escuro foi recusada em 02/12/2026: lembra outra marca. Vermelho sobre preto só em título
  grande; sobre o brilho vermelho, sobretítulo pequeno em branco, não em rosa.

## Estilos

| Tipo de vídeo | Onde está o perfil |
|---|---|
| Anúncio e vídeo com pessoa gravada | [`style.md`](../skills/clipforge-vertical-ad/references/style.md) da Skill `clipforge-vertical-ad` |
| Carrossel em vídeo | [`padrao-lotus.md`](../skills/clipforge-motion-composer/references/padrao-lotus.md) da Skill `clipforge-motion-composer` |
| Animação narrada | O guia do kit (`GET /api/animation/brands/<marca>/guide`), `docs/planos/identidade-animacao-lotus.md` e a estrutura abaixo |
| História com personagens | Abaixo |

### Animação narrada

A estrutura usada nas peças da Lotus até 22/12/2026, de 15 a 45 s:

1. **Conflito no quadro 0**, dito em até 3 s: o objeto já está em apuros, com texto, imagem e voz na mesma frase.
2. **Escalada:** o mesmo desenho piora em degraus, com informação nova a cada 1,5–3 s.
3. **Ação:** uma virada não óbvia, entre 8 e 12 s, e alguém ou algo que age. É a cena que pode desacelerar.
4. **Solução:** o desenho do começo, invertido. A marca entra como prova, não como assunto.
5. **Fecho no auge**, com tela final de 1,5–2,5 s ou nenhuma. Anúncio leva o logotipo aprovado.

Um só palco do começo ao fim, corte seco, sem glitch, partícula nem zoom sem motivo, uma palavra-chave por frase, e texto na tela que não repete a fala
depois do começo.

### História com personagens

- **Formato:** vertical, 40 a 50 s, para redes sociais. História fechada, entendida sem som.
- **Aprovado:** pixel art; corpo inteiro (estilo 2) nas cenas e bonequinho (estilo 1) para uso pequeno; as cinco salas e os cinco vídeos de 22/12/2026.
- **Estrutura usada:** problema visível em até 3 s; piora em degraus; pausa antes da virada; alguém resolve fazendo algo na tela; fecho de até 3 s que
  repete o quadro do começo com outro sentido, onde a marca assina. Funciona sem som.
- **Medidas usadas:** 10 a 14 falas curtas (até 12 palavras), 2 a 3 vozes, 20 a 30 planos, 3 a 5 lugares com três profundidades, nada parado acima de 2,5 s,
  corte seco e texto na tela de até cinco palavras.
- **Recusado:** personagem que mistura foto e desenho, retrato pontilhado, estilos misturados, boneco parado de frente, objeto fora de perspectiva.
- Logotipo oficial em pixels, sem mudar proporção. A Lotus Squad usa a flor e o nome; a AtomX, o símbolo e «ATOM». Cores e gestos: `docs/planos/identidade-animacao-lotus.md`.

## Elenco e lugares fixos

| Id | Papel | Quando usar |
|---|---|---|
| `lotus`, `lotus_b` | Equipe da Lotus Squad | Quando a história junta as marcas |
| `pixel`, `atomx`, `shiva`, `irisac` | Personagem principal da marca | Nos vídeos da marca; os outros só como equipe |
| `cygana` | Personagem principal da Cygana: o olho do símbolo em linha, com mãos e pés soltos, sem braço nem perna | Nos vídeos da Cygana |
| Salas `lotus`, `pixel`, `atomx`, `shiva`, `irisac` | Onde cada marca trabalha | Pelo menos uma cena por vídeo |
| Sala `cygana` (`cygana_noite`, `cygana_amanhecer`, `cygana_apagada`) | O estúdio escuro da Cygana, com o painel de linhas | Nos vídeos da Cygana |
| `apressado`, `vendedor_coco`, lugar `praia` | Elenco de apoio e lugar da primeira história da Cygana | Livres para qualquer marca |

O olho da Cygana foi aprovado em 23/12/2026 («esta aprovado apenas o ultimo feito»): só a linha do símbolo oficial, sem íris, cílio nem pálpebra. O
acabamento é a linha com luz, escolhido em 24/12/2026 («com luz»); a chapada continua no estúdio como opção. A sala dela e as peças da primeira história foram aprovadas no mesmo dia («Aprovo, pode animar»). O elenco de apoio está no acervo e pode voltar.

«Como funciona um HD?» não tem personagem nem sala. As peças dela (o HD, o motor em corte, o fio de cabelo, os efeitos de explicar e encaixar, os sons) são livres para qualquer marca, com cor e texto por parâmetro; a música é da Shiva Labs.

## Limites

Sem preço, prazo, garantia, plantão de 24 horas ou promessa de resolver tudo. Sem pirataria. Nenhum nome de pessoa da equipe.

## Já contado

| História | Em uma linha | Data | Situação |
|---|---|---|---|
| Com quem eu falo? (Lotus Squad) | Fornecedores empurram o problema, a Lotus junta todos e falta o pão | 22/12/2026 | Aprovada, sem voz |
| A impressora assombrada (Pixel) | Folhas com olhos viram o cartaz de um gato perdido | 22/12/2026 | Aprovada, sem voz |
| Duelo no galpão (AtomX) | Faroeste pelo único ponto com sinal | 22/12/2026 | Aprovada sem voz; em 28/12/2026, também com vozes de teste, a música `atomx_faroeste` e os efeitos |
| Plantão (Shiva Labs) | Mãe e filho levam o computador como a um hospital | 22/12/2026 | Aprovada, sem voz |
| Casa comigo? (IRISAC) | Cartões de flores trocados quase estragam um pedido | 22/12/2026 | Aprovada sem voz; música `irisac_orquestra` escolhida; versão com vozes de teste espera aprovação |
| Não pisca (Cygana) | Um «ajuste rápido» na sexta às seis apaga uma vírgula, e o olho passa o fim de semana procurando | 24/12/2026 | Aprovada sem voz; música `cygana_assalto` escolhida; duas versões com vozes de teste esperam escolha |
| Como funciona um HD? (Shiva Labs) | Um HD aberto, uma pergunta por peça, a velocidade que dobra e o que acontece se ele cair ligado; 28 s, em volta, sem fala e sem personagem | 28/12/2026 | Aprovada com som; música `hd_por_dentro`; a parte técnica espera conferência num HD aberto |

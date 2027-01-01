# Changelog

## 1.38.1 (2027-01-01)

- **Cor pela API mais curta (2027-01-01).** Saiu o que a rota e a frase do erro já dizem; ficaram a ordem, as escolhas e as armadilhas. Para que serve cada rota se procura em [`rotas-da-api.md`](../rotas-da-api.md).

## 1.38.0 (2026-12-30)

- **Música e legenda na linha do tempo:** arraste o meio para mudar de lugar e as bordas para mudar o começo e o fim. A legenda feita da fala para na palavra, e a tela diz qual.
- **O gráfico muda de tamanho pela borda.** A tela prepara o tamanho novo, com andamento e **Cancelar**, e só então grava.
- **Um lote aceita 64 operações** (eram 50), e a troca de ordem cabe em montagens de até 50 trechos. Na API, `maxOperations` diz o número.
- **Alt com as setas** seguidas grava uma versão só.
- `put-caption` com o mesmo texto não muda mais o que cada palavra mostra.
- **A área Cor não abre mais uma janela.** Os estilos são cartões com o quadro do vídeo, quatro controles ficam à vista e o resto está em **Mais controles**. Clicar num trecho mostra a cor dele.
- **Soltar um controle de cor grava**, e um **Desfazer** volta. Saíram **Abrir a cor**, **Gravar nova versão** e **Juntar às mudanças**. Só a proposta automática espera por **Aceitar**.
- **Controles e recusas da cor em palavras simples**, com o nome técnico pequeno ao lado. Na API nada muda.

## 1.37.0 (2026-12-29)

- **Os anúncios verticais abrem na mesma tela**, separados dos projetos na entrada e no seletor do topo. Eles são de outra Skill: um anúncio se muda pelo `edit.json`, em `clipforge-vertical-ad`, nunca pelas operações da sequência.
- **Recusa da API em português na tela**, sem nome de campo. A resposta da API não mudou.

## 1.36.0 (2026-12-29)

- **O vídeo editado toca na hora**, no centro da tela, com cortes, enquadramento, legenda, títulos, imagens, cor e música. **Original** continua a um toque. O que só a prévia exata mostra aparece com o nome.
- **Mexer num controle muda o vídeo enquanto se mexe, e soltar grava**, sem **Aplicar**. Um **Desfazer** volta. Zoom e **Legendar pela fala** mostram antes e gravam em **Usar**.
- Continuam esperando por **Aplicar**: os formulários de tempo exato, a transparência rápida, o tratamento de voz e as sugestões da revisão.
- **Um encaixe pronto** (**Fundo desfocado**, **Encher a tela**, **Janela pequena**) não tira mais o zoom, o recorte nem a transição do trecho. Na API nada muda.

## 1.35.0 (2026-12-29)

- **Esticar um trecho:** arraste a borda para fora, ou use `extend` na API, e a gravação em volta volta com a legenda, os fades e o enquadramento no lugar. Trazer de volta uma fala cortada não pede mais inserir e apagar.
- `trim` não mudou: passar da borda continua recusado.
- Depois de `split`, a legenda corrigida volta até 10 s além do corte. Mais longe, ela vem da transcrição, sem a correção.
- **Cortar com música:** na tela, a música encurta junto com o vídeo, na mesma versão. Na API nada muda: mande o `put-music` ou o `delete-music` no lote do corte.

## 1.34.0 (2026-12-29)

- **Cortar, aparar, mover e apagar na própria linha do tempo**, com o mouse, as teclas ou o botão direito. Cada gesto grava na hora, e um Desfazer o desfaz inteiro.
- Os formulários continuam, com outro nome: **Dividir num tempo exato**, **Aparar num tempo exato**, **Mover para um tempo exato** e **Apagar um trecho da lista**. Na API nada muda.

## 1.33.0 (2026-12-29)

- **Refazer** (`redo`, sozinho no lote como `undo`) traz de volta o que foi desfeito, também depois de recarregar a página. Quem só usa `undo` não muda nada.

## 1.32.0 (2026-12-29)

- A Edição virou uma tela só, com Cortes, Editar, Cor e Revisar: os passos na tela usam os nomes novos, em todos os capítulos. Na API nada muda.
- A mudança aparece na hora e espera por **Aplicar**; sair antes pergunta, e a Skill diz para levar a pergunta ao usuário.
- As ferramentas sugerem o ponto do vídeo, e uma pausa encurtada é uma mudança só.

## 1.31.0 (2026-12-29)

- [Corte ou sequência](references/corte-ou-sequencia.md) ensina a trazer de volta uma fala cortada (um trecho não cresce), a recuperar um clipe montado cujo JSON se perdeu e a achar «o clipe de ontem».
- [Música sob a fala](references/musica-sob-a-fala.md#efeito-sonoro-numa-sequência) diz como pôr um efeito no lugar da música, o que se perde, e que só vai com o sim do usuário.
- [Legenda e título](references/legenda-e-titulo.md#destaque-e-fonte-pesada): o nome dos controles do destaque na tela, e o aviso de que `settings` troca o grupo inteiro.
- [Enquadramento](references/enquadramento.md) dizia que template com alpha entra como gráfico: nenhum entra.
- Pedidos novos no índice: o começo da frase cortado e a caixa na palavra falada.

## 1.30.0 (2026-12-29)

- Capítulo novo: [corte ou sequência](references/corte-ou-sequencia.md), com a conferência de qual está aberto e onde existe a caixa na palavra falada. As rotas de cor, música, B-roll, pausa, palavras e variantes que faltavam entram nos capítulos.

## 1.29.0 (2026-12-29)

- O que o programa exige, o que o sistema sabe fazer e o que se escolhe ficam em seções separadas, e a Skill manda procurar antes na biblioteca. Entram a legenda em outro idioma, a caixa na palavra falada, a estimativa da exportação e o conta-gotas pela API. As variantes por conta e as medidas da prévia saíram do `SKILL.md` para capítulos. O cabeçalho ganhou `requests`, `creates` e `why-own-skill`, de onde sai o índice do `AGENTS.md`.
- **1.28.0 (2026-12-28). Muitos cortes, e o que perguntar antes.** Exportação, prévia em vídeo e QC da sequência inteira não têm mais limite de cortes por causa da memória ou do comando do Windows. As capacidades dizem se a gravação pede a escolha de `original` e trazem os pontos de partida e os limites de `personFraming`.
- **1.27.1 (2026-12-26). O que a prévia em movimento não mostra.** Nem halo, nem grão, nem a camada cuja máscara muda a cada quadro, e a tela avisa. Gravar, pôr no lote ou fechar com proposta sem aceitar ou rosto sendo seguido pergunta antes.
- **1.27.0 (2026-12-26). Igualar sem lavar os pretos.** A proposta não passa dos pretos nem das luzes da referência, e pode usar meios-tons (`gamma`). O que fazer com a nota «A proposta parou antes».
- **1.26.0 (2026-12-26). Máscara de cor na tela.** Qual parte escolher para o rosto, a roupa, o fundo ou a pele, ver a máscara antes da cor, conferir o rosto seguido e o que vai ou não junto ao copiar e exportar. Um estilo pode ter só halo ou grão. **Acertar a pele** também aceita a mesma pessoa em outro projeto.
- **1.25.0 (2026-12-26). Igualar duas câmeras em dois projetos.** A referência pode ser um trecho de outro projeto, na tela e na API: de onde saem as marcas, o que fazer quando falta converter e por que `notLog` é resposta do usuário.
- **1.24.0 (2026-12-26). Cor automática, halo e grão na tela.** Onde ficam corrigir, igualar e acertar a pele, o que marcar, como ler a proposta e o que fazer com cada resposta. Onde ligar halo e grão, como ver o quadro final e o que fazer com a recusa. Quem escolhe é o usuário.
- **1.23.0 (2026-12-26, máscara de cor).** Nova reference: janela, faixa de cor, pessoa e pele pela API, seguir o rosto, ver a máscara antes da cor e o que é recusado. O ajuste de pele da rota `color/skin` já vem dentro da máscara. Opção, nunca padrão.
- **1.22.0 (2026-12-26, halo e grão de filme).** Como pedir os dois pela API, onde conferir o quadro final e o aviso do tamanho do arquivo. Opção, nunca padrão. Reúne a entrada sem versão logo abaixo.
- **Cor automática pela API (2026-12-26).** Corrigir, igualar tomadas e acertar a pele: qual rota, quando não usar, o que marcar com gente na imagem e como aceitar.
- **1.21.0 (2026-12-26, cor pela API).** Nova reference: ler como a gravação foi feita, cor do trecho e da sequência inteira, LUT importada, estilos salvos, exportar `.cube` e o que é recusado. Opção, nunca padrão.
- **1.20.0 (2026-12-26). Cor na tela.** Nova reference: onde abrir o painel Cor, a ordem que ajuda, o que cada aviso quer dizer, copiar a cor e conferir com o quadro do FFmpeg. Estilo de cor é opção do usuário, nunca escolha da Skill.
- **1.19.0 (2026-12-25).** Reúne as entradas sem versão logo abaixo, até a versão anterior.
- **Vídeo deitado longo (2026-12-25).** A exportação sai em pedaços e continua depois de uma queda. A capa da variante por conta também funciona na tela deitada.
- **Quando marcar a região da pessoa (2026-12-25).** Também com alguém de lado, com a mão no rosto ou muita pele à mostra, e com que campos; e o que fazer com `internal-cut`. Veio de um teste com gravação real.
- **Curva arrastada na tela (2026-12-25).** A chave, o ponto do enquadramento e a rampa do zoom abrem o desenho da curva; na API nada muda.
- **Nomes mais curtos na lista de operações (2026-12-25).** Na tela, «Tratar a voz e o áudio do trecho» e «Título com tempo próprio», para caberem no celular. Na API nada muda.
- **Texto na tela deitada (2026-12-24).** Legenda, destaque, caixa e título funcionam na sequência deitada: por que informar `x` e `y`, o que acontece com a legenda de um corte e os dois avisos novos.
- **Imagem de outra forma, a escolha na tela (2026-12-25).** Onde a tela pergunta como entra a gravação ou o B-roll que não é 16:9.
- **A pessoa na tela deitada (2026-12-24).** As escolhas de `personFraming`, o que fazer com várias pessoas, emendas e original em pé, e como ler as recusas. O pedido funciona pela API e pela tela.
- **Transparência exata ou rápida (2026-12-24).** Escolha por projeto e por trecho, com o ganho de tempo, a diferença de cor e quando cada uma ajuda. Opção, nunca padrão.
- **Movimento vivo (2026-12-24).** `elastic` e `bounce` nas curvas; repetição e tremor da imagem em `settings.live`, com folga na escala em tela cheia. Só a pedido.
- **Imagem na tela deitada (2026-12-25).** Enquadramento, zoom, B-roll e layouts lado a lado já funcionam; gravação que não é 16:9 pede uma escolha da pessoa, com as três opções explicadas.
- **Tela deitada, a escolha na tela (2026-12-24).** Onde se escolhe o formato, e que o que ainda recusa aparece desligado com o motivo.
- **Tela deitada, a base (2026-12-24).** Quem escolhe o formato, que ele não muda depois, e onde está a lista do que ainda recusa.
- **Música sob a fala (2026-12-24).** Nova reference: só arquivo autorizado, onde fica na tela, redução pelas palavras, recusas e o que ouvir antes de entregar. Sai a regra de que música não entra. Opção, nunca padrão.
- **Ritmo do movimento (2026-12-24).** As curvas `speed` e `bezier` na imagem, no zoom, no enquadramento e nos títulos; título que entra de fora da tela e para dentro da área segura. Opção, nunca padrão.
- **Limpador de voz (2026-12-24).** Segundo jeito de baixar o barulho de fundo: quando usar, força, risco de comer palavras e o que fazer sem o programa na máquina.
- **Tratamento de voz (2026-12-24).** Nova reference: onde fica, as seis partes, trecho vence faixa, desligar num trecho, escuta A/B e o clipe num pedido só. Nomes atuais das operações de som.

- **1.18.0 (2026-12-23, fundo desfocado não é padrão de estilo).** Diz o que sai quando ninguém escolhe o enquadramento, como arrastar a janela e marcar a pessoa na tela, e manda o clipe novo inteiro para o documento único da `clipforge-clip-producer`. Explica o aviso de contraste da legenda.

- **1.17.1 (2026-12-23, espaço da palavra acesa).** O destaque com escala reserva o espaço: diz o que muda no afastamento e na quebra da linha.

- **1.17.0 (2026-12-23, legenda por palavra e recorte que segue).** Nova reference de legenda e título; o reenquadramento pode seguir a pessoa e diz onde a perdeu; o que entra na sequência (uma gravação, sem legenda, B-roll mudo, sem música); perfil de volume para clipes.

- **1.16.0 (2026-12-23, o estilo sai da regra).** Abertura, estrutura, ritmo, zoom e enquadramento viram opções escolhidas com o usuário pelo passo comum de `canais/README.md`; o piloto da picape fica como caso, não como calibração.

- **1.15.0 (2026-12-22, tempo e intervenções da pessoa).** Como ler o relatório de atividade da sequência e do editor de corte, e o que um agente não pode fazer para não contar como a pessoa.
- **1.14.1 (2026-12-18, reestruturação das Skills).** Só Markdown: `description` mais curta (473 → ~300 caracteres).

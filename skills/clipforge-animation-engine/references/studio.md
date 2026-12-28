# Studio `/animation`

Conteúdo:

- [O que o Studio oferece](#o-que-o-studio-oferece)
- [Regras que o Studio respeita](#regras-que-o-studio-respeita)
- [Humano e agente juntos](#humano-e-agente-juntos)
- [Limites atuais](#limites-atuais)

O Studio é a interface do motor de animação no frontend
(`http://127.0.0.1:5173/animation`). Ele usa só a API local
(`/api/animation`, veja [`api.md`](api.md)) e os componentes do pacote
`animation/src`. O documento continua sendo um `clipforge.animation-document`
(v2 em documentos novos; v1 abre e salva igual): tudo o que o Studio faz, um agente também faz pela API, e vice-versa.

Código: `frontend/src/animation/`. Rota registrada em
`frontend/src/shared/navigation.ts` e `frontend/src/Workspace.tsx`.

## O que o Studio oferece

| Área | O que faz |
|---|---|
| Lista de animações | Cria um projeto (`POST /projects`), vertical ou horizontal, e lista os existentes com o formato. A horizontal já nasce com a revisão 1; depois disso o formato não muda (`docs/index.html#formato-video`). |
| Revisões | Histórico imutável (número, data, cenas, duração, avisos, SHA-256). "Abrir" carrega os bytes gravados no editor; "Tornar atual" só move o ponteiro (`PUT /projects/{id}/current`). |
| Cenas | Lista com ordem, template ou número de camadas (ou os dois, na cena de template com camadas por cima), duração escrita (quadros ou palavras) e quadros resolvidos. Subir, descer, duplicar (IDs novos), remover e adicionar cena de template ou de camadas. Clicar numa cena leva o Player ao primeiro quadro dela. |
| Aba Cena | Nome, tempo (`durationFrames` ou `wordStart`/`wordEnd`), template e o **formulário de props gerado do manifesto** (`GET /manifest`); o campo de superfície lista só as da marca do documento. Cenas de camadas: elemento, `startFrame`, `endFrame`, `z` e props de cada camada. |
| Pontos de um valor que se move | «Editar o movimento», no campo da camada: o desenho do valor no tempo. Um ponto vai para os lados (quadro inteiro, sem passar do vizinho) ou para cima e para baixo (valor), um de cada vez; setas do teclado, Delete e os números fazem o mesmo. Tocar no desenho leva a prévia àquele quadro, e «Pôr ponto no quadro N» cria um ali, com o valor que já se via. Ponto por palavra, por nó ou contado do fim continua assim: «Soltar da palavra» é um botão à parte. Num valor fixo, «Fazer se mover» cria o primeiro ponto. |
| Curva de um valor que se move | No mesmo lugar, abaixo dos pontos: um trecho por vez, com as formas em miniatura, o desenho com alças de arrastar (também pelas setas do teclado) e os números ao lado. Escreve no documento o mesmo texto que o agente escreve (`speed(0.1,0.6)`). «Ver o ritmo» toca o trecho no tempo real; «Mostrar o meio na prévia» leva o Player até ele. Serve também para a curva de um vínculo. |
| Caminho | «Arrastar na prévia», no campo do caminho: os nós sobre a imagem, em pé ou deitada, com os puxadores do nó escolhido. O nó pode ser suave (a curva sai dos vizinhos), ter puxadores ou ser um canto. «Pôr nó depois» não muda a linha; «Apagar nó» muda, e o andamento preso a ele vira o número onde estava. Um pontinho por quadro mostra o ritmo. Setas do teclado, Delete e números fazem o mesmo. |
| Aba Dados | Editor mínimo de `data[]`: ID, rótulo, unidade, curva, pontos (`x, y` por linha) e fonte (publicador, título, URL, data de acesso). |
| Aba Documento | Marca, destino (post ou anúncio), formato fixo e o bloco `audio` (somente leitura). |
| Aba JSON | O documento cru. É o texto enviado à API, byte a byte. "Formatar" reescreve com indentação de 2 espaços. |
| Desfazer e refazer | Botões no alto e Ctrl+Z / Ctrl+Y; dentro de um campo de texto, o Ctrl+Z é o do navegador. Um arraste é um passo. Desfazer tudo devolve os bytes abertos. Abrir outra revisão recomeça a lista. |
| Prévia no celular | Com um movimento aberto, a imagem fica pequena e presa no alto enquanto se arrasta; o resto da prévia fica embaixo do editor. |
| Player | Desenha o quadro com o mesmo `<Composition>` e o mesmo registro de componentes do renderer. Scrub, quadro a quadro, número do quadro, reproduzir/pausar, repetir e faixa de cenas. A partir de 1 min, também tempo em minutos, saltos de 10 s, cena anterior e próxima e «Editar cena N». |
| Guias de área segura | Só na prévia: mínima (topo 120, base 340, esquerda 48, direita 130; bloqueia no lint) e conservadora (topo 200, base 540, esquerda 70, direita 200; aviso), com a linha de legenda em y 1460 (base 460; em documento de anúncio, a guia vira a área livre dos anúncios; valores da área segura orgânica de 15/12/2026, `animation/src/lint/math.ts`). Na horizontal, a área de texto e a faixa da legenda. |
| Paridade | Pede o PNG do quadro atual ao backend (`GET …/frames/{n}`) e mostra lado a lado, sobreposto com opacidade ou em "Diferença" (preto = igual). |
| Validação e lint | Validador TypeScript do pacote a cada edição; "Validar na API" roda o validador em C#; a recusa 422 ao salvar aparece igual. Clicar numa issue foca o campo do `path`. |
| Render | Rascunho (720 × 1280) e entrega (1080 × 1920) da revisão aberta, com progresso, etapa, cancelamento, falha com `code`/`message`/stderr e, no fim, o probe, o vídeo e o link do MP4. A entrega confere o lint primeiro. Recusada por ele (`animation.lint_blocking`), o cartão lista as issues (código, path, mensagem, dica, quadro). |
| Lint de layout | "Rodar lint" chama `POST …/revisions/{rev}/lint` ([`lint.md`](lint.md)) na revisão aberta e acompanha o job na fila: progresso, motivo da espera, cancelamento, falha, contagem de erros e avisos, se bloqueia a entrega, e as issues com o quadro da pior ocorrência. Clicar numa issue foca o campo do `path`. |
| Intercâmbio | Exporta o pacote da revisão atual (`POST …/package`: idioma, briefing, marca, narração opcional) como `clipforge-animation-package_<projeto>_rev<N>_<idioma>.json`. Importa a resposta em dois passos: o arquivo é validado por `…/imports/preview` (veredito, revisão base, o que muda, issues com caminho) e só é gravado por `…/imports/apply` depois de uma confirmação explícita; 409 pede um pacote novo, 422 lista as issues e reimportar o mesmo arquivo mostra "já aplicado", sem duplicar. A narração do pacote é informada por UUID (o Studio não lista narrações). |
| Guia da marca | Painel de leitura de `GET /brands/{marca}/guide`: tom, faça/não faça, ritmo, cores com amostra, fontes na própria fonte do kit, movimento e templates "quando usar". Não edita nada. |
| Pontos de aprovação | Roteiro, voz, primeiro corte e final, como marcadores **locais** (localStorage deste navegador). |

## Regras que o Studio respeita

- **Prévia e render coerentes.** O Player só recebe um número de quadro. O
  relógio do navegador existe apenas no host do Studio, para avançar esse
  número ao reproduzir; templates e elementos nunca veem tempo. Animações
  CSS/WAAPI dentro do palco são pausadas e posicionadas pelo adaptador do
  próprio runtime.
- **Fluidez não se mede no painel do navegador do app.** Ali a mesma animação
  mostra de 1 a 18 quadros por segundo, e no Chrome sem janela roda de 56 a 60.
  Meça no Chrome sem janela antes de dizer que algo trava; o MP4 não depende disso.
- **Mesmo ambiente do renderer.** O palco é desenhado no tamanho do documento e só
  escalado na tela. O hospedeiro do palco descarta os estilos do app (fonte,
  cor, `box-sizing`, regras de `h1`), como a página do renderer, que não tem
  CSS. As fontes são os arquivos dos kits de marca declarados no manifesto,
  carregadas com `FontFace` depois de conferir o SHA-256; sem fonte, a prévia
  mostra o erro e não desenha com outra família.
- **Catálogo igual.** O Studio compila `animation/src`; a API serve
  `animation/dist`. A barra de estado compara o manifesto que o Studio
  reconstrói com o da API. Se diferirem, rode `npm run build` em `animation/`
  e recarregue o Studio antes de confiar na prévia.
- **Nada é consertado.** Os formulários só escrevem o valor digitado. Limpar
  uma prop opcional **remove** a chave (o default do manifesto vale); nunca
  grava `null`. Pontos de dados só entram no documento quando todas as linhas
  são pares de números; um valor novo de cena, camada ou item pode nascer
  inválido de propósito, e o validador aponta.
- **Revisões imutáveis.** "Salvar revisão" envia o texto do editor com
  `expectedCurrentRevisionId`; 409 significa que outra gravação aconteceu
  (recarregue o projeto); 422 mostra as issues do Core e não grava nada.
  Reenviar os mesmos bytes devolve a mesma revisão.
- **Render só de revisão salva.** Com alterações não salvas, o Studio avisa que
  o render e o PNG de paridade são da revisão gravada.
- **Importação sem conserto.** O Studio envia à API os bytes do arquivo de
  importação exatamente como lidos (a idempotência é pelo SHA-256 do arquivo);
  nunca reformata nem conserta. A importação só grava depois da prévia e da
  confirmação. Se houver edições não salvas, a revisão nova é criada mas não
  abre sozinha no editor. O pacote exportado é sempre o da revisão atual
  gravada: edições não salvas e revisões antigas ficam de fora.
- **Aprovar não é publicar.** Os pontos de aprovação não bloqueiam render e não
  autorizam publicação.

## Humano e agente juntos

O fluxo recomendado divide o trabalho assim:

1. **Agente escreve.** Seguindo o [`SKILL.md`](../SKILL.md), o agente monta o
   documento, valida (`POST /validate`), cria o projeto e salva a revisão.
   Dê às cenas nomes únicos e descritivos: é por eles que a pessoa vai pedir
   ajustes ("na cena *Gancho*, troque a cor").
2. **Agente confere sozinho.** Folha de contato e PNGs de quadro
   (`contact-sheet`, `frames/{n}`) antes de chamar a pessoa.
3. **Pessoa revisa no Studio.** Abre `/animation/{projectId}`, vê a revisão
   atual, faz o scrub, liga as guias de área segura e usa "Comparar o quadro"
   nos quadros que importam (o do meio de cada cena, transições, texto perto
   das margens). Marca os pontos de aprovação.
4. **Ajuste.** A pessoa pode editar no Studio (formulário ou JSON) e salvar uma
   revisão nova, ou pedir ao agente pelo nome da cena. O agente relê o projeto
   (`GET /projects/{id}`) antes de gravar: se a pessoa salvou no meio, o
   `expectedCurrentRevisionId` antigo recebe 409 e o agente parte da revisão
   nova (`GET …/revisions/{rev}/document`).
5. **Render.** Rascunho primeiro; entrega só depois do "Final" aprovado. O
   pedido é idempotente: repetir pelo Studio ou pela API devolve o mesmo job.

Para apontar algo à pessoa, cite o número da revisão, o nome da cena e o
quadro: no Studio, o campo "Quadro" do Player leva direto a ele.

## Limites atuais

- Narração: o validador local não enxerga transcrições nem revisões de
  narração. Documentos com `audio.narration` ou cenas por palavras precisam de
  "Validar na API"; o Player usa a composição devolvida pela API nesse caso.
- Repetição, tremor, fonte de um vínculo e o `id` de um nó ainda se editam na aba
  JSON.
- Num caminho levado por outra camada (`motion.move`, um grupo), a linha de editar
  fica no lugar escrito, e a tela avisa que o desenho pode sair deslocado.
- Com um ponto por palavra, o desenho dos pontos só aparece com a composição da
  API; os números e a forma da curva continuam ali.
- O lint de layout mede a revisão **salva**, não o texto do editor; o Studio
  não roda o lint sozinho (só pelo botão ou na recusa da entrega).
- Template, elemento ou versão sem o tamanho do projeto aparece desativado, com o motivo.
- A comparação "Diferença" é visual (modo de mesclagem); o Studio não calcula
  uma diferença numérica de pixels.
- Os pontos de aprovação são locais ao navegador; não há rota de aprovação na
  API.
- Não há rota para apagar projetos: projetos de teste ficam na lista.

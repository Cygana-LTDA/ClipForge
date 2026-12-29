# Publicação: textos, capa, capítulos e o ZIP

Conteúdo: [Preparar o pacote](#preparar-o-pacote) · [Rotas](#rotas) · [Limites](#limites) · [Capítulos](#capítulos) · [Disclosure](#disclosure) · [Gravar e exportar](#gravar-e-exportar) · [No navegador](#no-navegador)

## Preparar o pacote

Escreva no idioma da produção (`en` ou `pt-BR`, o do roteiro); o outro também é aceito, se o usuário quiser. Quantos títulos, descrições e capas oferecer é escolha dele. Se não disser, leve só os que forem diferentes de verdade e avise que pode pedir mais.

**Estilo e teste pequeno.** Empacotar não passa pelo passo comum de estilo: use a [ficha do canal](../../../canais/README.md#a-ficha) ou faça uma pergunta. Quando o jeito de titular é novo, o teste pequeno é um título, o começo da descrição e a ideia da capa, mostrados na conversa antes de gravar.

**A capa exportada sai sem o texto por cima.** O `overlay` é só uma sugestão que segue em `metadata.json`: quem quiser a capa com texto precisa escrevê-lo na imagem antes do upload. Diga isso ao mostrar a capa. Capa sem texto é uma opção: `overlay: null`.

**Antes de existir roteiro aprovado**, a API não dá propostas nem grava revisão, porque capa e capítulo apontam para um parágrafo do roteiro. Dá para rascunhar na conversa: títulos, descrição e a capa descrita pela cena («o cais ao amanhecer»). Diga que é rascunho, não invente ID e, com o roteiro aprovado, confira o texto com ele e troque a cena pelo parágrafo.

1. Leia `/publication/proposals` assim que o roteiro estiver aprovado. São rascunhos tirados do título do roteiro, não uma fórmula: escreva variantes no jeito do canal, com as fontes do roteiro, e selecione um título, uma descrição e uma capa. O tempo do capítulo sai do vídeo aprovado: não escreva tempo à mão na descrição.
2. Simule com `expectedScriptRevisionId` e `expectedRevisionId`, grave e confira o ID e `documentSha256` ([operar pela API](operacao.md)).
3. Com o vídeo final aprovado, mostre a capa gerada, os textos, os tempos dos capítulos, os `warnings` e os créditos daquela saída. Entregue o checklist de direitos, fatos, capa e metadados na tela e espere a decisão. A aprovação deixa de valer para novas exportações quando a revisão ou o vídeo mudam.
4. Antes do ZIP, simule com os IDs aprovados da revisão e do vídeo. Depois de exportar, confira ID, hash e tamanho pelo recibo, baixe pelo link local e rode o [verificador](../scripts/check_package.py).

O pacote é para upload manual. Aprovar no ClipForge não autoriza upload, agendamento nem publicação. No relatório, inclua o SHA-256 do ZIP e os arquivos presentes.

## Rotas

Nas rotas relativas, `P` é `/api/production-projects/{projectId}/publication`.

- `GET /production-projects/{projectId}/publication` projeta roteiro efetivamente aprovado, vídeo vigente aprovado, revisões, pacotes, auditoria e capacidades.
- `GET P/proposals` oferece variantes derivadas do roteiro aprovado e fontes e créditos já disponíveis. `paragraphs` lista os parágrafos do roteiro (`paragraphId`, `sectionTitle` e o começo do texto), na ordem em que um capítulo pode apontar para eles. `selectedTitle`, `selectedDescription` e `selectedThumbnail` são índices de base zero. A proposta de thumbnail fixa um `paragraphId` e inclui `overlay` e `direction`, ambos textos editoriais; `overlay: null` diz que a capa não leva texto. O PNG exportado é o frame central da cena selecionada, **sem o `overlay` desenhado**, na proporção do vídeo e com 1280 px no lado maior: 1280 × 720 para 16:9, 720 × 1280 para 9:16. O tamanho sai de `width` e `height` do manifesto. O texto sugerido segue só nos metadados. As variantes vêm no idioma do roteiro.
- `POST P/revisions?dryRun=true` valida a entrada ([exemplo em inglês](../fixtures/publication-revision.example.json), [exemplo em pt-BR com capítulos](../fixtures/publication-revision.pt-BR.example.json)) e devolve o número seguinte e o hash esperado. Use `POST P/revisions` para gravar. A primeira revisão exige `expectedRevisionId: null`. Fixe as revisões vigentes em todas as edições.
- `GET P/revisions/{revisionId}` consulta uma revisão imutável. `GET P/revisions/{revisionId}/thumbnail/{outputId}.png` serve a imagem derivada do vídeo vigente aprovado. `GET P/outputs/{outputId}/provenance` lê as seleções e fontes fixadas no render aprovado.
- `POST P/revisions/{revisionId}/review` é a decisão humana. A pessoa informa `expectedOutputId`, `decision`, `confirmed: true` e o objeto `checklist` com `copyright`, `factuality`, `thumbnail` e `metadata`. A aprovação exige os quatro itens verdadeiros e o MP4 final vigente aprovado. Um ator de agente recebe HTTP 403. Rejeição precisa de checklist registrado e pode ser feita antes de haver vídeo aprovado.
- `POST P/packages?dryRun=true` confirma elegibilidade e arquivos previstos sem gravar. `POST P/packages` exporta a revisão e o render identificados por `expectedRevisionId` e `expectedOutputId`. A repetição dos mesmos IDs reaproveita o artefato. Os registros anteriores permanecem consultáveis depois de mudanças editoriais.
- `GET P/packages/{packageId}` lê recibo e manifesto. `GET P/packages/{packageId}/download` baixa o ZIP e verifica os bytes contra o hash registrado. Use o recibo para obter a confirmação do download.

## Limites

| Campo | Limite | Por quê |
|---|---|---|
| `language` | `en` ou `pt-BR` | São os idiomas das produções. Use o do roteiro, a menos que o usuário peça o outro. |
| `titles` | até 100 caracteres cada | O YouTube recusa título maior. |
| `descriptions` | até 5000 caracteres cada | O YouTube recusa descrição maior. |
| `titles`, `descriptions`, `chapters` | sem `<` e `>` | O YouTube recusa os dois sinais. |
| `keywords` | 500 caracteres no total, contando 1 por separador e 2 por termo com espaço; até 100 por termo; sem vírgula nem aspas | O YouTube recusa acima de 500 e descarta termo acima de 100. Pode ser lista vazia. |
| `thumbnails` | cada uma num parágrafo diferente do roteiro; `overlay` até 70 caracteres ou `null`; `direction` até 600 | A capa sai de uma cena do vídeo. |
| `disclosure` | até 500 caracteres ou `null` | Tamanho do campo no ClipForge. |
| Quantidade | de 1 a 50 títulos, descrições e thumbnails | Pelo menos um de cada, porque o pacote leva um escolhido. O teto só protege o tamanho do arquivo. |

Outra rede pode aceitar menos (uma legenda curta, por exemplo). O pacote é para upload manual: escreva para o destino que o usuário disser.

## Capítulos

`chapters` é opcional: uma lista de `{paragraphId, title}`, na ordem do roteiro, com até 100 itens e título de até 100 caracteres. Cada capítulo começa na cena daquele parágrafo. Com o vídeo aprovado, o estado traz `chapters` com o `timestamp` de cada um, e o `metadata.json` do pacote traz a mesma lista e `chapterText`, pronto para colar no fim da descrição.

O YouTube só mostra capítulos se houver pelo menos três, o primeiro em 0:00 e todos com 10 segundos ou mais. Quando a lista não cumpre isso, ou não cabe na descrição, o estado avisa em `warnings`. O aviso não bloqueia, porque o destino pode ser outro. Um pacote sem o campo continua como antes.

## Disclosure

Um texto curto que diz ao público o que ele pode não perceber. Preencha quando o vídeo tiver:

- voz gerada ou clonada;
- imagem ou som gerado por IA, ou cena realista de algo que não aconteceu;
- parceria paga, produto recebido ou outro interesse que o usuário informar.

Confira na narração, nos créditos e com o usuário; na dúvida, pergunte. Nada disso: `null`. Escreva só o que é verdade neste vídeo, no idioma dos metadados («A narração é sintética.»).

O texto segue em `metadata.json` e `provenance.json`. O ClipForge não o põe na descrição nem marca a opção da plataforma: avise o usuário, que faz isso no upload e confere a regra atual do destino.

Toda narração de produção sai de um motor de voz. Com o vídeo aprovado e `disclosure` vazio, o estado traz um item em `warnings`. A revisão e a exportação seguem liberadas: quem decide é o usuário.

## Gravar e exportar

As regras de gravação são as de [operar pela API](operacao.md). Nunca reclassifique vídeo histórico como vigente.

O ZIP guarda `video.mp4`, `metadata.json`, `thumbnail.png`, `provenance.json` e `manifest.json`. O [manifesto v1](../fixtures/publication-manifest.example.json) fixa as revisões editoriais, o hash do documento da timeline, o output, a aprovação de vídeo, checklist e aprovação editorial e os hashes SHA-256 das quatro entradas referenciadas. O recibo registra o hash do ZIP inteiro, pois este não pode fazer parte do conteúdo que ele próprio identifica. Confira com `python skills/clipforge-narrative-production/scripts/check_package.py pacote.zip --sha256 HASH_DO_RECIBO`.

## No navegador

Abra **Pacote editorial** para editar variantes a partir do roteiro vigente. Em **Capítulos**, **Criar capítulo** abre um no primeiro parágrafo livre, **Começa em** muda o parágrafo (a lista se reordena pelo roteiro) e **Apagar capítulo** o retira; nada vale antes de **Salvar revisão editorial**. Com o render aprovado, use **Visualizar thumbnail** e **Inspecionar fontes e créditos do vídeo**. O controle **Aprovar revisão editorial** apresenta o checklist humano. Após a decisão, **Gerar pacote para upload manual** entrega o link **Baixar pacote ZIP**.

# Escopo do Planejamento (Marco 2B), operação por agentes e critérios de aceite

O que o Planejamento de vídeos oferece, como um agente deve operá-lo e o que precisa continuar verdadeiro quando essa área muda. A API e o passo a passo do navegador estão em [video-planning.md](video-planning.md); a arquitetura do modo narrativo está em `docs/index.html`, seção `producao-narrativa`.

## O que a tela e a ficha oferecem

- Tela **Planejamento** dentro do modo Produção narrativa (`/production/planning`, ficha em `/production/planning/{id}`): quadro Kanban por estado, busca, filtros por série e data-alvo e link direto para cada pauta. O estado muda pelo teclado, no cartão ou na ficha.
- Ficha por vídeo com tema, objetivo, público, formato, duração estimada, prioridade e data-alvo. A entrada por título e tema registra uma ideia rápida; os outros campos se preenchem ao longo do trabalho.
- Editor do roteiro de trabalho e das notas, com revisões recuperáveis. Planejamento e rascunhos aceitam o idioma do editor; o roteiro aprovado segue o idioma do briefing.
- Lista de materiais por pauta (links, pesquisas, textos, referências visuais, arquivos locais, ideias de B-roll) com origem, tipo e licença ou autorização quando conhecidas. O que precisar de conferência é destacado.
- Checklist ordenável por formulário, com pendências e próximos passos, e os estados `ideia`, `em planejamento`, `pronto para revisão`, `em produção` e `arquivado`. A data-alvo serve ao planejamento editorial.
- Encaminhamento à produção somente depois da aprovação humana do tema na revisão atual, com confirmação explícita no mesmo padrão da revisão do briefing. Cria ou recupera a produção vinculada e registra a revisão da pauta usada. Ao abrir uma produção vinculada, a pauta, os materiais e o roteiro de trabalho ficam consultáveis; pesquisa, claims, aprovação editorial e roteiro para TTS seguem o fluxo da produção.

## Operação por agentes

- A API lista e filtra pautas, lê o detalhe por ID e registra atualizações de roteiro, materiais e checklist. O detalhe inclui revisão atual, vínculos, últimas mudanças, pendências e ações permitidas. A tela usa a mesma API.
- Contexto em Markdown legível e pacote estruturado versionado para intercâmbio com GPT. Alterações vindas de pacote passam por validação e prévia antes de serem aplicadas.
- A Skill localiza a pauta pelo ID ou pela busca, preserva o histórico, indica o que falta e retoma o trabalho. O `dry-run` mostra os efeitos propostos. As mutações usam revisão esperada, `Idempotency-Key` e identidade do agente, com consulta de confirmação depois da escrita.
- Rótulos semânticos e equivalentes por teclado para ordenação e edição; nada depende de coordenadas ou de arrastar e soltar.

## Critérios de aceite

- O usuário cria uma pauta sem depender de uma oportunidade, guarda um roteiro, anexa materiais, define próximos passos e retoma tudo após reinício.
- Um agente encontra a mesma pauta pela API, exporta o contexto, aplica uma alteração autorizada, confirma o resultado e reenvia o comando sem criar duplicatas.
- Uma edição concorrente retorna conflito; a revisão salva permanece disponível e o editor pode recuperar o rascunho local para comparar.
- O encaminhamento aprovado cria uma única produção vinculada, registra a revisão da pauta utilizada e deixa o rascunho disponível para a pesquisa e o roteiro.
- Uma cópia de banco de uma versão anterior migra sem perder briefing, documento de edição e MP4 históricos.

---
name: clipforge-editorial-editing
description: Planeja, monta e revisa vídeos curtos no fluxo ClipForge. Use para melhorar gancho, roteiro, ritmo, enquadramento de rosto e tela, legendas ou áudio de uma edição. Para gerar candidatos importáveis de um pacote de análise, use clipforge-editorial-selection. Para renderizar intervalos já definidos sem decisões editoriais, use clipforge-clip-producer.
metadata:
  version: "1.0.0"
---

# Edição editorial no ClipForge

Transforme uma gravação autorizada ou um corte existente em uma edição que cumpra a promessa da abertura, preserve o sentido do original e respeite o idioma do público.

## Abra só a referência pertinente

| Pedido | Leia |
|---|---|
| Melhorar a abertura, escrever o roteiro ou tirar barriga | [Gancho e roteiro](references/gancho-e-roteiro.md) |
| Ajustar zoom, legibilidade ou a composição de rosto e tela | [Enquadramento](references/enquadramento.md) |
| Corrigir áudio, sincronismo ou validar uma exportação | [Revisão do áudio](references/revisao-do-audio.md) |
| Calibrar a edição com um exemplo concreto ou retomar o piloto | [As três versões da picape](references/piloto-da-picape.md) |

Em uma montagem completa, use gancho e roteiro para decidir a estrutura, enquadramento para montar os planos e revisão do áudio no arquivo exportado. Abra o estudo de caso quando ajudar a resolver uma decisão. Numa revisão pontual, preserve as decisões já aprovadas que o pedido não altera.

## Trabalhe com a revisão certa

No navegador, abra **Edição** e escolha o projeto, ou use a rota local /editing/{id}. Pela API, confirme os mesmos IDs de projeto, transcrição e revisão antes de editar.

- Resolva a fonte e a versão em revisão. Use o objetivo, o idioma do público e as referências já informados. Para o piloto da picape, fala, gancho escrito e legendas são em inglês. Em outro vídeo, o idioma vem do público do trabalho.
- Cruze a transcrição com os frames e, quando disponível, com o áudio. Ancore decisões ligadas à fala nos índices de palavras da revisão de transcrição do projeto. Tempos relativos de preview servem à revisão. Para candidatos importáveis, siga o contrato e a Skill de seleção editorial.
- Para operar o ClipForge, confira quais operações o documento de edição e a API local aceitam. Preserve original e transcrições. A prévia e o render de uma edição do ClipForge devem consumir a mesma revisão.
- Se a montagem pedir operações além da capacidade atual, explique a lacuna. Quando o pedido autorizar um protótipo independente, use a mídia local em leitura, grave uma saída separada e identifique o arquivo como protótipo. Render ou aprovação editorial não autorizam publicação.
- Ao entregar, indique a edição ou arquivo revisado, as mudanças solicitadas e o que foi de fato verificado. Validação técnica, inspeção visual e escuta são verificações distintas. Declare qualquer uma que tenha ficado pendente.

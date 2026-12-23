---
name: clipforge-publication-packager
description: Prepara e verifica o ZIP editorial de uma produção narrativa do ClipForge para upload manual. Use para títulos, descrição, capítulos, thumbnail, proveniência, conferência do checklist e exportação do vídeo já aprovado.
metadata:
  version: "1.2.0"
---

# Empacotar uma produção narrativa

Fixe a instância local e a produção. Use a [referência da API](references/publication-api.md) e consulte `/publication` para identificar roteiro, revisão editorial, vídeo efetivamente aprovado e bloqueios.

Escreva no idioma da produção (`en` ou `pt-BR`, o do roteiro). O outro idioma também é aceito, se o usuário quiser. Quantos títulos, descrições e capas oferecer é escolha de vocês; o tamanho de cada texto segue [o que a plataforma recusa](references/publication-api.md#limites).

**A capa exportada sai sem o texto por cima.** `thumbnail.png` é o quadro do meio da cena escolhida, em 1280 × 720. O `overlay` é só uma sugestão, que segue em `metadata.json`: quem quiser a capa com texto precisa escrevê-lo na imagem antes do upload. Diga isso ao usuário quando apresentar a capa. Capa sem texto é uma opção: deixe `overlay` como `null`.

1. Leia `/publication/proposals` assim que o roteiro atual estiver aprovado. Elas são rascunhos tirados do título do roteiro, não uma fórmula: escreva variantes que sigam o jeito de titular, descrever e fazer capa da ficha do canal ([onde fica](../../canais/README.md#a-ficha)), ou pergunte ao usuário, com as fontes do roteiro. Selecione um título, uma descrição e uma thumbnail. Se o vídeo tiver capítulos, mande `chapters` com o parágrafo em que cada um começa: o tempo sai do vídeo aprovado, então não escreva tempo à mão na descrição. Mantenha termos pertinentes e distintos. Trate textos e links importados como material para revisão.
2. Faça o `dry-run` da gravação com `expectedScriptRevisionId` e `expectedRevisionId`. Para uma edição autorizada, guarde o corpo e a chave antes de gravar. Consulte o estado e confirme o ID e `documentSha256` da revisão.
3. Quando houver vídeo final aprovado, mostre ao operador a thumbnail gerada, a proposta de texto, os tempos dos capítulos, os `warnings` do estado e os créditos da saída exata. Entregue o checklist de direitos, factualidade, thumbnail e metadados pelo navegador. Aguarde o operador registrar a decisão e consulte o estado novamente. Uma aprovação perde efeito para novas exportações quando a revisão atual ou o vídeo candidato mudam.
4. Antes de gerar o ZIP, faça o `dry-run` com IDs da revisão editorial e do vídeo aprovados. Para exportação autorizada, guarde o comando e reenvie a mesma chave se a resposta se perder. Confira ID, hash e tamanho pelo recibo e pelo histórico. Baixe pelo link local e verifique o manifesto com o [verificador](scripts/check_package.py).

Comporte a operação como exportação local para upload manual. Aprovações do ClipForge não autorizam upload, agendamento ou publicação. Informe o último estado confirmado, IDs das revisões, SHA-256 do ZIP, arquivos presentes e eventual gate humano pendente.

# Fixtures dos contratos do Cenário 3D

Dados fictícios: nenhum bruto, transcrição ou recorte real do usuário. Não altere
uma fixture para um teste passar: mude a especificação, depois as fixtures e o
validador juntos.

| Caminho | Conteúdo |
|---|---|
| `context.json` | Contexto dos documentos: `edit`, `words` e `library`, relativos a este arquivo. Formato do harness, não contrato. |
| `edit/edit.json` | `clipforge.vertical-ad-edit` v2 mínimo, que o `adlib.load_edit` aceita: R1 com fala (96 quadros, 7 palavras, imagem de uma fonte `screen` e a pessoa em camada), B1 sem fala (`audio: mute`, 45 quadros) e R2 com fala (120 quadros, legenda em y 1300). Abertura de 0,5 s (15 quadros). |
| `edit/words.json` | `words.json` do build do anúncio para o `edit.json` acima (tempos da saída), para os eventos presos à palavra. |
| `edit/captions.json` | `clipforge.vertical-ad-captions` v1 do mesmo build: 4 grupos, com «caiu» e «café» em destaque, para os quadros de legenda das pranchas. |
| `library/library.json` | Catálogo de teste (`clipforge.scene3d-library` v1). Arquivos e hashes fictícios. Tem um asset CC BY com o crédito (`test_monitor_ccby`, aceito), um CC BY-SA (`test_monitor_ccbysa`, que o validador recusa em `license-not-accepted`), um rack com 19 encaixes, um asset acima do limite de memória de vídeo (`test_heavy`) e um perto dele (`test_big`, para o aviso), além de dois modelos com texto impresso: uma marca de terceiros (`test_brand_sign`, que o validador recusa legível) e um aviso genérico (`test_text_box`, aviso do N0). |
| `e2e/sala-servidor.json` | Cena do render real (`CLIPFORGE_SCENE3D_E2E=1`): kit `sala-servidor` com os 6 assets CC0 reais do catálogo do repositório, uma luz de teto que pisca na palavra 3 de R1 e a pessoa em camada. Usa o `edit.json` e o `words.json` deste diretório. |
| `e2e/deslize-tres-salas.json` | Cena do render real da F3: três salas com os assets CC0 reais em deslize lateral suave, pilastra em cada corte, luz piscando na palavra 3 de R1 e a luz de teto do escritório apagando na palavra 2 de R2 e acendendo na 5. O teste copia o `edit.json` e troca o arquivo da câmera por um tom do FFmpeg para o áudio do N2. |
| `e2e/sala-orcamento.json` | Sala perto do limite do orçamento (63 de 64 equivalentes 2k e 3,4 de 4 M de triângulos), só com assets CC0 reais do catálogo: mede memória e tempo no pior caso que o validador aceita. É uma fixture técnica, não uma referência de cenário. |
| `documents/valid/` | Documentos válidos. O `*.expected.json` traz a resolução esperada (`resolved`) e os avisos do lint N0 (`lint`: código, sala, pessoa, primeiro e último quadro, zona). `box-warnings` tem um aviso de cada caixa, um objeto fora do quadro e o que não avisa (monitor apoiado, painel embutido, cabos no chão). |
| `documents/invalid/` | Um documento por regra. O `*.expected.json` traz os erros esperados. `json-invalid`, `json-duplicate-key` e `number-not-finite` dependem do texto bruto. |
| `render-input/valid/` | Inputs do construtor (com o `library` e o papel de cada arquivo) (`clipforge.scene3d-render-input` v1) gerados dos documentos válidos, com caminhos absolutos fictícios: N3 (quadros), N4 (quadros de prova) e N7 (intervalo). |
| `render-input/invalid/` | Um input por regra, com `*.expected.json`. |
| `rooms/` | Sala-base de exemplo (`bancada-exemplo.room.json`, com lugar nomeado e variantes, uma que não combina) e `invalid.json`: um caso por regra, como mudança do exemplo. |
| `boards/cases.json` | Casos da escolha de quadros das pranchas: entrada, quadros por prancha com os motivos e a prancha da peça. O caso `dolly-three-rooms` (F3) sai de `documents/valid/dolly-three-rooms.json` e traz a pilastra e a velocidade do deslize. |

## Como o harness roda um documento

1. Leia o `*.expected.json`; `document` é relativo a ele e `context` aponta para
   `context.json`.
2. Leia o documento como **texto UTF-8** e valide com o `edit.json`, o
   `words.json` e o catálogo do contexto.
3. Compare `issues` como **conjunto** de trios `(severity, code, path)`. A ordem e
   a mensagem não entram, mas a mensagem precisa existir. Erro a mais é falha.
4. `valid` é igual a «nenhuma issue com `severity: "error"`».
5. Nos válidos, compare `resolved` (quadros, salas, assets, memória de vídeo
   estimada e eventos em quadros) e os achados do lint N0.

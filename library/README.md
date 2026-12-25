# Biblioteca

O que já existe para reusar em todos os módulos, numa lista só. Cada módulo continua dono do catálogo dele; aqui só se lê.
A regra de cada campo da ficha está em [`docs/index.html#biblioteca`](../docs/index.html#biblioteca).

| Arquivo | O que faz |
|---|---|
| `contract.py` | A ficha `clipforge.library-item` v1 e a conferência dela. Exemplos certos e errados em `fixtures/`. |
| `exporters/` | Um arquivo por módulo: lê o catálogo dele e devolve fichas. |
| `index.py` | Junta as fichas num índice gerado, fora do Git, e confere tudo (`check`). |
| `search.py`, `glossary.json` | A busca em português e as palavras em inglês que ela também aceita. |
| `sheet.py` | A página com as imagens que já existem. |
| `previews/` | Pede ao módulo dono a imagem que falta e a guarda fora do Git (`previews`). |
| `brand_copies.py` | Compara os quatro lugares que repetem cor e fonte de cada marca; um teste o usa. |

```powershell
& .venv/Scripts/python.exe -m library search balcão
& .venv/Scripts/python.exe -m library list --kind track --owner lotus --owner livre
& .venv/Scripts/python.exe -m library sheet folha.html balcão
& .venv/Scripts/python.exe -m library previews --dry-run     # as imagens que faltam, sem desenhar
& .venv/Scripts/python.exe -m library check
```

A busca não acha um item de título em inglês? Acrescente a palavra ao `glossary.json`. Os ícones do motor entram pelo nome que o
documento usa (`ship`), como etiqueta da peça que os desenha: um ícone novo precisa do nome em português ali, e um teste cobra.

Item novo num módulo aparece sozinho. Módulo novo: um arquivo em `exporters/`, com `MODULE`, `inputs` e `export`, e o nome na
lista `ALL`.

# Biblioteca

O que já existe para reusar em todos os módulos, numa lista só. Cada módulo continua dono do catálogo dele; aqui só se lê.
A regra de cada campo da ficha está em [`docs/index.html#biblioteca`](../docs/index.html#biblioteca).

| Arquivo | O que faz |
|---|---|
| `contract.py` | A ficha `clipforge.library-item` v1 e a conferência dela. Exemplos certos e errados em `fixtures/`. |
| `exporters/` | Um arquivo por módulo: lê o catálogo dele e devolve fichas. |

Item novo num módulo aparece sozinho. Módulo novo: um arquivo em `exporters/`, com `MODULE`, `inputs` e `export`, e o nome na
lista `ALL`.

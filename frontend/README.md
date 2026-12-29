# Tela do ClipForge

React com TypeScript, montada pelo Vite. Fala só com a API local (`http://127.0.0.1:5187`): sem analytics, fonte da web ou serviço
externo.

O `scripts/start.ps1`, na raiz, abre a API e a tela juntas. Só a tela, com a API já aberta: `npm run dev`.

Em `src/`, cada assunto tem a sua pasta, e na raiz ficam só a entrada e o menu. O que há em cada pasta e o que cada uma pode usar:
[docs/index.html#arquitetura](../docs/index.html#arquitetura); o teste `tests/folderBoundary.test.ts` confere.

Testes, build e lint, na raiz do repositório: `& .venv/Scripts/python.exe scripts/run_tests.py frontend`.

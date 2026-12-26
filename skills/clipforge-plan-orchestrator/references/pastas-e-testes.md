# Pastas, testes e máquina com vários agentes

## Pastas

| Situação | Pasta |
|---|---|
| Agentes escrevendo ao mesmo tempo | Uma worktree e uma branch para cada um |
| Um depois do outro | A mesma |
| Só leitura | A mesma |
| Ajuste de um ou dois arquivos ao lado de outro agente | A mesma, testando com `--alone` e os próprios caminhos |

Na mesma pasta, a mudança pela metade de um quebra o teste do outro e descarta o resultado que já tinha passado.

`<plano>` é um nome curto do trabalho, um só mesmo quando são vários planos. Rode do checkout principal, para uma pasta não nascer dentro da outra:

```powershell
git worktree add -b <plano> .claude/worktrees/<plano> main              # a branch de integração
git worktree add -b <plano>-<parte> .claude/worktrees/<plano>-<parte> <plano>    # a de um agente
```

- A pasta nova não tem o que o Git ignora. O `run_tests.py` acha o `.venv` do checkout principal sozinho. O resto é copiado do checkout principal, só para quem vai usar: `node_modules` de `animation/`, `animation/render/`, `frontend/` ou `verticalad/renderer/`, e `animation/dist`. Nada é instalado nem baixado.
- Cada pasta compila o .NET de novo na primeira vez, e tudo ocupa disco: não crie pasta para quem só lê.
- Os arquivos sem commit do checkout principal são do usuário. Não vão para a pasta nova e ninguém mexe neles.
- `git stash` é um só para todas as pastas: não use.
- **Juntar:** com a entrega conferida, `git merge --no-ff <plano>-<parte>` na pasta de integração. Conflito quem resolve é a coordenação, relendo os dois lados. Parte lançada antes disso e que precise da mudança traz a branch de integração para a dela.

## Testes

| Quem e quando | Comando |
|---|---|
| Agente, enquanto mexe | `python scripts/run_tests.py <suíte> -- <arquivo ou filtro>` |
| Agente, depois de uma falha | O mesmo, só com o que falhou |
| Agente, no fim, uma vez | `python scripts/run_tests.py --changed <seus caminhos>` (com `--alone` se dividir a pasta) |
| Coordenação, ao juntar partes que se tocam | As suítes das duas partes |
| Coordenação, uma vez, antes de pedir o ok | `python scripts/run_tests.py --full` |

- `--changed` deixa de fora os testes de render. Mudança que os afeta pede o nome da suíte.
- A suíte inteira no meio do trabalho é o desperdício mais comum: espera na fila e responde o que o teste focado já diria.
- Antes de medir tempo ou memória, espere os agentes pararem e use `--measure`. Número tirado com a máquina cheia é provisório, e se diz isso.

## Máquina

- A fila é uma só para testes, renders e transcrições de todas as pastas ([como funciona](../../clipforge-vertical-ad/references/fila-da-maquina.md)).
- Memória cheia é o que mais segura a fila. Com ela alta, lance o próximo agente quando um terminar.
- O usuário pode estar usando o computador. Pare só os processos que esta orquestração abriu.

## Commits

Um ou poucos por parte, só com os arquivos dela, por `python scripts/commit_paths.py`. Em arquivo compartilhado, `--list` mostra os trechos e `--pick` leva só os seus. Mudança em Skill passa pela conferência antes do commit.

Com vários agentes mexendo em Skills, cada um escreve em `## Unreleased` e a coordenação dá o número da versão ao juntar.

## Limpeza

Depois do merge na `main`:

1. Confira em cada pasta se sobrou arquivo sem commit ou ignorado que valha guardar (`git status --short --ignored`). `artifacts/` de uma worktree some com ela: copie antes o que o usuário vai querer.
2. `git worktree remove <pasta>`, sem `--force`. Se recusar, olhe o motivo.
3. `git branch -d <branch>`, que recusa branch ainda não juntada.

Só as pastas e branches desta orquestração. As outras podem ser de outra sessão.

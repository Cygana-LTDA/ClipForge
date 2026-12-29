# Pastas, testes e máquina com vários agentes

## Pastas

| Situação | Pasta |
|---|---|
| Agentes escrevendo ao mesmo tempo | Uma worktree e uma branch para cada um |
| Um depois do outro | A mesma |
| Só leitura | A mesma |
| Ajuste de um ou dois arquivos ao lado de outro agente | A mesma, testando com `--alone` e os próprios caminhos |

Na mesma pasta, a mudança pela metade de um quebra o teste do outro e descarta o resultado que já tinha passado.

`<plano>` é um nome curto do trabalho, um só mesmo quando são vários planos:

```powershell
python scripts/agent_folder.py <plano> --base main                                      # a branch de integração
python scripts/agent_folder.py <plano>-<parte> --base <plano> --files <caminhos>        # a de um agente
python scripts/agent_folder.py --base <plano>                                           # só o sinal, sem criar nada
```

- **O sinal** responde «pode abrir mais um» ou «não abra» (código 4), com o motivo e a conta. Diz não com dois agentes já escrevendo, com alguém há mais de um minuto na fila, com esperas longas ou rodadas acima do tempo na última hora, com pouca memória livre, ou se outra pasta já muda um dos `--files`. Sem ninguém escrevendo em outra pasta, o que passou na última hora só avisa. Os limites vêm do registro de um dia medido e estão explicados no próprio programa.
- **Arquivos disputados:** ele lista o que duas pastas abertas estão mudando, com commit ou sem. O que já foi juntado à integração não conta. Resolva antes da junção: um dos dois agentes larga o arquivo.
- **A pasta nasce pronta:** `node_modules` do checkout principal e `animation/dist` feita das fontes dela. O `run_tests.py` acha o `.venv` sozinho. Nada é instalado nem baixado. «FALTA» na resposta quer dizer que ela não está pronta.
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
| Coordenação, uma vez por grupo de entregas juntadas | `python scripts/run_tests.py --changed <arquivos do grupo>`, na pasta de integração |
| Conferência | Nada do que já passou: só o que ela plantar ou achar |
| Coordenação, uma vez, antes de pedir o ok | `python scripts/run_tests.py --full`, que não divide a máquina com outro teste |

- `--changed` deixa de fora os testes de render. Mudança que os afeta pede o nome da suíte.
- A suíte inteira no meio do trabalho é o desperdício mais comum: espera na fila e responde o que o teste focado já diria.
- Os arquivos do grupo: `git diff --name-only <commit de antes do grupo>`.
- **Junte primeiro, teste depois.** Entregas que ficam prontas perto uma da outra entram juntas, e o grupo é testado uma vez. Falhou? Repita só o que falhou para achar de qual delas veio. Não espere uma entrega demorada só para aumentar o grupo.
- **O que passou não roda de novo.** O rodador reconhece os mesmos arquivos em outra pasta e com outro commit, e diz `REAPROVEITADO`. Isso é resposta, não falta de teste. `--no-reuse` só com suspeita de teste que falha de vez em quando.
- **Um teste para cada comportamento que pode dar errado,** não um para cada detalhe. Antes de criar, procure o que já percebe o mesmo defeito e aumente aquele. Sobra teste? Prove plantando o defeito: só sai o que outro também pega.
- **Rodada longa tem vigia.** Acima de 2 minutos, ligue junto `python scripts/run_log.py --watch`, na mesma pasta: ele escreve uma linha na hora em que uma suíte falha e termina com a rodada, também quando ela morre. No Claude Code, pela ferramenta Monitor com o prazo máximo (30 min); se o prazo acabar antes da rodada, ligue de novo. Falhou: prepare o conserto enquanto o resto roda, sem mudar a pasta em teste, e a coordenação conta ao usuário na hora, sem esperar a pergunta.
- Antes de medir tempo ou memória, espere os agentes pararem e use `--measure`. Número tirado com a máquina cheia é provisório, e se diz isso.

## Máquina

- A fila é uma só para testes, renders e transcrições de todas as pastas ([como funciona](../../clipforge-vertical-ad/references/fila-da-maquina.md)).
- `python scripts/run_log.py` diz por que cada rodada falhou, e `python scripts/queue_waits.py <começo>`, por que se esperou.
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

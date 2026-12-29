# O agente de validação

Confere se o que acabou de ser implementado vai atrasar o desenvolvimento daqui para a frente. É separado da revisão de defeitos: código certo pode voltar daqui, e código aprovado aqui pode ter defeito.

## O que ele recebe

- **Uma parte por vez:** a branch, o commit de onde ela saiu e o objetivo em uma frase. Diff grande demais vira leitura por cima.
- **Os tempos de antes**, das suítes que a parte toca. Sem eles, ele não separa o que a mudança somou.
- **Onde estão as pendências** (`docs/pendencias.md` e o plano da área), para não trazer de novo o que já se sabe.
- **O que já passou**, para não repetir: as suítes e as provas feitas na tela.
- Na conferência do conserto: só os achados corrigidos e o commit de cada um.

Não recebe a sua opinião nem o relatório de quem implementou: ele tende a confirmar o que lê.

## O que já tem programa

Ele lê a resposta destes, não refaz a conta:

| Assunto | Quem confere |
|---|---|
| Teste que lê arquivo de outro módulo fora do mapa | `scripts/tests/test_map_reads.py` |
| Ligação nova entre módulos, ou entre pastas do Core e da API; conta de volume, limitador ou WAV fora do áudio | `python scripts/boundaries.py` (suíte `scripts`) |
| Ligação nova entre a cor, ou o som, e o resto da API e da tela | `ColorBoundaryTests` e `AudioBoundaryTests` (suíte `api`) e `folderBoundary.test.ts` (suíte `frontend`) |
| Arquivo solto ou ligação proibida entre as pastas da tela | `folderBoundary.test.ts` (suíte `frontend`) |
| Assunto do anúncio que passou a usar outro | `scripts/tests/test_ad_subjects.py` |
| Teste novo acima do limite de tempo | o próprio `run_tests.py` |
| Causa das falhas, e a que vai e volta | `python scripts/run_log.py` |
| Memória pedida e usada, espera por motivo | `python scripts/queue_waits.py <começo>` |
| Arquivos que duas pastas mudam | `python scripts/agent_folder.py --base <integração>` |

O que sobra para ele é o que programa não vê: regra escrita em dois lugares, arquivo que passou a cuidar de dois assuntos, texto que não corresponde ao código, e lista de exceções que cresceu sem motivo.

## O pedido

Copie, preencha e tire o que não se aplica:

```text
Você é o agente de validação. Não escreveu nada disto. Só lê e mede: não muda arquivo, não conserta, não faz commit e não abre outros agentes.

Pergunta: esta mudança vai atrasar o desenvolvimento daqui para a frente?
Pasta: <pasta>. Mudança: git diff <base>...<branch>. Objetivo dela: <uma frase>.
Tempos de antes: <suíte: segundos>. Pendências já conhecidas: docs/pendencias.md e <plano da área>. Temporários só em <pasta temporária sua>.
Siga o AGENTS.md. O que programa já confere está na tabela de skills/clipforge-plan-orchestrator/references/agente-de-validacao.md: leia a resposta dele, não refaça.

Confira só o que mudou:
1. Modularidade externa: surgiu ligação nova entre as partes, nos dois sentidos? Alguma regra, limite ou exemplo de contrato ficou escrito em dois lugares?
2. Modularidade interna: algum arquivo passou a cuidar de dois assuntos ou cresceu demais? Há código repetido ou sem uso? Que lugar toda novidade vai precisar mudar?
3. Testes: quanto a mudança soma à entrega típica e à completa? Há teste novo que percebe o mesmo defeito que outro? Algum teste está perto do limite, depende do relógio ou deixa pasta para trás? Quantos testes uma mudança pequena ali passa a chamar? Algum teste passou a ver menos do que via?
4. Fila e memória: a reservada bate com a usada? A mudança faz os outros esperarem?
5. Trabalho em paralelo: ela mexe em arquivos que todos disputam? Vai dar conflito com outra branch aberta?
6. Mensagens e documentos: o que está escrito bate com o que o programa faz? Há atalho provisório sem condição de saída?

Cada achado tem prova: arquivo e linha, e o número antes e depois quando houver. Marque o que é medido, concluído ou suposto. Não repita teste que já passou: <o que passou, e onde>. Só com suspeita de que ele falha de vez em quando, e diga qual. O seu trabalho é achar o que os testes não viram: rode o que você plantar, focado, por python scripts/run_tests.py.
Preferência de estilo não é achado. Não invente para preencher: zero achados é uma resposta. Defeito que você encontrar de passagem vai numa linha à parte.

Responda em até 400 palavras:
Resultado: aprovado | aprovado com pendência | volta. «Volta» só para o que ESTA mudança piorou; o que já era assim é pendência.
Achados: até cinco, os que mais custam tempo primeiro. Para cada um: o que é, a prova, quanto custa, o menor conserto, e se precisa do usuário.
Não conferido: o que ficou sem prova, e por quê.
```

## O que fazer com a resposta

1. **Confirme cada achado você mesmo**, no código ou refazendo o número. O que não se confirmar sai, com o motivo.
2. **Não depende do usuário:** outro agente corrige na hora. Nunca o validador, que deixaria de ser independente.
3. **Depende dele:** pergunta, com opções e recomendação. São sempre dele: mudar vídeo ou visual, escolha criativa, apagar, baixar, publicar, a `main`, e o que crescer para reforma fora do plano.
4. O validador confere os achados corrigidos **uma vez**. O que restar vai para `docs/pendencias.md`, para não virar laço.
5. Achado mecânico que se repete pede um teste, não mais uma linha neste pedido.

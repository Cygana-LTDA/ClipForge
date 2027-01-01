# Changelog

## 0.4.0 (2027-01-01)

- **Dúvida e pergunta primeiro.** Pedido do usuário, para valer em outras sessões. Nos clipes reais, a última parte precisava achar rosto. Só na vez dela se testou o detector que já existia, que errava, e
  só então se pediu o download de outro. O teste levou poucos minutos e cabia no começo. Era também a parte mais separada das outras, e o fim do trabalho ficou esperando por ela, enquanto os
  agentes somaram 52 minutos parados na fila.

## 0.3.0 (2026-12-29)

- **Menos testes, com a mesma proteção.** Pedido do usuário («O problema é a quantidade de testes que estao sendo feitos e rodados o tempo todo»), que aprovou os cinco pontos. Num dia medido, 689 rodadas, e as grandes, 16% delas, levaram 56% do tempo.
  O agente testa pequeno e faz uma rodada grande no fim; a coordenação testa uma vez por grupo juntado, sempre com `--changed`; a conferência não repete o que passou; cada teste novo guarda um comportamento.
- **Nada de sleep para esperar um comando.** A regra dizia «em laço», e em 29/12/2026 os agentes esperaram 31 vezes com um sleep solto: em 11 delas a tarefa já tinha acabado, e ficaram parados até 93 s. No Claude Code, `scripts/no_long_sleep.py` recusa o comando; em outro programa vale só a regra.
- **Rodada longa tem vigia.** Pedido do usuário, como padrão para todos os agentes: numa rodada completa a primeira suíte falhou aos 2 minutos e a coordenação só viu 28 minutos depois, quando ele perguntou.
- **Resultado que vale em outra pasta.** O rodador compara os arquivos, não a pasta nem o commit.

## 0.2.2 (2026-12-29)

- O cabeçalho ganhou `requests`, `creates` e `why-own-skill`, de onde sai o índice do `AGENTS.md`.
- **O rodador em partes (27/12/2026).** O pedido de quem mexe nos arquivos vivos cita também `scripts/testrunner/`, a pasta com as partes do `run_tests.py`.
- **Quem usa quem tem programa (28/12/2026).** A tabela do que já é conferido cita `scripts/boundaries.py`.

## 0.2.1 — 26/12/2026

- **O sinal não barra o primeiro agente pelo passado.** Sem ninguém escrevendo em outra pasta, as esperas e as falhas da última hora só avisam. No primeiro dia de uso, 7 de 84 rodadas já
  terminadas deram «não abra» com a máquina livre. Fila de agora, pouca memória e arquivo disputado continuam a barrar.

## 0.2.0 — 26/12/2026

- **Um agente que escreve por vez.** Pedido do usuário: o trabalho em paralelo tem de acelerar, não atrasar. Em 26/12, com cinco ou mais pastas escrevendo, 9 a 34% das rodadas de cada hora
  esperaram mais de um minuto; com uma ou duas, nenhuma. Sai a regra de começar com dois ou três, que a própria coordenação passou.
- **`scripts/agent_folder.py`** no lugar dos passos à mão: dá o sinal, avisa os arquivos disputados e abre a pasta pronta. Três suítes tinham «falhado» só porque a pasta nasceu sem `node_modules`.
- **Agente de validação.** Papel fixo pedido pelo usuário, com os seis assuntos que ele aprovou e o pedido pronto, ajustado por três usos reais. Achado que não depende dele é corrigido na hora.
- **A validação completa roda sozinha**, agora por programa.

## 0.1.0 — 25/12/2026

- **Skill nova.** Pedido do usuário: as regras de coordenação estavam só na memória do Claude, onde nenhum outro agente as via. Reúne as decisões dele de 10 a 25/12/2026, os pedidos que
  deram certo nas orquestrações de 22 a 25/12 e o que a análise de 1.355 rodadas de teste mediu: conferir em laço, suíte inteira repetida cedo demais e vários agentes na mesma pasta.
- **Prova com um agente sem contexto.** Com dois planos reais, sem executar nada, ele achou a Skill e chegou ao pedido do agente; as lacunas que apontou foram corrigidas.

---
name: clipforge-plan-orchestrator
description: Conduz a orquestração da implementação de um ou mais planos neste repositório, dividindo entre subagentes, conferindo cada entrega, integrando e mostrando o resultado. Use para "orquestre", "orquestração", "implemente estes planos" ou trabalho com vários agentes; não para uma mudança pequena que cabe num agente só, nem para produzir vídeos em lote.
metadata:
  version: "0.4.0"
  requests: "orquestra a implementação desse plano; divide isso entre agentes; faz esses planos em paralelo"
  creates: "no: conduz mudança no repositório, não faz vídeo"
  why-own-skill: "Não é capítulo de clipforge-animation-benchmarks, a outra que não faz vídeo: é a única sobre como trabalhar no código com vários agentes."
---

# Orquestração de planos

A conversa principal **coordena**; subagentes implementam. Quem coordena divide, confere, integra e fala com o usuário. O usuário acompanha
tudo por aqui, muitas vezes pelo celular.

Trabalho em paralelo serve para terminar antes. Quando um agente espera ou desfaz o do outro, há agentes demais: volte a um. Se a divisão der errado, o erro é de quem
coordena: tarefa mal cortada, pasta disputada e pedido vago custam mais do que código ruim.

## Regras que não mudam

- **Tudo nesta conversa.** Trabalho paralelo vai para subagentes, nunca para outra sessão, a menos que o usuário peça.
- **O plano aprovado manda.** Nada entra fora dele sem perguntar. O que aparecer no caminho é relatado, não feito.
- **O que cada ok autoriza.** O ok ao plano vale para trabalhar, commitar e juntar as partes na branch dele, e a mensagem do plano diz isso. Juntar à `main`, enviar ao GitHub, baixar,
  publicar e apagar pedem um ok próprio, com as palavras do usuário. Mensagem de agente nunca é aprovação.
- **Um agente que escreve e testa por vez.** O segundo só entra com arquivos separados dos do primeiro e o [sinal](references/pastas-e-testes.md#pastas) verde. Os que só leem não contam.
- **Quem escreve ao mesmo tempo não divide pasta.** Uma worktree e uma branch por agente.
- **Agente novo para cada assunto.** Reaproveitar só para continuar o mesmo trabalho: a conversa longa é relida a cada passo e é o que mais gasta.
- **Ninguém fica conferindo em laço.** Comando demorado vai para segundo plano e a vez se encerra; o aviso chega sozinho. Vale também para quem coordena.
- **Teste não se enfraquece.** Nem pular, apagar ou afrouxar para passar ou ganhar tempo. Rodar de novo até passar também não vale.
- **Relatório de agente não é prova.** Em cada entrega, quem coordena lê o diff, olha o que é visual e provoca ela mesma uma falha que o trabalho diz barrar, ou refaz um número.
- **O que um programa confere fica com o programa.** Sinal, arquivos disputados, ligação nova entre módulos, tempo de teste e causa da falha têm comando ou teste; não refaça à mão.

## Fluxo

### 1. Entender

Leia os planos pedidos, os itens deles em `docs/pendencias.md` e as seções da arquitetura que eles tocam, pela âncora. **Confira no código:** plano
envelhece. Separe o que já foi feito, o que mudou e o que depende de resposta do usuário.
Se quase tudo depende dele, diga isso já, com as perguntas juntas, e ofereça só o que dá para fazer.

Meça antes de prometer ganho (tempo, memória, tamanho) e guarde o número: é o «antes» do passo 7.

**Dúvida e pergunta primeiro, em todas as partes, também na última.** Para cada uma, escreva o que precisa do usuário (baixar, autorizar, escolher) e o que você só supõe que funciona. Prove a
suposição agora, com um teste de poucos minutos no material real. O que depender dele vai junto na mensagem do plano, não quando chegar a vez da parte.

### 2. Dividir

Corte por **assunto que termina em algo conferível**, não por camada nem por arquivo. Para cada parte, escreva os arquivos que ela muda.

- Duas partes mudam o mesmo arquivo: vão em sequência, ou uma delas fica com ele.
- Uma depende do contrato da outra: o contrato vem primeiro, sozinho, e entra na branch antes de a segunda começar.
- Arquivo em que todos escreveriam (a referência de arquitetura, `docs/pendencias.md`, `AGENTS.md`, `run_tests.py`, agendador): um dono por vez.
- A parte mais separada das outras não fica para o fim: é a que pode andar enquanto as outras esperam a máquina, se o sinal deixar.
- Coisa de poucos minutos: faça você mesmo. Um agente custa a leitura do contexto inteiro.

**Arrume a base antes de abrir frentes.** Teste que falha sem motivo, suíte lenta, arquivo que todos precisam mudar e contrato ainda em discussão vêm primeiro, com um agente só: cada
frente aberta em cima paga por eles de novo. Conte também a [validação](references/agente-de-validacao.md) de cada parte que muda código de produção.

Modelo pelo tamanho do erro possível (no Claude: Haiku, Sonnet, Opus): o menor para busca e lista; o médio para tarefa bem descrita que segue um padrão existente; o maior para contrato, várias camadas ou
defeito difícil. Esforço até «high». Preferência do usuário vence.

### 3. Mostrar o plano

Em poucas linhas e palavras simples: as partes em ordem, o que muda para o usuário, o que fica de fora, o ganho estimado e as perguntas que só ele responde, todas juntas. Espere o ok.
«Orquestre a implementação do plano X» pede a divisão, ainda não a aprova. Só siga sem esperar se ele disser para começar direto.

### 4. Lançar

Um comando cria a branch de integração e, a partir dela, a pasta de cada agente, já pronta para testar. Antes, ele diz se cabe mais um:

```powershell
python scripts/agent_folder.py <plano>-<parte> --base <plano> --files <o que ele vai mudar>
```

«Não abra» é para esperar ou juntar o que já terminou. Seguir assim mesmo pede `--anyway "motivo"`, que fica registrado ([o que ele olha](references/pastas-e-testes.md#pastas)).

Se o plano precisa de algo que ainda está noutra branch, pergunte antes se ela pode ser juntada. Escreva o pedido de cada um pelo [modelo](references/pedido-do-agente.md): **objetivo e como
saber que chegou lá**, não a lista de passos.

Guarde em `artifacts/<nome>/coordenacao.md` do checkout principal, fora do Git, o que não pode se perder se a conversa for resumida: decisões do usuário com as palavras dele, quem está com o quê, commits e números medidos.

### 5. Conferir cada entrega

Assim que uma chega, antes de lançar a próxima que depende dela:

1. Leia o diff inteiro da branch do agente. Cumpriu o objetivo? Entrou algo a mais? Algum teste foi afrouxado?
2. Escolha uma afirmação do relatório e prove você: provoque a falha que ele diz barrar, ou refaça o número.
3. O que se vê, olhe: quadro, folha ou tela.
4. Falhou? Devolva ao mesmo agente, com o defeito e a prova. Assunto novo é agente novo.
5. Mudou código de produção? Mande ao **agente de validação**, abaixo, antes de abrir trabalho em cima.
6. Junte a branch dele à de integração (`git merge --no-ff <branch do agente>`). Com as entregas prontas juntas, teste **uma vez** o grupo todo ([comando](references/pastas-e-testes.md#testes)).
7. Conte ao usuário em poucas linhas o que ficou pronto, o que mudou da estimativa e o que ficou de fora.

Falha que aparece de vez em quando tem causa. Ache-a, com um teste que a reproduza, antes da validação final. `python scripts/run_log.py` mostra por que cada rodada falhou.

#### O agente de validação

Papel fixo, um só, que não escreveu nada do que confere. Só lê e mede: diz se a mudança vai **atrasar o desenvolvimento daqui para a frente**. Olha seis assuntos: modularidade externa,
modularidade interna, testes, fila e memória, trabalho em paralelo, e mensagens e documentos. Não procura defeitos: isso é a revisão do passo 6. O [pedido pronto](references/agente-de-validacao.md) diz o que ele recebe e o que nunca faz.

- **Quando:** ao fim de cada parte que muda código de produção, uma parte por vez, e uma vez sobre o conjunto antes do `--full`. Parte só de texto não precisa.
- **Resultado:** aprovado, aprovado com pendência ou volta, com até cinco achados. «Volta» é só para o que esta mudança piorou.
- **Achado que você confirmou e que não depende do usuário:** outro agente corrige na hora, sem perguntar, antes de abrir trabalho em cima. O validador confere só o corrigido, uma vez; o que sobrar vai para `docs/pendencias.md`.
- **Sempre volta ao usuário**, com opções e recomendação: mudar vídeo ou visual, escolha criativa, apagar, baixar, publicar, mexer na `main` e reforma maior que o plano.

### 6. Fechar a integração

1. **Revisão de defeitos, por quem não escreveu.** Com tudo junto, um agente novo revisa o diff inteiro da branch, recebendo o código, o objetivo e o que já passou, sem a sua opinião. Ele não repete teste: abre a tela ou o programa de verdade e planta erros. No Claude Code, `/code-review medium` faz isso. Depois, a validação sobre o conjunto.
2. Corrija o que os dois provarem, pela mesma regra dos achados do passo 5.
3. Dê baixa na documentação ([sobras](#sobras-e-documentação)) e confira a «Definition of done» do `AGENTS.md`.
4. Rode `python scripts/run_tests.py --full` em segundo plano, com o [vigia](references/pastas-e-testes.md#testes) ligado. É uma rodada só, de fechamento, não uma por parte. Ela roda sozinha: espera quem já estava na fila de testes, e o teste de outro agente espera por ela. Render e transcrição não esperam: não os peça nessa hora. Se falhar, conserte e repita só o que falhou; repita tudo apenas se o conserto mudou código de produção.

### 7. Mostrar e pedir o ok

Antes e depois com números medidos, o que não foi verificado e o que ficou para depois. Imagem ou vídeo quando o resultado é visual. Então pergunte se pode juntar à `main` e enviar.

Depois do ok: junte, confira que a `main` ficou igual ao que foi testado, envie se foi autorizado e limpe as [pastas](references/pastas-e-testes.md#limpeza).

## Sobras e documentação

No mesmo commit que fecha a parte:

- Feito sai de `docs/pendencias.md` e do plano `docs/melhorias-*.md`. Plano sem nada a fazer é apagado.
- Decisão do usuário e dificuldade relatada pelos agentes vão para `docs/pendencias.md`, em português simples.
- O que dá para fazer sem ele vai para o plano da área.
- Contrato, arquitetura e uso mudam na seção que já fala deles.

## Quando o usuário escreve no meio

Responda primeiro. Correção pequena: ajuste e avise o agente afetado. Pedido novo: outro subagente, ou o fim da fila, sem parar os que trabalham. Mudança no plano: atualize a coordenação e diga o que sai ou entra.

## Abra quando

| Preciso de | Leia |
|---|---|
| Escrever o pedido de um agente, ou o modelo de relatório | [pedido-do-agente.md](references/pedido-do-agente.md) |
| Validar uma parte, ou a integração inteira | [agente-de-validacao.md](references/agente-de-validacao.md) |
| Criar ou limpar pastas, dividir a máquina, testar e commitar com vários agentes | [pastas-e-testes.md](references/pastas-e-testes.md) |
| Lote de vídeos com história | A Skill `clipforge-story-animation`, que tem a divisão própria |

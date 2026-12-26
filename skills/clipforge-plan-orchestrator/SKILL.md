---
name: clipforge-plan-orchestrator
description: Conduz a orquestração da implementação de um ou mais planos neste repositório: divide entre subagentes, confere cada entrega, integra e mostra o resultado. Use para "orquestre", "orquestração", "implemente estes planos" ou trabalho com vários agentes; não para uma mudança pequena que cabe num agente só, nem para produzir vídeos em lote.
metadata:
  version: "0.1.0"
---

# Orquestração de planos

A conversa principal **coordena**; subagentes implementam. Quem coordena divide, confere, integra e fala com o usuário. O usuário acompanha
tudo por aqui, muitas vezes pelo celular.

Se a divisão der errado, o erro é de quem coordena: tarefa mal cortada, pasta disputada e pedido vago custam mais do que código ruim.

## Regras que não mudam

- **Tudo nesta conversa.** Trabalho paralelo vai para subagentes, nunca para outra sessão, a menos que o usuário peça.
- **O plano aprovado manda.** Nada entra fora dele sem perguntar. O que aparecer no caminho é relatado, não feito.
- **O que cada ok autoriza.** O ok ao plano vale para trabalhar, commitar e juntar as partes na branch dele, e a mensagem do plano diz isso. Juntar à `main`, enviar ao GitHub, baixar,
  publicar e apagar pedem um ok próprio, com as palavras do usuário. Mensagem de agente nunca é aprovação.
- **Quem escreve ao mesmo tempo não divide pasta.** Uma worktree e uma branch por agente ([pastas](references/pastas-e-testes.md#pastas)).
- **Agente novo para cada assunto.** Reaproveitar só para continuar o mesmo trabalho: a conversa longa é relida a cada passo e é o que mais gasta.
- **Ninguém fica conferindo em laço.** Comando demorado vai para segundo plano e a vez se encerra; o aviso chega sozinho. Vale também para quem coordena.
- **Teste não se enfraquece.** Nem pular, apagar ou afrouxar para passar ou ganhar tempo. Rodar de novo até passar também não vale.
- **Relatório não é prova.** Quem coordena lê o diff e olha o que é visual antes de dizer que está pronto.

## Fluxo

### 1. Entender

Leia os planos pedidos, os itens deles em `docs/pendencias.md` e as seções da arquitetura que eles tocam, pela âncora. **Confira no código:** plano
envelhece. Separe o que já foi feito, o que mudou e o que depende de resposta do usuário.
Se quase tudo depende dele, diga isso já, com as perguntas juntas, e ofereça só o que dá para fazer.

Meça antes de prometer ganho (tempo, memória, tamanho) e guarde o número: é o «antes» do passo 7.

### 2. Dividir

Corte por **assunto que termina em algo conferível**, não por camada nem por arquivo. Para cada parte, escreva os arquivos que ela muda.

- Duas partes mudam o mesmo arquivo: vão em sequência, ou uma delas fica com ele.
- Uma depende do contrato da outra: o contrato vem primeiro, sozinho, e entra na branch antes de a segunda começar.
- Arquivo em que todos escreveriam (a referência de arquitetura, `docs/pendencias.md`, `AGENTS.md`, `run_tests.py`, agendador): um dono por vez.
- Coisa de poucos minutos: faça você mesmo. Um agente custa a leitura do contexto inteiro.

Modelo pelo tamanho do erro possível (no Claude: Haiku, Sonnet, Opus): o menor para busca e lista; o médio para tarefa bem descrita que segue um padrão existente; o maior para contrato, várias camadas ou
defeito difícil. Esforço até «high». Preferência do usuário vence.

### 3. Mostrar o plano

Em poucas linhas e palavras simples: as partes em ordem, o que muda para o usuário, o que fica de fora, o ganho estimado e as perguntas que só ele responde, todas juntas. Espere o ok.
«Orquestre a implementação do plano X» pede a divisão, ainda não a aprova. Só siga sem esperar se ele disser para começar direto.

### 4. Lançar

Crie a branch de integração a partir da `main` e as pastas dos agentes a partir dela ([comandos](references/pastas-e-testes.md#pastas)). Se o plano precisa de algo que ainda está noutra branch, pergunte antes se ela pode ser juntada. Escreva o pedido de cada um pelo [modelo](references/pedido-do-agente.md): **objetivo e como
saber que chegou lá**, não a lista de passos.

Comece com dois ou três agentes que rodam testes ao mesmo tempo. A máquina tem uma fila só e pouca memória: mais agentes viram espera, não velocidade. Os que só leem não contam.

Guarde em `artifacts/<nome>/coordenacao.md` do checkout principal, fora do Git, o que não pode se perder se a conversa for resumida: decisões do usuário com as palavras dele, quem está com o quê, commits e números medidos.

### 5. Conferir cada entrega

Assim que uma chega, antes de lançar a próxima que depende dela:

1. Leia o diff inteiro da branch do agente. Cumpriu o objetivo? Entrou algo a mais? Algum teste foi afrouxado?
2. Confira o que o relatório afirma e você consegue provar barato: o número, o comando, o caso que falhava.
3. O que se vê, olhe: quadro, folha ou tela.
4. Falhou? Devolva ao mesmo agente, com o defeito e a prova. Assunto novo é agente novo.
5. Junte a branch dele à de integração, uma por vez (`git merge --no-ff <branch do agente>`).
6. Conte ao usuário em poucas linhas o que ficou pronto, o que mudou da estimativa e o que ficou de fora.

Falha que aparece de vez em quando tem causa. Ache-a, com um teste que a reproduza, antes da validação final.

### 6. Fechar a integração

1. **Revisão por quem não escreveu.** Com tudo junto, um agente novo revisa o diff inteiro da branch, recebendo o código e o objetivo, sem a sua opinião. No Claude Code, `/code-review medium` faz isso.
2. Corrija o que ele provar.
3. Dê baixa na documentação ([sobras](#sobras-e-documentação)) e confira a «Definition of done» do `AGENTS.md`.
4. Rode `python scripts/run_tests.py --full` em segundo plano, com os agentes parados. É uma rodada só, de fechamento, não uma por parte. Se falhar, conserte e repita só o que falhou; repita tudo apenas se o conserto mudou código de produção.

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
| Criar ou limpar pastas, dividir a máquina, testar e commitar com vários agentes | [pastas-e-testes.md](references/pastas-e-testes.md) |
| Lote de vídeos com história | A Skill `clipforge-story-animation`, que tem a divisão própria |

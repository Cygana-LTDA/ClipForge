# Padrão de autoria das Skills do ClipForge

Uma Skill ensina um agente a usar o ClipForge num tipo de trabalho: tudo o que o sistema sabe fazer ali, o que ele
exige, e o que fica livre para criar. Siga este padrão antes de criar ou mudar uma. O verificador
`scripts/check_skills.py` faz cumprir as regras marcadas com ✔, roda na suíte `scripts` e em cada commit que toca
Skills, e diz como consertar o que reprova.

Base: a orientação da Anthropic para Skills
(<https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices>) e para
`CLAUDE.md`/`AGENTS.md` (<https://code.claude.com/docs/en/memory>).

## Onde entra o que é novo

| O que surgiu | Onde vai |
|---|---|
| Função nova num assunto que já tem Skill | Um capítulo em `references/` daquela Skill, ou uma parte de um que existe, com uma linha em «O sistema sabe fazer» |
| Tipo de trabalho novo, que o usuário pede com outras palavras e que nenhuma Skill conduz | Uma Skill nova, com `why-own-skill` |
| Programa que só outro programa chama | `skills/internas.json`, com o motivo |
| Marca, canal ou estilo aprovado | A ficha em `canais/`, nunca uma Skill |
| Regra igual em várias Skills | Um arquivo só, citado pelas outras |
| Rota nova da API, com o que recebe, responde e recusa | A frase na própria rota (`.WithSummary`) e a do erro, nunca uma Skill |

Na dúvida, é capítulo. Muitas Skills parecidas fazem o agente abrir a errada, e a `description` de todas é lida em toda conversa.

O cabeçalho de cada Skill diz isso, dentro de `metadata`, com valores de uma linha entre aspas:

```yaml
metadata:
  version: "1.0.0"
  requests: "troca a música desse vídeo; faz uma trilha mais calma; a música está alta demais"
  creates: "yes"
  why-own-skill: "Não é capítulo de clipforge-story-animation: os mesmos comandos servem a todos os módulos."
```

## Regras

1. ✔ **O `SKILL.md` é um índice**: até ~5 mil tokens (caracteres ÷ 4) e 500 linhas. Ele
   traz o propósito, as regras que não mudam, o fluxo com um parágrafo e um comando por
   passo e uma tabela que aponta as references.
2. ✔ **A `description` é curta**: até 400 caracteres, em terceira pessoa, dizendo o que a
   Skill faz e quando usá-la (e quando não). Não lista o conteúdo nem cita arquivos, e não leva dois-pontos seguidos de
   espaço, que quebram o cabeçalho.
3. **O detalhe vai para `references/`**, a um nível de profundidade do `SKILL.md`, lido
   sob demanda. Uma reference não manda abrir outra reference para ser entendida, fora a que guarda as regras comuns da Skill. ✔ Teto de
   ~8 mil tokens por reference (32 mil caracteres): acima disso, divida por assunto.
4. ✔ **Reference com mais de 100 linhas tem sumário no topo**: uma linha `Conteúdo:`
   seguida dos links para as seções, nas primeiras 30 linhas.
5. ✔ **Nunca mande ler a referência de arquitetura inteira.** Cite a seção pela âncora
   (`docs/index.html#cenario-3d-render`); a âncora precisa existir. O mapa das seções está
   no `AGENTS.md` («Reading the architecture reference by anchor»). Também não mande
   reler o `AGENTS.md`: ele já está carregado, e por isso tem teto próprio ✔ (200 linhas).
6. ✔ **Links relativos existem**, inclusive a âncora (`edit-json.md#campos`). Vale também para
   o que o código cita: um comentário aponta uma seção como `references/<arquivo>.md «Título»`
   (ou `references/<arquivo>.md, "Título"`), o título precisa ser um cabeçalho do arquivo (pode
   ser só o começo dele), e todo caminho `skills/<skill>/(references|scripts)/…` citado em
   qualquer arquivo precisa existir. `CHANGELOG.md`, os planos em `docs/planos/` e
   `docs/pendencias.md` ficam de fora: registram nomes de outra época. Na página da arquitetura, os links para `../skills/` também
   precisam existir.
7. **O que é comum a várias Skills vira uma reference compartilhada**, citada por todas,
   nunca uma cópia (exemplo: a fila da máquina em
   [`clipforge-vertical-ad/references/fila-da-maquina.md`](clipforge-vertical-ad/references/fila-da-maquina.md)).
8. **Comando com muitas opções fica no `--help` do script**; a Skill mostra o comando
   típico e aponta o `--help`. Opção que já mudou uma entrega pode ser explicada numa
   reference.
9. **Nada de casos datados ou histórico no `SKILL.md`** («na peça X de 07/12…»): a regra
   fica, o caso vai para o `CHANGELOG.md` ou para a reference de armadilhas da Skill.
10. ✔ **Versão e `CHANGELOG.md` em toda mudança**: `metadata.version` no frontmatter (patch
    para texto, minor para fluxo novo) e uma entrada no `CHANGELOG.md` ao lado. O verificador
    exige que a primeira entrada com versão seja a do frontmatter, e recusa outro número no texto: quem
    grava `skillVersion` numa proveniência manda ler o cabeçalho. **Com vários agentes na
    mesma branch, ninguém escolhe o número:** cada um põe a sua entrada em `## Unreleased`, sem
    versão (`- **O que mudou (data).** …`), e não mexe no `metadata.version`; quem integra junta as
    entradas, dá um número só e atualiza o frontmatter.
11. ✔ **O índice do `AGENTS.md` sai das Skills.** `metadata.requests` traz pelo menos três pedidos, do jeito que o
    usuário fala, sem repetir o de outra Skill. Depois de mudar um, rode `python scripts/check_skills.py --write-index`;
    a tabela não se edita à mão. O `name` do frontmatter é o nome da pasta.
12. Não mova nem renomeie uma reference que código cite pelo caminho (`git grep` antes).
    Nome de Skill também é gravado em registros e contratos (`skillName`, `actor.skill`): ao juntar
    Skills, o valor antigo continua valendo e a nova explica. Skill de marco encerrado que nada usa vai
    para `skills/_arquivadas/`, fora do verificador.

13. ✔ **Script de Skill serve só a ela.** O que a API, um módulo ou outra Skill importa ou roda
    mora num módulo na raiz (`scheduler/`, `verticalad/`, `scene3d/`…), e a Skill aponta para
    ele. O verificador recusa código de fora que use `skills/<skill>/scripts`; comentário que só
    diz de onde algo veio passa.
14. **Skill ensina a usar o sistema, não um estilo.** Fica como regra: comando, contrato, área segura,
    leitura, licença, segurança, aprovação e o tempo vindo da transcrição. Gancho, estrutura, ritmo,
    duração, legenda, trilha, imagem e capa são **opção**, sem um padrão escondido no texto. Skill que
    cria manda construir o estilo antes, pelo passo comum de [`canais/README.md`](../canais/README.md),
    e guarda o que foi aprovado na ficha do canal, nunca na Skill. O que é de uma marca vira perfil
    opcional, lido só quando o pedido for dela. Onde o programa ainda obriga, escreva «hoje o programa
    exige isto». Não crie teste que exija um estilo.
    ✔ Skill que cria (`creates: "yes"`) separa três seções com estes nomes: **«O programa exige»** (o que é recusado,
    direito, segurança, aprovação), **«O sistema sabe fazer»** (tudo, com o caminho, e o que ele não faz) e **«Você
    escolhe»** (o que está aberto, com exemplos bem diferentes entre si e chamados de exemplo). Também aponta o passo
    comum e manda procurar na [biblioteca](clipforge-asset-library/SKILL.md) antes de fazer algo novo. As outras escrevem
    `creates: "no: <motivo>"`.
15. ✔ **Toda função que o verificador enxerga tem uma Skill que a ensina, ou uma linha em `skills/internas.json`; a rota da API se explica sozinha.** Ele monta a
    lista (`scripts/skills_catalog.py`) com: programas em Python, Node e PowerShell; subcomandos, também os que saem de uma
    lista ou de uma função do próprio arquivo; comandos npm da animação; telas; e as rotas da API, com verbo e endereço,
    tiradas do registro `api-routes.txt`, que um teste da API mantém verdadeiro. Reprova o que nenhum arquivo alcançado pelos
    links de uma Skill cita com uma explicação. Citar não é ensinar: diga para que serve, quando usar e o limite.
    - **Rota.** Basta a frase «para que serve» no registro, que sai da própria rota. A Skill não repete endereço, campo nem código
      de erro: aponta [como achar uma rota](rotas-da-api.md) e diz o que a rota não diz, que é a ordem, a escolha, a aprovação, o
      limite e a armadilha. Uma rota sem a frase reprova, a não ser que uma Skill a ensine.
    - **Rota que não existe reprova**, em qualquer `.md` de uma Skill, com o verbo quando ele está escrito junto. O verificador só
      fala quando tem certeza: endereço escrito desde `/api/` ou `$api`, com o verbo na frente, começado por uma palavra que só a
      API usa (`/projects/{id}/…`), ou `…/cancel` na mesma linha de um desses. Um parâmetro pode ter qualquer nome (`{id}`, `<id>`, `$id`).
      **Ele não vê:** endereço curto sem verbo que também pode ser página, arquivo ou campo (`/production/{id}`, `…/layers`,
      `/profiles`); endereço curto que existe noutra área; o começo de um endereço, citado sem verbo, mesmo que sozinho não responda;
      palavra no lugar de um parâmetro de texto livre (`/vertical-ads/{slug}`); verbo numa linha e endereço na outra; rota citada
      dentro de um script; e nome de campo ou de código de erro.
    - **`skills/internas.json`** é para o que nenhum agente usa, com o motivo, um arquivo por linha. `*` vale por um nome só
      (`historias/*/video.py`), nunca por uma pasta inteira. Linha que sobra também reprova.
    - **O que ele não vê:** opção nova num comando (`--x`) e campo novo num corpo ou num documento; botão ou painel novo numa
      tela que já existe; subcomando lido à mão de `sys.argv` ou `process.argv`, sem `add_parser`; programa `.sh`, `.bat` ou
      em C#; função de uma biblioteca, como um efeito ou uma peça do acervo; e se a explicação está certa ou basta. Nada
      disso reprova: quem cria escreve o capítulo, e quem revisa confere.
16. ✔ **Skill nova se justifica.** `metadata.why-own-skill` cita a Skill existente mais próxima e diz por que o trabalho
    não é um capítulo dela.

17. ✔ **A Skill mora em `skills/`; em `.claude/skills` e `.agents/skills` só há fichas.** São as pastas em que o Claude Code e o
    Codex procuram Skills dentro do repositório. Cada ficha tem o `name` e a `description` da Skill e manda ler o arquivo
    dela em `skills/`. O mesmo `--write-index` as escreve e apaga a de uma Skill que saiu: depois de criar, renomear ou mudar
    a `description`, rode-o. O registro vale só aqui: não copie Skill do ClipForge para `~/.claude/skills` nem `~/.codex/skills`,
    onde a cópia envelhece sem ninguém ver.

## Exceções

Uma Skill que precise passar de um limite por um motivo real entra em `EXCEPTIONS`, no
próprio `scripts/check_skills.py`, com o motivo. Nunca afrouxe o limite para todas.

## Conferir

```powershell
& .venv/Scripts/python.exe scripts/check_skills.py --write-index    # depois de mudar um pedido, a description ou o nome
& .venv/Scripts/python.exe scripts/check_skills.py
& .venv/Scripts/python.exe scripts/run_tests.py scripts -- test_check_skills.py
```

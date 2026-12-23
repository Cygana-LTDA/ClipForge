# Padrão de autoria das Skills do ClipForge

Siga este padrão antes de criar ou mudar uma Skill. Ele existe porque as Skills cresceram
até virar manuais (um `SKILL.md` de ~15 mil tokens) e mandavam ler a referência de
arquitetura inteira (`docs/index.html#…`, ~86 mil tokens). O verificador
`scripts/check_skills.py` faz cumprir as regras marcadas com ✔; ele roda em
suíte `scripts` e precisa passar.

Base: a orientação da Anthropic para Skills
(<https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices>) e para
`CLAUDE.md`/`AGENTS.md` (<https://code.claude.com/docs/en/memory>).

## Regras

1. ✔ **O `SKILL.md` é um índice**: até ~5 mil tokens (caracteres ÷ 4) e 500 linhas. Ele
   traz o propósito, as regras que não mudam, o fluxo com um parágrafo e um comando por
   passo e uma tabela «Abra quando» apontando as references.
2. ✔ **A `description` é curta**: até 400 caracteres, em terceira pessoa, dizendo o que a
   Skill faz e quando usá-la (e quando não). Não lista o conteúdo nem cita arquivos.
3. **O detalhe vai para `references/`**, a um nível de profundidade do `SKILL.md`, lido
   sob demanda. Uma reference não manda abrir outra reference para ser entendida. ✔ Teto de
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
   qualquer arquivo precisa existir. `CHANGELOG.md`, os planos `docs/melhorias-*.md` e
   `docs/pendencias.md` ficam de fora: registram nomes de outra época.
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
    exige que a primeira entrada com versão seja a do frontmatter. Se a Skill
    grava `skillVersion` numa proveniência, o texto acompanha a versão. **Com vários agentes na
    mesma branch, ninguém escolhe o número:** cada um põe a sua entrada em `## Unreleased`, sem
    versão (`- **O que mudou (data).** …`), e não mexe no `metadata.version`; quem integra junta as
    entradas, dá um número só e atualiza o frontmatter.
11. ✔ **Toda Skill entra na tabela de roteamento do `AGENTS.md`** («Skill routing»), e o
    `name` do frontmatter é o nome da pasta.
12. Não mova nem renomeie uma reference que código cite pelo caminho (`git grep` antes).
    Skill de marco encerrado que nada usa vai para `skills/_arquivadas/`, fora do
    verificador.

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

## Exceções

Uma Skill que precise passar de um limite por um motivo real entra em `EXCEPTIONS`, no
próprio `scripts/check_skills.py`, com o motivo. Nunca afrouxe o limite para todas.

## Conferir

```powershell
& .venv/Scripts/python.exe scripts/check_skills.py
& .venv/Scripts/python.exe scripts/run_tests.py scripts -- test_check_skills.py
```

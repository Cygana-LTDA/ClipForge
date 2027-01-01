# Changelog

## 0.7.3 (2027-01-01)

- **O caminho do autor externo aponta o lugar certo (2027-01-01).** `references/exchange.md` tem a ordem e os comandos; o formato da resposta está no `api.md` do motor, que deixou de repetir as rotas.

## 0.7.2 (2026-12-29)

- **Aprovações.** O exemplo do `narrate` usava a API normal com `--scratch-approve`, que aprova briefing, pesquisa e roteiro sozinho. Agora é o de uma raiz descartável, noutra porta, com a condição ao lado: na raiz real, só com ordem dita pelo usuário.
- `references/narration.md`: a raiz real, passo a passo, também para vídeo em pé (o briefing vai em `16:9` só para gerar a voz), e a raiz descartável num comando.
- `narrate --resume` não pede mais `--scratch-approve`: retomar não aprova nada.

## 0.7.1 (2026-12-29)

- Recebe o pedido de vídeo narrado em pé, também o feito só com fotos ou vídeos do usuário, e aponta a `clipforge-narrative-production` para o deitado com pauta e dossiê.

## 0.7.0 (2026-12-29)

- O que o programa exige, o que o sistema sabe fazer e o que se escolhe ficam em seções separadas, e a Skill manda procurar antes na biblioteca. O cabeçalho ganhou `requests`, `creates` e `why-own-skill`, de onde sai o índice do `AGENTS.md`.
- **A narração mudou de pasta (2026-12-28).** `references/narration.md`: numa raiz de dados descartável, a junção é `audio` (a narração fica em `audio/narracao/`), além de `worker` e `voices`.
- **A pausa real se mede em `audio/` (2026-12-28).** A conta saiu de `word_timing.py`, sem mudar resultado nem comando.

- **O roteiro com personagens diz o que o motor tem (2026-12-28).** `references/character-script.md` dizia que não há personagem no catálogo; `character.client` existe. O texto diz o que ele cobre e o que continua sem personagem.

- **A legenda se corrige e um trecho se refaz sozinho (2026-12-28).** Tudo opcional.
  - `audio-narration.json` traz `captionFixes`: a grafia do roteiro onde a palavra casa com a ouvida.
  - A fala é conferida por uma passada do Whisper sem o roteiro como pista; sem ela, o comando diz «fala NÃO conferida».
  - `retake` refaz um trecho, com semente escolhida ou não, ou volta a uma tomada anterior, no mesmo projeto de animação; `seed` por parágrafo na narrativa.
  - `voice-test` compara vozes e sementes sem criar produção.
  - `text.caption` v7 na tabela de versões.

- **A narrativa manda na fala, e a peça pode não ter fala (2026-12-28).** Tudo opcional: `narrative.json` antigo gera o mesmo pedido.
  - `paragraphs` diz onde a voz quebra e quanto espera. Correção: o texto prometia pausa de 150 a 300 ms entre frases, que não existe entre parágrafos.
  - `durationSeconds` faz cena, ou peça inteira, sem fala; `save` e `asset` ganham `--new-project "Nome"`.
  - Fonte com `origin` e `note`, para documento fora da internet e conta própria.
  - `align` casa número por extenso com algarismos, põe a palavra não reconhecida na cena certa e mede a pausa no áudio (`tailFrames`).
  - `narrate` mostra o andamento da conferência das vozes, da fila e da transcrição, e grava `speech-check.json`.
  - `render` diz por que espera e o que foi feito no áudio; `asset` aceita Lottie `.json`.

- **0.6.0 (2026-12-25).** Reúne as entradas sem versão logo abaixo, até a versão anterior.

- **Lint mais rápido (2026-12-25).** Um vídeo de 10 min 24 s é conferido em 5 min 14 s. As regras não mudam.

- **Roteiro maior (2026-12-25).** O `narrate` passa a caber em 80 seções e 400 parágrafos.

- **Conferência no formato do documento (2026-12-24).** `render` compara o MP4 com o tamanho do documento, vertical ou horizontal, no rascunho e na entrega. Antes, uma entrega horizontal certa saía como tamanho errado. As referências dizem o tamanho, os limites e as margens dos dois formatos.

- **Vídeo de 10 min medido (2026-12-24).** Tempo do lint em vídeo longo, retomada quando a API cai, limite de seções e parágrafos do `narrate` e o que muda numa peça que entra na produção narrativa.

- **Lint na fila da máquina (2026-12-24).** `lint` espera o trabalho da API e lê o resultado (`--timeout`). `render --profile delivery` mostra os problemas também quando é o próprio trabalho que confere o lint.

- **Vídeo longo e horizontal (2026-12-24).** O render interrompido continua dos trechos prontos, e o pacote de intercâmbio segue o formato do projeto (`references/exchange.md`).

- **0.5.1 (2026-12-23, sem o crédito do pinguim).** O personagem saiu do motor, e o aviso `lint.credit.required` com ele.

- **0.5.0 (2026-12-23, as versões novas do motor como opção).** `references/document.md` diz o que cada versão nova de legenda, template e cena permite escolher, sem trocar nenhuma por padrão; o destino de anúncio no documento e o comando que lista quadros e áreas livres.

- **0.4.0 (2026-12-23, a voz é escolhida e a estrutura é livre).**
  - Correção: a Skill tratava o clone da voz do usuário como a voz de qualquer canal. Agora ele só narra quando o usuário pede, para um vídeo dele. O `narrate` lê `voice` do `narrative.json`, recusa o clone sem `--owner-voice "<frase dele>"` e, sem escolha, mostra as vozes; novo subcomando `voices`.
  - `sectionKind` deixa de ser preenchido pela posição: sem ele, o roteiro sai em estrutura livre (`structure: "free"`). `pace` troca ou desliga os avisos de abertura, cena, duração e frases iguais.
  - Correção: `narrate` em inglês enviava o idioma `en`, que a API recusa; agora envia `en-us`.
  - Folha de quadros antes do render e crédito obrigatório na descrição.
  - Canal sem kit, fonte secundária, ritmo por voz e para criança.

- **0.3.0 (2026-12-23, o estilo sai da regra).** O arco de conflito, a duração de 15 a 45 s, o ritmo e o tratamento do texto viram opções; a estrutura vem da ficha do canal, construída pelo passo comum de `canais/README.md`. Imagem gerada por IA passa a ser escolha de cada canal. Seguem como regra fonte, leitura, área segura, aprovação e tempo da transcrição. O formato do `narrative.json` e o `composer.py` não mudam.

- **0.2.2 (2026-12-21, personagens retirados).** `references/character-script.md` deixa de citar `character.person` e `cast.counter`, que saíram do motor por ordem do usuário; o formato de roteiro continua, sem repertório fixo de ações.

- **0.2.1 (2026-12-18, reestruturação das Skills).** Só Markdown: `description` mais curta (589 → ~320 caracteres) e os links para «Formato do `narrative.json`» com a âncora certa (`#3-formato-do-narrativejson`).
  - Sumário («Conteúdo:») no topo das references com mais de 100 linhas.

## 0.2.0 (2026-12-15)

- `references/character-script.md`: the script format for stories acted by characters (`character.person`, `cast.counter`): fixed cast, set and props, shot and focus per scene, actions anchored to narration words, narrator vs character lines and speech balloons, one physical action per beat, continuity between cuts, on-screen text, and the per-scene table. Based on the character prototype the user approved on 15/12/2026.
- `examples/build_document_lotus01.py`: the versioned "document from code" example of the F6 Lotus Squad piece (`flow.handoff`); it finds `scripts/composer.py` from the Skill or from a copy inside the repository, and regenerates the approved document byte for byte from that piece's work folder.
- Helper commands added during the F6 Lotus Squad piece (`scripts/composer.py`, tests in `tests/`):
  - `narrate` now sends the narrative `brand` to `/package` (without it the API answered 400 as soon as the manifest had more than one brand) and takes `--resume <productionId>` to continue a production already created instead of generating another narration.
  - New `asset <file> [--name N]`: imports the file as a project asset and stores its `assetId` in the state under a name.
  - New `tracks`: lists the usable tracks of the music catalog.
- `references/document.md`: new section "Documento a partir de código" (the `build_document.py` pattern: word indexes by text, scenes as a table, adjustment of one scene, props only for the phase shown); two pitfalls updated to the F6 lint (the stamp entrance overshoot no longer needs `stampAt` moved; the conservative zone is y 1380 for critical text and y 1460 for captions, not the ad margin).

## 0.1.0 (2026-12-15)

- First version (`docs/motor-animacao.md` §10 F6, "Autoria com Claude").
  - Flow: narrative with a hook of up to 3 s and named scenes, user approval gate,
    narration and Whisper transcript, `clipforge.animation-document` v2, layout lint
    (0 errors), per-scene middle-frame previews and contact sheet, adjustment by
    named scene, delivery render with an independent check of the MP4.
  - `references/`: narrative method (brand-agnostic, from the script method of the
    F5 pieces), narration chain and word-index selection, document authoring and
    known pitfalls, GPT/Claude exchange path (`clipforge.animation-package` /
    `clipforge.animation-import`), quality bar and safety rules.
  - `scripts/composer.py` (stdlib only): `table`, `narrate`, `words`, `align`,
    `save` (with the `--only-scene` guard), `diff`, `scenes`, `lint`, `preview`,
    `render`; tests in `tests/` run against an in-process fake of the API.
  - Proven end to end on a sourced pt-BR piece (4 scenes, 16 s) with existing
    templates: narration by the default voice, lint 0 errors, one named-scene
    adjustment round, delivery MP4.

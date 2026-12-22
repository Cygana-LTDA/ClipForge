# Melhorias do Cenário 3D

Plano pedido pelo usuário em 19/12/2026, a partir das pesquisas sobre edição das salas (fases A a
D), renders auxiliares (E a H) e pendências do módulo (I a P). A maior parte foi entregue em 21 e
22/12/2026. Este documento guarda o que cada fase entregou, as decisões e medidas que explicam o
código e o que ainda falta. O contrato e as regras estão em `docs/index.html#cenario-3d`; os
comandos, na Skill `clipforge-scene3d`; as decisões do usuário, em `docs/pendencias.md`.

## Situação das fases

| Fase | O que é | Entrega |
|---|---|---|
| A | Edição por id, com cascata e lote | `a313184` |
| B1 | Sala-base com variantes, copiada na criação | `0df03c4` |
| B2 | Sala-base referenciada e presa por hash | não feita |
| C | Balcão, bancada e caixa por código | `dcb668f` |
| D | Avisos de limite e colisão | `25c8fb1` |
| E | Prancha limpa e fim do painel cinza | `6ff8715` |
| F | Móvel na frente da pessoa | `8a1548c` |
| G | A pessoa acompanha a luz da sala | `bc0f79b` |
| H | Sombra num passe separado | só o teste, em 22/12, sem código |
| I | Recorte | `2e76bca` |
| J | Gravação real na sala | `8f07b58`, `a59e8f0` |
| K | Sombra de contato | `13d916b`, `371039a`, `079cdb1`, `50add42` |
| L | Avisos do N0 e texto legível | `8bc30c2` |
| M | Pranchas, legenda e tempos | `6b8a11d`, `3fc5e5a`, `7447c02` |
| N | Catálogo | `d4eadcd` |
| O | Kits por roteiro | primeiro kit: `f17defd`, `770692a`, `9a71f6f` |
| P | Câmera e telas | `fe7ff7e`, `99fe69c`, `6d3931b`, `23a2877` |

## Fases entregues: decisões, medidas e limites

### Edição das salas (A, B1, C e D)

- **A.** O contrato do documento não mudou. O `remove` sem `--cascade` recusa e lista o que sairia
  junto. O lote (`apply`) é tudo ou nada e vira uma revisão só. Props antigos não ganham id
  explícito, porque isso mudaria o hash.
- **B1.** O `author new` resolve a base e as variantes e grava um documento comum. A origem fica em
  `revisoes/<nome>.origem.json`, porque o documento é fechado. Variantes aplicam numa ordem fixa, e
  conflito é erro. Os arquivos têm o nome do kit, sem braço.
- **C.** `dims` e `surface` valem só nos paramétricos: escala por eixo estica ripas e puxadores nos
  modelos do catálogo.
- **D.** São avisos, não erros. Medidos em 14 documentos (163 objetos) antes de ligar: com
  tolerância zero, 34 avisos, 23 deles falsos (cabos no chão e painéis na parede); com as
  tolerâncias atuais, 11, todos de caixas que se cruzam de fato.

### Prancha limpa e móvel na frente (E e F)

- **E.** A prancha limpa (`--clean-plate`) é a sala sem a pessoa e sem a sombra dela. O N7, a
  aprovação e o build do anúncio a recusam (`6ff8715`, `23a2877`).
- **F.** A máscara é uma imagem por take, feita no Workbench com cor por objeto, numa sessão curta
  própria e com cache separado. Escolhida entre dez formas por ter hash exato e não depender da
  luz. A borda ficou a no máximo 1,1 px da projeção num balcão girado e a cerca de 0,3 px da borda
  do Cycles em 1080.
- As faces de cima do tampo saem pretas na máscara, em vez de um corte numa altura; assim funciona
  com o móvel girado.
- Limite físico: entre a borda de trás e a da frente do tampo, o mesmo pixel pode ser a mão ou o
  quadril. Diminuem a faixa: tampo de 0,40 a 0,60 m, câmera a 1,0 ou 1,2 m, ou gravar com uma mesa
  coberta com o pano do fundo, 1 a 2 cm mais alta que o tampo da cena. Sem a mesa, a prova deu 58 px.
- Só `balcao` e `caixa` podem ficar na frente. Um modelo do catálogo entra em `SOLID_MODELS` depois
  de a máscara dele ser olhada; precisa ser fechado e sem vidro.

### Luz da sala na pessoa (G)

- Decisão do usuário de 18/12: num apagão sem luz a pessoa some; com pouca luz fica escura, mas
  visível.
- Uma medida curta no Cycles, com uma coluna cinza na marca, dá um ganho RGB por quadro. A luz se
  soma, então basta uma medida por lâmpada com evento. A medida é a mesma do rascunho à entrega.
- O piso (`FLOOR`, 96) não é física. A medida sozinha dava 3 de 255 e a pessoa virava silhueta; 40
  servia na prancha, mas a cor padrão do anúncio apagava a pessoa. Trocar o piso não refaz a sala.
- O ganho é um só para a pessoa inteira: ela não ganha lado claro nem sombra nova no rosto.
- Descartado: o Light Probe Volume do EEVEE (bake estático, sem leitura por Python).

### Recorte, gravação real e sombra (I, J e K)

- **I.** O modelo e o cache ficam em `%USERPROFILE%\.cache\clipforge\`, com SHA-256 conferido ao
  carregar. Quadro de entrada repetido reaproveita a saída anterior; escolhido em vez de recortar no
  fps nativo, que mudaria o `matte.json`, o build e o render. Recorte v1 pronto continua valendo; só
  `--renew` refaz. Com fonte de 24 fps, 20% menos quadros passam pela rede. O tremor da borda não
  caiu: 0,38 px na v2 contra 0,36 px na v1.
- **J.** O `person fit` mede o alfa e encaixa a camada na marca; escolhido em vez de marcador na
  gravação. Na gravação real (278 quadros), sem o encaixe a pessoa ficava a 0,46 m da marca. A caixa
  da cabeça sai da altura da pessoa, não da do quadro: caiu de até 672 px para até 306. Palavras
  sintéticas são recusadas na aprovação e na entrega.
- **K.** A sombra de contato nasce na composição, fora do Blender. Além dela, o plano da sombra da
  sala segue a sola de cada quadro, suavizada; a pessoa, a escala e a legenda não se movem. Na
  gravação real, a sola varia de 5 px depois a 36 px antes da marca no mesmo take, por isso não serve
  um valor único. A distância entre sola e sombra caiu de até 6,7 cm para até 1,4 cm. O limite do
  aviso «pés × sombra» é 4 cm.
- Se a sola medida fica 15 px ou mais acima de um sapato e não volta, o render avisa a partir de qual
  quadro.
- `contactShadow` fica desligado quando o campo não existe, para não mudar peça aprovada.

### Texto, pranchas, tempos e catálogo (L, M e N)

- **L.** `text.facing` diz para que lado o texto do modelo aponta e a altura da letra em cada lado.
  O limite de 6 px (`TEXT_MAX_GLYPH_PX`) segue valendo até uma pessoa ler o cartaz de calibração num
  celular.
- **M.** Os quadros do gesto mais aberto, da cabeça mais alta e da legenda entram nas pranchas, com
  no máximo 6 quadros de legenda por take. `captions.joinShort` fica desligado nos vídeos aprovados e
  só age em trecho sem `text`.
- A tabela de tempos da F0 é só o ponto de partida: depois do primeiro render de cada tipo de sala
  vale o que a máquina mediu (`timings.json`). Medidos no N6, por quadro: 0,36 a 0,40 s na sala do
  deslize, com a máquina reservada, e 2,34 s na sala do limite, com a máquina ocupada (tabela: 0,30).
  No N5, de 4,0 a 9,6 s com a máquina reservada (tabela: 6,12).
- **N.** Várias entradas do catálogo podem usar peças de um mesmo glTF. Todo campo do catálogo que
  desenha entra no hash do take. A segunda régua da escala é argumento do comando, não campo.
- Por causa do construtor 0.4.0 e desses campos, todo hash de take mudou. Vídeo pronto não muda, mas
  refazer o N7 de uma peça aprovada pede aprovação nova.

### Kits e câmera (O e P)

- **O.** O kit é uma sala-base em dados, com quatro regras de posição (`against_wall`, `on_surface`,
  `facing`, `clear_of_mark`) resolvidas em números no `author new`, sem busca nem sorteio. Escolhido
  em vez de um solver de restrições. O `rooms[].seed` fixa os sorteios; sem o campo, a chave é o id
  da sala e o hash não muda. `author kits` lista as salas com etiquetas.
- **P.** Os movimentos são calculados por quadro em Python. A prova com pessoa e tela viva (N6, 96
  quadros) abriu a órbita e deixou a aproximação fechada: a pessoa em camada não crescia com a sala,
  que aumentou 16%, e o chão corria 107 px sob os pés. Na órbita, com o eixo na pessoa, os pés
  ficaram parados (até 6 px). O N0 avisa quando o chão corre mais de 12 px (`cast.feet_slide`).
- A tela viva entra no hash pelo SHA-256 do vídeo e pelo intervalo, não pelos PNGs, que mudam com a
  versão do FFmpeg. «Só dados fictícios» na tela é regra de quem escreve; nenhum programa confere.
- O EEVEE varia 1 nível em 0,2% dos pixels: teste de EEVEE compara com tolerância.

## Fase H: teste feito, sem adoção

O teste de ruído de 22/12 usou três quadros N4 seguidos (Cycles HIP com OIDN), com e sem a sombra,
numa sala e com figura sintética.

| Medida | Resultado |
|---|---|
| Fora da sombra, diferença com × sem | média 0,13 nível, p99 1, máximo 4,7 |
| Razão nos pretos (abaixo de 30) | p99 de 11%: 1 nível em 8 bits já pesa |
| Tempo por quadro, com × sem | 9,9 s × 9,0 s |
| Área que a sombra toca | 5% dos pixels, numa faixa de 9% da altura |
| Passe a 1/2 da resolução | erro p99 de 2,2 níveis, máximo 44, nos cabos do chão |

O ruído não impede, mas o passe inteiro custa quase o mesmo que refazer a sala. A recomendação é não
fazer agora. Só compensa se o usuário costumar regravar depois de aprovar a sala final; a pergunta
está em `docs/pendencias.md`.

## Fase B2: sala-base referenciada e presa por hash (não feita)

Só quando vários vídeos do mesmo braço precisarem receber uma correção da base.

- A sala do documento passa a poder dizer
  `"base": {"room": "bancada-tecnica", "sha256": "…", "variants": {…}}` mais `overrides` por id.
  Mudança aditiva na v1 (recomendado) ou uma v2: decidir na hora.
- O `author rebase` troca o hash de forma explícita. Um vídeo antigo nunca muda sozinho, e a
  aprovação cai quando a sala muda.
- O cache não muda, porque o hash é da sala resolvida. Antes de começar, um teste confirma que a
  mesma sala dá o mesmo hash em B1 e em B2.

Arquivos: `scene3d/validate/`, `scene3d/render/`, `scene3d/author/`. Depende de B1. Esforço: ~2 dias.

## Sobras da implementação de 21 e 22/12/2026

### Dependem de uma resposta do usuário

As perguntas estão em `docs/pendencias.md`. Aqui fica o trabalho que cada resposta libera.

| # | O que falta | O que fazer | Arquivos |
|---|---|---|---|
| S1 | A sombra de contato não liga sozinha nas gravações novas. | Aprovada a aparência, somar `"contactShadow": True` ao `cast` que o `new` grava. | `scene3d/author/__init__.py` (`compose_document`) |
| S2 | Na sala `sala-servidor`, o quadro elétrico (8 cm) e o saco de lixo (18 cm) atravessam a estante. | Afastar os dois só na sala-base, que vale para salas novas. A sala aprovada não muda. | `scene3d/rooms/sala-servidor.room.json` |
| S3 | Só a bancada técnica tem variantes. | Escrever as que o usuário pedir para cada braço. | `scene3d/rooms/` |
| S4 | A letra de marca do extintor (0,025 m no catálogo, ~0,010 m medido) e do fogão (0,020 contra ~0,011) está maior que a real. | Corrigir se o usuário aceitar: isso afrouxa a regra da marca de terceiros. | `scene3d/library/library.json` |
| S5 | Fase H. | Se ele regravar depois da sala pronta, testar o render em tamanho cheio só da faixa da sombra, guardando mais que 8 bits. | `scene3d/builder/`, `scene3d/render/` |
| S6 | Tampo de laminado claro, madeira e gaveteiro em 1k. | Baixar só com a autorização de cada item e trocar as entradas. O gaveteiro gasta 21 dos 64 equivalentes da sala; em 1k seriam uns 5. | `scene3d/library/library.json` |

### Sem depender do usuário

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S7 | As pranchas mostram a sala sem a cor do anúncio. Um quadro escuro que parece bom ali pode sumir no vídeo. | Aplicar nas pranchas a mesma etapa de cor do build, ou mostrar as duas versões lado a lado. | `scene3d/boards/`, `scene3d/person/composite.py` | nenhuma |
| S8 | A gravação sintética dos E2E leva mais de 2 min por peça, soma mais de 2,5 GB em três FFmpeg e não pede vaga. Duas juntas levaram a máquina a 14,8 de 15,1 GB. | Cache por conteúdo e vez no agendador. | `scene3d/person/synthetic.py` | nenhuma |
| S9 | O E2E da Skill falha no cache se o construtor muda durante a rodada. | Gravar a versão no começo e dizer «o construtor mudou durante o teste». | `scene3d/tests/test_e2e_skill.py` | nenhuma |
| S10 | O exemplo `--hero destaque=wifi_router_01`, na ajuda e nos comentários, cita um objeto que não está no catálogo. | Trocar por um que exista. | `scene3d/author/__init__.py`, `__main__.py`, `ops.py` | nenhuma |
| S11 | A textura da tela viva não entra no orçamento (cerca de 0,12 equivalente 2k por tela). | Somar em `room_budget`. | `scene3d/validate/document.py` | nenhuma |
| S12 | A memória declarada passa da medida: na sala do limite, o N3 declarou 3.896 MiB de RAM e 4.921 de VRAM e usou 2.531 e 2.457. É seguro, mas segura outros trabalhos. | Rever `SCHEDULER_MODEL` com medição nova. | `scene3d/validate/registry.py` | máquina livre |
| S13 | A luz da tela viva conta, na medida da pessoa, como no primeiro quadro do vídeo. | Medir em alguns instantes quando o vídeo muda muito de brilho. | `scene3d/builder/probe.py`, `scene3d/render/relight.py` | uma cena que peça |
| S14 | Móvel na frente com órbita ou deslize é recusado. | Máscara por quadro, em vez de uma por take. | `scene3d/validate/front.py`, `scene3d/builder/` | uma cena que peça |
| S15 | Só o `carrinho-monitor` recebe vídeo na tela. | Campo `screen` nos outros props por código. | `scene3d/validate/registry.py` | uma cena que peça |
| S16 | `modular_electric_cables` e `mounted_fluorescent_lights` entram inteiros. | Criar entradas novas por peça e manter as atuais, para não mudar documentos. | `scene3d/library/library.json` | uma cena que peça |
| S17 | Faltam os outros kits da fase O: escritório, reunião, recepção, copa, depósito, sala de estar, loja, corredor; e os objetos headset, telefone IP, ponto de acesso, testador de cabo, escada e vidro. | Um kit por pauta, na forma da `bancada-tecnica`. | `scene3d/rooms/`, `scene3d/builder/` | uma pauta |
| S18 | O cabo solto do kit `escritorio-pequeno` é azul, fora da paleta. | Cor nova só em sala nova: mudar o kit muda as salas antigas. | `scene3d/builder/kits.py` | kit novo |
| S19 | O quadro de cortiça do kit não desvia do que está na parede. Na bancada, o `seed` 120 evita o choque, só com a semente de visual 7. | Tratar o quadro como objeto com posição, no próximo kit. | `scene3d/builder/kits.py` | kit novo |
| S20 | `sala-servidor` e `escritorio-pequeno` aparecem sem etiquetas no `author kits`. | Acrescentar `about`, sabendo que muda o SHA-256 da origem (o documento não muda). | `scene3d/rooms/` | junto da S2 |
| S21 | Não dá para ver um material do catálogo sem renderizar uma sala. | O `library inspect` gerar uma amostra do material. | `scene3d/library/` | nenhuma |
| S22 | Linha fina e fraca perto do pé de trás no começo da gravação real. Vem da sombra da sala e só aparece ampliada. | Olhar de novo na próxima gravação; tratar se aparecer em tamanho normal. | `scene3d/builder/person.py` | gravação nova |
| S23 | A segunda opinião de rosto (Haar) não roda: o OpenCV não está no `.venv`. | Pedir a instalação se a heurística de pele errar numa gravação real. | `scene3d/checks/caption.py` | autorização |
| S24 | `benchmarks.md` da Skill está perto do limite de 8.000 tokens por referência. | Dividir em medidas do render e medidas do recorte na próxima mudança. | `skills/clipforge-scene3d/references/` | nenhuma |

### A conferir com trabalho real

- Uma gravação real pela sala até o anúncio pronto: N6 e build do começo ao fim com `contactShadow`
  e sala do Blender. Começar por `build.py EDIT --work DIR --range 0:3`.
- Órbita com uma pessoa filmada: a prova usou um boneco chapado, que não garante um rosto de verdade.
- Órbita e tela viva dentro de um anúncio montado; moiré com a gravação de uma tela real.
- N7 com móvel na frente e luz na pessoa; duas pessoas na mesma sala com `relight`.
- Sombra com outras gravações: só houve uma. Passo, salto e sapato perdido foram simulados.
- Recorte `auto` real pedindo a vez antes da sala: testado com recorte falso.
- Bancada técnica: pessoa filmada, movimento e vídeo; um evento que apague a lupa (são dois alvos, os
  LEDs e `luz-lupa`); um objeto no lugar `destaque`; os visuais `escritorio-noite` e
  `sala-servidor-fria`.
- Vídeo limpo da pessoa (`boards --video`): movimento e som.
- `balcao` × `caixa` e `bancada` × `caixa` nas salas de teste: conferidos pela caixa, não pelos
  vértices.
- O SHA-256 do modelo ResNet50 do recorte veio do arquivo local, sem fonte independente.

## O que fica de fora

- Escala por eixo nos modelos do catálogo.
- JSON Merge Patch nos overrides, porque troca listas inteiras; JSON Patch por índice.
- Guardar a sala como `.blend` ou glTF com `extras`: ninguém valida esses dados.
- Library overrides do Blender como modelo de edição: pesados para um fluxo de agente.
- Trocar a tabela de tempos da F0: o `timings.json` já corrige a previsão.

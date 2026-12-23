# Cenário 3D: o que falta

Só o que ainda não foi implementado. O que está pronto está descrito em `docs/index.html#cenario-3d` e na Skill
`clipforge-scene3d`; as decisões do usuário, em `docs/pendencias.md`. Quando um item for feito, apague-o aqui no mesmo
commit; quando não sobrar nenhum, apague o arquivo. A numeração não é refeita, porque `docs/pendencias.md` cita os
itens pelo número: um número que falta já foi feito ou descartado.

## Fase B2: sala-base referenciada e presa por hash

Só quando vários vídeos do mesmo braço precisarem receber uma correção da base.

- A sala do documento passa a poder dizer
  `"base": {"room": "bancada-tecnica", "sha256": "…", "variants": {…}}` mais `overrides` por id.
  Mudança aditiva na v1 (recomendado) ou uma v2: decidir na hora.
- O `author rebase` troca o hash de forma explícita. Um vídeo antigo nunca muda sozinho, e a
  aprovação cai quando a sala muda.
- O cache não muda, porque o hash é da sala resolvida. Antes de começar, um teste confirma que a
  mesma sala dá o mesmo hash copiada (como é hoje) e referenciada.

Arquivos: `scene3d/validate/`, `scene3d/render/`, `scene3d/author/`. Esforço: ~2 dias.

## Itens em aberto

### Liberados pelas respostas de 22/12

| # | O que falta | O que fazer | Arquivos |
|---|---|---|---|
| S2 | Na sala `sala-servidor`, o quadro elétrico (8 cm) e o saco de lixo (18 cm) atravessam a estante. | Afastar os dois só na sala-base, que vale para salas novas. A sala aprovada não muda. | `scene3d/rooms/sala-servidor.room.json` |
| S3 | As salas propostas ainda não existem: AtomX «A Base», Pixel «Central Pixel» e Cygana «Estúdio aberto». Só a bancada técnica, aprovada, tem variantes. | Uma sala por vez, quando um roteiro do braço pedir, com as variantes que ele precisar. | `scene3d/rooms/` |
| S6 | Tampo de laminado claro, madeira e gaveteiro leve. | Desenhar por código quando uma sala precisar, com os modelos pagos ou com crédito só como referência. | `scene3d/builder/` |
| S26 | O validador ainda aceita CC BY, e a regra nova é não usar em cena nova. | Aviso no N0 quando a cena usa um asset CC BY. Não recusar: cena antiga continua valendo. | `scene3d/validate/document.py` |
| S27 | A última frase do piloto é mais larga que a tela. | Ligar `captions.fitSafe` no `edit.json` dele quando for renderizado de novo. | espaço de trabalho do piloto |

### Sem depender do usuário

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S7 | As pranchas mostram a sala sem a cor do anúncio. Um quadro escuro que parece bom ali pode sumir no vídeo. | Aplicar nas pranchas a mesma etapa de cor do build, ou mostrar as duas versões lado a lado. | `scene3d/boards/`, `scene3d/person/composite.py` | nenhuma |
| S8 | A gravação sintética dos E2E leva mais de 2 min por peça, soma mais de 2,5 GB em três FFmpeg e não pede vaga. Duas juntas levaram a máquina a 14,8 de 15,1 GB. | Cache por conteúdo e vez no agendador. | `scene3d/person/synthetic.py` | nenhuma |
| S9 | O E2E da Skill falha no cache se o construtor muda durante a rodada. | Gravar a versão no começo e dizer «o construtor mudou durante o teste». | `scene3d/tests/test_e2e_skill.py` | nenhuma |
| S11 | A textura da tela viva não entra no orçamento (cerca de 0,12 equivalente 2k por tela). | Somar em `room_budget`. | `scene3d/validate/document.py` | nenhuma |
| S12 | A memória declarada passa da medida: na sala do limite, o N3 declarou 3.896 MiB de RAM e 4.921 de VRAM e usou 2.531 e 2.457. É seguro, mas segura outros trabalhos. | Rever `SCHEDULER_MODEL` com medição nova. | `scene3d/validate/registry.py` | máquina livre |
| S13 | A luz da tela viva conta, na medida da pessoa, como no primeiro quadro do vídeo. | Medir em alguns instantes quando o vídeo muda muito de brilho. | `scene3d/builder/probe.py`, `scene3d/render/relight.py` | uma cena que peça |
| S14 | Móvel na frente com órbita, deslize ou aproximação é recusado. | Máscara por quadro, em vez de uma por take. | `scene3d/validate/front.py`, `scene3d/builder/` | uma cena que peça |
| S15 | Só o `carrinho-monitor` recebe vídeo na tela. | Campo `screen` nos outros props por código. | `scene3d/validate/registry.py` | uma cena que peça |
| S16 | `modular_electric_cables` e `mounted_fluorescent_lights` entram inteiros. | Criar entradas novas por peça e manter as atuais, para não mudar documentos. | `scene3d/library/library.json` | uma cena que peça |
| S17 | Faltam os outros kits por roteiro: escritório, reunião, recepção, copa, depósito, sala de estar, loja, corredor; e os objetos headset, telefone IP, ponto de acesso, testador de cabo, escada e vidro. | Um kit por pauta, na forma da `bancada-tecnica`. | `scene3d/rooms/`, `scene3d/builder/` | uma pauta |
| S18 | O cabo solto do kit `escritorio-pequeno` é azul, fora da paleta. | Cor nova só em sala nova: mudar o kit muda as salas antigas. | `scene3d/builder/kits.py` | kit novo |
| S19 | O quadro de cortiça do kit não desvia do que está na parede. Na bancada, o `seed` 120 evita o choque, só com a semente de visual 7. | Tratar o quadro como objeto com posição, no próximo kit. | `scene3d/builder/kits.py` | kit novo |
| S20 | `sala-servidor` e `escritorio-pequeno` aparecem sem etiquetas no `author kits`. | Acrescentar `about`, sabendo que muda o SHA-256 da origem (o documento não muda). | `scene3d/rooms/` | junto da S2 |
| S21 | Não dá para ver um material do catálogo sem renderizar uma sala. | O `library inspect` gerar uma amostra do material. | `scene3d/library/` | nenhuma |
| S22 | Linha fina e fraca perto do pé de trás no começo da gravação real. Vem da sombra da sala e só aparece ampliada. | Olhar de novo na próxima gravação; tratar se aparecer em tamanho normal. | `scene3d/builder/person.py` | gravação nova |
| S23 | A segunda opinião de rosto (Haar) não roda: o OpenCV não está no `.venv`. | Pedir a instalação se a heurística de pele errar numa gravação real. | `scene3d/checks/caption.py` | autorização |
| S25 | O N0 não avisa quando a aproximação amplia a gravação da pessoa além da resolução dela. Só pesa com `travel` grande ou pessoa em tamanho cheio. | Somar a ampliação ao aviso de resolução. | `scene3d/validate/` | nenhuma |
| S24 | `benchmarks.md` da Skill está perto do limite de 8.000 tokens por referência. | Dividir em medidas do render e medidas do recorte na próxima mudança. | `skills/clipforge-scene3d/references/` | nenhuma |
| S28 | Quatro modelos sem o campo `text`, por não terem sido vistos de perto: `tool_cart` (possível logotipo), `standing_chalkboard_01` (giz), `hanging_picture_frame_02` e `_03`. | Ver cada um de perto num render, preencher `text` e marcar o que tiver marca legível. | `scene3d/library/library.json` | nenhuma |
| S29 | A maior parte dos modelos do catálogo só foi medida, não vista. O `tile` do `metal027` (1 m) e do `paintedplaster017` (2 m) foi escolhido sem tamanho real na fonte, e o `vintage_microwave` tem 1,07 m de largura na própria Poly Haven. | Uma folha com cada modelo ao lado de uma pessoa de altura conhecida; corrigir o que destoar em entrada nova, para não mudar salas antigas. | `scene3d/library/` | junto da S21 |
| S30 | A escala de quatro balcões sem unidade seguiu só a altura do tampo: `modern_reception_desk_marble_wood_metal_tri`, `reception_desk_01`, `island_counter` e `counter_desk_with_cabinets_low_poly`. A URL do `.bin` do `painted_wooden_cabinet` segue o padrão da fonte, mas não foi baixada por ela. | Segunda régua em cada um (porta, gaveta ou banqueta) com `library inspect`; conferir a URL no próximo download autorizado. | `scene3d/library/library.json` | nenhuma |

### A conferir com trabalho real

- Uma gravação real pela sala até o anúncio pronto: N6 e build do começo ao fim com `contactShadow`
  e sala do Blender. Começar por `build.py EDIT --work DIR --range 0:3`.
- Órbita com uma pessoa filmada: a prova usou um boneco chapado, que não garante um rosto de verdade.
- Aproximação da câmera na qualidade final (N7), com apagão (`relight` em zero) e com uma pessoa que anda
  durante a fala.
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

- Cartão com a câmera em movimento: no teste não ficou melhor que a camada (22/12).
- Sombra num passe separado, para trocar a gravação sem refazer a sala: custa quase o mesmo que refazer (9,9 s por
  quadro com ela, 9,0 s sem), e o usuário decidiu não adotar (22/12). O manual do Blender confirma que o passe
  «Shadow Catcher» existe só no Cycles; o EEVEE tem um passe de sombra próprio.
- Vários enquadramentos da mesma sala, com zoom ou câmeras com nome: fora do escopo (22/12). O Blender troca de câmera
  por marcador na linha do tempo, sempre em quadro inteiro, se um dia voltar.
- Sombra nos pés ligada por padrão: desligada por enquanto (22/12). O campo `contactShadow` continua disponível.
- Corrigir para menos a letra da marca do extintor e do fogão: o valor maior do catálogo é a margem de segurança contra
  marca legível. O limite de 6 px também fica como está.
- Escala por eixo nos modelos do catálogo.
- JSON Merge Patch nos overrides, porque troca listas inteiras; JSON Patch por índice.
- Guardar a sala como `.blend` ou glTF com `extras`: ninguém valida esses dados.
- Library overrides do Blender como modelo de edição: pesados para um fluxo de agente.
- Trocar a tabela de tempos da F0: o `timings.json` já corrige a previsão.

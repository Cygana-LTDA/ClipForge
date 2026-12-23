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
| S3 | As salas propostas ainda não existem: AtomX «A Base», Pixel «Central Pixel» e Cygana «Estúdio aberto». Só a bancada técnica, aprovada, tem variantes. | Uma sala por vez, quando um roteiro do braço pedir, com as variantes que ele precisar. | `scene3d/rooms/` |
| S6 | Tampo de laminado claro, madeira e gaveteiro leve. | Desenhar por código quando uma sala precisar, com os modelos pagos ou com crédito só como referência. | `scene3d/builder/` |
| S27 | A última frase do piloto é mais larga que a tela. | Ligar `captions.fitSafe` no `edit.json` dele quando for renderizado de novo. | espaço de trabalho do piloto |

### Sem depender do usuário

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S12 | A memória declarada passa da medida: na sala do limite, o N3 declarou 3.896 MiB de RAM e 4.921 de VRAM e usou 2.531 e 2.457. É seguro, mas segura outros trabalhos. | Rever `SCHEDULER_MODEL` com medição nova. | `scene3d/validate/registry.py` | máquina livre |
| S13 | A luz da tela viva conta, na medida da pessoa, como no primeiro quadro do vídeo. | Medir em alguns instantes quando o vídeo muda muito de brilho. | `scene3d/builder/probe.py`, `scene3d/render/relight.py` | uma cena que peça |
| S14 | Móvel na frente com órbita, deslize ou aproximação é recusado. | Máscara por quadro, em vez de uma por take. | `scene3d/validate/front.py`, `scene3d/builder/` | uma cena que peça |
| S15 | Só o `carrinho-monitor` recebe vídeo na tela. | Campo `screen` nos outros props por código. | `scene3d/validate/registry.py` | uma cena que peça |
| S16 | `modular_electric_cables` e `mounted_fluorescent_lights` entram inteiros. | Criar entradas novas por peça e manter as atuais, para não mudar documentos. | `scene3d/library/library.json` | uma cena que peça |
| S17 | Faltam os outros kits por roteiro: escritório, reunião, recepção, copa, depósito, sala de estar, loja, corredor; e os objetos headset, telefone IP, ponto de acesso, testador de cabo, escada e vidro. | Um kit por pauta, na forma da `bancada-tecnica`. | `scene3d/rooms/`, `scene3d/builder/` | uma pauta |
| S18 | O cabo solto do kit `escritorio-pequeno` é azul, fora da paleta. | Cor nova só em sala nova: mudar o kit muda as salas antigas. | `scene3d/builder/kits.py` | kit novo |
| S19 | O quadro de cortiça do kit não desvia do que está na parede. Na bancada, o `seed` 120 evita o choque, só com a semente de visual 7. | Tratar o quadro como objeto com posição, no próximo kit. | `scene3d/builder/kits.py` | kit novo |
| S22 | Linha fina e fraca perto do pé de trás no começo da gravação real. Vem da sombra da sala e só aparece ampliada. | Olhar de novo na próxima gravação; tratar se aparecer em tamanho normal. | `scene3d/builder/person.py` | gravação nova |
| S23 | A segunda opinião de rosto (Haar) não roda: o OpenCV não está no `.venv`. | Pedir a instalação se a heurística de pele errar numa gravação real. | `scene3d/checks/caption.py` | autorização |
| S30 | A URL do `.bin` do `painted_wooden_cabinet` segue o padrão da fonte, mas não foi baixada por ela. | Conferir no próximo download autorizado. | `scene3d/library/library.json` | download autorizado |
| S31 | O `exclude` do catálogo deixa peças para trás: `_drop_nodes` apaga o pai e depois pergunta de novo se o filho sai. O balcão `modern_reception_desk_marble_wood_metal_tri` abre com um vaso de 2 m no meio. Nenhuma cena no Git usa os dois assets com `exclude`. | Decidir a lista antes de apagar, com teste; subir o `BUILDER_VERSION`; tirar o «NÃO USE ainda» da nota do balcão. | `scene3d/builder/assets.py`, `scene3d/library/library.json` | nenhuma |
| S32 | `painted_wooden_table` (tampo a 0,96 m) e `painted_wooden_bench` parecem altos, com a medida da própria fonte. | Medir com `library inspect` e criar entrada com `rescales`, quando uma cena usar. | `scene3d/library/library.json` | uma cena que peça |
| S33 | O aviso `person.enlarged` supõe gravação de 1080 px de largura: com uma mais estreita, avisa tarde. | Ler a largura no `scene3d.person fit`, que já abre o vídeo. | `scene3d/person/fit.py`, `scene3d/validate/` | nenhuma |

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

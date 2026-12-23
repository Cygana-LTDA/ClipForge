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
| S32 | `painted_wooden_table` (tampo a 0,96 m) e `painted_wooden_bench` parecem altos, com a medida da própria fonte. | Medir com `library inspect` e criar entrada com `rescales`, quando uma cena usar. | `scene3d/library/library.json` | uma cena que peça |

### A conferir com trabalho real

Entre parênteses, a data e o resultado do que já se conferiu; linha sem data nunca foi conferida. O que passou por inteiro sai.

- Órbita com uma pessoa filmada (21/12: passou com um boneco chapado, que não garante um rosto de verdade).
- Aproximação da câmera com apagão (`relight` em zero), com uma pessoa que anda durante a fala e na qualidade final, N7
  (22/12: passou no N6, num anúncio montado com gravação real de 4,6 s, sombra de contato e luz na pessoa).
- Órbita e tela viva dentro de um anúncio montado (21/12: a tela viva só passou pela etapa `base`, com o boneco); moiré com a
  gravação de uma tela real (21/12: só o pior caso, listras de 2 px).
- N7 com móvel na frente e luz na pessoa (22/12: passou no N3, no N4 e no anúncio em N6); duas pessoas na mesma sala com
  `relight`.
- Sombra com outras gravações: só houve uma (22/12: passo, salto e sapato perdido passaram simulados sobre ela).
- Recorte `auto` real pedindo a vez antes da sala, dentro do build (22/12: passou com recorte falso; o `matte.py` real, sozinho,
  pegou a vez dele).
- Bancada técnica: pessoa filmada, movimento e vídeo (22/12: passaram os quadros parados, em N1, N3 e N4, com o boneco); um
  evento que apague a lupa (são dois alvos, os LEDs e `luz-lupa`); um objeto no lugar `destaque` (22/12: só pelo N0, sem
  render); os visuais `escritorio-noite` e `sala-servidor-fria`.
- Vídeo limpo da pessoa (`boards --video`): movimento e som (22/12: seis quadros olhados, sem guias e com a pessoa inteira).
- `balcao` × `caixa` e `bancada` × `caixa` nas salas de teste, pelos vértices (22/12: passaram pela caixa).
- O SHA-256 do modelo ResNet50 do recorte, numa fonte independente (21/12: fixado a partir do arquivo local).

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

# Módulo Cenário 3D do ClipForge: contexto e plano de implementação

**Proposta de 16/12/2026. Ainda depende da aprovação do usuário.** Nenhuma parte
do módulo existe no código.

O módulo monta, por código, salas 3D realistas no Blender, e a pessoa filmada
de verdade entra nelas. O resultado alimenta o anúncio vertical
(`clipforge-vertical-ad`), que continua cuidando de legenda, trilha, capa e
volume.

## Como usar este documento

1. Antes de uma fase, leia o `AGENTS.md`, o `docs/index.html` e este documento.
2. Cada fase da seção [10](#10-fases) cabe numa sessão própria e termina num
   resultado verificável.
3. Ao fechar uma fase, atualize a tabela [Estado das fases](#estado-das-fases)
   e o [Registro de decisões](#11-registro-de-decisões). Contratos e endpoints
   novos vão também para o `docs/index.html` e para a lista de contratos do
   `AGENTS.md`.
4. Se uma decisão nova contrariar este documento, ela precisa da confirmação
   do usuário antes de ser implementada.
5. As escolhas da seção [3](#3-escolhas-pendentes) seguem abertas. Não as trate
   como decididas.

### Estado das fases

| Fase | Situação | Observação |
|---|---|---|
| F0: Medições | não iniciada | Blender na RX 9060 XT, tempo por quadro, memória |
| F1: Fundação | não iniciada | contrato, validador, construtor mínimo, biblioteca |
| F2: Piloto em camada | não iniciada | uma sala, pessoa recortada por cima, aprovação do usuário |
| F3: Câmera e várias salas | não iniciada | deslize lateral, pilastra, eventos de luz, cache por sala |
| F4: Pessoa dentro da cena | não iniciada | cartão no Blender, sombra, oclusão, alfa da pessoa |
| F5: Integração e Skill | não iniciada | fonte `scene3d` no edit do anúncio e Skill de autoria |
| F6: Extras | não iniciada | sob demanda |

## 1. Objetivo e escopo

### Origem

Em 16/12/2026 o usuário trouxe o guia «Blender to AI Visuals: The Process», de
@Swahshots (link na seção [12](#12-referências)):

- o Claude monta no Blender um esboço cinza da cena, com salas, manequins,
  câmera e tempos presos à música;
- um modelo pago de vídeo por IA (Genjutsu, no Higgsfield) transforma esse
  esboço em imagem com cara de filmada.

Avaliadas as alternativas abertas, o usuário descartou a IA generativa para
esse caso:

- o modelo que cabe na RX 9060 XT de 8 GB (Wan VACE 1.3B, em 480p) ficaria longe
  do resultado do guia;
- o usuário não quer conteúdo com cara de IA;
- o usuário não quer custo por geração.

Ficou o formato **híbrido**:

- **o cenário sai do Blender por código**, com materiais, móveis e luz reais;
- **as pessoas são filmadas de verdade** (os rostos dos braços: Bidu, Kalleo,
  Leon, Sabrina, João) e recortadas pelo RVM, que o ClipForge já usa;
- **o anúncio vertical termina o vídeo**, como já faz hoje.

### O que fica do guia

A ideia boa do guia é planejar tudo antes, num esboço com tempo marcado. Daí
saem quatro coisas:

- **a cena descrita como diretor**: salas, ações, tempos e câmera;
- **a câmera em deslize lateral** que passa de sala em sala;
- **a pilastra que passa na frente da lente** e esconde a troca de sala;
- **o truque das variantes**: a mesma cena com outro visual vira outro vídeo.

Aqui, a cena vira um documento versionado e o Blender produz a imagem final,
sem a etapa de IA.

### Por que um módulo separado

| Opção | Por que não |
|---|---|
| Dentro do motor de animação | O motor desenha quadros em HTML num Chromium sem janela, com determinismo e contratos próprios. O Blender é outro processo, outra linguagem (Python `bpy`) e outro tipo de imagem. Misturar os dois quebraria as fronteiras do motor. A prova de 3D em WebGL da F7 do motor continua lá, para o 3D estilizado. |
| Dentro da Skill `clipforge-vertical-ad` | A Skill edita. O cenário é uma fonte de imagem, com biblioteca de assets, instalação do Blender e render pesado na GPU. Isso merece pacote, contrato e testes próprios. |

O módulo fica na raiz, em `scene3d/`, como o `animation/`. Mas começa mais
leve do que o motor: na v1 não tem API, banco nem Studio. Funciona por arquivos
e scripts, do mesmo jeito que o anúncio vertical roda sem o banco do ClipForge.
A integração com a API e o Studio fica para quando o formato estiver aprovado
(seção [10](#10-fases)).

### Fora do escopo

- **Geração de imagem ou vídeo por IA no pipeline.** Pode voltar como extra,
  só para trechos curtos sem rosto, e só se o usuário pedir.
- **Pessoas e personagens 3D.** Gente na tela é sempre gente filmada.
- **Publicação automática.**
- **Produção em massa.**
- **Ferramentas ou assets pagos.**

## 2. Decisões tomadas

Todas foram confirmadas pelo usuário em 16/12/2026.

| Tema | Decisão | Motivo |
|---|---|---|
| Formato | Híbrido: cenário 3D por código + pessoa real recortada | Rosto real, sem cara de IA e sem o rótulo de conteúdo gerado |
| IA generativa | Fora deste pipeline | A qualidade possível com 8 GB não serve, e o usuário não quer «IA slop» |
| Custo | Zero: Blender (livre) e assets de licença livre | Pedido do usuário |
| Separação | Módulo próprio, como o motor de animação | Tecnologia e propósito diferentes |
| Supervisão | O usuário aprova cada peça. Aprovar não autoriza publicar | Regra do projeto |

## 3. Escolhas pendentes

Propostas deste documento que ainda precisam da resposta do usuário:

1. **Nome do módulo.** Proposta: «Cenário 3D», pasta `scene3d/`, contratos
   `clipforge.scene3d-*`.
2. **Modo de composição padrão** (seção [7.5](#75-os-dois-modos-de-composição)).
   Proposta: começar em camada (F2) e passar para o cartão (F4) depois que o
   piloto for aprovado.
3. **Renderizador da entrega.** Proposta: EEVEE no rascunho e, na entrega, o
   que a F0 medir como melhor custo-benefício, EEVEE ou Cycles.
4. **Quadro.** Proposta: 1080×1920 a 30 fps, igual ao anúncio vertical. O 4:3 do
   guia não serve para Reels, TikTok e Shorts.
5. **Licenças aceitas.** Proposta: só CC0 (Poly Haven, ambientCG). CC-BY entra
   só com o crédito registrado no catálogo, e NC ou «uso editorial» nunca.
6. **Primeiro piloto.** Proposta: Pixel, «o escritório onde tudo quebra», com
   uma sala (o rack) e uma fala gravada do Leon.

## 4. O que não fazer

- **IA generativa:** nenhum modelo de imagem ou vídeo no caminho do render
  (seção [1](#fora-do-escopo)).
- **Código vindo do documento:** o documento de cena é dado, nunca Python. O
  construtor `bpy` é código do repositório, revisado no Git. O validador
  recusa campo desconhecido em vez de passar adiante.
- **Add-ons e scripts de terceiros:** nada de instalar add-on do Blender de
  marketplace nem rodar script baixado da internet. Ideias sim, código não,
  como no motor de animação.
- **Download no render:** assets e Blender ficam numa biblioteca local, com
  SHA-256 conferido. Baixar só por comando explícito, como o
  `matte.py --download`, nunca durante o build.
- **Licença incerta:** asset sem licença registrada no catálogo não entra.
  Também ficam fora os de licença NC, os de «uso editorial» e os de licença
  de loja que proíbe redistribuir o render.
- **Marca de terceiros na cena:** nada de logotipo, embalagem ou produto
  reconhecível de outra empresa. Nas telas dentro da cena, só dados fictícios,
  como nas demos para cliente. Na Shiva, nada de pirataria (sistema craqueado,
  «de graça»).
- **Upscale:** a entrega é renderizada na resolução final a partir do mesmo
  documento, nunca ampliada do rascunho.
- **Automação da interface do Blender:** o Blender roda sem janela
  (`blender -b`), sem clique nem controle do computador.

## 5. Invariantes do projeto que se aplicam

- **Local-first:** render e validação na máquina, sem chamada de IA em runtime.
- **Intercâmbio por arquivo versionado:** o Claude escreve um
  `clipforge.scene3d-document`, e o validador confere antes de qualquer render.
  Dado inválido não é consertado em silêncio.
- **Autoridade temporal:** quando uma sala acompanha uma fala, a duração dela
  vem do trecho (`takes[]`) do `edit.json`, que por sua vez vem dos índices de
  palavras da transcrição. O documento de cena aponta para o trecho pelo `id`
  e nunca traz segundos próprios para a fala.
- **Imutabilidade:** brutos e transcrições não mudam. Cada render fica ligado
  ao hash do documento, dos assets, da versão do Blender e da versão do
  construtor que o produziram.
- **Determinismo:** semente fixa, amostras fixas e Blender de versão fixada. O
  mesmo documento deve dar os mesmos quadros na mesma máquina (conferido por
  hash de quadro na F1).
- **Saída de processo não confiável:** a saída do Blender e do FFmpeg passa
  por `ffprobe` antes de ser promovida, e um arquivo parcial é apagado no
  cancelamento.
- **Dados do usuário:** brutos e recortes ficam em `Clips/` e em
  `artifacts/`, nunca no Git.

## 6. Ambiente-alvo

| Máquina | Uso |
|---|---|
| Desktop principal (Ryzen 5 7600X, RX 9060 XT 8 GB, 16 GB, Windows 11 Pro) | Render de entrega |
| Notebooks (LOTUS-BOOK07, LOTUS-BOOK03, DESKTOP-PGVNBOH; GPU integrada) | Autoria, validação e rascunho em baixa resolução |

- **Blender:** a LTS vigente (5.2 em 16/12/2026), em versão portátil, fixada e
  conferida por SHA-256. Fica em `%USERPROFILE%\.cache\clipforge\blender\<versão>\`,
  fora do repositório, que mora no OneDrive. Instalado por
  `scripts/setup-scene3d.ps1`, a criar.
- **GPU:** a AMD lista a RX 9060 XT (RDNA 4, gfx1200) como compatível com o HIP
  no Windows. Ainda não está confirmado que o Blender fixado traz o kernel HIP
  de gfx1200. A F0 verifica isso. Sem o kernel, o Cycles roda na CPU e o
  EEVEE continua na GPU.
- **GPU integrada:** o desktop também tem a GPU do Ryzen, e o Blender precisa
  ser direcionado para a RX, como já acontece com o Chromium e o PyTorch.
- **Memória:** 16 GB de RAM limitam texturas e salas por cena. A F0 mede o pico.

## 7. Arquitetura

### 7.1. Visão geral

```
Roteiro aprovado
      │
      ▼
Skill clipforge-scene3d ──► scene.json (clipforge.scene3d-document v1)
      │                          │
      │                          └──► ficha de gravação (para o usuário)
      ▼
Gravação real ──► ingest, transcrição e edit.json do anúncio vertical
                                  │
      scene.json + takes do edit ─┤
                                  ▼
                 scene3d render (Blender sem janela → passes → FFmpeg)
                                  │
                                  ▼
            MP4 do cenário (+ alfa da pessoa no modo cartão)
                                  │
                                  ▼
       clipforge-vertical-ad build (camadas, legenda, trilha, capa, LUFS)
```

Cada fronteira tem um contrato versionado:

- **autoria → render:** o documento de cena;
- **render → Blender:** o input do construtor;
- **render → anúncio:** um arquivo de vídeo comum na F2 e na F3, e uma fonte
  própria do `edit.json` a partir da F5.

O construtor não sabe de onde veio o documento. O anúncio vertical não sabe
como o cenário foi desenhado.

### 7.2. Pacote `scene3d/` (raiz do repositório)

```
scene3d/
  builder/     Python executado dentro do Blender (bpy): monta, ilumina e renderiza
  validate/    validador do documento, em Python puro (roda fora do Blender)
  library/     library.json: catálogo de assets (id, arquivo, licença, origem, autor, SHA-256)
  kits/        salas paramétricas, rigs de câmera e presets de luz, em código
  fixtures/    documentos válidos e inválidos usados pelos testes
  tests/       pytest; render real só com CLIPFORGE_SCENE3D_E2E=1
```

- **Invocação:**
  `blender -b --factory-startup -P scene3d/builder/main.py -- --input <render-input.json>`.
  O `--factory-startup` ignora as preferências e os add-ons da máquina.
- **Assets:** o catálogo fica no Git. Os arquivos (modelos, texturas, HDRIs)
  ficam em `%USERPROFILE%\.cache\clipforge\scene3d-assets\`, baixados por
  comando explícito e conferidos pelo hash.
- **Validador em Python** na v1, porque ainda não há API. Se a API entrar
  (F6), um validador C# no Core passa a ler as mesmas fixtures, como fazem o
  motor e o `animation/fixtures/`.

### 7.3. Contrato `clipforge.scene3d-document` v1 (rascunho)

```json
{
  "schema": "clipforge.scene3d-document",
  "version": 1,
  "brand": "pixel",
  "frame": {"width": 1080, "height": 1920, "fps": 30},
  "timing": {"edit": "../edit.json"},
  "look": {"preset": "escritorio-dia", "seed": 7},
  "camera": {
    "rig": "dolly-lateral",
    "height": 1.35,
    "focal": 26,
    "speed": "constant",
    "hiddenCut": "pillar"
  },
  "rooms": [
    {
      "id": "rack",
      "kit": "sala-servidor",
      "size": [3.2, 2.6, 2.8],
      "take": "R1",
      "props": [
        {"asset": "rack-19u", "at": [0.9, 0.0, -1.1]},
        {"asset": "switch-24p", "parent": "rack-19u", "slot": 12}
      ],
      "lights": [{"preset": "teto-fluorescente"}],
      "events": [{"at": {"take": "R1", "word": 3}, "do": "flicker", "target": "teto-fluorescente"}],
      "cast": [{"slot": "leon", "take": "R1", "mode": "layer", "mark": [0.0, 0.0, -0.4]}]
    }
  ]
}
```

- **`timing.edit`** aponta para o `edit.json`, e `rooms[].take` amarra a sala ao
  trecho. A duração da sala é a do trecho (seção [5](#5-invariantes-do-projeto-que-se-aplicam)).
  Uma sala sem fala usa `"duration"` em segundos, e só ela.
- **`events[].at`** aceita uma palavra do trecho (`take` + índice da palavra) ou um
  segundo relativo ao início da sala. Assim a luz pisca na palavra certa.
- **`cast[]`** reserva o lugar da pessoa filmada: a marca no chão, o modo
  (`layer` ou `card`) e o trecho que fornece a imagem.
- **Campo desconhecido, asset fora do catálogo, kit inexistente ou trecho que
  não existe no `edit.json`** são erro de validação.

O formato final é fechado na F1, com as fixtures.

### 7.4. Ficha de gravação

O mesmo documento gera, em HTML ou Markdown, a ficha que o usuário leva para a
gravação. Para cada trecho com pessoa, ela traz:

- altura e distância da câmera, lente (no iPhone, 1x = 26 mm equivalentes) e
  tripé;
- direção e cor da luz principal, iguais às da sala 3D;
- marca no chão, para onde olhar e o enquadramento esperado;
- fundo: parede lisa que contraste com a roupa, para o RVM recortar bem;
- duração prevista do trecho e a fala do roteiro.

Pessoa e sala só combinam se forem filmadas como a cena pede. É a ficha que
garante isso.

### 7.5. Os dois modos de composição

| | Camada (`layer`) | Cartão (`card`) |
|---|---|---|
| Como | O Blender renderiza a sala sem a pessoa. No `edit.json`, o render entra como `takes[].picture` e o bruto como `takes[].layers` com `"matte": "auto"`. | O recorte do RVM (`fgr.mp4` + `pha.mp4`) vira uma sequência PNG com alfa, aplicada num plano dentro da sala. O Blender renderiza a pessoa junto. |
| Câmera | Parada ou com aproximação lenta. A pessoa não tem paralaxe. | Deslize lateral com paralaxe real, dentro de um ângulo-limite. |
| Oclusão e sombra | Não. Uma sombra de contato suave pode ser simulada no render. | Sim: a pilastra passa na frente da pessoa e ela projeta sombra no chão. |
| Legenda × rosto | Funciona como hoje, pelo alfa da camada (`capface.py`). | Precisa de um passe de alfa da pessoa vindo do Blender. O anúncio vertical teria de aceitar esse alfa externo, o que muda o contrato (F4). |
| Reuso | Quase total: camadas, cache do recorte, `layout_test.py`. | Novo no construtor e no anúncio. |

A proposta é começar em camada, que já existe quase inteira, e deixar o cartão
para quando o piloto estiver aprovado.

### 7.6. Render

- **Passes:** imagem final e, no modo cartão, o alfa da pessoa. Profundidade e
  máscara por objeto ficam disponíveis para o lint e para depuração.
- **Sequência de quadros → FFmpeg:** `h264_amf` na GPU AMD, com `libx264` como
  alternativa, igual ao motor de animação.
- **Rascunho:** 540×960 com amostras baixas, possível nos notebooks.
  **Entrega:** 1080×1920, sempre renderizada de novo (seção [4](#4-o-que-não-fazer)).
- **Cache por sala:** a chave é o hash do trecho do documento, dos assets, da
  versão do Blender e da do construtor. Mudar uma sala refaz só ela, como o
  `--blocks` do anúncio.
- **Tempo por quadro:** desconhecido até a F0. Não prometa prazo antes da
  medição.

### 7.7. Integração com o anúncio vertical

- **F2 e F3:** o render é um arquivo de vídeo comum, declarado em `sources`
  do `edit.json` e usado como `takes[].picture`. O contrato
  `clipforge.vertical-ad-edit` não muda.
- **F5:** uma fonte própria, `sources.<id>.kind: "scene3d"`, como a fonte `site`
  já existente. O build do anúncio chama o render da sala com o intervalo do
  trecho e reaproveita o cache. Essa mudança de contrato atualiza parsers,
  testes, fixtures, a Skill e o `docs/index.html`, como exige o `AGENTS.md`.

### 7.8. Validação e lint

Regras duras, que bloqueiam o render:

- o schema e as referências: kit, asset, trecho e palavra existem;
- todos os assets têm licença aceita no catálogo;
- a soma das salas bate com a soma dos trechos, com tolerância de um quadro;
- a pilastra cobre o corte por pelo menos N quadros (N definido na F3);
- no modo cartão, o ângulo entre a câmera e o plano da pessoa fica dentro do
  limite que a F4 medir.

Avisos, para o usuário julgar:

- o lugar da pessoa invade a área da legenda ou sai da área segura do anúncio
  vertical. A legenda nunca fica sobre a cabeça, o rosto ou o pescoço;
- a velocidade da câmera prejudica a leitura do texto;
- a luz da sala diverge da luz anotada na ficha de gravação.

## 8. Catálogo inicial

Um começo modesto, que cresce conforme as pautas pedirem:

- **Salas (kits paramétricos):** escritório pequeno, sala de servidor, bancada
  técnica, recepção ou balcão de loja, corredor ou garagem.
- **Objetos por braço:**
  - Pixel: rack, switch, roteador, impressora, câmera de CFTV;
  - Shiva Labs: bancada, notebook aberto, console, ferramentas;
  - IRISAC: balcão com celular, monitor com tela de atendimento;
  - Cygana: monitor com site;
  - AtomX: a definir com o usuário.
- **Rigs de câmera:** parada, aproximação lenta, deslize lateral com pilastra,
  órbita curta.
- **Presets de luz:** luz prática de teto, piscar, corte para preto, luz de
  tela, janela de dia.
- **Telas dentro da cena:** a tela de um monitor ou celular 3D recebe como
  textura um MP4 do motor de animação ou do modelo de demo, sempre com dados
  fictícios. É a ponte natural entre os dois módulos.

## 9. Riscos conhecidos

- **Pessoa que não «senta» na sala:** luz, perspectiva ou cor diferentes
  denunciam a montagem. As defesas são a ficha de gravação, o `grade` aplicado
  ao quadro composto e a sombra de contato.
- **Recorte com defeito:** mão cortada em linha reta e encosto de cadeira
  transparente já aconteceram (pitfall 25 do anúncio vertical). Antes do build
  inteiro, rode o `layout_test.py` num trecho com gesto.
- **Kernel HIP ausente para gfx1200:** o Cycles cai para a CPU, bem mais lenta.
  A F0 responde a isso antes de qualquer outra fase.
- **Cara de maquete:** sala vazia e limpa demais parece CGI. Os kits precisam
  de sujeira, uso e objetos fora do lugar desde a F1.

## 10. Fases

### F0: Medições

- Instalar o Blender LTS portátil no desktop principal e num notebook.
- Confirmar o dispositivo HIP da RX 9060 XT nas preferências e direcionar o
  render para ela, não para a GPU integrada.
- Medir, numa sala de teste com assets CC0, o tempo por quadro e o pico de
  memória em 540×960 e em 1080×1920. Comparar o EEVEE com o Cycles na GPU e o
  Cycles na CPU.
- **Resultado:** `skills/clipforge-scene3d/references/benchmarks.md` (ou o
  lugar que a F1 definir), com a recomendação de renderizador para a escolha 3.

### F1: Fundação

- Contrato `clipforge.scene3d-document` v1 e o input do construtor, com
  fixtures válidas e inválidas.
- Validador em Python e testes (pytest).
- Construtor mínimo: uma sala paramétrica, câmera parada, uma luz, render para
  MP4.
- Catálogo com cerca de cinco assets CC0, fixados por hash, e o comando de
  download explícito.
- Determinismo: o mesmo documento renderizado duas vezes dá os mesmos hashes
  de quadro.

### F2: Piloto em camada

- Ficha de gravação gerada a partir do documento.
- Piloto (escolha 6): uma sala, uma fala gravada, composição pelas camadas do
  anúncio vertical.
- **Aceite:** o usuário aprova a peça.

### F3: Câmera e várias salas

- Deslize lateral, pilastra que esconde o corte e várias salas numa tomada.
- Eventos presos à palavra (luz que pisca, corte para preto).
- Cache por sala.

### F4: Pessoa dentro da cena

- Modo cartão: sequência PNG com alfa num plano, sombra projetada, oclusão
  pela pilastra.
- Passe de alfa da pessoa e o anúncio vertical aceitando esse alfa na
  conferência legenda × rosto (mudança de contrato no anúncio).
- Medir o ângulo-limite do cartão para o lint.

### F5: Integração e Skill

- Fonte `kind: "scene3d"` no `edit.json` (seção [7.7](#77-integração-com-o-anúncio-vertical)).
- Skill `clipforge-scene3d`: roteiro aprovado → documento → validação →
  ficha de gravação → rascunho por sala → ajuste por sala → entrega → `edit.json`.
- **Aceite:** uma peça feita pela Skill sem edição manual do documento e
  aprovada pelo usuário.

### F6: Extras

Sob demanda:

- integração com a API e o Studio: revisões no SQLite, prévia e jobs;
- variantes: a mesma cena com outro visual ou outra marca;
- inserts por IA sem rosto, se o usuário pedir.

## 11. Registro de decisões

| Data | Decisão | Quem |
|---|---|---|
| 16/12/2026 | Processo Blender → IA do guia de @Swahshots avaliado; IA generativa fora (qualidade em 8 GB, cara de IA, custo) | Usuário |
| 16/12/2026 | Formato híbrido: cenário 3D por código + pessoa real recortada | Usuário |
| 16/12/2026 | Só ferramentas e assets sem custo | Usuário |
| 16/12/2026 | Módulo separado, como o motor de animação | Usuário |
| 16/12/2026 | Plano deste documento proposto; escolhas da seção 3 abertas | Proposta |

O motor de animação deixa «geração de vídeo por IA» e «personagens 3D
realistas» fora do escopo dele (`docs/motor-animacao.md`, seção 1). Em
16/12/2026 o usuário explicou o motivo: «IA slop» e a natureza HTML do motor.
IA não está proibida no ClipForge, desde que tudo passe pela supervisão dele.

## 12. Referências

### Código e documentos do projeto

- Camadas, recorte e fonte `site`: `skills/clipforge-vertical-ad/references/edit-json.md`
  (seções «Camadas» e «React de site»), `scripts/matte.py`, `scripts/plate.py`,
  `scripts/layout_test.py`.
- Erros conhecidos de recorte: `skills/clipforge-vertical-ad/references/pitfalls.md`
  (item 25).
- Padrão de módulo, determinismo e encode na AMD: `docs/motor-animacao.md`.
- Arquitetura e contratos: `docs/index.html`.

### Fontes externas

- Guia de origem: «Blender to AI Visuals: The Process», @Swahshots, Google
  Docs `1EF47NP86PWBVNpEe1O7y430n4PXNXQtLdCfDqRwk8ls`, lido em 16/12/2026.
- Blender e versões LTS: blender.org/download/lts.
- Assets CC0: polyhaven.com/license e ambientcg.com.
- HIP no Windows, lista de GPUs (RX 9060 XT, gfx1200):
  rocm.docs.amd.com/projects/install-on-windows/en/latest/reference/system-requirements.html.
- Alternativa por IA avaliada e descartada em 16/12/2026: Wan VACE
  (github.com/ali-vilab/VACE) e o fluxo «Blender to ComfyUI AI Renderer 2.0»
  (civitai.com/models/2507175).

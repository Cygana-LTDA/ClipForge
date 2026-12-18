# Módulo Cenário 3D do ClipForge: contexto e plano de implementação

**Plano de 16/12/2026, com as definições fechadas com o usuário no mesmo dia.**
O que ainda está aberto fica na seção [3](#3-escolhas-pendentes). Nenhuma parte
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
5. As escolhas que ainda estão na seção [3](#3-escolhas-pendentes) seguem
   abertas. Não as trate como decididas.

### Estado das fases

| Fase | Situação | Observação |
|---|---|---|
| F0: Medições | concluída | RX no HIP confirmada; EEVEE nas prévias e Cycles GPU com 64 amostras na entrega; números em `skills/clipforge-scene3d/references/benchmarks.md`; determinismo com tolerância, Vulkan e orçamento de VRAM aprovados |
| F1: Fundação | concluída | contratos `clipforge.scene3d-*`, validador, catálogo CC0 com escala, lint N0, prancha, cache, construtor `bpy` com Workbench, EEVEE e Cycles, render por perfil e fila da máquina |
| F1.5: Agendador por recursos | concluída | scripts e API na mesma fila por máquina; aceites 1, 4, 5 e 6 verificados; 2, 3, 7 e 8 esperam render real (`CLIPFORGE_SCHEDULER_E2E=1`); `machine.json` criado pelo usuário no terminal |
| F2: Piloto em camada | em andamento | ficha de gravação, aprovação `clipforge.scene3d-approval` v1, pranchas, checagens, sombra na camada e cartão parado prontos; piloto com a voz clonada e uma pessoa sintética; o aceite (o usuário aprova a peça) está à espera |
| F3: Câmera e várias salas | concluída | deslize lateral, pilastra (4 quadros cobertos, 2 de cada lado, margem de 8 px), várias salas, eventos presos à palavra, sessões e pedaços por take, N2 com áudio, regra de flash |
| F3.5: Troca de vez entre pedaços | concluída | o render longo (e o build do anúncio) solta as vagas entre sessões do Blender e guarda o lugar com o tempo restante medido; cede no máximo 3 vezes seguidas; aceites 1, 2 e 3 no E2E `test_e2e_handover.py` com o N6 de três salas (a entrega N7 só roda com a aprovação do usuário); fator de sessão revisto e mantido em 10 |
| F4: Pessoa dentro da cena | não iniciada | cartão no Blender, sombra, oclusão, alfa da pessoa |
| F5: Integração e Skill | em andamento | fonte `scene3d` no `edit.json` (aditiva na v2), Skill `clipforge-scene3d` 1.0.0 e comandos `scene3d.author` prontos; peça do piloto feita só pela Skill, com a voz clonada, até o N6 montado no anúncio; o aceite (o usuário aprova a peça) está à espera |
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
| Nome | «Cenário 3D», pasta `scene3d/`, contratos `clipforge.scene3d-*` | Proposta aceita |
| Renderizador | Os dois motores do Blender, cada um num nível: EEVEE no rascunho e nas prévias de aparência, Cycles na GPU no quadro final de prova, no trecho final e na entrega. A F0 confirma na máquina | Seções [7.6](#76-render) e [7.9](#79-prévias-e-aprovação) |
| Quadro | 1080×1920 a 30 fps, igual ao anúncio vertical. Nada acima de 30 fps | O 4:3 do guia não serve para Reels, TikTok e Shorts |
| Primeiro piloto | Pixel, «o escritório onde tudo quebra», com uma sala (o rack) e uma fala gravada do Leon | Proposta aceita |
| Máquinas | Todo render e toda prévia rodam só no desktop principal. Os notebooks ficam com autoria e validação | Os notebooks são fracos demais para render |
| Prévias | Escada de prévias com dois portões: o agente se confere e corrige antes, e o usuário vê todos os níveis | Cortar o tempo de cada volta de ajuste (seção [7.9](#79-prévias-e-aprovação)) |
| Fila e memória de vídeo | O Blender entra na fila de render que já existe, com o render longo em pedaços por take, e com salvaguardas contra falta de memória de vídeo | Seção [7.10](#710-fila-de-render-e-memória-de-vídeo) |
| Agendador por recursos | Entra neste plano como fase própria. O desenho da seção [7.11](#711-agendador-por-recursos) ainda é proposta (escolha 3 da seção [3](#3-escolhas-pendentes)) | Pedido do usuário: usar mais da máquina quando ela aguenta, sem estourar |

## 3. Escolhas pendentes

Em 16/12/2026 o usuário respondeu às escolhas 1 e 3, deu uma resposta
provisória para a 2 (só CC0 por enquanto) e apontou o «PC do trabalho»
(LOTUS-BOOK07). O registro está na seção [11](#11-registro-de-decisões). O texto
abaixo fica como a proposta aceita. Na escolha 2, as perguntas guardadas
continuam abertas.

1. **Modo de composição padrão** (seção [7.5](#75-os-dois-modos-de-composição)).
   Proposta revisada depois da pesquisa de 16/12/2026:
   - a camada continua como padrão;
   - a F2 ganha um teste descartável de cartão com a câmera parada, lado a lado
     com a camada, com o mesmo recorte e a mesma sala;
   - o modo é escolhido por take, pelo campo `cast[].mode`, que o documento de
     cena já tem;
   - se o cartão parado não ficar melhor que a camada, a F4 pode ser adiada ou
     cortada.
2. **Licenças aceitas.** Proposta: só CC0 (Poly Haven, ambientCG). CC-BY entra
   só com o crédito registrado no catálogo, e NC ou «uso editorial» nunca.
   Perguntas guardadas para depois:
   - O crédito exigido pelo CC BY pode ir na descrição do post?
   - O eletrônico (rack, switch, roteador, monitor, celular, notebook) sai
     modelado por código? Não há versão CC0 realista dele.
   - CC BY-SA entra?
   - O que é o «console» da Shiva Labs, e o que entra pela AtomX?

   A vitrine de candidatos (CC0, CC BY, exemplos que a regra corta e pagos só
   como referência de preço) está em `artifacts/scene3d/referencias-assets/index.html`,
   fora do Git. O próximo passo combinado é um agente desenhar, como referência,
   versões parecidas por código.
3. **Agendador por recursos** (seção [7.11](#711-agendador-por-recursos)).
   Propostas que precisam de resposta:
   - limite de uso de 85% para CPU, RAM e VRAM;
   - 2 vagas de CPU no desktop até a medição dizer mais, e 1 no PC do
     trabalho e nos notebooks;
   - a API entra no agendador desde a F1.5, e não só os scripts;
   - sem o arquivo da máquina, tudo roda um por vez. A API perde os dois
     renders juntos de hoje, a menos que o arquivo da máquina libere 2 vagas;
   - na disputa, vale o menor tempo restante estimado, e não a porcentagem
     concluída, com as prévias sempre antes;
   - prioridade «abaixo do normal» do Windows para os renders longos;
   - posição das fases: F1.5 entre a F1 e a F2, e F3.5 logo depois da F3.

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
| Desktop principal (Ryzen 5 7600X, RX 9060 XT 8 GB, 16 GB, Windows 11 Pro) | Todo render: prévias, rascunho e entrega |
| Notebooks (LOTUS-BOOK07, LOTUS-BOOK03, DESKTOP-PGVNBOH; GPU integrada) | Autoria e validação em Python puro. Nenhum render nem prévia (decisão de 16/12/2026) |

- **Blender:** a LTS vigente (5.2 em 16/12/2026), em versão portátil, fixada e
  conferida por SHA-256. Fica em `%USERPROFILE%\.cache\clipforge\blender\<versão>\`,
  fora do repositório, que mora no OneDrive. Instalado por
  `scripts/setup-scene3d.ps1`, a criar.
- **GPU:** a AMD lista a RX 9060 XT (RDNA 4, gfx1200) como compatível com o HIP
  no Windows. A documentação do Blender confirma o suporte da série RX 90x0 no
  Cycles desde a 4.4, e o manual lista a «Radeon RX 9000 Series». O filtro de
  ruído (OIDN) roda na GPU em placas RX 7000 ou mais novas no Windows. Falta
  confirmar na prática, na F0, que a placa aparece como dispositivo HIP e
  renderiza. Sem isso, o Cycles roda na CPU e o EEVEE continua na GPU.
- **EEVEE sem tela:** o manual diz que o EEVEE não funciona em «Windows sem
  tela». O desktop tem monitor, mas a F0 confirma o `blender -b` chamado pelos
  scripts.
- **Versão:** fixar a 5.2 LTS. A 5.3 (nov/2026) trocou o backend gráfico
  padrão no Windows para Vulkan, e a 5.2 já mudou a luz de tela do EEVEE em
  relação à 5.1.
- **GPU integrada:** o desktop também tem a GPU do Ryzen, e o Blender precisa
  ser direcionado para a RX, como já acontece com o Chromium e o PyTorch.
- **Memória:** 16 GB de RAM limitam texturas e salas por cena. A F0 mede o pico.
- **Quanto usar de cada máquina:** fica num arquivo local dela, fora do
  repositório (seção [7.11](#711-agendador-por-recursos)).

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

O formato final foi fechado na F1: valem `scene3d/validate/` e as fixtures em
`scene3d/fixtures/`, que acrescentam ao rascunho `timing.takes`, `surfaces`,
`look.environment`, ids de props e luzes e o rig `static`.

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

O que a pesquisa de 16/12/2026 acrescentou:

- **Sombra real na camada.** No Cycles, a pessoa pode entrar na cena como um
  plano invisível para a câmera que só projeta sombra (visibilidade de raio:
  câmera desligada, sombra ligada). O render da sala sai com a sombra no chão,
  e a pessoa continua colada por cima. No EEVEE isso não foi confirmado.
- **Shadow catcher não é necessário.** Ele serve para pôr um objeto 3D sobre
  uma filmagem real. Aqui o chão já é 3D e recebe a sombra direto.
- **O cartão é «2.5D».** Ferramentas como o Nuke e o SynthEyes tratam o plano
  com alfa assim: se a câmera girar demais, a pessoa parece chapada. Nenhuma
  fonte dá o ângulo-limite em número, e a F4 mede.
- **Cartão no EEVEE tem armadilhas** de transparência e de sombra (modos
  Dithered e Blended, Alpha Clip serrilhando o cabelo e bugs relatados de
  sombra de sequência de imagens). No Cycles elas são menores.
- **Modo por take.** Gancho, escalada e CTA ficam em camada, com a câmera
  parada ou num zoom lento. O cartão só faz sentido nos takes com deslize de
  câmera ou com algo passando na frente da pessoa, em geral o início da ação e
  a conclusão.

A proposta revisada está na escolha 1 da seção [3](#3-escolhas-pendentes).

### 7.6. Render

- **Passes:** imagem final e, no modo cartão, o alfa da pessoa. Profundidade e
  máscara por objeto ficam disponíveis para o lint e para depuração.
- **Sequência de quadros → FFmpeg:** `h264_amf` na GPU AMD, com `libx264` como
  alternativa, igual ao motor de animação.
- **Motor por nível, não por cena.** O motor é uma escolha do perfil de render
  (o input do construtor), nunca um campo do documento de cena. Assim a
  prévia e a entrega leem o mesmo documento. Trocar de motor é uma linha no
  `bpy`. O trabalho está em manter um bloco de ajustes para cada motor
  (amostras, denoise e dispositivo HIP no Cycles; memória de sombra e ray
  tracing de tela no EEVEE), em calibrar a luz do EEVEE para ficar parecida com
  a do Cycles e em testar os presets de luz nos dois.
- **Rascunho:** 540×960 no EEVEE, no desktop. **Entrega:** 1080×1920 no
  Cycles, sempre renderizada de novo (seção [4](#4-o-que-não-fazer)). O EEVEE só
  vira motor de entrega se a F0 mostrar que o Cycles não cabe no tempo ou na
  memória.
- **Cintilação:** o denoise do Cycles é espacial e pode cintilar entre quadros.
  Semente fixa (não animada), passes de albedo e normal e amostras suficientes.
  A F0 e o nível N5 das prévias conferem isso em movimento.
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

### 7.9. Prévias e aprovação

Antes do render completo, cada take passa por uma escada de prévias, da mais
barata à mais cara. O nível é um perfil do input do construtor
(`profile`, mais `frames` ou `range`), não um campo do documento de cena, como
os perfis `draft`, `delivery` e `lint` do motor de animação. Todos os quadros
de uma prévia saem numa única sessão do Blender, porque abrir o programa e
compilar os shaders pode custar mais que o render das prévias baratas.

| Nível | O que é | Para julgar |
|---|---|---|
| N0 Lint geométrico | Validador e projeção da câmera em todos os quadros, sem render | Tempos, referências, pessoa dentro do quadro e da área segura, ângulo do cartão, cobertura da pilastra |
| N1 Esboço | Workbench ou clay em 540×960, com o recorte real da pessoa e as guias | Composição, câmera, escala, lugar da pessoa |
| N2 Animatic | Workbench a 30 fps com o áudio do trecho | Ritmo, velocidade do deslize, evento de luz na palavra certa |
| N3 Aparência | EEVEE em 540×960, quadros-chave | Luz geral, cor, materiais, legenda × rosto, contraste da legenda |
| N4 Quadro de prova | 1 a 3 quadros por take em 1080×1920, no motor e nas amostras da entrega | Material, sombra, borda do recorte a 100%, ruído |
| N5 Trecho final | 1 a 2 s críticos em qualidade de entrega, com áudio (`build.py --range`) | Cintilação do denoise, tremor da borda do recorte, paralaxe |
| N6 Rascunho completo | A peça inteira em 540×960, montada no anúncio | A peça em movimento, com legenda e trilha |
| N7 Entrega | 1080×1920, render novo do mesmo documento | Tudo |

**Dois portões:**

1. **O agente se confere primeiro.** Em cada nível ele roda as checagens
   automáticas, abre cada imagem e corrige o que conseguir. Ele repete até
   ficar satisfeito. Depois de 3 voltas sem resolver, mostra ao usuário mesmo
   assim, dizendo o que ainda falha. Aviso que o agente decidiu manter nunca é
   escondido.
2. **O usuário vê todos os níveis.** O N0 chega como uma lista de checagens.

**Apresentação:**

- **Uma prancha por take.** O anúncio tem de 30 a 50 s e 4 ou 5 takes: gancho,
  escalada do conflito, início da ação, conclusão (resolvida por um dos braços)
  e CTA. Cada quadro tem rótulo com take, número, tempo e motivo, e as guias
  desenhadas. O gancho ganha mais quadros, porque os primeiros segundos seguram
  quem assiste.
- **Mais uma prancha da peça inteira**, com 1 ou 2 quadros por take, para
  julgar a sequência.
- **Vídeos curtos em MP4.** GIF não serve para julgar luz, por causa da
  paleta.
- **A partir da 2ª rodada, antes e depois** com os mesmos quadros lado a lado.

**Escolha dos quadros.** Uma função determinística, testada com fixtures,
escolhe os quadros e escreve o motivo de cada um na prancha:

- início, meio e fim de cada take e os quadros antes do corte;
- os eventos de luz (`events[].at`), antes, durante e depois;
- os extremos e o pico de velocidade do deslize;
- a pilastra entrando, cobrindo e saindo;
- no cartão, o quadro de maior oclusão e o de maior ângulo;
- o quadro de gesto, de maior largura do alfa da pessoa (pitfall 25), e o da
  cabeça mais alta;
- as palavras-chave e as trocas de grupo da legenda.

Quadros a menos de cerca de 0,5 s um do outro se juntam.

**Checagens que o agente roda sozinho:**

- schema, referências e licença (seção [7.8](#78-validação-e-lint));
- pessoa dentro da área segura e legenda fora da cabeça e do pescoço, em
  **todos** os quadros, pela projeção (N0) e depois pelo alfa;
- contraste da legenda, exposição e histograma, quadro preto, regra de flash e
  trecho parado (portadas do lint do motor de animação);
- borda do recorte medida no `pha.mp4` em resolução cheia, mesmo quando a
  prévia é baixa;
- hash de quadro por perfil (determinismo).

Ficam com o agente olhando a imagem: se a pessoa «senta» na sala, cara de
maquete, sombra plausível e marca de terceiros nas telas.

**Reaproveitado do anúncio vertical:** `preview.py`, `layout_test.py`,
`build.py --range`, `build.py --plan`, `color_preview.py`, `capcontrast.py`,
`safearea.py`, `qc.py`, `cover_frames.py`, `sheet.py` e o padrão de cache do
`build_cache.py`. No 3D, a detecção de rosto por cor de pele não serve, porque
madeira e luz âmbar já passaram por pele. Use sempre o alfa da pessoa.

**Aprovação:**

- por take, nos níveis de prévia, e da peça inteira no N6, antes da entrega;
- registrada num arquivo local pequeno, com formato versionado
  (`clipforge.scene3d-approval` v1): a frase do usuário, a data, o nível, o
  take e o hash resolvido do take;
- se o hash do take muda, a aprovação dele cai sozinha. A entrega recusa rodar
  se algum take diferir do aprovado;
- aprovar não autoriza publicar.

**Comentário vira revisão.** O usuário cita «take 3, quadro 4». O agente edita
só aquele take, grava uma revisão nova do documento e mostra a diferença. Se o
comentário mexe na fala ou no corte, a mudança vai para o `edit.json`, que é a
autoridade de tempo.

**Cache.** A chave por take e quadro combina:

- o hash do take resolvido, porque o tamanho de uma sala desloca as seguintes
  no deslize;
- os campos globais que ele usa;
- os SHA-256 dos assets;
- as versões do Blender e do construtor;
- o perfil e o número do quadro.

No modo camada, mudar a legenda ou a pessoa não refaz o render da sala. Proposta da F2, à espera do usuário:
quando a sala leva a sombra da pessoa recortada, trocar a gravação refaz a sala
(seção [11](#11-registro-de-decisões)).

### 7.10. Fila de render e memória de vídeo

Hoje o desktop tem dois «porteiros» que não sabem um do outro:

- **a fila dos scripts do anúncio vertical** (`render_lock.py`), com uma vaga,
  trabalho curto passando na frente e um build longo devolvendo a vaga entre
  etapas;
- **o porteiro da API** (`HeavyWorkGate`, até 2 vagas). O render de animação
  ocupa as duas.

Um build do anúncio e um render da API podem rodar juntos no mesmo PC.

**Como o Blender entra:**

- na fila do `render_lock.py`;
- a prévia conta como trabalho curto e passa na frente;
- o render longo é dividido em um pedaço por take, para que uma prévia caiba
  entre dois pedaços. Isso evita esperas como a da Cygana de 07/12, em que
  quatro prévias esperaram cerca de 33 min atrás de um build.

**Salvaguardas de memória de vídeo.** O manual do EEVEE avisa que, sem memória,
o driver pode travar ou derrubar o programa, e que não dá para prever quando.

1. **Um trabalho de GPU por vez.** Hoje só dentro de cada porteiro. A partir
   da F1.5, na máquina inteira (seção [7.11](#711-agendador-por-recursos)).
2. **Orçamento na validação.** A F0 mede quanto uma sala gasta, e o validador
   recusa cena acima do limite (texturas e geometria).
3. **Recursos do Blender.** O cache de texturas do Cycles na 5.2 e a saída para
   a RAM quando a GPU enche. Ela é mais lenta, mas não trava. O EEVEE não tem
   essa saída.
4. **Pedaços salvos no disco com hash.** Se o Blender cair, perde-se só o
   pedaço em andamento e o render retoma de onde parou. O processo tem
   tempo-limite. Se ele estourar, o erro aparece, sem baixar a qualidade em
   silêncio.

A partir da F1.5, essa fila vira o agendador da seção
[7.11](#711-agendador-por-recursos), que conta CPU, RAM e GPU da máquina
inteira, incluindo os jobs da API.

### 7.11. Agendador por recursos

Pedido do usuário em 16/12/2026: escolher, por máquina, quanto do
processamento usar; subir o paralelismo enquanto couber, sem estourar o
computador; e, na disputa, segurar o trabalho mais longe de terminar. O PC do
trabalho só aguenta um trabalho por vez, e o desktop talvez aguente mais. O
desenho abaixo é proposta. Os números e a abrangência estão na escolha 3 da
seção [3](#3-escolhas-pendentes).

**Como é hoje.** São quatro porteiros: os dois da seção
[7.10](#710-fila-de-render-e-memória-de-vídeo) e mais dois. Nenhum sabe dos
outros:

| Porteiro | Onde | Vagas | Quem usa |
|---|---|---|---|
| Fila de render | `render_lock.py`, em `%LOCALAPPDATA%\ClipForge\vertical-ad\render-lock\` | 1 por usuário do Windows | `build.py` por etapa (`BuildTurns`), `color_preview.py` |
| Fila do Whisper | `whisper_lock.py`, no padrão em `artifacts/vertical-ad/_whisper-lock` **de cada clone** | 1 | `ingest.py`, `speakers.py`, `takes.py`, `review.py`, etapa `words` |
| `HeavyWorkGate` | `JobResourcePolicy.cs`, na memória da API | `JobQueue:HeavyWorkSlots`, preso entre 1 e 2 | jobs da API, com reserva de fala; o render de animação ocupa todas |
| Trava de medição | `%USERPROFILE%\.cache\clipforge\animation-f0\heavy-measure.lock` | 1 | benchmarks e testes com GPU; a API não olha |

O que isso causa:

- **Ninguém conta a GPU da máquina.** Dentro da API, o render de animação
  (Chromium na RX) e a narração Qwen3-TTS e VoxCPM2 (ROCm,
  `HIP_VISIBLE_DEVICES=0`) já não rodam juntos, porque o render ocupa todas as
  vagas. Mas nada impede que um deles caia na placa de 8 GB junto com o
  Blender chamado por script.
- **O Whisper do script** (`medium` int8 na CPU) roda ao lado de um build e de
  um job da API.
- **A fila do Whisper vale por clone**, não pela máquina, a menos que todos os
  clones usem o mesmo `--lock-dir` ou `CLIPFORGE_WHISPER_LOCK_DIR`.
- **As vagas são contagem fixa.** Ninguém olha o uso real, e o PC do trabalho
  e o desktop recebem o mesmo limite.

**Desenho proposto.** Um agendador por máquina, usado pelos scripts e pela
API, com o mesmo protocolo de arquivo das filas de hoje.

- **Lugar:** `%LOCALAPPDATA%\ClipForge\scheduler\` (fila, travas, configuração
  e histórico). Fica fora do repositório, que mora no OneDrive e é igual em
  todas as máquinas.
- **Arquivo, não serviço.** Os scripts rodam sem a API, como a Skill roda sem
  o banco. Um serviço único precisaria estar sempre de pé. E a trava do
  sistema operacional já resolve a queda: o Windows solta a trava quando o
  processo morre.
- **Vagas são travas do sistema operacional:** `cpu-0.lock` até
  `cpu-<n-1>.lock` e `gpu.lock`. A exclusividade vem só delas, como hoje vem
  do `active.lock`.
- **Todas ou nenhuma.** O trabalho tenta pegar, sem esperar, todas as vagas
  que declarou. Se faltar uma, solta as que pegou e volta para a fila. Ninguém
  segura uma vaga esperando outra, então não há impasse.
- **A medição é um portão a mais.** Ela decide se cabe, mas nunca garante a
  exclusividade.
- **Scripts:** o código comum sai do `whisper_lock.py` para um módulo neutro
  (nome decidido na fase). `render_lock.py`, `whisper_lock.py` e `BuildTurns`
  viram fachadas com a mesma interface, para que `build.py`,
  `color_preview.py` e `ingest.py` não mudem.
- **API:** o `HeavyWorkGate` mantém as regras internas (reserva de fala, peso
  do render de animação) e, antes de liberar, pede a vaga da máquina por uma
  implementação C# do mesmo protocolo. O job em espera escreve o próprio
  ticket na fila da máquina, para os scripts o verem. O limite fixo de 1 a 2
  (`Math.Clamp`) passa a vir da configuração da máquina.
- **Trava de medição:** enquanto o `heavy-measure.lock` existir e não estiver
  velho, nenhum trabalho novo começa. As medições pedem a máquina inteira.

**Regras (o que deve continuar verdadeiro):**

1. Sem configuração, a máquina roda um trabalho pesado por vez (1 vaga de CPU
   e 1 de GPU), o regime que o usuário já usa por causa do PC do trabalho. É a
   única mudança de comportamento: hoje a API pode rodar dois renders juntos,
   e um build do script pode rodar ao lado de um job da API. A ordem continua
   a de hoje, e os testes de fila existentes passam sem mudança.
2. Uma vaga de GPU em qualquer máquina. Não é configurável: dois trabalhos na
   placa dividem a GPU, raramente acabam antes e disputam os 8 GB.
3. A exclusividade vem só das travas do sistema. A ordem vem só dos arquivos
   compartilhados, que todo processo lê igual (a regra do `order_key` hoje).
4. Processo que morre solta as vagas sozinho. Ticket abandonado sai como hoje.
5. Nunca pausar um processo para dar vez: pausar não libera VRAM nem RAM. A
   troca só acontece entre pedaços.
6. Trabalho sem necessidade medida conta como máquina inteira (todas as
   vagas), que é o comportamento seguro.
7. O número de threads de cada processo é fixo por perfil e entra na chave de
   cache. Nunca muda com a carga do momento: no `libx264`, outro `-threads`
   pode mudar os bytes do arquivo.
8. Cancelamento, tempo-limite e limpeza de parcial continuam como hoje.
9. Quem espera diz por quê, por exemplo: «VRAM: 6,9 de 8 GB em uso, faltam
   1,2 GB».

**Configuração por máquina.** Um arquivo local com formato versionado (nome do
contrato a fechar na fase):

```json
{
  "schema": "clipforge.machine-profile",
  "version": 1,
  "cpuSlots": 2,
  "limits": {"cpuPercent": 85, "ramPercent": 85, "vramPercent": 85},
  "gpuNameHint": "RX 9060 XT",
  "longJobPriority": "belowNormal"
}
```

- Fica em `%LOCALAPPDATA%\ClipForge\scheduler\machine.json`. Sem o arquivo,
  vale o padrão seguro da regra 1, com limites de 85%. Arquivo inválido é
  erro claro, nunca conserto silencioso.
- `cpuSlots` vai de 1 até um teto (por exemplo, metade das threads lógicas: 6
  no desktop). Proposta: 1 no PC do trabalho e nos notebooks, 2 no desktop
  até a medição dizer mais.
- `gpuNameHint` aponta a RX, como `Animation:GpuNameHint` e
  `Narration:Gpu:DeviceName`. A VRAM medida é a dela, não a da GPU integrada.
- As chaves `JobQueue:*` do `appsettings` continuam valendo para os
  consumidores internos da API. O total da máquina vem deste arquivo.
- O `--status` mostra a configuração lida, as vagas e o uso medido.

**Medição (Windows com placa AMD).** O agendador lê antes de liberar cada
trabalho, sem abrir um PowerShell por leitura (o `gpu-sampler.ps1` dos
benchmarks leva cerca de 1 s por amostra).

| Recurso | Como medir | Observação |
|---|---|---|
| CPU | `GetSystemTimes` (kernel32), diferença entre duas leituras | Sem nome de contador traduzido |
| RAM | `GlobalMemoryStatusEx`: memória física livre e commit | O contador `\Memory` vem traduzido no Windows pt-BR |
| VRAM total | DXGI `GetDesc1`, campo `DedicatedVideoMemory` da RX | Já lido por `animation/render/tools/dxgi-adapters.ps1` |
| VRAM em uso | Contador PDH `\GPU Adapter Memory(*)\Dedicated Usage`, aberto com `PdhAddEnglishCounterW` e filtrado pelo LUID da RX | Soma todos os processos, navegador e jogos inclusive. O LUID muda a cada boot e é lido na hora. O `gpu-sampler.ps1` já usa esse contador |
| VRAM do próprio processo | DXGI `IDXGIAdapter3::QueryVideoMemoryInfo` | Dá o orçamento e o uso **do processo que pergunta**, não da máquina. Serve para o trabalho de GPU se conferir, não para o agendador |

- Em Python por `ctypes` (o `whisper_lock.py` já chama o kernel32 assim) e em
  C# por P/Invoke. Nenhuma dependência nova.
- Vale o maior valor das últimas leituras (por exemplo, 3 em 6 s), para não
  aproveitar um vale de um instante.

**Admissão.** Um trabalho começa quando:

- pegou todas as vagas que declarou;
- para CPU, RAM e VRAM, `max(medido, reservado) + declarado` fica abaixo do
  limite. `reservado` é a soma do que os trabalhos em curso declararam. Assim
  um trabalho que acabou de abrir e ainda não chegou ao pico conta pelo pico;
- a trava de medição está livre.

Se não cabe, espera e diz o motivo. Nada baixa de qualidade para caber.

**O que cada trabalho declara.** Uma tabela versionada no repositório, por
tipo de trabalho e perfil: vagas de CPU e threads, pico de RAM, pico de VRAM,
se usa a GPU e o tempo estimado (por quadro ou por segundo de mídia).

| Trabalho | Vagas de CPU | GPU | De onde vem o número |
|---|---|---|---|
| Blender: Workbench e EEVEE (prévias, rascunho) | 1 | sim | F0 deste módulo |
| Blender: Cycles na GPU (prova, trecho final, entrega) | 1 | sim | F0 deste módulo |
| Render de animação (5 Chromium + FFmpeg) | todas | sim | F0 do motor (`render-results.md`) |
| Narração Qwen3-TTS e VoxCPM2 | 1 | sim | `voice-results.md` (`peakVramReservedMiB`) |
| Narração Kokoro | 1 | não | medição na fase |
| Whisper (`medium` no script, `small` na API) | 1 | não | medição na fase |
| Build do anúncio e renders FFmpeg da API | 1 | não | `times.json` e medição na fase |

- O encode `h264_amf` usa um bloco separado da placa. Se ele precisa da vaga
  de GPU, a medição decide.
- O tempo estimado melhora com um histórico local, como o `times.json` do
  build. O pico de memória só muda por revisão no Git.

**Prioridade.** Ordem de quem espera:

1. Prévias pedidas pelo usuário (N0 a N5, `build.py --range`,
   `color_preview.py`): o grupo `short` de hoje.
2. Menor tempo restante estimado.
3. Empate: quem chegou antes (a antiguidade de hoje).

- **Tempo restante, não porcentagem.** Um trabalho de 1 min em 10% acaba
  antes de um de 2 h em 90%.
- **Como se estima:** antes de começar, o tempo total; entre pedaços, os
  pedaços que faltam vezes o tempo medido por pedaço. A estimativa fica num
  arquivo ao lado do ticket, porque o nome do ticket precisa continuar
  legível pelas cópias antigas.
- **Proteção contra espera infinita:** continua a regra do `MAX_SHORT_BYPASS`
  (3), estendida. Um trabalho passado para trás 3 vezes seguidas vai por
  ordem de chegada até rodar.

**Troca de vez só entre pedaços.**

- O render longo do Blender sai em um pedaço por take (seção
  [7.10](#710-fila-de-render-e-memória-de-vídeo)), cada um salvo com hash.
- No fim de cada pedaço, o trabalho solta as vagas e guarda o lugar na fila,
  como o assento do `BuildTurns`. Se alguém que acaba antes couber, ele roda.
  Se não, o render longo segue sem esperar.
- O processo do Blender termina no fim do pedaço. Só um processo encerrado
  libera a VRAM. O custo de abrir o Blender e compilar shaders de novo vem da
  F0. Se ele for alto, um pedaço junta mais de um take.
- Um pedaço nunca é interrompido para dar vez.
- O mesmo render longo cede no máximo 3 vezes seguidas.

**Limites por processo.**

| Processo | Limite | Onde |
|---|---|---|
| Blender | `--threads N` | Input do construtor, por perfil |
| FFmpeg | `-threads N` e `-filter_threads` | Build do anúncio e render do cenário. A API já usa `-threads 1` e `2` em partes |
| Whisper | `cpu_threads` do faster-whisper | `Worker:CpuThreads` (10 hoje) na API; `adlib.py` no script, hoje no padrão da biblioteca |
| Chromium do motor | número de workers (5 hoje) | `animation/render/lib/plan.mjs` |
| PyTorch da narração | `torch.set_num_threads` | Worker de narração |
| Windows | Prioridade «abaixo do normal» nos renders longos; prévias no normal | `BELOW_NORMAL_PRIORITY_CLASS` no `subprocess`; `Process.PriorityClass` no C# |

- As threads saem da vaga (threads lógicas ÷ vagas de CPU) e ficam fixas por
  perfil (regra 7). Trocar `cpuSlots` invalida o cache dos renders cuja saída
  depende das threads.
- A prioridade de processo do Windows só vale para a CPU. Não há controle
  equivalente para a GPU.

**Compatibilidade com clones e worktrees antigos.**

- O nome do ticket continua no formato de hoje
  (`<enqueued_ns>-<pid>-<priority>-<seniority_ns>-<seq>.ticket`), que as cópias
  antigas leem. Dado novo vai num arquivo ao lado.
- Uma cópia antiga só olha `render-lock\queue` e o `active.lock`. Para ela
  esperar, cada trabalho do agendador mantém um ticket vivo nessa fila
  enquanto roda. A cópia antiga vê o ticket à frente e espera, como hoje.
- No outro sentido, um ticket antigo vivo, ou o `active.lock` preso sem
  `running.json` (hoje mostrado como «versão anterior do script»), conta como
  trabalho de máquina inteira. Nenhum trabalho novo começa enquanto um ticket
  antigo mais velho espera.
- A fila do Whisper mantém a pasta e a regra de uma transcrição por vez. O
  Whisper também pede a vaga de CPU do agendador, sempre nessa ordem (Whisper
  primeiro, máquina depois), para não haver impasse.
- O teste usa a cópia congelada que já existe
  (`tests/fixtures/legacy_queue/legacy_whisper_lock.py`, de antes das
  prioridades) e uma nova cópia congelada da versão atual.

**Testes, quando for implementado:**

- **Python, sem processo real:** conta de admissão (medido, reservado,
  declarado e limite), ordem por tempo restante com a proteção de 3, vagas
  todas-ou-nenhuma e validação do `machine.json`.
- **Python, com processos reais:** como no `test_render_queue.py`, numa pasta
  de travas privada. Dois trabalhos de GPU nunca juntos, processo morto
  soltando as vagas, fila mista com as duas cópias congeladas, trava de
  medição respeitada e impasse ausente com Whisper e máquina aninhados.
- **C#:** o mesmo protocolo contra fixtures compartilhadas com o Python
  (estado da fila → ordem e admissão esperadas), como o `animation/fixtures/`.
  Um teste entre processos com um detentor Python e um C# confere que o
  `msvcrt.locking` e o `FileStream.Lock` enxergam a mesma trava. Os testes do
  `HeavyWorkGate` (`AnimationHeavyWorkGateTests`, `HeavyWorkGateTests`) seguem
  sem asserção afrouxada.
- **Medição:** leitor com valores injetados nos testes de unidade. Na máquina
  real, só com uma variável de ambiente, como o `CLIPFORGE_ANIMATION_E2E=1`.
- **Determinismo:** mesmos hashes de quadro com o trabalho sozinho e ao lado
  de outro.

**Documentação, quando for implementado:**

- `docs/index.html`: a seção de jobs (fila por tipo, orçamento de render, peso
  do `animation_render`), a tabela de configuração (linha `JobQueue` e o
  arquivo da máquina) e a lista de contratos, se o `machine.json` virar
  contrato.
- `AGENTS.md`: a lista de contratos, no mesmo caso.
- `README.md`: o item `JobQueue` da seção «Configuração», a frase «o render
  ocupa as duas vagas de trabalho pesado», como criar o `machine.json` e como
  ver o `--status`.
- `skills/clipforge-vertical-ad/SKILL.md`: os itens «uma transcrição Whisper
  por vez» e «um render por vez por usuário do sistema».
- `docs/motor-animacao.md` §6.7: o render que ocupa «as duas vagas».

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

O levantamento de 16/12/2026 está na vitrine em
`artifacts/scene3d/referencias-assets/index.html`. O que ele mostrou:

- **CC0 cobre bem o ambiente:** móveis, ferramentas, luminárias, câmera de
  CFTV, texturas e HDRIs, quase tudo do Poly Haven e do ambientCG.
- **Não há eletrônico moderno em CC0.** Rack, switch, roteador, impressora,
  celular, monitor, notebook novo e balcão de loja só existem em CC BY, com
  qualidade irregular.
- **Nenhuma sala de servidor pronta serve.** Melhor montar por código.
- **O título engana.** Um modelo se chama «[CC0]», mas o campo de licença diz
  CC BY. O catálogo grava a licença do campo oficial, nunca a do título.
- **Marca de terceiros aparece até em CC BY** (TP-Link, Dell, Lenovo, Apple,
  Ubiquiti), e esses modelos ficam fora.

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
- **Prévia barata que engana:**
  - o EEVEE muda a luz indireta, a sombra suave e o reflexo em relação ao
    Cycles. Por isso o quadro de prova (N4) no motor da entrega é obrigatório
    antes de aprovar a luz;
  - a baixa resolução esconde o serrilhado do recorte e do cabelo. A borda é
    medida no `pha.mp4` em resolução cheia;
  - a cintilação só aparece em movimento. Para isso existe o trecho final (N5).
- **Quadros-chave perdem o que acontece entre eles.** Na Pixel de 07/12, a
  prancha mostrou +9 px e o render inteiro +86 px. Por isso as checagens
  geométricas rodam em todos os quadros.
- **Falta de memória de vídeo no EEVEE:** pode derrubar o driver sem aviso. As
  defesas estão na seção [7.10](#710-fila-de-render-e-memória-de-vídeo).
- **Paralelismo que não rende** (seção [7.11](#711-agendador-por-recursos)):
  dois trabalhos juntos podem demorar mais do que um depois do outro, por
  disputa de memória, cache ou calor do processador. O aceite 8 da F1.5 mede
  isso, e sem ganho o desktop fica com 1 vaga.
- **Medição que engana:**
  - um trabalho que acabou de abrir ainda não chegou ao pico. A admissão soma
    o que os trabalhos em curso declararam;
  - a VRAM em uso inclui navegador, jogos e o próprio Windows, e oscila;
  - o contador pode apontar a GPU integrada. O LUID da RX é lido a cada
    boot.
- **Duas implementações do protocolo** (Python e C#) podem divergir. As
  fixtures compartilhadas e o teste entre processos são a defesa.
- **Cópias antigas dos scripts** em clones e worktrees não conhecem as vagas
  novas. A ponte de tickets da seção 7.11 faz elas esperarem, e um ticket
  antigo vivo derruba o agendador para uma vaga.
- **Impasse entre filas aninhadas** (Whisper, assento do build e agendador). A
  defesa é a ordem fixa de aquisição e as vagas todas-ou-nenhuma.
- **Hash que muda com as threads:** o `libx264` pode gerar outros bytes com
  outro `-threads`. Por isso o número de threads é fixo por perfil e entra na
  chave de cache.
- **Render longo que nunca termina** por ceder a vez a prévias sem fim. A
  defesa é o limite de 3 cessões seguidas.

## 10. Fases

### F0: Medições

- Instalar o Blender 5.2 LTS portátil no desktop principal.
- Confirmar que a RX 9060 XT aparece como dispositivo HIP no Cycles e
  renderiza sem cair para a CPU, e desmarcar a GPU integrada.
- Numa sala de teste com assets CC0, medir em 540×960 e em 1080×1920:
  - o tempo por quadro e o pico de memória de vídeo e de RAM do EEVEE, do
    Cycles na GPU (com HIP-RT ligado e desligado) e do Cycles na CPU;
  - quantas amostras o Cycles precisa para ficar sem ruído visível;
  - o custo fixo de abrir o Blender e compilar os shaders, e o custo de cada
    nível de prévia (seção [7.9](#79-prévias-e-aprovação)).
- Confirmar que o filtro de ruído roda na GPU e conferir a cintilação em 2 s
  de vídeo (60 quadros a 30 fps), com semente fixa.
- Conferir que o mesmo quadro sai idêntico em duas execuções seguidas e depois
  de reiniciar a máquina.
- Comparar lado a lado a pessoa recortada com sombra: no EEVEE e no Cycles, na
  camada com o plano que só projeta sombra e no cartão parado.
- Confirmar o `blender -b` chamado pelos scripts, com o backend gráfico fixado.
- Calibrar o EEVEE contra o Cycles nos mesmos quadros e medir o orçamento de
  memória de vídeo de uma sala típica, para o validador.
- **Resultado:** `skills/clipforge-scene3d/references/benchmarks.md` (ou o
  lugar que a F1 definir), confirmando ou corrigindo a decisão de renderizador
  da seção [2](#2-decisões-tomadas).

### F1: Fundação

- Contrato `clipforge.scene3d-document` v1 e o input do construtor, com
  fixtures válidas e inválidas.
- Validador em Python e testes (pytest).
- Construtor mínimo: uma sala paramétrica, câmera parada, uma luz, render para
  MP4.
- Catálogo com cerca de cinco assets CC0, fixados por hash, e o comando de
  download explícito.
- Determinismo: o mesmo documento renderizado duas vezes dá os mesmos hashes
  de quadro, por perfil.
- Os dois motores no construtor, escolhidos pelo perfil (seção [7.6](#76-render)).
- Perfis de prévia no input do construtor (`profile`, mais `frames` ou
  `range`), o lint geométrico (N0), a função de escolha de quadros e o cache
  por quadro (seção [7.9](#79-prévias-e-aprovação)).
- Entrada na fila do `render_lock.py`, com prévia como trabalho curto, e o
  orçamento de memória de vídeo no validador (seção
  [7.10](#710-fila-de-render-e-memória-de-vídeo)).

### F1.5: Agendador por recursos

«F1.5» e «F3.5» são nomes, não renumeração: as referências a F0–F6 continuam
valendo. Desenho na seção [7.11](#711-agendador-por-recursos).

**Posição:** depende da F0, que mede o pico de memória que o Blender vai
declarar, e da F1, cuja entrada na fila o agendador estende. Vem antes da F2 porque o
piloto é onde as prévias se repetem ao lado de builds e de renders da API.
Não toca o construtor, então pode correr em paralelo à F2, numa sessão
própria.

- Módulo comum de fila em Python, com vagas de CPU e de GPU e travas
  todas-ou-nenhuma. `render_lock.py`, `whisper_lock.py` e `BuildTurns` viram
  fachadas com a mesma interface.
- `machine.json` com validador, e o padrão seguro sem o arquivo.
- Medição de CPU, RAM e VRAM (kernel32, PDH e DXGI) e admissão com reserva.
- Tabela do que cada trabalho declara, com os números da F0 e dos
  benchmarks. Trabalho sem número conta como máquina inteira.
- Prioridade: prévia, depois menor tempo restante, depois antiguidade, com a
  proteção de 3.
- Limites por processo (threads e prioridade do Windows), fixos por perfil.
- API: o `HeavyWorkGate` pedindo a vaga da máquina em C#, o ticket da API
  visível no `--status` e o fim do limite fixo de 1 a 2, se a escolha 3 da
  seção [3](#3-escolhas-pendentes) confirmar a API desde o início.
- Respeito ao `heavy-measure.lock` e compatibilidade com cópias antigas.
- `--status` com vagas, uso medido e motivo de cada espera.
- Testes e documentação listados na seção 7.11.
- **Aceite:**
  1. Sem `machine.json`, `test_render_queue.py`, `test_queue_log.py`,
     `test_measure_lock.py` e os testes do `HeavyWorkGate` passam sem mudar
     nenhuma asserção.
  2. No desktop, com 2 vagas de CPU, um build do anúncio e uma prévia EEVEE
     rodam juntos.
  3. Um Blender chamado por script e um render de animação da API nunca usam
     a GPU ao mesmo tempo. O log do agendador, com início e fim de cada
     trabalho, comprova.
  4. Um trabalho de teste que declara mais RAM do que cabe espera e diz o
     motivo.
  5. Na fila mista com as cópias congeladas, nunca rodam mais trabalhos do que
     o permitido.
  6. Matar um processo com vagas libera as vagas no ciclo seguinte de
     leitura.
  7. O mesmo render dá os mesmos hashes de quadro sozinho e ao lado de outro
     trabalho.
  8. No desktop, dois trabalhos juntos terminam antes do que um depois do
     outro. Se não terminarem, `cpuSlots` fica em 1 e isso vai para o
     [Registro de decisões](#11-registro-de-decisões).

### F2: Piloto em camada

- Ficha de gravação gerada a partir do documento.
- Piloto: Pixel, «o escritório onde tudo quebra», uma sala (o rack), uma fala
  gravada do Leon, composição pelas camadas do anúncio vertical.
- Prancha por take e da peça, reaproveitando `preview.py` e `layout_test.py`;
  arquivo de aprovação `clipforge.scene3d-approval` v1; checagens de
  exposição, quadro preto, contraste e legenda × rosto.
- Se a escolha 1 da seção [3](#3-escolhas-pendentes) for aceita: o teste
  descartável de cartão parado, lado a lado com a camada.
- **Aceite:** o usuário aprova a peça.

### F3: Câmera e várias salas

- Deslize lateral, pilastra que esconde o corte e várias salas numa tomada.
- Eventos presos à palavra (luz que pisca, corte para preto).
- Cache por take resolvido e render longo em pedaços por take.
- Quadros de evento e de pilastra na prancha, animatic com áudio (N2), regra
  de flash e salvar só o take alterado.

### F3.5: Troca de vez entre pedaços

**Posição:** logo depois da F3, que cria o render longo em pedaços por take.
Sem pedaços, não há onde ceder a vez (seção
[7.11](#711-agendador-por-recursos)).

- No fim de cada pedaço, o render longo solta as vagas e guarda o lugar. Se
  houver na fila um trabalho que cabe e acaba antes, ele roda primeiro.
- O processo do Blender termina no fim do pedaço, para liberar a VRAM. Se o
  custo de reabrir medido na F0 for alto, um pedaço junta mais de um take.
- Tempo restante calculado pelos pedaços que faltam vezes o tempo medido por
  pedaço, gravado ao lado do ticket.
- No máximo 3 cessões seguidas do mesmo render.
- A ordem por tempo restante passa a valer também para as etapas do build do
  anúncio, que já soltam a vaga entre elas.
- **Aceite:**
  1. Com uma entrega Cycles longa rodando, uma prévia N3 pedida começa no fim
     do pedaço em curso, sem esperar a entrega inteira.
  2. A entrega retoma e dá os mesmos hashes de quadro de uma entrega sem
     interrupção.
  3. O render longo cede no máximo 3 vezes seguidas e termina.

### F4: Pessoa dentro da cena

- Modo cartão: sequência PNG com alfa num plano, sombra projetada, oclusão
  pela pilastra.
- Passe de alfa da pessoa e o anúncio vertical aceitando esse alfa na
  conferência legenda × rosto (mudança de contrato no anúncio). O gancho é o
  `capface.MATTE_PROVIDER`.
- Medir o ângulo-limite do cartão para o lint.
- Quadros de oclusão e de ângulo na prancha e métricas da borda do recorte.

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
| 16/12/2026 | Nome «Cenário 3D» e pasta `scene3d/` | Usuário |
| 16/12/2026 | EEVEE e Cycles juntos, cada um num nível; entrega no Cycles na GPU, a confirmar na F0; Blender 5.2 LTS fixado | Usuário, depois da pesquisa de renderizadores |
| 16/12/2026 | Quadro 1080×1920 a 30 fps, nada acima de 30 fps | Usuário |
| 16/12/2026 | Primeiro piloto: Pixel, sala do rack, fala do Leon | Usuário |
| 16/12/2026 | Render e prévias só no desktop; notebooks fora | Usuário |
| 16/12/2026 | Escada de prévias N0–N7 com dois portões; o usuário vê todos os níveis; prancha por take e da peça; MP4; aprovação por take e da peça num arquivo local versionado; autocorreção com teto de 3 voltas | Usuário |
| 16/12/2026 | Blender na fila do `render_lock.py`, render em pedaços por take, salvaguardas de memória de vídeo | Usuário |
| 16/12/2026 | Vitrine de assets guardada; perguntas de licença ficam para depois | Usuário |
| 16/12/2026 | Agendador por recursos da máquina entra neste plano como fase própria: configurar por máquina quanto usar, medir e subir o paralelismo enquanto couber, e na disputa priorizar o que acaba antes | Usuário (pedido) |
| 16/12/2026 | Desenho da seção 7.11 e fases F1.5 e F3.5 propostos; números e abrangência na escolha 3 | Proposta |
| 16/12/2026 | Escolha 1: camada como padrão e teste de cartão parado na F2, lado a lado; modo por take em `cast[].mode` | Usuário |
| 16/12/2026 | Escolha 3: valem os números propostos (85% de CPU, RAM e VRAM; 2 vagas de CPU no desktop, 1 no PC do trabalho e nos notebooks; API no agendador desde a F1.5; um por vez sem `machine.json`; menor tempo restante com prévias antes; «abaixo do normal» nos renders longos; F1.5 entre F1 e F2, F3.5 depois da F3) | Usuário |
| 16/12/2026 | Escolha 2, por enquanto: só CC0 no catálogo. As perguntas sobre CC BY, eletrônico por código e CC BY-SA continuam guardadas | Usuário |
| 16/12/2026 | «PC do trabalho» = LOTUS-BOOK07, a máquina principal de trabalho do dia a dia no `lotus-brain/docs/maquinas.md`. Fica com 1 vaga, como os notebooks | Usuário (aponta o `lotus-brain`) |
| 16/12/2026 | Blender 5.2.6 LTS fixado (`blender-5.2.6-windows-x64.zip`, SHA-256 `005457c5228eb777adadc3587a8d8eef864cac730b92001f6cffd1918c1f033e`) e 7 assets CC0 do Poly Haven para a sala de teste, baixados pelo Chrome do usuário com o OK dele e conferidos por hash | Usuário |
| 16/12/2026 | F0, F1 (parte em Python puro) e F1.5 em paralelo, com subagentes, por pedido do usuário. A parte da F1 que roda o Blender espera os números da F0 | Usuário |
| 16/12/2026 | F0: decisão de renderizador confirmada na RX 9060 XT (HIP e HIP-RT ok, OIDN na GPU). EEVEE nas prévias e no rascunho; Cycles na GPU com 64 amostras e OIDN na entrega (~6,1 s por quadro em 1080×1920) | Medição (F0) |
| 16/12/2026 | Propostas da F0, aprovadas pelo usuário no mesmo dia: (a) determinismo com tolerância (até 2 níveis, até 6% dos pixels, PSNR ≥ 60 dB), porque EEVEE, Cycles GPU e OIDN na GPU não repetem bit a bit; (b) backend Vulkan com a RX fixada por `--gpu-device` e `HIP_VISIBLE_DEVICES=0`, no lugar do OpenGL padrão da 5.2; (c) orçamento por sala de 64 equivalentes 2k e 4 M de triângulos (avisos em 48 e 3 M); (d) Cycles na entrega, com ~25 min por take de 8 s | Usuário (propostas da F0) |
| 16/12/2026 | F3: a pilastra cobre o corte por pelo menos 4 quadros (2 de cada lado, margem de 8 px). Medido no Cycles e no EEVEE: 1 quadro de cada lado já esconde o corte; 2 cobrem a tolerância de 1 quadro entre o corte do anúncio e o da cena | Medição (F3) |
| 16/12/2026 | F3: o piscar respeita a regra de flash do motor de animação (no máximo 3 por segundo); o Workbench acompanha os eventos de luz pela exposição; `BUILDER_VERSION` 0.2.0. Uma sessão do Blender junta takes seguidos enquanto o trabalho for menor que 10 vezes o custo de abrir (escolha do agente; a F3.5 pode rever) | Implementação (F3) |
| 16/12/2026 | Piloto da F2: a fala sai do clone da voz do usuário (`voxcpm2:clone-user`), não de uma gravação de áudio. O texto é provisório, escrito pelo orquestrador, para o usuário revisar. A imagem da pessoa continua dependendo de vídeo filmado; por enquanto ela é sintética | Usuário |
| 16/12/2026 | Proposta da F2, à espera do usuário: com pessoa recortada na sala (modo camada com sombra), trocar a gravação refaz o render da sala, porque a sombra vem do alfa da pessoa. Contraria a frase da seção 7.9; sem pessoa gravada, o hash é o da F1 | Proposta (F2) |
| 16/12/2026 | Teste de cartão parado da F2 (pessoa sintética): o cartão não ficou claramente melhor que a camada (a roupa escurece e satura). Pela escolha 1, isso pesa a favor de adiar ou cortar a F4; decisão do usuário | Medição (F2) |
| 17/12/2026 | Determinismo depois de reiniciar a máquina conferido: todos os perfis ficam dentro da tolerância decidida (Workbench idêntico; Cycles GPU com 1 nível em ~5,5% dos pixels, PSNR 65 dB). Detalhe em `skills/clipforge-scene3d/references/benchmarks.md`, seção 5 | Medição |
| 16/12/2026 | F1: na sala real, o Cycles com OIDN na GPU muda ~6,35% dos pixels em 1 nível entre execuções iguais. A tolerância de determinismo passa a ser de até 8% dos pixels, mantidos os 2 níveis e o PSNR ≥ 60 dB | Usuário |
| 16/12/2026 | F1: contratos `clipforge.scene3d-document`, `-render-input`, `-render-result` e `-library` v1 fechados com fixtures em `scene3d/fixtures/`. Coordenadas com Y para cima no documento, pessoa padrão de 1,75 m no lint, `timing.takes` opcional, escala e tamanho de cada modelo no catálogo. O Blender entra no agendador como `blender-preview` ou `blender-cycles` | Implementação (F1) |
| 16/12/2026 | F1.5: admissão de um trabalho sozinho no agendador. Ele só espera se os outros programas já passaram do limite; com outros trabalhos do agendador rodando, vale `max(medido, reservado) + declarado < limite`. Sem isso, a narração VoxCPM2 (9.452 MiB declarados) nunca rodaria | Usuário (proposta da F1.5) |
| 16/12/2026 | F1.5: contratos `clipforge.machine-profile`, `clipforge.job-resources` e `clipforge.scheduler-ticket` v1; módulo comum `jobqueue.py` e agendador `scheduler.py` na Skill do anúncio vertical, com o protocolo em C# na API; as linhas do Blender declaram os números da F0 no limite do orçamento por sala | Implementação (F1.5) |
| 17/12/2026 | F3.5: a troca de vez entre pedaços usa o assento do `BuildTurns` para o render longo do Cenário 3D e para o build do anúncio. No fim de cada pedaço, o trabalho grava o tempo restante no arquivo ao lado do ticket (pedaços que faltam vezes o tempo medido por pedaço no próprio trabalho; o Cenário 3D pesa cada sessão pelos quadros e usa a previsão da F0 antes da primeira) e solta as vagas. Quem está à frente na ordem roda no intervalo; sem ninguém, o pedaço seguinte começa na primeira olhada. O processo do Blender já terminou quando a vaga sai | Implementação (F3.5) |
| 17/12/2026 | F3.5: cessão é uma fronteira em que outro trabalho foi antes (a vez seguinte não saiu na primeira olhada, ou o `history.jsonl` tem o início de outro ticket desde a fronteira). Depois de 3 cessões seguidas (`CLIPFORGE_QUEUE_MAX_SHORT_BYPASS`), o trabalho mantém as vagas para o pedaço seguinte, grava uma linha `hold` no histórico e zera a contagem. O protocolo da ordem não mudou: o `pieces` do arquivo ao lado do ticket e a linha `hold` são só exibição, e o C# os ignora | Implementação (F3.5) |
| 17/12/2026 | F3.5: o fator de sessão fica em 10 vezes o custo de abrir o Blender. Com os números da F0, o Cycles nunca junta takes (1 s de take custa 184 s, contra 35 s do limite), então a entrega cede depois de cada take; no EEVEE (N6), uma sessão só pega o take seguinte abaixo de 25 s de trabalho (2,8 s de take), e o custo fixo fica abaixo de ~10%. Baixar o fator pouparia poucos segundos a uma prévia e subiria o custo fixo dos takes curtos acima de 10%; o Workbench (N2) é prévia e não passa pela troca | Implementação (F3.5) |
| 17/12/2026 | F3.5: o E2E usa o N6 (EEVEE, mesma fila longa e mesmos pedaços da entrega), porque o N7 só roda com a aprovação da peça pelo usuário e uma aprovação nunca é simulada; no teste, o fator de sessão vai a 1 para a cena de três salas ter duas fronteiras. Medido no desktop: as prévias N3 começaram 0,24 s e 0,89 s depois do fim do pedaço em curso, com 96 s e 61 s de render ainda pela frente; os 261 quadros retomados ficaram dentro da tolerância (pior caso 2 níveis, 0,77% dos pixels, PSNR 74 dB); com teto 1, o render cedeu uma vez, manteve a vaga na segunda fronteira e terminou | Medição (F3.5) |
| 17/12/2026 | F3.5: corrigido um erro da F1.5 que a troca de vez expôs: o `scheduler._drop` apagava o arquivo ao lado do ticket sem nova tentativa, e o Windows recusa apagar um arquivo que outro processo está lendo; o render longo caía ao soltar o assento. Agora as remoções tentam de novo e nunca levantam erro, como o `Drop` do C# | Implementação (F3.5) |
| 17/12/2026 | F5: a fonte `sources.<id>.kind: "scene3d"` (`document` + `profile` N2, N6 ou N7) é aditiva dentro do `clipforge.vertical-ad-edit` v2, como a `site` de 10/12: edits sem ela não mudam, uma cópia antiga da Skill recusa o valor com erro claro, e uma v3 reescreveria todos os edits sem mudar o sentido de nenhum campo | Implementação (F5) |
| 17/12/2026 | F5: o vídeo da fonte começa no quadro 0 da cena; um take coberto pela cena mostra o próprio lugar nela (até 1 quadro), em tempo real; o build pede a sala uma vez por execução, antes da primeira etapa de render (sem vaga nem assento da fila), e recorta antes os `matte: "auto"` dos takes cobertos | Implementação (F5) |
| 17/12/2026 | F5: o documento é escrito só por `python -m scene3d.author` (validado antes de gravar, revisões em `revisoes/`, eventos presos à palavra pelo texto); as salas iniciais dos kits são a sala do rack do piloto e o escritório do teste da F3 | Implementação (F5) |
| 18/12/2026 | Eletrônico moderno desenhado por código («props procedurais»: rack 19", servidores, patch panel, switch, organizador, nobreak, patch cords, cabos no chão, carrinho com monitor e caixa aberta), sem marca e com dados fictícios, com orçamento de triângulos conferido e LEDs que respeitam a regra de flash; o piloto da Pixel passa a ter o rack como herói; `BUILDER_VERSION` 0.3.0 | Implementação (pedido do orquestrador) |
| 18/12/2026 | Pendência da F1.5: `vertical-ad-render`, `whisper-api` e `api-ffmpeg-render` medidos com `scheduler.py --measure` no desktop, com a máquina parada, a trava de medição presa e mídia sintética (padrão de teste do FFmpeg e fala do SAPI). Cada um fica com 1 vaga de CPU e sem vaga de GPU, e vale o pior estágio: build 1.530 MiB, 614 MiB de VRAM do Chrome e 85% de CPU; Whisper da API 1.050 MiB e 84%; renders FFmpeg da API 1.830 MiB, 200 MiB de VRAM e 32%. O `whisper-script` continua como máquina inteira, porque o `medium` não está no cache do desktop e baixar pesos exige o OK do usuário | Medição |
| 18/12/2026 | O `h264_amf` não pede a vaga de GPU por si: medido sozinho em 1080×1920, ele usa o bloco de vídeo da RX (VCN a 96%), cerca de 40 MiB de VRAM e 8% de CPU, com o motor 3D parado. Hoje ele só roda dentro de trabalhos que já seguram a GPU. O build do anúncio e os renders da API usam `libx264`. Quem passar a usá-lo num trabalho de CPU declara a VRAM | Medição |
| 18/12/2026 | Um job da API cancelado enquanto espera as vagas da máquina tira o ticket da fila na hora. Isso é coberto por um teste do `JobQueue` com a vaga presa por outro processo; o teste falha sem o `_waiting` da F1.5 | Implementação |
| 18/12/2026 | Pendência da F1: cancelamento real. O `python -m scene3d.render` transforma SIGBREAK e SIGTERM no mesmo KeyboardInterrupt do Ctrl+C, o que mata o Blender, apaga a `.partial`, solta a vez e sai com 130. Antes, um Ctrl+Break ou o `CTRL_BREAK_EVENT` de quem iniciou o render encerrava o Python sem limpeza. E2E real na RX (`test_e2e_cancel.py`): saída 130 em 0,2 s no meio da 2ª sessão, Blender morto, nenhum parcial, o pedaço de R1 intacto no cache, as 2 vezes da fila com fim no histórico, e a 2ª execução refez só o corredor e R2 (71 s). O build do anúncio espera até 30 s essa limpeza antes de encerrar o render | Implementação |
| 18/12/2026 | Pendência da F1: N5 completo em 1080 (Cycles, 64 amostras, OIDN) de 2 s do take R1 de `fixtures/e2e/sala-servidor.json`: 60 quadros em 473 s, cerca de 7,5 s por quadro, acima dos 6,1 s da F0 na sala de teste. Saída h264 1080×1920 BT.709 com regra de flash ok. O N7 espera a aprovação da peça | Medição |
| 18/12/2026 | Pendência da F3: `camera.rig_not_available` fica no validador, com teste de unidade de um rig registrado sem construtor. O construtor recusa com o mesmo código, e os próximos rigs da seção 8 entram no registro antes do construtor; sem a regra, a recusa só viria depois da fila | Implementação |
| 18/12/2026 | Pendências da F5: o build pede a sala antes da primeira etapa de render, também sem `base`, sempre fora de vaga e assento. O vídeo da sala vai até o último quadro que a principal ou qualquer gancho mostra, e um gancho que mostra a sala num take coberto com outros segundos do bruto é recusado. O `pilot --prepare-only` deixa de gravar a cópia do `scene.json` do piloto, que não era usada | Implementação |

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
- Filas e vagas de hoje (seção 7.11): `skills/clipforge-vertical-ad/scripts/whisper_lock.py`
  (regras da fila e compatibilidade de nomes), `render_lock.py`, os testes
  `test_render_queue.py` e `test_queue_log.py`,
  `backend/src/ClipForge.Api/Services/JobResourcePolicy.cs` e `JobQueue.cs`,
  `skills/clipforge-animation-benchmarks/scripts/voice/measure_lock.py` e
  `animation/scripts/lib/heavy-lock.ts` (trava de medição).
- Medição de GPU já usada nos benchmarks:
  `skills/clipforge-animation-benchmarks/scripts/render/gpu-sampler.ps1` e
  `animation/render/tools/dxgi-adapters.ps1`.

### Fontes externas

- Guia de origem: «Blender to AI Visuals: The Process», @Swahshots, Google
  Docs `1EF47NP86PWBVNpEe1O7y430n4PXNXQtLdCfDqRwk8ls`, lido em 16/12/2026.
- Blender e versões LTS: blender.org/download/lts.
- Assets CC0: polyhaven.com/license e ambientcg.com.
- HIP no Windows, lista de GPUs (RX 9060 XT, gfx1200):
  rocm.docs.amd.com/projects/install-on-windows/en/latest/reference/system-requirements.html.
- Blender, lidos em 16/12/2026:
  - notas de versão 4.4 (Cycles, RDNA4): developer.blender.org/docs/release_notes/4.4/cycles/;
  - notas 5.2 LTS: developer.blender.org/docs/release_notes/5.2/cycles/ e .../5.2/eevee/;
  - manual, GPU no Cycles: docs.blender.org/manual/en/latest/render/cycles/gpu_rendering.html;
  - manual, limitações do EEVEE: docs.blender.org/manual/en/latest/render/eevee/limitations/limitations.html;
  - manual, visibilidade e shadow catcher: docs.blender.org/manual/en/latest/render/cycles/object_settings/object_data.html;
  - manual, materiais do EEVEE (sombra transparente): docs.blender.org/manual/en/latest/render/eevee/material_settings.html.
- Windows, para a medição do agendador (documentação da Microsoft em
  learn.microsoft.com, não relida nesta sessão; conferir na F1.5):
  `GetSystemTimes`, `GlobalMemoryStatusEx`, `PdhAddEnglishCounterW`,
  `IDXGIAdapter3::QueryVideoMemoryInfo` e `SetPriorityClass`.
- Motores avaliados e descartados: LuxCoreRender (ativo, compatível com a 5.2
  LTS, mas é add-on de terceiro), Radeon ProRender (parou no Blender 4.0),
  appleseed, Mitsuba 3 e Unreal.
- Alternativa por IA avaliada e descartada em 16/12/2026: Wan VACE
  (github.com/ali-vilab/VACE) e o fluxo «Blender to ComfyUI AI Renderer 2.0»
  (civitai.com/models/2507175).

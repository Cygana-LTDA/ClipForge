# Personagens: `character.person` e o template `cast.counter`

Protótipo de estilo da F6 (15/12/2026): personagens animados em **2.5D** para
histórias que pedem gente (o primeiro caso é a Lotus 01, «Empurra-empurra»,
cenas 01–05). Tudo é código do repositório, SVG/HTML desenhado quadro a quadro,
sem pacote novo, sem WebGL e sem arte de terceiros.

## O que é o "2.5D" daqui

| Recurso | Como é feito | Onde |
|---|---|---|
| Rig com articulações | Esqueleto 2D (quadril, tronco, pescoço, cabeça, ombro/cotovelo/mão, quadril/joelho/pé). As transformações são aplicadas **nos pontos** (curvas de Bézier), nunca como `transform` de SVG — o SVG transformado já quebrou o golden de render duplo. | `elements/character/rig/geom.ts`, `pose.ts` |
| Volume e luz | Cada parte é uma forma **iluminada**: recortada pelo próprio contorno, pinta a cor de recorte (luz vermelha da marca, à direita), a sombra deslocada e a cor base deslocada para cima/esquerda (luz principal). Cabeça e tronco ganham um brilho suave. Sombra de contato com gradiente radial. Sem traços (nada abaixo de 3 px). | `rig/body.ts` |
| Vida | Respiração, peso trocando de pé, cabeça mexendo e piscada (fase por `random(seed)`) em todo personagem, sempre. | `rig/actions.ts` (`idlePose`, `blinkOpen`) |
| Ações | `idle`, `talk`, `point` (antecipação → estocada com mola → cutucões), `shrug`, `facepalm`, `phone`, `arms-crossed`, `tap-foot`, `check-watch`, `sigh`, `look-phone`, `walk`, `recoil` (squash ao ser acusado), `thumbs-up`, `hands-hips`. Troca com mistura de 6 quadros, cada ação no seu próprio relógio. Pegar o rosto/orelha/quadril usa IK de dois ossos (`reach`). | `rig/actions.ts` |
| Boca | Bate nas **palavras da transcrição** (autoridade temporal): uma abertura a cada ~3 letras dentro da palavra, fechada entre palavras. | `lipFlap`, `speechSpans` |
| Virar | A troca de lado passa por largura 0 em 5 quadros (o "giro de papel"). | `facingAt` (template) |
| Cenário 3D | Loja em centímetros (chão, parede, balcão, caixa, impressora, roteador na prateleira, relógio de parede) projetada por câmera **pinhole com inclinação**; caixas com faces visíveis e luz por face. Personagens são "outdoors" em pé no ponto projetado dos pés, na escala da projeção. Pintura de trás para a frente. | `templates/cast/counter/logic.ts` |
| Câmera | Planos nomeados (`wide`, `counter`, `party1..3`, `queue`); o movimento interpola posição, inclinação, focal e deslocamento de lente → paralaxe real. Deriva lenta de "operador" em função do quadro **absoluto** (continua através do corte). | `SHOTS`, `cameraAt` |
| Profundidade de campo | Desfoque (`feGaussianBlur`) da parede proporcional à distância do foco; pessoas muito à frente do foco vão para uma camada desfocada pintada por último. Vinheta radial. | `Counter.tsx` |

Determinismo: tudo é função pura de (props, quadro); os dois sentidos de seek
dão o mesmo hash (suítes `character-person` e `cast-counter`). Cada SVG de
quadro inteiro termina com o retângulo-guarda chaveado pelo quadro absoluto.

## `character.person` v1 (elemento, `alpha: true`)

Uma pessoa sobre qualquer cena de camadas.

| Prop | Tipo | Uso |
|---|---|---|
| `look` | enum | `owner`, `isp`, `dev`, `tech`, `customerA`…`customerE` (roupa nas cores da marca; pele e cabelo são dados da tabela de presets, não cores da marca). |
| `x`, `y`, `height` | px | Pés (x, linha do chão) e altura total. |
| `facing` | `right`/`left` | Para onde olha. |
| `enter`, `enterFrames` | enum, quadros | `walk-left`/`walk-right`: entra andando. |
| `actions[]` | `{ from, action, expression?, turn? }` | `from` em quadros **da camada**; dura até a próxima. Expressões: `neutral`, `annoyed`, `worried`, `smug`, `surprised`, `tired`, `happy`. |
| `speech` | `{ fromWord, toWord }` | Índices da transcrição em que a boca mexe. |
| `rim` | cor | Token da luz de recorte (padrão `accent`, clareado 25% para `fg`). |

## `cast.counter` v1 (template)

«Balcão parado com personagens»: o dono atrás do caixa travado, a fila
crescendo e os fornecedores na frente jogando a culpa. Mesmo elenco em todas as
cenas; cada cena escolhe câmera e falas. Continuidade entre cortes é do autor:
`camera.from` = `camera.to` da cena anterior, idem `queue` e `clock`.

| Prop | Uso |
|---|---|
| `overline` | Sobretítulo (esquerda, y 262), visível no quadro 0. |
| `owner` `{ look, label?, actions[] {action, expression?, atWord?} }` | O rosto segue quem fala. |
| `device.status` | Rótulo do caixa (pílula cinza sobre o PDV; a tela mostra um aviso desenhado, sem texto miúdo). |
| `parties[]` (2–3) `{ label, look }` | Da esquerda para a direita; rótulo em pílula sobre a cabeça. |
| `enterAtWord` | Os fornecedores surgem com pulo (mola + squash) nesta palavra. |
| `blame[]` `{ from, to, say?, gesture, atWord?, untilWord? }` | Quem fala, o balão, o gesto (`point`, `shrug`, `thumbs-up`, `talk`) e o alvo; o alvo apontado recua; a boca bate de `atWord` a `untilWord`. Sem palavra: 15% da cena. |
| `chaos` `{ atWord? }` | Todos apontam para o próximo, em ciclo (o meme do "aponta-aponta"). |
| `queue` `{ from, to }` | Quem chega entra andando pela direita, um de cada vez. |
| `clock` `{ from, to }` | Mostrador HH:MM (canto superior direito, em pílula) e ponteiros do relógio de parede. |
| `camera` `{ from, to }` | Planos acima. |
| `tag`, `caption` (`pill`), `background` | Como nos outros templates. |

Textos com `textMark`: rótulos e balão só aparecem onde cabem na área segura
conservadora e não colidem com outro rótulo (o de quem fala tem prioridade);
tamanho fixo de tela (32 px rótulo, 42 px balão).

## Limites conhecidos do protótipo

- Vista 3/4 fixa (sem costas nem perfil puro); a mão é uma luva simples.
- O boné do `isp` ainda lê como capacete; o `thumbs-up` lê como "dedo para cima".
- Personagens são planos (outdoors): a câmera não deve girar em volta deles.
- Só as cenas 01–05 da Lotus 01 têm planos; as fases da virada, do conserto, do
  time e do fecho (cenas 06–11) ainda não existem neste template.

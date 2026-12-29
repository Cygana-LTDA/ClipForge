# `edit.json`: a legenda

Parte do contrato `clipforge.vertical-ad-edit`: `captions.style`, com o padrão de todos os trechos, e `takes[].caption`, de um trecho só. `maxWords`, `fitSafe` e os outros campos de `captions` estão na [tabela de campos](edit-json.md#campos).

Conteúdo:

- [Posição e estilo da legenda](#posição-e-estilo-da-legenda): opções para mostrar ao usuário, campos e limites;
- [Legenda × rosto conferida](#legenda--rosto-conferida): `faceChecked`;
- [Trecho sem legenda](#trecho-sem-legenda): `hide`;
- [Legenda em outro idioma](#legenda-em-outro-idioma): o anúncio não tem.

## Posição e estilo da legenda

![Oito legendas do mesmo quadro](legendas.png)

A imagem é um boneco desenhado com o kit da Pixel: use-a só para falar de forma (caixa, tamanho, posição), nunca de cor ou fonte, e avise o usuário. A prévia que vale para escolher é a feita com o kit do cliente. As opções estão em `verticalad/caption-looks.json`. Para mostrar as mesmas opções **no quadro, na fonte e nas cores do vídeo**, com os campos prontos para colar:

```powershell
& .venv\Scripts\python.exe verticalad/scripts/revisao/caption_options.py <edit.json> --work artifacts/vertical-ad/<slug> [--take R1] [--at 4.2]
```

Precisa das etapas `words` e `overlay`; com a `base`, o fundo é a gravação. Grava `review/legendas.png` e `review/legendas.json`. A lista é ponto de partida: mude qualquer campo, ou passe a sua com `--looks`. O jeito de entrar é movimento: mostre num trecho de 3 a 5 s com `build.py --range`.

**Antes de o bruto chegar**, faça a mesma folha com o kit do cliente e uma gravação de exemplo: rode o [`sample_ad.py`](build-e-previas.md#exemplo-que-roda-sem-gravação), troque `brand` no `edit.json` da pasta criada, rode `build.py` com `--stages words,overlay` e depois o comando acima. O fundo sai cinza e as palavras são de exemplo; repita no quadro real quando a gravação chegar, porque o fundo muda a leitura. Sem kit, [monte um](../brands/README.md#novo-cliente) antes.

| O pedido pede | Campos que mais mudam |
|---|---|
| Energia, corte rápido | `maxWords: 1`, `size` 100 a 120, `weight` 900, `case: "upper"` |
| Ler sobre fundo cheio ou claro | `outline` grosso, ou `box` escura |
| Calma, explicação | `maxWords: 5`, `size` 40 a 50, `enter: "group"` |
| Limpo, claro | `color` escura com `box` clara, `enter: "fade"` |
| Editorial | `align: "left"`, `weight` 400, `keyword` com `look: "text"` |
| Marca forte | `keyword` com `look: "pill"`, `color` do kit, `radius` 0 |
| Sem legenda num trecho | `"caption": {"hide": true}` |

A cor vem do pedido, do estilo do canal ou do kit. Escreva `captions.style` em todo vídeo novo, mesmo quando a escolha for a do template: sem ele, todo vídeo sai com a legenda 1 da imagem.

`captions.style` (padrão de todos os trechos) e `takes[].caption` (por trecho) valem na v1 e na v2. Sem eles, o overlay sai byte a byte como antes: `#cap` em y 1180 do `verticalad/template/overlay.html`, ou onde o `scene.css` do vídeo puser.

| Campo | Valor |
|---|---|
| `y` | Pixel de saída do **centro vertical** da linha de legenda (`#capLine` é centrado no topo de `#cap`). Padrão do template: 1180. De 60 a 1860. |
| `size` | Tamanho da fonte em px (template: 64). De 1 a 1920. |
| `outline` | `"none"` ou `{"width": px, "color": "#RRGGBB[AA]"}`: contorno por `-webkit-text-stroke`, atrás do preenchimento. `width` maior que 0 e até 1080; cor padrão preto a 85%. As pílulas de palavra-chave ficam sem contorno. |
| `shadow` | Preset `"default"` (a sombra do template), `"soft"`, `"strong"` (a sombra aprovada na Cygana v002 para texto branco sobre site) ou `"none"`; ou `{"x", "y": -1080 a 1080 px, "blur": 0 a 1080 px, "color": "#RRGGBB[AA]"}`. |
| `box` | `"none"` ou `{"color": "#RRGGBB", "opacity": maior que 0 até 1, "padding": 0 a 1080 px, "radius": 0 a 1080 px}`, todos opcionais (padrão preto, 0,55, 8 px, 12 px): caixa escura translúcida atrás de **cada palavra**, para legenda sobre parede clara ou site quando o contorno não bastou (é a sugestão final do `capcontrast.py`). As pílulas de palavra-chave mantêm o próprio fundo. `"none"` em `takes[].caption` desliga a caixa do `captions.style` no trecho. Sem o campo, o render sai byte a byte igual. |
| `color` | `"#RRGGBB"`: cor das palavras (template: branco). O aviso de contraste mede com ela. |
| `weight` | Peso da fonte, de 100 a 900 (template: 800). A fonte do kit precisa ter o peso. |
| `case` | `"upper"` (tudo em maiúscula), `"lower"` (tudo em minúscula) ou `"none"` (como escrito, o do template). |
| `align`, `x` | `"center"` (template), `"left"` ou `"right"`; `x` é a coluna do centro ou da borda, de 0 a 1080. Sem `x`: 540, 120 e 780, os limites da área comum aos quatro destinos. |
| `enter` | `"pop"` (template: cada palavra salta quando é falada), `"fade"` (aparece suave), `"cut"` (entra seca) ou `"group"` (o grupo inteiro com a primeira palavra). |
| `keyword` | Palavra com `*`. `{"look": "pill", "color", "ink", "radius"}`: cor do fundo, do texto e canto (0 a 1080 px) da pílula; o que faltar segue o kit, e com `color` sem `ink` o texto é branco. `{"look": "text", "color"}`: sem pílula, só muda a cor da palavra. |

**Limites.** Os da tabela são do quadro de 1080 × 1920: letra mais alta que ele, ou contorno, sombra e caixa mais largos, não têm o que mostrar; o peso vai até onde a fonte declara. Leitura é só aviso do build, com os trechos: letra abaixo de 24 px ou acima de 120, contorno acima de 12, sombra a mais de 40 da letra e `padding` acima de 40.

Campo desconhecido, `null` ou valor fora da faixa é erro no carregamento e no app. O estágio `overlay` grava o estilo de cada grupo de legenda em `overlay/captions.js` (`s`); `timing.js` e o `captions.js` da etapa `words` não mudam, então `--stages overlay` basta para aplicar. O `engine.js` aplica os campos inline com prioridade `important`, então eles vencem uma regra `!important` do `scene.css`. O `fitSafe` e a medida da prévia (`verticalad/renderer/capfit.js`, `rects.json`) já usam a posição e o tamanho pedidos.

```json
"captions": {"maxWords": 3, "style": {"y": 900, "size": 46, "outline": {"width": 1.5}, "shadow": "strong"}},
"takes": [{"id": "caveira", "start": 12.4, "end": 14.4, "text": "...", "caption": {"y": 1205}}]
```

A prévia confere em seguida se a legenda cai sobre o rosto ou o pescoço (veja a prévia em [build-e-previas.md](build-e-previas.md)).

### Legenda × rosto conferida

O `capface.py` estima rosto e pescoço pela cor da pele e pode errar: na Shiva Switch parte 2 (09/12), tomou as mãos pelo rosto e acusou «sobre o rosto» em todo o R1, com a legenda no peito. Depois de olhar os quadros do trecho e confirmar que a legenda está livre, registre quem conferiu e quando:

```json
{"id": "R1", "...": "...", "caption": {"y": 1180, "faceChecked": {"by": "Leon", "at": "2026-12-09", "note": "mãos no peito"}}}
```

| Campo | Valor |
|---|---|
| `by` | Obrigatório. Quem olhou os quadros (1 a 80 caracteres). |
| `at` | Obrigatório. Data da conferência, `AAAA-MM-DD`. |
| `note` | Opcional. O que foi visto (até 300 caracteres). |

- Só em `takes[].caption`, v1 e v2. Em `captions.style` é erro: calaria trechos que ninguém olhou. `true` sozinho também é erro, porque a revisão precisa dizer quem conferiu.
- Não é estilo: o overlay sai igual, sem render novo. Um `caption` só com `faceChecked` não muda a posição da legenda.
- É o que libera o trecho no `review.py --strict-caption-face`, que sai com erro quando a legenda cobre cabeça ou pescoço num trecho sem `faceChecked`.
- A prévia e o `review.py` continuam medindo o trecho, mas o aviso sai da lista de avisos. O `captionFace` do `preview.json` e do `review.json` guarda `faceChecked` no trecho e a linha em `confirmed`. O resumo do `review.py --summary` mostra `conferido: legenda × rosto: R1 conferido por Leon em 2026-12-09 (...)` e, se a estimativa ainda acusa algo, o que ela acusa. Assim, uma legenda movida depois da conferência continua visível.
- Ao mudar o enquadramento ou a posição da legenda do trecho, confira de novo e atualize `at`.

### Trecho sem legenda

Quando a fala já está escrita na tela (a mensagem lida de um balão do painel, um texto de site lido em voz alta), a legenda repete o texto e disputa o olhar. Na IRISAC de 09/12, ela foi escondida à mão no `timeline.js`. Agora é campo do trecho:

```json
{"id": "R1", "...": "...", "text": "Oi, quanto fica|um combo de 22?", "caption": {"hide": true}}
```

- Só em `takes[].caption`, v1 e v2, e só em trecho com fala. `true` ou `false` (`false` é o mesmo que não ter o campo). Com `true`, qualquer outro campo de `caption` (`y`, `faceChecked`...) é erro: não há legenda para posicionar nem conferir. Em `captions.style` também é erro.
- O estágio `overlay` tira os grupos do trecho de `overlay/captions.js`; o `captions.js` da etapa `words` e o `timing.js` não mudam, então `--stages overlay` basta. As palavras continuam valendo para âncoras (`R1:combo`).
- O trecho não conta para áreas seguras nem para legenda × rosto: não há legenda a medir.
- O `text` continua sendo a fala aprovada: o `review.py` ainda compara a voz com ele, e a similaridade abaixo de 0,8 continua sendo problema. As divergências de palavra (`caption` e `elision`) não vão para a fila de escuta, porque não há legenda a corrigir; o trecho sai com `captionHidden: true` em `review.json`. O paper edit anota `legenda escondida (caption.hide)`.

### Legenda em outro idioma

O anúncio não tem. O `text` do trecho é a grafia da fala, casada palavra por palavra com o que o Whisper ouviu. Uma tradução ali não é recusada, mas as palavras que não foram ouvidas ficam com o tempo repartido por igual, a etapa `words` avisa que texto e voz não batem, e a revisão compara os dois e aponta problema. `language` só diz em que idioma a pessoa fala.

Para a legenda traduzida, monte o vídeo na Edição ou como clipe montado: [como traduzir](../../clipforge-editorial-editing/references/legenda-e-titulo.md#legenda-em-outro-idioma). Lá não há a interface animada nem os efeitos do anúncio: diga isso ao usuário antes de trocar.

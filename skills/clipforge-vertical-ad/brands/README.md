# Kits de marca

Esta pasta é `skills/clipforge-vertical-ad/brands/`, relativa à Skill. Não confunda com `canais/`, na raiz do repositório: lá ficam as fichas de estilo; aqui, só cor, fonte e logotipo, que o `brand` do `edit.json` chama pelo nome da pasta.

Cada pasta `brands/<marca>/` contém:
- **`brand.json`:** cores, fonte, logos e origem;
- **`logo-vertical.svg` e `logo-symbol.svg`:** versões brancas, para fundo escuro;
- **outros logotipos (opcional):** cada arquivo declarado em `logos` (por exemplo `"red": "logo-vertical-red.svg"`) vai para `overlay/logos/<chave>.svg`, e o edit escolhe o do template com `"logo": "<chave>"`. `logos.onDark` (opcional) diz qual deles o template usa por padrão nas áreas escuras (lampejo da marca e tela final); com ele, o build afasta o brilho vermelho do logotipo. A Shiva Labs usa `"onDark": "red"` desde 09/12. Sem `onDark`, o template usa `vertical`, como antes;
- **`fonts/`:** o arquivo da fonte com a licença dele.

O `build.py` gera o `brand.css` a partir desse kit. Cada cor `X` vira `--X` e `--XRgb`, e o template usa `accent`, `accentDeep`, `accentHi`, `accentLight`, `problem` e `bg`, mais a opcional `problemInk` (texto sobre `problem`; sem ela, branco).

**A marca também está escrita em outros três lugares:** `animation/src/brand/` (motor), `motion_base.py` (carrossel) e `pixelstudio/estudio.py` (pixel art). Mudou uma cor ou a fonte aqui, mude neles, ou declare a diferença com o motivo em `library/brand_copies.py`; os testes comparam os quatro.

**Cor do problema (`problem`):** é a segunda cor de destaque do template (pílula da legenda até `captions.problemUntil`, checks, alertas). Use só cor do manual da marca, diferente do `accent`. Confira o contraste do texto: se branco ficar abaixo de 4,5:1, defina `problemInk` com uma cor escura da marca.

**Nos kits da Lotus e dos braços:** desde 21/12/2026 todos os kits usam o Rosa Destaque com `problemInk` preto (`#EB7B88` nos braços, `#F07A8D` no IRISAC). Azul na Pixel e verde na Cygana e no IRISAC saíram porque não são cores de marca nos manuais; o Verde Online `#4FD18B` do IRISAC é só funcional (status, botão do WhatsApp, confirmação) e entra no vídeo apenas desenhado na cena. Neles, **nunca use laranja ou âmbar com texto escuro:** em 02/12/2026 o usuário reprovou essa pílula porque lembra outra marca, indesejada.

## Novo cliente

1. **Fonte de verdade:** o manual da marca, em PDF, que o usuário guarda fora do repositório; se não achar, peça a ele. Cliente ou canal **sem manual**: não invente nem pegue o kit de outra marca. Junte o que ele já usa (logotipo, perfil, embalagem, site), proponha de 2 a 3 combinações de cores e uma fonte de licença livre, mostre num quadro do `preview.py` e, com a escolha dele, preencha o `brand.json`: `source` diz «sem manual, escolhido com o usuário em <data>» e as chaves são as que o template usa (`accent`, `accentDeep`, `accentHi`, `accentLight`, `problem`, `problemInk`, `bg`). Sem logotipo em vetor, faça o nome em texto num SVG simples e avise que é provisório. O repositório é público: o kit de um cliente só entra num commit se o usuário pedir. Cor que não esteja no manual não entra no kit. Não use a paleta de outra marca nem a de um briefing que contradiga o manual. As marcas da Lotus usam os manuais versão 2027 (`Manual da Marca - <Marca>.pdf`).
2. **Logo:** extraia os vetores da página do logotipo. Para o IRISAC, usamos PyMuPDF num ambiente à parte: `page.get_drawings()` dá os caminhos brancos, e a estrela em degradê foi redesenhada em SVG. Compare o resultado com o manual renderizado antes de usar. O brilho vermelho do template tira o contraste de um logotipo todo vermelho, então o `vertical` do kit é a versão branca, a colorida ou a clara. Desde 07/12, a regra é o todo vermelho em fundo escuro, com o brilho longe dele: guarde a versão toda vermelha como outra chave de `logos` e declare `"onDark"` com ela (o build troca o brilho de trás do logotipo por um halo escuro). Só a Shiva Labs declara `onDark` hoje; AtomX e Cygana usam a colorida e a Pixel a monocromática clara. Toda vermelha, colorida e monocromática clara são opções válidas em fundo escuro (os manuais dos braços preferem a toda vermelha; o quadro «Marcas do ecossistema» do manual da Lotus mostra a clara; confirmado pelo usuário em 21/12/2026). Os quatro kits usam a paleta comum do ecossistema: vermelho `#BE1622`, Vermelho Faceta `#AC151F` (`accentDeep`), Rosa Destaque `#EB7B88`, fundo `#0A0A0A` e fonte Exo 2.
3. **Fonte:** fontes embutidas em PDF costumam ser subconjuntos sem acentos. Use a fonte oficial, com licença que permita guardar o arquivo (por exemplo, OFL), e guarde o texto da licença junto.
4. **Confirmação:** mostre as cores e o logo ao usuário antes do primeiro render.

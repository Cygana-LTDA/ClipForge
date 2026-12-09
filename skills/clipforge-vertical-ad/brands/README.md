# Kits de marca

Cada pasta `brands/<marca>/` contém:
- **`brand.json`:** cores, fonte, logos e origem;
- **`logo-vertical.svg` e `logo-symbol.svg`:** versões brancas, para fundo escuro;
- **outros logotipos (opcional):** cada arquivo declarado em `logos` (por exemplo `"red": "logo-vertical-red.svg"`) vai para `overlay/logos/<chave>.svg`, e o edit escolhe o do template com `"logo": "<chave>"`. `logos.onDark` (opcional) diz qual deles o template usa por padrão nas áreas escuras (lampejo da marca e tela final); com ele, o build afasta o brilho vermelho do logotipo. A Shiva Labs usa `"onDark": "red"` desde 09/12. Sem `onDark`, o template usa `vertical`, como antes;
- **`fonts/`:** o arquivo da fonte com a licença dele.

O `build.py` gera o `brand.css` a partir desse kit. Cada cor `X` vira `--X` e `--XRgb`, e o template usa `accent`, `accentDeep`, `accentHi`, `accentLight`, `problem` e `bg`, mais a opcional `problemInk` (texto sobre `problem`; sem ela, branco).

**Cor do problema (`problem`):** é a cor da fase do problema (pílula da legenda, checks, alertas) e precisa combinar com a marca. Prefira uma cor do manual diferente do `accent`, como o destaque de palavras-chave (Shiva Labs e AtomX: Rosa Destaque #EB7B88), ou uma cor ligada ao assunto, como o verde do WhatsApp quando o problema é uma conversa. **Nunca use laranja ou âmbar com texto escuro:** em 02/12/2026 o usuário reprovou essa pílula porque lembra outra marca, indesejada. Confira o contraste do texto: se branco ficar abaixo de 4,5:1, defina `problemInk` com o preto da marca.

## Novo cliente

1. **Fonte de verdade:** use o manual da marca, que fica em `C:\Users\user\Downloads\Manual\` (AtomX, Cygana, IRISAC, Pixel, Shiva Labs). Não use a paleta da Lotus nem a de um briefing que contradiga o manual.
2. **Logo:** extraia os vetores da página do logotipo. Para o IRISAC, usamos PyMuPDF num ambiente à parte: `page.get_drawings()` dá os caminhos brancos, e a estrela em degradê foi redesenhada em SVG. Compare o resultado com o manual renderizado antes de usar. O brilho vermelho do template tira o contraste de um logotipo todo vermelho, então o `vertical` do kit é a versão branca, a colorida ou a clara. Desde 07/12, a regra é o todo vermelho em fundo escuro, com o brilho longe dele: guarde a versão toda vermelha como outra chave de `logos` e declare `"onDark"` com ela (o build troca o brilho de trás do logotipo por um halo escuro). Os kits de AtomX, Cygana, Pixel e Shiva Labs (lote de 30/11/2026) seguiram esse caminho e usam o vermelho `#BE1622`, o fundo `#0A0A0A` e a fonte Exo 2 dos manuais.
3. **Fonte:** fontes embutidas em PDF costumam ser subconjuntos sem acentos. Use a fonte oficial, com licença que permita guardar o arquivo (por exemplo, OFL), e guarde o texto da licença junto.
4. **Confirmação:** mostre as cores e o logo ao usuário antes do primeiro render.

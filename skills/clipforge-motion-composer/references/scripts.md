# Scripts dos carrosséis em motion

Conteúdo:

- [Outro canal](#outro-canal)
- [Fluxo](#fluxo)
- [Cards ilustrados, manual e trilha do banco (padrão de 14/12/2026)](#cards-ilustrados-manual-e-trilha-do-banco-padrão-de-14122026)
- [Pasta de entrega](#pasta-de-entrega)
- [Tempos e trilha](#tempos-e-trilha)
- [API do módulo](#api-do-módulo)
- [Componentes de marca](#componentes-de-marca)

Os carrosséis em motion (9:16 com trilha e feed 4:5 mudo) são montados por um script Python curto que importa o módulo comum `scripts/motion_base.py`. O script do carrossel guarda só os textos e as decisões da peça: `CARDS`, `FMT` e `build()`. O resto fica no módulo: chamadas à API, camadas, componentes de marca, tempos, quadros de conferência, render, pasta de entrega e conferência final.

Rode tudo com o Python do `.venv` do ClipForge, que tem o numpy, com `ffmpeg` e `ffprobe` no PATH. A API do motion fica em `CLIPFORGE_MOTION_API`, por padrão `http://127.0.0.1:5187/api`. Para subir só o backend, use `dotnet run --artifacts-path %TEMP%\ClipForge-run-artifacts --no-launch-profile` em `backend\src\ClipForge.Api`. A porta vem de `Urls` no `appsettings.json`. Para usar outra porta, defina `Urls=http://127.0.0.1:<porta>` no ambiente.

## Outro canal

O perfil da Lotus está escrito em `TEMA_ECOSSISTEMA` e `TEMA_IRISAC`. Um `Tema(...)` não herda nada dele: a fonte e as nove cores são obrigatórias, e a falta de uma dá erro com o nome dela. Grade, brilho e rótulo começam desligados.

```python
CANAL = mb.Canal("Vôlei na areia", tema=mb.Tema(
    fonte="Arial", fundo="#F4E9D8", texto="#1B2A41", destaque="#F2A541", acao="#1B6CA8", brilho="#F4E9D8",
    tinta="#1B2A41", cinza="#5B6472", branco="#1B2A41", grafite="#1B2A41", rotulo="Regra:", entrada="aparece"))
mb.definir_tema(mb.tema_do_braco(CANAL))
mb.executar(braco=CANAL, titulo="Cinco regras", ...)
```

Em fundo claro, use tons escuros também em `cinza` (rótulo e rodapé) e em `branco` (a cor que, a 3 % e 10 %, forma o cartão); senão os dois somem. `tinta` é o texto sobre a pílula comum. Confira num quadro.

| O que | No perfil da Lotus | Em outro canal |
| --- | --- | --- |
| Pasta de entrega | Os cinco braços em `Clips\Prontos` | `Canal(pasta, prefixo)` cria a dele em `Clips\Prontos`; `executar(destino=…)` usa uma pasta qualquer |
| Cores e fonte | Tema do ecossistema | `Tema(...)`, sem valor de fábrica. A fonte precisa ser uma das três do motor |
| Rótulo do cartão | «Tradução:» | `Tema(rotulo="…")`; sem ele, não há rótulo. Passe o mesmo texto em `ignorar` |
| Entrada dos secundários | `"sobe"` | `"aparece"`, `"parada"` ou uma função `(x, y) -> quadros-chave`. O quadro é o `start` do componente |
| Transição entre cards | A de cada `Card` | `cut`, `slide` ou `fade`, com `quadros_transicao` em `cena()` |
| Fundo | Preto, grade e brilho | Cor lisa; `Tema(grade=72, alfa_brilho=80)` liga a grade e o brilho; `executar(fundos={"4x5": png})` usa a arte do canal, no tamanho do formato |
| Trilha | Volume 1, sem fades | `documento(..., audio={"volume": 0.6, "fadeOutFrames": 20})` |
| Clima da trilha gerada | Três climas de fábrica do `python -m audio clima` | [Um clima próprio](#tempos-e-trilha), ou uma faixa autorizada do usuário |
| Cartão translúcido e sobretítulo | O desenho do manual | Escreva as camadas com `shape`, `text`, `pill` e `image` |

- **Tempo mínimo do card.** Existe para dar tempo de ler, em qualquer canal, e um card mais curto para o comando. `--aceitar-curto` libera, com o motivo na entrega.
- **Ilustração.** Qualquer PNG ou SVG do canal entra em `midias` e vira camada com `image()` ou `ilustracao_camada()`; desenho por código, foto ou arte do usuário servem. Para usar as primitivas de `ilustracao.py`, chame antes `definir_paleta(fundo=, grafite=, contorno=, apoio=, texto=, acao=, destaque=, branco=)` e gere com `gerar(..., fonte=("Família", arquivo))`: sem a paleta do canal, `gerar` para com erro. Os tons escuros dos equipamentos desenhados são fixos.
- **Exemplos.** `modelo_checklist.py` e `exemplo_carrossel.py` mostram o formato do script, não um estilo a repetir.

## Fluxo

1. **Script do carrossel.** Copie `scripts/exemplo_carrossel.py` (o «Dicionário do técnico» da Shiva Labs reduzido a 5 cards) e troque `BRACO`, `TITULO`, `CARDS`, as mídias do kit, o tema e os textos de `build()`. Para conferir a tabela de tempos sem abrir a API, rode `python <carrossel>.py tempos`.
2. **Pasta de entrega.** `executar()` chama `pasta_entrega(BRACO, TITULO)` e cria `<Clips>\Prontos\<pasta do braço>\<Prefixo> - <Título> (carrossel motion)`. O script do carrossel é copiado para `scripts\`.
3. **Fundo.** Sem `scripts\fundo-<fmt>.png`, o `create` gera o fundo da marca com `fundo_marca.py` na cor `cor_brilho`. Para gerar à mão: `python fundo_marca.py --saida fundo-9x16.png --largura 1080 --altura 1920 --cor "#BE1622"`. O `--cor` é obrigatório, a não ser com `--alfa 0`; `--base` e `--grade 0` trocam a cor lisa e tiram a grade. No IRISAC, `--cor "#DA4A61" --curvas` troca a grade pelas curvas do manual (`TEMA_IRISAC` já pede). Um `fundo-<fmt>.png` que já existe nunca é refeito.
4. **Trilha.** A tabela de tempos termina com o comando da trilha, com a duração, a virada (primeiro corte seco depois da capa) e os cortes secos. O `--cuts` escolhe o BPM em que todos os cortes caem na batida, e o `--hit-at` põe um acento no corte do fecho:

   ```
   python -m audio clima --mood punchy --duration 27 --drop-at 19.5 --cuts 19.5,24 --hit-at 24 --register
   ```

   Aponte `TRILHA` (ou a variável `CARROSSEL_TRILHA` do exemplo) para o WAV gerado. A faixa entra no catálogo como não aprovada, e o usuário precisa ouvi-la antes da entrega.
5. **Projetos e quadros.** `python <carrossel>.py` (ou `create`) cria um projeto por formato, sobe o fundo, as mídias e a trilha, salva a revisão e tira os quadros de conferência (`trabalho\conferencia\<fmt>\`, prancha `trabalho\prancha-<fmt>-rev1.png` e relatório de área segura). Depois de cada ajuste, rode `revise <tag>`. Para só refazer os quadros, rode `frames <tag>`.
   **Cor do MP4.** O `create` faz o projeto com `color: "bt709"`, e o MP4 sai com a cor pedida. O `revise` segue o projeto: um carrossel antigo, sem o campo, continua sem ele. Para ligá-lo num antigo, a pedido do usuário, ponha `doc["color"] = "bt709"` no `build()`.
6. **Render.** `python <carrossel>.py render` baixa o MP4 9:16 para o topo da pasta e a capa (quadro 0) para `capa.jpg`, além dos cards do 4:5 para `feed-4x5\`. O MP4 da versão anterior vai para `trabalho\anteriores\`.
7. **Conferência.** `python scripts/verificar.py "<pasta de entrega>"` confere a área segura quadro a quadro contra o PNG do fundo (fora os quadros de transição do vídeo único), a tinta no quadro 0, a duração de cada card, o LUFS integrado (alvo −14 ± 1) e o pico real (no máximo −1 dBTP). O resultado fica em `trabalho\conferencia\verificacao-v<N>.txt`, e o comando sai com 1 se algo falhar.

Um card mais curto que a fórmula faz o `create` e o `revise` pararem. Use `--aceitar-curto` só para um desvio combinado.

## Cards ilustrados, manual e trilha do banco (padrão de 14/12/2026)

Estes números são do estilo aprovado da Lotus. Para outro canal, são só um exemplo do que o script faz.

Ponto de partida: `modelo_checklist.py` mais `modelo_ilustracoes.py`. Ordem de trabalho:

1. **Manual.** Leia o manual do braço (`Manual da Marca - <Braço>.pdf`, guardado pelo usuário fora do repositório) e anote a versão preferencial do logotipo para fundo escuro. Na AtomX, é a «toda vermelha», e `logo_toda_vermelha()` gera o SVG a partir do kit.
2. **Ilustrações.** Faça uma função por card que devolve `(svg, 660, altura)`:
   - 240 px de altura na capa e no fecho, 380 px nos itens e na virada;
   - use as primitivas de `ilustracao.py` e só a paleta do manual; outra cor só quando a cor é o assunto;
   - texto curto, em anotação rosa e sem emoji;
   - números ilustrativos, nunca dados de cliente.

   `python modelo_ilustracoes.py` gera os PNGs em `scripts\ilustracoes\` e a prancha em `trabalho\prancha-ilustracoes.png`. **Mande a prancha ao usuário e espere a aprovação.**
3. **Trilha.** Rode `python trilha_banco.py previas --virada <s> --duracao <s> --saida Clips\_trilhas "<Gênero\Artista - Título>" ...` com 3 a 5 faixas com energia, descartando as marcadas «ABRE FRACA». Mande as prévias e espere a escolha. Depois:
   - `python trilha_banco.py cortar "<faixa>" ... --saida Clips\_trilhas\banco-<faixa>-<braço>-<tema>.wav`, com `--drop-perto <s>` quando a faixa tem vários drops;
   - ponha na virada os quadros que o comando imprime (`quadros_virada`), para o fecho cair na batida.
4. **Projetos e quadros.** `create`, com as ilustrações em `midias()` como `ilus-<nome>`. Mande a prancha de quadros ao usuário antes do `render`.
5. **Render e conferência.** O `verificar.py` pega o que a prancha não mostra, como uma ilustração que sai da área durante a subida.

| Peça | 9:16 | 4:5 |
| --- | --- | --- |
| Número e sobretítulo (`cabecalho_item`) | y 288 | y 88 |
| Título e palavra-chave | a partir de y 400 | a partir de y 250 |
| Ilustração dos itens (`ILUS_*`) | x 120, y 852, 640 px | x 80, y 690, 760 px |
| Ilustração da capa (240 de altura) | y 1.000, parada | y 870, parada |
| Conversa do fecho e assinatura | y 740 e y 1.020 | y 570 e y 870 |

## Pasta de entrega

| Braço (aceita) | Pasta em `Clips\Prontos` | Prefixo |
| --- | --- | --- |
| IRISAC, irisac | `Irisac` | `IRISAC` |
| Shiva, Shiva Labs | `Shiva` | `Shiva Labs` |
| AtomX | `AtomX` | `AtomX` |
| Pixel | `Pixel` | `Pixel` |
| Cygana | `Cygana` | `Cygana` |

- A raiz `Clips` vem de `CLIPFORGE_CLIPS` ou, sem ela, de `<raiz do repositório>\Clips`, e precisa existir.
- Outro canal passa um `Canal` ([como](#outro-canal)).
- Braço desconhecido, título vazio ou com caractere inválido para pasta (`\ / : * ? " < > |`) dão erro.
- O caminho nunca cai em `Clips\Testes`. Se a raiz estiver dentro de uma pasta `Testes`, a função recusa.

| Onde | O quê |
| --- | --- |
| topo | `<Prefixo> - <Título> - 9x16 (vN).mp4` (só a última versão) e `capa.jpg` |
| `feed-4x5\` | `card-NN-vN.mp4` e `card-NN-vN-ultimo-quadro.png` |
| `trabalho\` | `document-<fmt>.json`, `plan-<fmt>-vN.json`, `assets.json` (projetos e assets), `formatos.json` (tamanho, zonas e áudio, lido pelo `verificar.py`), `prancha-*.png`, `capa-vN.*`, `carrossel-4x5-vN.mp4` e `anteriores\` |
| `trabalho\conferencia\` | PNGs de quadro, relatórios de área segura e `verificacao-vN.txt` |
| `scripts\` | script do carrossel e `fundo-<fmt>.png` |

`Pastas(raiz)` dá esses caminhos (`mp4(v)`, `capa`, `feed()`, `card(fmt, i, v)`, `trabalho`, `conferencia`, `documento(fmt)`, `plano(fmt, v)`, `prancha(fmt, tag)`, `estado`, `formatos`, `scripts`, `fundo(fmt)`).

## Tempos e trilha

- **Fórmula** Tempo por card = 1,0 s + máx(1,5 s; caracteres ÷ 15), arredondado para cima em 0,5 s, com mínimo de 3,0 s (`tempo_formula`). A capa, o fecho e o piso da virada entram em `minimos` (`{índice: segundos}`). A virada fica com o maior valor entre 4,0 s e a fórmula.
- **Contagem (regra de 10/12/2026)** Conte os caracteres sem aspas (`«» “” "" ‘’`), sem sobretítulo e sem rótulo (`contar_caracteres(texto, ignorar=(sobretítulo, "Tradução:"))`). Quebras de linha e espaços repetidos contam como um espaço. Com as aspas, um verbete perto de um degrau de 0,5 s ganharia meio segundo sem motivo.
- **`quadros_para(texto, mínimo)`** Dá os quadros de um card pela fórmula. `tabela_tempos` e `leitura` mostram a tabela, e um card curto aparece como `CURTO`.
- **`cortes(CARDS)`** Dá os cortes secos depois da capa, a virada, o fecho e o total. `bpm_para_cortes(CARDS, lo, hi)` lista os BPMs em que a virada e o fim caem numa linha de compasso e todos os cortes secos caem na batida, com a mesma conta do `--cuts` da trilha. O deslize do miolo não precisa cair na batida.
- **Clima próprio** `python -m audio clima --mood-file meu-clima.json --duration 27 --drop-at 19.5 --cuts 19.5,24 --register` gera uma faixa com o clima do canal: andamento, tom, acordes, instrumentos e força da virada. Rode na raiz do repositório. `python -m audio clima --modelo calm-tech` imprime um clima de fábrica para copiar e mudar. O clima fica escrito na nota de licença. O arranjo é o comum, ou o de um clima de fábrica com `family`; sempre tem introdução, virada e final: quem não quer virada usa uma faixa autorizada. A faixa continua sem aprovação até o usuário ouvir.

## API do módulo

| Grupo | Nomes |
| --- | --- |
| API local | `req`, `upload`, `esperar_job`, `revisao_atual`, `quadro_png`, `baixar_cards`, `salvar_revisao`, `render`, `frames`, `ErroApi`, `api_base` |
| Movimento | `SLIDE`, `SEC_AT`, `STAGGER`, `RISE_F`, `RISE_DY`, `PULSE_F`; `key`, `static`, `rise`, `aparece`, `entrada`, `ENTRADAS`, `pulse`, `punch` |
| Camadas | `layer`, `text`, `pill`, `pill_h`, `shape`, `image`, `background`, `altura_texto` |
| Marca | `Canal`, `Tema`, `TEMA_ECOSSISTEMA`, `TEMA_IRISAC`, `definir_tema`, `tema_do_braco`, `cor`, `misturar`; `overline`, `translation_card`, `cabecalho_item`, `assinatura` |
| Ilustração | `ILUS_W`, `ILUS_9X16`, `ILUS_4X5`, `ilustracao_camada` (desenho em `ilustracao.py`) |
| Documento | `Card`, `cena`, `documento`, `documento_semente`, `quadros_de_transicao` |
| Tempos | `contar_caracteres`, `tempo_formula`, `tempo_card`, `quadros_para`, `tabela_tempos`, `leitura`, `cortes`, `bpm_para_cortes`, `resumo_bpm` |
| Conferência | `ZONAS_9X16`, `ZONAS_4X5`, `png_tamanho`, `salvar_png`, `png_rgb`, `tinta`, `caixa`, `mascara_fora`, `fora_da_area`, `outside_safe`, `quadros_do_video`, `varrer_video`, `loudness`, `avaliar_som`, `guias` |
| Pasta | `pasta_entrega`, `nome_pasta`, `braco_info`, `raiz_clips`, `Pastas` |
| Fluxo | `executar(braco=, titulo=, cards=, fmt=, build=, midias=, trilha=, minimos=, ignorar=, cor_brilho=, destino=, fundos=)` |

`build(nome_fmt, a)` devolve o documento. `a` traz `project`, `fundo`, um assetId por item de `midias` (`{"logo": caminho, ...}`), `trilha` (só nos formatos com `audio`), além de `W` e `H`. Cada formato de `FMT` precisa de `W`, `H`, `safe` (zonas `(x0, y0, x1, y1)`) e `audio`. As outras chaves (`X`, `TW`, `HEAD`, `TITLE`, `CARD_Y`, `CW`...) são posições do layout que `overline` e `translation_card` usam.

## Componentes de marca

- **`overline(f, d, valor)`** Desenha o sobretítulo do manual: traço curto de 40 × 4 px mais o texto em caixa alta de 32 px, na cor de destaque, parado desde o quadro 0. No IRISAC, `estrela=<asset>` põe a estrela do logotipo (40 × 40 px, PNG de `ilustracao.estrela_irisac(pasta)`) no lugar do traço.
- **`translation_card(f, d, linhas, keyword=None, start=SEC_AT)`** Desenha o card translúcido atrás da tradução: fundo branco a 3 %, borda a 10 % e cantos de 24 px, com o rótulo «Tradução:» e o texto. O rótulo e a entrada vêm do tema. O card entra no quadro 10, e o texto, com o stagger. Com `start=0`, fica parado desde o quadro 0, como na virada, e `keyword` vira uma pílula com punch.
- **Formas sólidas** Por padrão, o card usa duas formas sólidas, com cores misturadas sobre o fundo (`#232323` e `#111111` em `#0A0A0A`), que o motor atual desenha. `translucido=True` usa uma forma só, com `#RRGGBBAA` e `strokeColor`/`strokeWidth`, para quando o motor aceitar alfa e contorno.
- **Campos novos do motor** `strokeColor` e `strokeWidth` em `shape` e `pill`, `letterSpacing` em `text`, `pill` e `overline`, e cor com alfa (`cor("#FFFFFF", 0.03)`) só entram no documento quando o chamador os passa.
- **Âncoras** A pílula usa âncora 0 / 0,5, para que o punch e o pulso cresçam para a direita sem sair da área segura.

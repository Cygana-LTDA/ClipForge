# Changelog

## 1.11.2 (2027-01-01)

- **O manual das rotas saiu (2027-01-01).** `references/motion-api.md` ganhou a ordem do trabalho em seis passos e continua com o formato do documento. Para que serve cada rota se procura em [`rotas-da-api.md`](../rotas-da-api.md).

## 1.11.1 (2026-12-29)

- O texto da rota que baixa o MP4 diz o que ela devolve.

## 1.11.0 (2026-12-29)

- O que o programa exige, o que o sistema sabe fazer e o que se escolhe ficam em seções separadas, e a Skill manda procurar antes na biblioteca. O mínimo de 3 s por card é um freio do script, que `--aceitar-curto` solta, e não uma regra. A duração da entrada do texto deixou de ter número. O cabeçalho ganhou `requests`, `creates` e `why-own-skill`, de onde sai o índice do `AGENTS.md`.
- **A trilha vem de `audio/` (28/12/2026).** Medir a faixa, cortar com o drop na virada e gerar por código saíram do anúncio vertical, sem mudar nenhum som. `trilha_banco.py` continua igual.
  `trilha_clima.py` saiu: use `python -m audio clima --mood-file meu-clima.json ...`, e `--modelo <clima>` para copiar um de fábrica.

## 1.10.0 (2026-12-23)

- **Outro canal não herda a aparência da Lotus (23/12/2026).** A paleta fica escrita por inteiro só em `TEMA_ECOSSISTEMA`. `Tema(...)` sem a fonte ou uma cor dá erro com o nome do campo; grade, brilho e rótulo começam desligados; `executar` usa o tema do `Canal` quando o script não chamou `definir_tema`. `fundo_marca.py` exige `--cor` (ou `--alfa 0`) e ganha `--grade`. `ilustracao.py` ganha `definir_paleta` e `gerar(fonte=)`, e `gerar` exige o kit ou a fonte. As peças da Lotus saem iguais. Um script que contava com a herança parte do perfil: `definir_tema(mb.TEMA_ECOSSISTEMA, destaque="#...")`.
- **Campo opcional `color` na raiz do documento (23/12/2026).** `"bt709"` faz o MP4 e os cards guardarem a cor pedida, qualquer que seja: antes, `#BE1622`, por exemplo, aparecia como `#CB261E`. O `create` já faz o projeto novo com o campo, e `salvar_revisao` segue o projeto: revisar um carrossel antigo não o acrescenta. Sem o campo, o comando e o arquivo são os de antes.

## 1.9.1 (2026-12-23)

- `scripts/trilha_clima.py` vira um atalho para `musicgen.py --mood-file`: mesma faixa, amostra por amostra, e o arquivo de clima aceita `family`. O reajuste (`--from-track`) de uma faixa de clima próprio, que o gerador passou a recusar por aqui, volta a funcionar.

## 1.9.0 (2026-12-23)

- O que os scripts impunham vira opção, e o padrão continua o mesmo para os carrosséis que já existem: `Canal` (pasta, prefixo e tema de qualquer canal), `executar(destino=, fundos=)`, `Tema.rotulo`, `Tema.entrada`, `Tema.grade`, `Tema.alfa_brilho` e `documento(audio=)`.
- `scripts/trilha_clima.py`: trilha gerada com um clima próprio, além dos três do `musicgen.py`, que não muda.
- `SKILL.md`: limites do programa (30 s, 12 cards, fontes, corte da imagem, cards mudos), tempo de leitura e área segura para todo canal.

## 1.8.0 (2026-12-23)

- O estilo sai da regra: número de cards, abertura, entradas, tipografia, ilustração e trilha são opções, construídas antes pelo passo comum de `canais/README.md`. `references/padrao-lotus.md` fica no mesmo endereço como perfil opcional da Lotus, e `references/scripts.md` diz o que os scripts ainda trazem dele. Scripts e contrato não mudam.

## 1.7.1 (2026-12-22)

- O `music.py` e o `musicgen.py` que o carrossel usa estão em `verticalad/scripts/trilha/`. Nenhum resultado muda.

## 1.7.0 (2026-12-22)

- `overline(..., estrela=asset)` marca o sobretítulo com a estrela do logotipo do IRISAC no lugar do traço, e `ilustracao.estrela_irisac(pasta)` gera o PNG dela a partir do logotipo do kit. É opção, e não regra do tema: sem ela, o documento sai igual ao de antes, também com `TEMA_IRISAC`, então o script de um carrossel aprovado não muda de resultado.

## 1.6.0 (2026-12-21)

- Fundo do IRISAC com curvas finas que se cruzam no lugar da grade, em branco a 7 % (`fundo_marca.py --curvas`, ligado por `TEMA_IRISAC`). O fundo dos outros braços sai igual, byte a byte, e o PNG de um carrossel que já existe nunca é refeito.
- `references/padrao-lotus.md` ganha a exceção do IRISAC: estrela no lugar do traço, título em Bold 700, rosas próprios, curvas e logotipo branco.
- Os manuais passam a ser citados pelo nome do arquivo, sem caminho da máquina.

## 1.5.1 (2026-12-21)

- `TEMA_IRISAC` usa os cinzas do manual do IRISAC (texto `#D6D6DA`, rodapé `#A3A3A8`, grafite `#131314`) no lugar dos da Lotus. Pedido do usuário: corrigir tudo que desvia do manual da marca. Teste em `tests/test_motion_base.py::test_tema_irisac`.

## 1.5.0 (2026-12-21)

- O padrão dos carrosséis da Lotus (ilustração em todo card, prévia antes do render, manual do braço, trilha com energia) sai do `SKILL.md` e vira `references/padrao-lotus.md`, lido quando o carrossel é da Lotus. O `SKILL.md` fica só com a ferramenta `/motion`, os scripts e um parágrafo que aponta o padrão (regra 9 do `skills/README.md`: nada de caso datado no índice). Pedido do usuário de 21/12/2026: uma responsabilidade por Skill.
- O padrão ganha duas regras que estavam só fora do repositório: faixas animadas não repetem o card e a entrega vai para `Clips\Prontos`, nunca `Clips\Testes`.

## 1.4.1 (2026-12-18)

- Só Markdown: sumário («Conteúdo:») no topo de `references/motion-api.md` e `references/scripts.md`, que passam de 100 linhas.

## 1.4.0 (2026-12-14)

Padrão do carrossel da AtomX «Ninguém acha o cabo?», aprovado pelo Leon em 14/12/2026. Ele pediu que os próximos já saiam assim.

- **Cards ilustrados.**
  - `ilustracao.py`: página HTML com o SVG no card translúcido do manual e a fonte do kit, PNG 2x pelo Chrome headless (`html_para_png`, `gerar`), prancha para aprovação (`prancha`).
  - Primitivas de desenho: trilhos, patch panel, cabo, etiqueta com «?», anotação em pílula rosa, checklist, cronômetro, conversa de encaminhamento, espaguete de cabos e lupa.
- **Componentes no `motion_base.py`.**
  - `ilustracao_camada`: a ilustração sobe no quadro 14, ou fica parada desde o quadro 0 na capa e na virada.
  - `cabecalho_item`: número como pílula secundária na linha do sobretítulo espaçado.
  - `assinatura`: logotipo, slogan e site num card translúcido.
  - `ILUS_9X16` e `ILUS_4X5`: no 9:16, 640 px de largura em y 852, para caber na área segura também durante a subida. A v3 do carrossel, com 660 px, saiu 24 px da área.
- **Trilha do banco.** `trilha_banco.py`:
  - `previas`: corta várias faixas com o drop no corte da virada, em −14 LUFS, e avisa a prévia que abre fraca;
  - `cortar`: corta a faixa escolhida, com fade, limitador e silêncio extra de 0,8 s, porque a API recusa trilha com a duração exata do vídeo;
  - `quadros_virada`: dá a duração da virada para o fecho cair na batida.
- **Modelos.** `modelo_checklist.py` e `modelo_ilustracoes.py` (AtomX, manual aplicado). O `exemplo_carrossel.py` continua como modelo tipográfico.
- **Testes.** `tests/test_cards_ilustrados.py`.

## 1.3.0 (2026-12-10)

Melhorias pedidas nas `NOTAS.md` dos dois primeiros carrosséis em motion, o IRISAC «Onde o pedido se perde» e o Shiva Labs «Dicionário do técnico». Feitas e testadas no LOTUS-BOOK03 nas branches `feat/motion-motor` e `feat/motion-scripts`, juntadas em `feat/melhorias-carrossel`. Documentos sem os campos novos validam e renderizam igual, pixel a pixel, ao pintor de `b0ac54a`.

- **Motor.**
  - Cores com alfa (`#RRGGBBAA`) no `fill` das camadas e no `color` da pílula. O `background` continua `#RRGGBB`.
  - Contorno interno (`strokeColor` e `strokeWidth`, de 0 a 40 px) em `shape` e `pill`, seguindo o `radius`.
  - `letterSpacing` (de −20 a 100 px) em `text` e `pill`, descontado na medida da pílula e nos alinhamentos.
  - Conferência de glifos antes do export e do PNG de quadro (HTTP 400, sem job): um caractere que a fonte do kit não tem bloqueia o render. Também bloqueia o `º` e o `ª` da Urbanist, que a fonte desenha como `o` e `a` comuns («5º LUGAR» saiu «5o LUGAR» no carrossel do IRISAC).
  - O editor preserva o alfa ao trocar a cor; contorno e espaçamento só entram pela API.
- **Scripts** (`scripts/`, referência em `references/scripts.md`).
  - `motion_base.py`: as funções que cada carrossel copiava (API, camadas, presets de movimento, tabela de tempos pela fórmula, `bpm_para_cortes`, conferência de área segura e de som), os temas de marca e os componentes `overline()` e `translation_card()`. A contagem de caracteres é sem aspas, sem sobretítulo e sem rótulo.
  - `pasta_entrega(braco, titulo)`: o carrossel vai para `Clips\Prontos\<Braço>\<Braço> - <Título> (carrossel motion)\`, nunca para `Clips\Testes\`. No topo da pasta, só o MP4 9:16 e a `capa.jpg`.
  - `verificar.py <pasta>` genérico, `fundo_marca.py` (largura, altura e cor) e `exemplo_carrossel.py` como ponto de partida.
- **Trilha.** `musicgen.py --cuts` e `--hit-at` (Skill vertical-ad 1.6.0).

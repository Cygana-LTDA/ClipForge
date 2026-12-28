# rosto.py: closes dos personagens

Desenho próprio na mesma grade de 180×320 (rosto com 60 a 75 px), sem aumentar a cabeça pequena.

## Uso

```python
import rosto as R
b = R.busto('lotus', vista='frente', boca=0, olhar=(0,0), piscar=0, expressao='confiante', cabeca=(0,0), t=t)
# b['img'] 0..1 (h,w,3) · b['m'] máscara · b['ancora'] = (x,y) da base do pescoço dentro da img
b = R.falar('lotus', 'Então agora é uma conversa só.', t, 2.4, expressao='confiante')   # boca, piscada e cabeça sozinhas
b = R.busto('zelador', expressao='preocupado', piscar=R.pisca(t,'zelador'), t=t, **R.gesto('negar', t-1.2))
```

- Cole com a âncora, sem supor o tamanho: a tela é 180×272 com âncora (90,140); com `perto` maior que 1 ela muda.
- Para um close, a âncora fica bem perto de y=205 a 225 na tela do vídeo. O corpo só existe até 132 px abaixo dela: se a âncora ficar acima de y=188, aparece o corte de baixo.
- **Na horizontal** (480×270), `Close` escolhe sozinho lugar e tamanho, e estes são os números para quem quer mudar:

| closes no plano | `x` | `y` | `escala` | rosto |
|---|---|---|---|---|
| 1 | 240 | 184 | 1,5 | 104 a 125 px de largura, 111 a 146 de altura |
| 2 | 120 e 360 | 184 | 1,5 | o mesmo |
| 3 | 80, 240 e 400 | 184 | 1,5 | o mesmo |
| 4 | 60, 180, 300 e 420 | 135 | 1,0 | 74 a 97 px de largura |

  O queixo fica perto da linha 172, acima da legenda (189). Com `escala=1.5` o corpo vai até uns 196 px abaixo da âncora: o corte de baixo só aparece com `y` menor que 73.
- **As matrizes vêm da memória e são só para leitura.** Faça `.copy()` antes de pintar por cima.
- O perfil (`vista='lado'`) olha para a ESQUERDA, como em `gente.py`; `espelho=True` vira para a direita. A luz continua vindo da esquerda da tela.
- Com `perto=2.3`: âncora em x=94, y=225 (com `espelho=True`, x=86).
- Só há duas vistas: `frente` e `lado`. O gato só tem frente.

## Parâmetros

| nome | valores |
|---|---|
| `quem` | `lotus pixel atomx shiva irisac lotus_b` · `padeira fornecedor fornecedor_verde fornecedor_bege zelador dona_gato estoquista_a estoquista_b mae crianca florista encanador namorada` · `gato` |
| `expressao` | `neutro feliz preocupado surpreso bravo cansado confiante desconfiado` · `rindo segurando_riso emocionado faroeste culpado` (o gato entende as oito primeiras; nas outras fica neutro) |
| `boca` | 0 fechada, 1 entreaberta, 2 aberta, 3 O, 4 F/V. Queixo e barba acompanham |
| `falando` | `True` faz a boca 0 fechar os lábios. Sem isso, o «feliz» parado mostra o sorriso com dentes. Use durante toda a fala (`falar` já usa) |
| `olhar` | (x,y) de -1 a 1. x positivo = direita do rosto sem espelho; com `espelho=True` ele também inverte |
| `piscar` | 0 aberto, 1 meio, 2 fechado |
| `cabeca` | (dx,dy) em pixels; até uns 5 fica natural |
| `cabelo` | (dx,dy) do cabelo, para ele chegar um desenho depois (`gesto` já devolve) |
| `giro` | inclinação da cabeça em graus; até 6 fica natural |
| `sobrancelha` | (esquerda,direita) em pixels; negativo sobe. `(0,-3)` é a sobrancelha da namorada |
| `t` | respiração dos ombros |
| `perto` | 1 = close; 2 a 2,4 = close dos olhos, REDESENHADO nesse tamanho (só de frente) |
| `mao` | a mão na frente do rosto; ver «Mãos» |
| `bigode` | `'caido'`: pontas para baixo da boca, que acompanham a expressão; sem isso, o bigode aprovado |
| `luz_de` | `'esq'` (padrão, do alto à esquerda), `'dir'` ou `'baixo'`: os planos do rosto, o nariz e o pescoço são redesenhados para essa luz, e com `'dir'` a roupa também. Vale para quem tem esqueleto de gente; com `'baixo'`, a mão na frente do rosto continua com a luz de sempre |
| `extras` | ver abaixo |

`extras` aceita texto, lista ou dicionário: `'fone'` (pixel), `{'lupa':'baixa'}` ou `'alta'` (shiva), `'farinha'` (lotus), `'farelo'` (shiva), `{'suor':0..1}` e `{'lagrima':0..1}` (posição da gota), `{'vento':0..1}` (cabelo), `{'flor':n}` (flor da florista caída n px; `False` tira), `{'capuz':'baixo'}` (criança), `'paleto'` (florista), `'gravata'` (encanador).

## Dentro do estúdio (`estudio.Close`)

```python
Close('zelador', expressao='preocupado', **R.gesto_close('negar', ini=.3))
Close('estoquista_b', x=94, y=225, expressao='faroeste', perto=2.3, extras={'suor':[(0,0.),(1.5,1.)]})
Close('florista', escuros=[(0,0.),(.6,1.)])      # óculos escuros que descem; antes, from acervo.objetos import vestir
Close('florista', expressao=[(0,'feliz'),(.5,'surpreso')], extras={'paleto':1,'flor':[(0,0),(1.,14)]})
Close('gato', y=205, expressao='surpreso')
Close('zelador', luz_de='baixo')                       # lanterna no queixo
Close('florista', nome='ana', falando=True)           # a fala de «ana» mexe esta boca
```

`gesto_close` devolve `cabeca`, `cabelo` e `giro` como funções do tempo do plano. Prefira trocar `perto` entre planos a usar `escala` no close.

## Mãos

`mao='queixo'` põe a mão pronta; `mao=dict(...)` ajusta; uma lista põe duas (uma de cada lado). O braço inteiro gesticula, com a pele e a manga da pessoa, e toma o lugar do que estava parado daquele lado.

| pose | como fica |
|---|---|
| `queixo` · `silencio` · `boca` · `testa` | pensando, com o indicador no queixo (de perfil, o queixo no punho) · dedo nos lábios · tapa a boca · mão na testa (cobre um olho em parte) |
| `peito` | mão no peito; não acompanha a cabeça, como `segura` |
| `telefone` · `mostra` · `segura` | celular na orelha · cartão ao lado do rosto · caneca na altura do peito |
| `aceno` · `aponta` · `punho` | tchau · indicador erguido · punho fechado. Os dois primeiros abrem para fora do busto: dê folga desse lado (`x=70`), como na `testa` (`x=66`) e no `telefone`, que abrem o cotovelo |

O braço tem ombro, cotovelo e punho de comprimento fixo por pessoa (`rosto_braco.py`). A pose só diz onde o punho fica, para onde a mão aponta e quanto ela está à frente; o cotovelo mais natural sai da conta, para cada altura e largura de pessoa, e a pose pode dizer onde o quer (`cotovelo=(x, y)` a partir do ombro). `sobe` gira o ombro e o cotovelo do braço solto até a pose: nada desliza, e com menos de meio segundo o movimento fica brusco.
Pose nova: faça-a com o próprio corpo antes, olhe-a ampliada em gente larga, magra e na criança, de frente e de lado, e no meio da subida. `tests/test_bracos.py` mede comprimento, cotovelo e punho; se ficou natural, só o olho diz.

- No dict: `pose` (obrigatória), `gesto` (`aberta plana punho aponta cala pensa segura ouvido pinca`, para trocar os dedos), `lado='esq'` (lado da tela; de perfil é o braço de lá, que passa por trás do corpo), `x` e `y` (pixels: o punho anda e o braço acompanha até onde alcança), `ang` (graus), `k` (tamanho), `objeto` e `sobe` (0 = braço solto, 1 = na pose).
- Tudo anda no tempo: `mao=dict(pose='testa', sobe=[(0,0),(.4,1)])`; `mao=[(0,None),(1.2,'boca')]`.
- Objetos: `celular`, `celular_aceso`, `caneca`, `cartao`, `papel`, `flores`, `chave`; `objeto='nenhum'` tira o da pose. O seu: `@rosto_mao.objeto('nome')` sobre uma função `f(M)`.
- `rosto_mao.mao_solta('florista', gesto='aponta', ang=-30, objeto=None)` devolve a mão com o antebraço, para `Sobre`: dedo que entra de fora, mão que entrega.
- O gato não tem mão. A legenda `'auto'` e o `confere` veem essas mãos.

`Close(deitado='dir')` (ou `'esq'`) vira o busto um quarto de volta, com a cabeça para esse lado e o corpo saindo pelo outro; `x` e `y` continuam na base do pescoço. Quem gesticula é o braço de cima; `lado=` escolhe outro.

## Fala e movimento (`rosto_fala.py`, tudo acessível por `rosto`)

- `boca_da_fala(texto, t, dur)` → 0..4. Fecha em m, b, p; morde em f, v; arredonda em o, u; pausa na pontuação; termina fechada.
- Quando a voz existir: `boca_da_fala(texto, t, dur, palavras=[('Então',0.0,0.31),...])`, com os tempos da transcrição da narração. O texto deixa de mandar no tempo.
- Escreva números por extenso: algarismo vira pausa.
- `gesto(nome, t)` → `cabeca`, `cabelo`, `giro`: `acenar negar inclinar susto murchar levantar_queixo olhar_volta espiar riso falar tremer`. `t` começa no gesto. `inclinar`, `murchar`, `levantar_queixo` e `espiar` ficam na pose final.
- `pisca(t, semente)` → 0, 1, 2 em intervalos naturais e repetíveis.
- Não some `gesto('falar')` com outro gesto: escolha um por instante.

## Planos dos roteiros

| plano | chamada |
|---|---|
| duelo, close dos olhos | `busto('estoquista_a', expressao='faroeste', perto=2.3)`; no outro, `extras={'suor':u}` com u de 0 a 1 |
| sobrancelha da namorada | `expressao='desconfiado', sobrancelha=(0,-3)` |
| encanador chorando | `expressao='emocionado', extras={'gravata':1,'lagrima':u}` |
| sorriso da florista cai com a flor | `feliz` → `surpreso` com `extras={'flor':n}` crescendo |
| culpa da criança | `expressao='culpado'` ou `preocupado` com `olhar=(-1,1)` |
| lupa do examinador | `extras={'lupa':'baixa'}` → `'alta'` |

## Velocidade e arquivos

Média de 0,023 s por desenho novo (pior 0,09 s); repetido, 0,0001 s. A memória guarda 1024 bustos.
`rosto.py` (rosto e interface), `rosto_traco.py` (traço), `rosto_luz.py` (de onde vem a luz), `gente_cores.py` (a tabela de cores, a mesma do corpo), `rosto_gente.py` (braços do busto), `rosto_lado.py` (perfil), `rosto_mao.py` (gestos, poses e o braço vestido), `rosto_braco.py` (as juntas do braço, só geometria), `rosto_elenco.py` (peças de roupa e cabelo que servem a vários), `rosto_gato.py`, `rosto_fala.py`. Cada pessoa está em `acervo/personagens/`. `tests/test_desenho.py` guarda o hash de cada um.

## Evite

- `perto` entre 1,05 e 1,8: meio-termo sem ganho; use 1 ou 2 a 2,4.
- Aproximar aumentando a imagem pronta: o pixel cresce e o estilo quebra. Aproxime pela posição, com corte seco, ou trocando `perto` entre planos.
- Girar mais de 6° ou deslocar mais de 6 px: aparece a emenda do pescoço.
- `feliz` com `boca=0` sem `falando=True` no meio de uma fala: o sorriso pisca entre as sílabas.

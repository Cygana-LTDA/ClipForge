# D. Análise e sincronização sonora (seção 19): como construir

Pesquisa de 28/12/2026, só leitura. Nada foi instalado, baixado para uso nem testado na máquina. «Medir» marca o que só um teste aqui responde.

## 1. Resposta em 10 linhas

1. **Primeiro, um arquivo de análise por som**, preso ao SHA-256 dele, com batidas, inícios, seções, eventos e curvas. Calcula-se uma vez; Edição, animação, pixel art e Blender só leem. É a base de 18 dos 25 itens.
2. **Música feita por nós não se detecta:** a partitura já sabe cada batida. O gerador grava o mesmo arquivo, com a origem «declarada».
3. **Música pronta: Beat This!** (código e pesos MIT), rodando em ONNX no Python que já temos. O modelo pequeno (8 MB) perde só 0,3 ponto na batida e 1,1 no primeiro tempo para o grande. A pessoa precisa poder corrigir.
4. **Início, ataque e pico: numpy**, sem biblioteca nova. O caminho já existe em `music.py`; falta passo mais fino e localizar o ataque na onda.
5. **Risada, aplauso, grito, porta e música: um modelo só, `frame_mn10`** (15,5 MB, resposta a cada 40 ms). O autor confirmou por escrito, em 24/09/2026, o uso em produto. Serve para sugerir, nunca para cortar sozinho.
6. **Isso liga um campo que já existe e está vazio:** a nota do candidato aceita energia e pico do áudio, e hoje a API sempre grava «indisponível».
7. **Cortar no ritmo sem mexer na fala:** primeiro desloca-se a música; depois a imagem por cima da voz; por último a pausa. Nunca dentro de palavra.
8. **Encurtar música pronta:** caminho mais barato entre batidas parecidas, terminando com ajuste fino de velocidade. É o item mais arriscado ao ouvido; laço (repetição) vem antes, porque é um caso simples dele.
9. **Medidores: o FFmpeg mede, a tela desenha.** O medidor ao vivo do navegador não mede LUFS nem pico real e junta os canais, então não mostra fase.
10. **Não vale a pena:** madmom, Essentia e BeatNet (licença ou instalação), All-In-One (exige compilar no Windows), AcoustID (internet), e rede neural para medir deriva geral (perto do acaso até 200 ms).

## 2. Blocos de construção

### Bloco 0. O arquivo de análise (base de tudo)

**O que é.** Um documento por arquivo de som, imutável, que os outros módulos leem. Nenhum deles analisa áudio.

**Formas de fazer**

| Forma | A favor | Contra |
|---|---|---|
| **Formato próprio, JSON + curvas à parte (recomendado)** | cobre tudo; segue o padrão de contratos daqui; posição em amostra | é mais um contrato para manter |
| JAMS (ISC, v0.3.5 de 18/06/2025) | tem batida, posição no compasso, início, andamento, seção e etiqueta do AudioSet; cada observação tem tempo, duração, valor e confiança | tempo em segundos; não tem tipo próprio para curva contínua; a biblioteca puxa pandas |
| Marcadores dentro do WAV (`cue`, `smpl`) | viaja com o som e outros programas leem | só ponto e nome; não guarda confiança, curva nem origem. Bom como **exportação** |
| O `-quebras.json` do pixel art | já existe e já é lido por `pista.py` | só trecho e período do pulso; não lista batidas |

**Proposta: `clipforge.audio-analysis` v1**

```json
{
  "schema": "clipforge.audio-analysis", "version": 1,
  "audio": { "sha256": "…", "sampleRate": 48000, "samples": 8640000, "channels": 2 },
  "layers": {
    "grid":     { "origin": "declared|measured|manual", "tool": {"name":"beat-this-small","version":"1.1.0","weightsSha256":"…"},
                  "tempo":    [{ "sample": 0, "bpm": 122.0, "beatsPerBar": 4 }],
                  "beats":    [{ "sample": 11803, "inBar": 1, "bar": 1, "confidence": 0.98 }] },
    "onsets":   { "items": [{ "sample": 11790, "strength": 0.81, "band": "low" }] },
    "sections": { "items": [{ "start": 0, "end": 944262, "label": "A", "energy": 0.32 }] },
    "loops":    { "items": [{ "start": 188852, "end": 944262, "score": 0.97 }] },
    "events":   { "items": [{ "start": 5520000, "end": 5601600, "label": "laughter", "score": 0.74 }] },
    "levels":   { "integratedLufs": -14.1, "truePeakDbtp": -1.0, "lra": 5.2 },
    "curves":   { "file": "curvas.u16", "hopSamples": 480,
                  "items": [{ "id": "low", "hz": [20, 150], "scaleDb": [-60, 0], "offset": 0, "count": 18000 }] }
  }
}
```

Regras que fazem funcionar:
- **Posição em amostra inteira, a 48 kHz.** A Edição já usa 1.600 amostras por quadro. Segundos arredondados acumulam erro: o `pulso_s` de hoje tem 4 casas, até 0,05 ms por batida, ou 20 ms em 400 batidas.
- **Medição e correção separadas.** O arquivo não muda. O que a pessoa corrige («o 1 é aqui», «é o dobro») vai num ajuste ao lado.
- **Cada camada diz de onde veio** (ferramenta, versão, SHA dos pesos, parâmetros). Rede neural pode variar um fio entre computadores; por isso calcula-se uma vez e guarda-se.
- **Curva crua a 100 pontos por segundo.** O valor por quadro (24, 30 ou 60) é derivado na hora pelo maior ponto dentro do quadro, igual em todo lugar. Conta: 5 faixas × 10 min = 600 KB.
- **Ataque e soltura calculados antes**, sobre a curva inteira. Assim qualquer quadro pode ser desenhado sozinho e fora de ordem, o que a animação em trechos e o Blender exigem.

**Já existe:** `sonify.ts` faz o contrário (dado vira som) e já usa um valor de 0 a 1 por quadro com o mesmo resultado no C# e no TypeScript: é o molde do teste de igualdade. `scene3d` põe a câmera antes de cada quadro, sem quadros-chave: ler uma curva por quadro encaixa direto.

**Riscos.** Virar depósito de tudo. Só entra camada que alguém lê. **Prova:** o mesmo som gera o mesmo arquivo; um teste lê uma curva em Python, C# e TypeScript e compara os valores.

---

### Bloco 1. Grade da música: batida, compasso, andamento
Itens: D001, D002, D003, D004.

**Formas de fazer**

| Ferramenta | Código | Pesos | Situação em 12/2026 | Aqui (Win, Python 3.12, sem CUDA) |
|---|---|---|---|---|
| **Partitura (declarada)** | nosso | não há | `musicgen.py`, `compor.py` | sim; exata |
| **Beat This!** | MIT | MIT (aviso posto em 28/05/2026) | v1.1.0 de 14/04/2026 | sim; ONNX dispensa PyTorch |
| `music.py` (nosso) | nosso | não há | em uso | sim; já dá andamento e fase, mas supõe andamento fixo |
| librosa | ISC | não há | 1.1.0 pede Python 3.13; 0.11 e 1.0 aceitam 3.12 | sim; puxa numba, scipy e scikit-learn |
| madmom | BSD | **CC BY-NC-SA: proíbe uso comercial** | PyPI parado em 2018; só pelo repositório | não recomendo |
| BeatNet | CC BY 4.0 | mesmo repositório | PyPI de 2023 prende numba 0.54.1 e pede madmom | não |
| Essentia | AGPL (ou licença paga) | CC BY-NC-SA (ou paga) | ativa; sem pacote para Windows no PyPI | não |
| aubio | GPL-3 | não há | última versão de 2019 | não vale |
| All-In-One | MIT | MIT na ficha dos pesos | código parado em 2023 | exige compilar NATTEN e usa madmom e demucs |

**Precisão publicada** (GTZAN, acerto com folga de ±70 ms, F-measure):

| Sistema | Batida | Primeiro tempo |
|---|---|---|
| Beat This! grande (cerca de 20 M de parâmetros, 78 MB) | 89,1 | 78,3 |
| **Beat This! pequeno (cerca de 2 M, 8,1 MB)** | 88,8 | 77,2 |
| madmom (medido por outro artigo, de 2026) | 87,0 | – |

Como ler:
- **±70 ms são dois quadros a 30 fps.** O modelo responde a cada 20 ms. Depois dele, encoste cada batida no ataque mais forte por perto (Bloco 2), com limite de ±40 ms.
- **O primeiro tempo erra em mais de uma a cada cinco músicas.** Por isso a tela precisa de «o 1 é aqui», «dobro» e «metade».
- **Não há vencedor único.** Num teste de 2026 com músicas de 59 países, o madmom ficou acima (0,897 contra 0,841), quase sempre por escolher outro nível do compasso, não por errar a batida.
- **Difícil é música expressiva:** no conjunto SMC, 0,63, com 8% de erro de dobro ou metade.
- **Tempo na CPU:** música de 4 min 32 s em cerca de 5 s num Apple M4 (medida de terceiro). No Ryzen 7600X: medir.

**Por que não detectar o que já se sabe.** Detectar troca uma certeza por uma chance de erro, e o programa já aprendeu isso: o `scan` do `music.py` mantém o número do gerador e só registra a medição para conferir.

**Recomendado.** Declarada quando a música é nossa; Beat This! pequeno em ONNX quando é pronta; `music.py` como segunda opinião (dois métodos discordando = aviso). `onnxruntime` 1.31.1 e numpy já estão no `.venv` principal. O espectrograma de entrada (22.050 Hz, 128 faixas, passo de 441) é numpy. Converter do ponto de verificação oficial e fixar o SHA-256, em vez de usar conversão de terceiro. **Baixar o modelo é decisão do usuário.**

**Riscos.** Os autores avisam que parte da música usada no treino tem direitos e deixam a avaliação com quem usa. **Prova:** 20 músicas do catálogo com a grade declarada: comparar o detector com a partitura; ouvir com um clique em cada batida.

#### Fluxo 1A
- Caso de uso: tenho uma música e quero saber onde caem as batidas
- Itens: D001, D002, D004
- P1. A música foi gerada pelo ClipForge? → sim: OPÇÃO A / não: P2
- P2. Pode baixar um modelo de 8 MB? → sim: P3 / não: P4
- P3. As batidas soam certas com o clique? → sim: OPÇÃO B / não: OPÇÃO C
- P4. O andamento é fixo do começo ao fim? → sim: OPÇÃO D / não: OPÇÃO C
- OPÇÃO A: Ler da partitura (recomendada) | gerador grava a grade | nosso | P | sim | nada
- OPÇÃO B: Detector neural (recomendada p/ música pronta) | Beat This! pequeno, ONNX | MIT / MIT | M | sim, na CPU | erra o «1» às vezes
- OPÇÃO C: Marcar à mão | bater a tecla no ritmo e ajustar | nosso | P | sim | tempo da pessoa
- OPÇÃO D: Medir com numpy | music.py, com grade fixa | nosso | P | sim | não acha o compasso

#### Fluxo 1B
- Caso de uso: quero as batidas marcadas na linha do tempo
- Itens: D003
- P1. A grade da música já existe? → sim: P2 / não: OPÇÃO A
- P2. Vai usar em outro programa? → sim: OPÇÃO B / não: P3
- P3. São marcas demais para cortar? → sim: OPÇÃO C / não: OPÇÃO D
- OPÇÃO A: Criar a grade antes | Fluxo 1A | conforme 1A | M | sim | nada
- OPÇÃO B: Exportar marcadores | WAV cue ou CSV | nosso | P | sim | confiança e curvas
- OPÇÃO C: Menos marcas | só compassos ou seções | nosso | P | sim | batidas fracas
- OPÇÃO D: Todas as batidas (recomendada) | desenho com ímã na Edição | nosso | M | sim | nada

---

### Bloco 2. Ataques e picos
Itens: D005, D006, D007.

**O que o numpy resolve sozinho.** Quase tudo. São três contas diferentes:
- **Início (D005):** quanto a energia cresce, faixa a faixa, entre um quadro de análise e o seguinte (spectral flux). É o `onset_envelope` do `music.py`.
- **Ataque (D006):** o início filtrado por rapidez: energia curta (2 a 5 ms) muito acima da média recente (50 a 100 ms).
- **Pico (D007):** o valor máximo. O real, entre amostras, já existe em `som/base.py` (`true_peak`) e no `ebur128=peak=true`.

| Forma | Precisão | Licença | Observação |
|---|---|---|---|
| **Flux em numpy + busca do ataque na onda (recomendada)** | passo de 5 ms, depois a amostra em que a energia arranca | nosso | hoje o passo é de 23 ms: fino para andamento, grosso para sincronizar |
| SuperFlux | a 200 quadros/s, 5 ms; F 0,836 com folga de ±25 ms | código com texto BSD de 2 cláusulas | é o flux com um máximo entre faixas vizinhas: cerca de 10 linhas; reduz falso início em vibrato (até 60%, segundo o artigo) |
| librosa `onset_detect` com `backtrack` | igual ao passo escolhido | ISC | dependências pesadas para pouco ganho |
| Rede neural (mesmo artigo) | F 0,873, ±25 ms | pesos do madmom: não comercial | 4 pontos a mais não compensam |

**Recomendado.** Reescrever o SuperFlux em numpy a partir do artigo, com passo de 5 ms, e recuar até o começo do ataque na onda. Um quadro a 30 fps tem 33 ms, então 5 ms sobram.

**Riscos.** Fala tem muitos ataques: em voz, isso não acha «momento importante». Início fraco (corda, coro) é o caso ruim conhecido. **Prova:** sons do estúdio com início declarado (cada efeito já devolve o instante do ataque): erro mediano abaixo de 5 ms.

#### Fluxo 2
- Caso de uso: quero o instante exato em que um som acontece
- Itens: D005, D006, D007
- P1. O som foi posto por nós na linha do tempo? → sim: OPÇÃO A / não: P2
- P2. Quer o ponto mais forte ou o começo? → mais forte: OPÇÃO B / começo: P3
- P3. O som é seco, como batida ou impacto? → sim: OPÇÃO C / não: OPÇÃO D
- OPÇÃO A: Usar o tempo declarado (recomendada) | lista de efeitos | nosso | P | sim | nada
- OPÇÃO B: Maior pico no trecho | ebur128 ou true_peak | já temos | P | sim | é nível, não importância
- OPÇÃO C: Achar o ataque (recomendada) | energia curta x longa, numpy | nosso | P | sim | ruído dá falso ataque
- OPÇÃO D: Início por faixas | SuperFlux reescrito em numpy | nosso | P | sim | som suave fica impreciso

---

### Bloco 3. O que está soando: risada, aplauso, grito, porta, música
Itens: D008, D009, D010, D011, D012, D013.

**Formas de fazer**

| Modelo | Código | Pesos | Tamanho | Resolução | Qualidade publicada |
|---|---|---|---|---|---|
| **frame_mn10 (PretrainedSED)** | MIT | autor liberou o uso em aplicativo (24/09/2026) | 15,5 MB | **40 ms**, 447 sons | 43,26 PSDS1 |
| frame_mn06 | MIT | idem | 6,6 MB | 40 ms | 40,81 |
| BEATs strong | MIT | mesma liberação; base da Microsoft, MIT | 364 MB | 40 ms | 46,5 |
| EfficientAT mn10 | MIT | autor liberou o uso comercial | 4,9 M de parâmetros | trecho inteiro | mAP 47,1 |
| YAMNet | repositório TensorFlow | licença dos pesos não confirmada na fonte | 3,7 M de parâmetros | 0,96 s a cada 0,48 s | mAP 30,6 |
| PANNs por quadro | MIT | CC BY 4.0 | 327 MB | por quadro | mAP 38,5 |
| AST | BSD-3 | BSD-3 | não conferido | trecho inteiro | mAP 45,9 |
| CLAP | CC0 | Apache 2.0 (página do modelo) | não conferido | trecho inteiro | aceita texto livre («porta batendo»); menos calibrado |
| inaSpeechSegmenter | MIT | não confirmado à parte | TensorFlow | fala, música, ruído | bom em TV e rádio, mas **fala com música vira «fala»** |
| LaughterSegmentation | MIT | **só pesquisa** | 1,26 GB | risada | melhor de quatro num teste de 2026 |

PSDS1 e mAP são medidas diferentes: só se compara dentro da mesma.

**Por que o frame_mn10.** Um modelo resolve seis itens. A lista tem Laughter, Giggle, Chuckle, Belly laugh, Applause, Clapping, Cheering, Screaming, Shout, Door, Explosion, Gunshot, Alarm, Music e Speech. Tem 4% do tamanho do BEATs e perde cerca de 3 pontos. Cada som sai com a própria nota, então música embaixo da fala pode aparecer junto com a fala.

**Falsos positivos: o ponto fraco.**
- Risada em conversa espontânea: o melhor modelo de um estudo de 2022 achou 76%, mas **só 14% dos avisos eram risada**.
- Em conversa telefônica, um teste de 2026 deu 91% de acerto nos avisos e 76% achados. Em comédia, YouTube e seriado, os mesmos modelos mudam muito (F de 0,19 a 0,68).
- Conclusão: o resultado depende do material. Usar como **soma na nota e marca para a pessoa ouvir**. Subir o limite reduz avisos falsos e perde risadas.
- Truques baratos: exigir 300 ms de duração, juntar vizinhos, descontar onde o Whisper tem palavra com confiança alta, e comparar com o normal daquela gravação (percentil), não com um limite fixo.

**Lives.** Risada, grito e aplauso entram em `ObjectiveSignalCalculator.Calculate`. Os campos `audioEnergyPercentile`, `audioPeakPercentile` e `audioBoundarySilenceRatio` já existem, e `AnalysisExchangeService.cs` (linhas 217 e 298) chama sem eles. Energia e pico não precisam de modelo: dá para ligar já.

**Tempo na CPU.** Os autores só publicam em placa NVIDIA. O modelo é leve (o irmão mn10 faz 0,54 bilhão de contas por 10 s), mas o valor aqui é «medir».

**Riscos.** Gritos em jogo se confundem com efeitos do próprio jogo. **Prova:** 30 min de podcast e 30 min de live do usuário, marcados à mão: quantos dos 20 primeiros avisos prestam.

#### Fluxo 3A
- Caso de uso: achar risadas, aplausos e gritos numa gravação longa
- Itens: D009, D010, D011, D012
- P1. Basta achar os momentos mais altos? → sim: OPÇÃO A / não: P2
- P2. Pode baixar um modelo de 15,5 MB? → sim: P3 / não: OPÇÃO A
- P3. O som que procura está entre os 447? → sim: P4 / não: OPÇÃO C
- P4. Os avisos falsos atrapalham? → sim: OPÇÃO D / não: OPÇÃO B
- OPÇÃO A: Energia e pico | ebur128, campos já prontos | já temos | P | sim | não sabe o que é o som
- OPÇÃO B: Detector de sons (recomendada) | frame_mn10 em ONNX | MIT / autor liberou | M | sim; medir | erra em conversa comum
- OPÇÃO C: Procurar por texto | CLAP em janelas | CC0 / Apache 2.0 | M | sim; medir | nota pouco confiável
- OPÇÃO D: Detector + transcrição | desconta onde há palavra | MIT + nosso | M | sim | risada junto da fala

#### Fluxo 3B
- Caso de uso: saber onde há fala, música ou outro som
- Itens: D008, D013
- P1. Já temos a transcrição? → sim: P2 / não: OPÇÃO A
- P2. Precisa achar música embaixo da fala? → sim: OPÇÃO B / não: P3
- P3. Basta saber onde ninguém fala? → sim: OPÇÃO C / não: OPÇÃO B
- OPÇÃO A: Transcrever antes | fila do Whisper | já temos | P | sim | tempo de máquina
- OPÇÃO B: Classes por instante (recomendada) | frame_mn10, várias notas juntas | MIT / autor liberou | M | sim; medir | música baixa pode escapar
- OPÇÃO C: Vão entre palavras | transcrição + nível do som | já temos | P | sim | não diz o que toca

---

### Bloco 4. Impressão digital
Itens: D014.

**Três perguntas diferentes, três ferramentas:**

| Pergunta | Forma | Licença | Observação |
|---|---|---|---|
| É o mesmo arquivo? | SHA-256; depois, SHA do som decodificado | nosso | o segundo pega o mesmo som com etiqueta diferente |
| É a mesma gravação, comprimida ou cortada? | **Chromaprint, já no FFmpeg** (`-f chromaprint -fp_format raw`) + comparação de bits em numpy | LGPL 2.1 no conjunto; via FFmpeg, programa à parte | um código de 32 bits a cada 0,124 s; feito para gravações **quase idênticas** |
| Em que ponto da gravação longa está este trecho? | **correlação do envelope, já em `sync.py`** | nosso | precisão abaixo de 10 ms com microfones parecidos, 11 a 22 ms com eco (medido em L); o `audio-offset-finder` da BBC (Apache 2.0) faz parecido, com 10 ms |
| É a mesma, com velocidade ou tom mudado? | Panako ou Olaf | **AGPL + aviso de patentes dos autores** | Olaf 4.1.2 tem programa para Windows (14 MB); Panako pede Java |
| Que música famosa é esta? | AcoustID | serviço | internet; grátis só sem uso comercial; **a partir de 01/01/2027 exige chave da pessoa** |

`audfprint` é MIT, mas está parado desde 2019.

**AGPL:** rodar o Olaf como programa à parte, só na máquina da pessoa, não obriga a abrir o nosso código; pôr o código dele dentro do nosso, sim, se distribuirmos. Leitura de leigo.

**Recomendado.** Chromaprint para duplicata e para achar candidatos; `sync.py` para o ponto exato. Uso imediato: avisar quando a mesma faixa entra duas vezes no catálogo com nomes diferentes.

**Riscos.** Trecho curto (poucos segundos) e fala dão pouca informação ao Chromaprint. **Prova:** recomprimir 20 faixas em AAC 128, cortar e misturar com voz: todas achadas e nenhuma troca.

#### Fluxo 4
- Caso de uso: já tenho este som? em que ponto da gravação ele está?
- Itens: D014
- P1. Os dois arquivos são idênticos? → sim: OPÇÃO A / não: P2
- P2. Quer o ponto exato num som longo? → sim: OPÇÃO C / não: P3
- P3. O som teve velocidade ou tom mudados? → sim: OPÇÃO D / não: OPÇÃO B
- OPÇÃO A: Comparar o código do arquivo | SHA-256 | nosso | P | sim | nada
- OPÇÃO B: Impressão digital (recomendada) | Chromaprint do FFmpeg + numpy | LGPL, à parte | P | sim | só gravação quase igual
- OPÇÃO C: Encaixar um no outro (recomendada) | correlação do sync.py | já temos | P | sim | precisa de 4 s ou mais
- OPÇÃO D: Impressão resistente | Olaf ou Panako, à parte | AGPL; aviso de patente | M | sim | risco jurídico

---

### Bloco 5. Montagem no ritmo, sem mexer na fala
Itens: D015.

**Como os outros fazem.**
- **Premiere (celular):** marca as batidas em três quantidades (poucas, mais, todas); a pessoa arrasta e o clipe gruda.
- **CapCut (celular e navegador):** marca e a pessoa apara. No computador há um corte automático, segundo a ajuda dele; ela não diz como a fala é tratada.
- **DaVinci Studio:** mostra as batidas no clipe de som para a imagem grudar; não corta sozinho.
- Os recursos de marcar batida não decidem os cortes. **Nas fontes abertas, nenhum fala em proteger palavras.** Aqui a transcrição dá essa proteção.

**Formas de fazer, da que menos mexe para a que mais mexe:**
1. **Mover a música.** Com os cortes parados, testar cada deslocamento possível e escolher o que faz mais cortes caírem em batida, com peso maior para o primeiro tempo. É uma busca simples, e a fala fica intacta. O anúncio já faz isso com um ponto só (a virada).
2. **Esticar a música até cerca de 3%** com rubberband, para o último corte também cair certo. O artigo de 2013 ficou abaixo de 3%.
3. **Mover só a imagem:** B-roll, transições, títulos e zoom ficam na batida; a voz segue contínua.
4. **Mover cortes de fala só dentro da pausa.** Cada corte tem uma janela: do fim da palavra anterior ao começo da próxima.

**Algoritmo para 3 e 4 (programação dinâmica).** Para cada corte, os candidatos são as batidas dentro da janela e a posição atual. Custo = distância movida + castigo por batida fraca + castigo por plano curto demais. Escolhe-se a sequência mais barata, sem inverter a ordem. É instantâneo. Um artigo de 2026 junta a isso a energia: trecho forte corta a cada compasso, trecho calmo segura o plano.

**Patente.** A US 8,319,086 (Adobe) cobre apagar um trecho e alinhar o seguinte à batida; consta ativa até 06/2028 nos EUA. Não é parecer. Vale consultar alguém antes de distribuir o programa; usar aqui a ordem «mover a música primeiro» é outro desenho.

**Recomendado.** 1 e 3 primeiro. Mostrar antes e depois, corte a corte; a pessoa aceita. **Prova:** nenhuma palavra cortada (conferida pela transcrição) e cada corte aceito a até meio quadro da batida.

#### Fluxo 5
- Caso de uso: quero os cortes no ritmo da música
- Itens: D015
- P1. A música pode ser gerada para o vídeo? → sim: OPÇÃO A / não: P2
- P2. Mover o começo da música já resolve? → sim: OPÇÃO B / não: P3
- P3. O corte tem fala contínua por baixo? → sim: OPÇÃO C / não: P4
- P4. Há pausa em volta do corte? → sim: OPÇÃO D / não: OPÇÃO E
- OPÇÃO A: Música sob medida | musicgen segue os cortes | já temos | P | sim | não usa a faixa pronta
- OPÇÃO B: Deslocar a música (recomendada) | busca do melhor encaixe | nosso | P | sim | nem todo corte acerta
- OPÇÃO C: Mover só a imagem (recomendada) | B-roll e transição na batida | nosso | M | sim | a fala não muda
- OPÇÃO D: Mover dentro da pausa | programação dinâmica | nosso | M | sim | muda a respiração da fala
- OPÇÃO E: Deixar o corte onde está | avisar a distância até a batida | nosso | P | sim | corte fora do ritmo

---

### Bloco 6. O som move a imagem
Itens: D016, D017.

**Como os outros fazem.** O Remotion calcula o espectro a partir do número do quadro. O Blender transforma som em curva escolhendo faixa de frequência, ataque (5 ms) e soltura (200 ms). O After Effects cria um controle por canal com o volume (manual antigo; página atual não encontrada). Todos calculam antes, nenhum «escuta» na hora do render.

| Forma | Prós | Contras |
|---|---|---|
| **Curvas do Bloco 0, lidas por quadro (recomendada)** | um cálculo, três motores, mesmo valor | precisa de um ponto de leitura em cada motor |
| Cada motor calcula a sua (Blender «Sound to Samples», JS na animação) | pronto no Blender | três resultados diferentes; o Blender daqui não usa quadros-chave |
| Analisador do navegador ao vivo | fácil | não se repete igual no render, que desenha quadro a quadro |

**Desenho.**
- Faixas: grave (20–150 Hz), médio-grave, médio, agudo e o volume total. A pessoa escolhe a faixa, o alvo (escala, brilho, posição, opacidade), o mínimo, o máximo, o ataque e a soltura.
- Dois geradores: **pela curva** (segue o volume) e **pela batida** (um pulso que nasce em cada batida e morre em N quadros). O segundo parece mais limpo e funciona sem áudio de verdade na prévia.
- Quadros-chave (D017) = a mesma curva simplificada em poucos pontos, para a pessoa editar.
- **Som separado ajuda mais que filtro.** Na música nossa, usar a faixa do bumbo em vez de «graves».
- O número gravado no documento da animação passa a ser imutável, como o `levels[]` do Sonify.

**Riscos.** Tremor (soltura curta demais) e exagero. Piscar rápido em tela cheia é risco para pessoas fotossensíveis: limitar a três clarões por segundo (critério WCAG, citado de memória, não aberto agora). **Prova:** o mesmo quadro desenhado sozinho e em sequência sai idêntico; TypeScript e Python leem o mesmo valor.

#### Fluxo 6
- Caso de uso: quero um elemento que pulsa com o som
- Itens: D016, D017
- P1. Quer editar os pontos à mão depois? → sim: OPÇÃO A / não: P2
- P2. Deve pulsar em cada batida? → sim: OPÇÃO B / não: P3
- P3. Temos o instrumento em faixa separada? → sim: OPÇÃO C / não: OPÇÃO D
- OPÇÃO A: Virar quadros-chave | curva simplificada em pontos | nosso | M | sim | detalhe fino da curva
- OPÇÃO B: Pulso por batida (recomendada) | grade + queda em N quadros | nosso | P | sim | não segue o volume
- OPÇÃO C: Volume do instrumento | curva da faixa separada | nosso | P | sim | só música nossa
- OPÇÃO D: Volume de uma faixa de frequência | curva com ataque e soltura | nosso | M | sim | voz e bumbo se misturam

---

### Bloco 7. Remontar a música: durar mais ou menos, e repetir
Itens: D018, D019.

**Como os outros fazem.** O Remix do Premiere compara as batidas entre si, mantém começo e fim intactos e mexe só no meio. A página de 18/08/2026 promete ficar a até 5 s do pedido, em geral 1 s, e avisa que não entende a letra. O DaVinci tem recurso parecido, com até quatro versões. O Infinite Jukebox salta entre batidas parecidas.

**O algoritmo (artigos de 2013 e 2023):**
1. Grade de batidas (Bloco 1). 2. Para cada batida, notas (chroma), timbre (MFCC) e volume. 3. Matriz de quanto cada batida se parece com cada outra, medida em **pelo menos um compasso inteiro**, não numa batida só. 4. Seções por mudança brusca nessa matriz. 5. Saltos permitidos só entre a mesma posição do compasso. 6. Caminho mais barato do começo ao fim com a duração pedida. 7. Emenda de 10 a 50 ms no ataque, com o melhor encaixe da onda. 8. Sobra resolvida com rubberband, abaixo de 3%.

O artigo de 2023 mostra por que o passo 3 importa: o Remix da Adobe emendou batidas de mesmo acorde e o salto ficou audível. Com 17 ouvintes e 5 músicas, o método dele teve média maior que a do Remix, mas a amostra é pequena. Prender ao compasso deixa folga de ±2 s a 120 BPM; o passo 8 fecha a conta.

| Forma | Licença | Peso | Quando |
|---|---|---|---|
| **Regerar** | já temos | nenhum | música nossa: sempre |
| **Caminho entre batidas em numpy (recomendada)** | nosso | cerca de 300 linhas | música pronta |
| PyMusicLooper 3.8.0 (26/11/2026) | MIT | librosa 0.11, numba, pytaglib | só laço; roda à parte em Python 3.10 a 3.14; o próprio autor recomenda escolher ouvindo |
| Aparar e baixar no fim | já temos | nenhum | vídeo curto; pior final, risco zero |
| msaf (MIT, ativo) | MIT | scipy e librosa | só seções; não compensa a dependência |

**Laço (D019)** é um salto só, de trás para frente. O PyMusicLooper serve de referência de pontuação: notas parecidas antes e depois, castigo por degrau de volume e emenda no zero da onda. Fazer primeiro: testa os passos 1 a 3.

**Patente.** US 9,502,017 (Adobe), ativa até 2036 nos EUA: escolher saltos repetidamente aumentando o custo dos já usados. O caminho de custo mínimo de 2013 é anterior e não faz isso. Não é parecer jurídico.

**Riscos.** Voz cantada: a letra perde sentido. Música sem repetição: o próprio artigo admite saltos ruins. **Prova:** 10 faixas, três durações; o usuário ouve só as emendas (2 s antes e depois) sem saber onde estão.

#### Fluxo 7A
- Caso de uso: a música é mais longa ou mais curta que o vídeo
- Itens: D018
- P1. A música foi gerada pelo ClipForge? → sim: OPÇÃO A / não: P2
- P2. Falta ou sobra menos de 3%? → sim: OPÇÃO B / não: P3
- P3. O trecho tem voz cantada? → sim: OPÇÃO C / não: P4
- P4. A música repete partes? → sim: OPÇÃO D / não: OPÇÃO C
- OPÇÃO A: Gerar de novo na duração (recomendada) | musicgen ou compor | já temos | P | sim | nada
- OPÇÃO B: Esticar de leve | rubberband do FFmpeg | GPL, à parte | P | sim | leve mudança de andamento
- OPÇÃO C: Escolher o trecho e baixar no fim | aparar em compasso inteiro | nosso | P | sim | perde o final original
- OPÇÃO D: Remontar por batidas (recomendada) | caminho mais barato, numpy | nosso | G | sim | emenda pode ser ouvida

#### Fluxo 7B
- Caso de uso: quero repetir a música sem notar a volta
- Itens: D019
- P1. A música foi gerada pelo ClipForge? → sim: OPÇÃO A / não: P2
- P2. O arquivo já traz pontos de repetição? → sim: OPÇÃO B / não: P3
- P3. Quer resolver já, fora do programa? → sim: OPÇÃO D / não: OPÇÃO C
- OPÇÃO A: Compor em volta fechada | cauda do fim entra no começo | nosso | M | sim | nada
- OPÇÃO B: Usar os pontos do arquivo | ler smpl do WAV | nosso | P | sim | confia em quem marcou
- OPÇÃO C: Achar o laço (recomendada) | batidas parecidas + emenda | nosso | M | sim | a pessoa escolhe ouvindo
- OPÇÃO D: Programa à parte | PyMusicLooper 3.8 | MIT | P | sim; medir | dependências pesadas

---

### Bloco 8. Medidores
Itens: D020, D021, D022, D023, D024.

**Decisão central:** a prévia toca um arquivo já renderizado. Então dá para medir esse arquivo antes e mostrar o medidor andando junto com o som, com o mesmo número do controle de qualidade.

| Item | FFmpeg que já temos | Cuidado |
|---|---|---|
| Pico (D022) | `ebur128=peak=true+sample`, `astats` | o controle de qualidade de hoje olha o pico de amostra; o pico real pode passar dele |
| Fase (D023) | `aphasemeter=video=0:phasing=1`; valor de −1 (oposta) a 1 (igual) | por padrão só avisa após 2 s, e tolerância zero quase nunca acusa mono; vídeo ligado por padrão |
| Faixa dinâmica (D024) | `ebur128` dá LRA; PLR = pico real − volume integrado | `drmeter` existe (14 ou mais = muito dinâmico; abaixo de 8 = muito comprimido), mas é régua de música, não de fala |
| Espectrograma (D021) | `showspectrumpic` (escala log, paletas) | imagem fixa: não dá para ampliar nem ler o valor |
| Espectro (D020) | `showfreqs`, `aspectralstats` | melhor calcular a média por terço de oitava em numpy e desenhar |

LRA (EBU Tech 3342): janelas de 3 s, descarta silêncio (−70 LUFS e 20 LU abaixo da média) e mede do percentil 10 ao 95.

**Formas de desenhar**
- **Dados medidos + desenho nosso em canvas (recomendada).** Combina com as imagens de onda que a Edição já usa.
- **wavesurfer.js 8.1.7** (BSD-3, 26/12/2026): onda, regiões, régua e espectrograma prontos; em arquivo longo pede os picos já calculados. Boa opção se a tela de som crescer.
- peaks.js é LGPL-3 e audioMotion é AGPL-3: evitar dentro do nosso código.
- **AnalyserNode:** bom para efeito visual. Junta os canais em mono (não vê fase), suaviza no tempo e não conhece LUFS nem pico real.

**Traduzir em aviso.** «O som quase some num celular» (fase abaixo de 0), «há 14 LU entre a parte baixa e a alta». O gráfico fica atrás de «ver detalhe».

**Prova:** tons e ruídos sintéticos com resposta conhecida (canal invertido = −1; tom a −3 dBFS = −3).

#### Fluxo 8A
- Caso de uso: conferir nível, fase e variação do som pronto
- Itens: D022, D023, D024
- P1. Quer só saber se está bom para entregar? → sim: OPÇÃO A / não: P2
- P2. Precisa ver o valor enquanto toca? → sim: P3 / não: OPÇÃO B
- P3. O som já está renderizado? → sim: OPÇÃO C / não: OPÇÃO D
- OPÇÃO A: Aviso em palavras (recomendada) | ebur128 + aphasemeter no QC | já temos | P | sim | não mostra a curva
- OPÇÃO B: Relatório com números | LRA, PLR, pico real, fase | já temos | P | sim | leitura mais técnica
- OPÇÃO C: Medidor acompanhando o som | curva medida + canvas | nosso | M | sim | mede antes de mostrar
- OPÇÃO D: Medidor ao vivo | AnalyserNode ou AudioWorklet | nosso | G | sim | número pode diferir do final

#### Fluxo 8B
- Caso de uso: achar um ruído ou excesso de grave ou agudo
- Itens: D020, D021
- P1. O problema aparece só em alguns momentos? → sim: P2 / não: OPÇÃO A
- P2. Vai selecionar e corrigir na própria imagem? → sim: OPÇÃO C / não: OPÇÃO B
- OPÇÃO A: Espectro médio (recomendada) | numpy por terço de oitava | nosso | P | sim | não mostra quando
- OPÇÃO B: Imagem do espectrograma (recomendada) | showspectrumpic | já temos | P | sim | não amplia
- OPÇÃO C: Espectrograma interativo | dados em blocos ou wavesurfer | nosso ou BSD-3 | M | sim | mais tela para manter

---

### Bloco 9. Deriva entre som e imagem
Itens: D025.

**Por que a duração não basta.** O controle de qualidade compara início e duração dos fluxos. Um arquivo pode começar e terminar certo e estar torto no meio (som com buraco, vídeo de quadros irregulares), ou ter relógio lento desde a gravação, com o contêiner marcando tudo «certo».

**Quatro causas, quatro medidas:**

| Causa | Medida de verdade | Sinal |
|---|---|---|
| Buraco ou pacote perdido | amostras contadas × carimbo de tempo de cada pacote (ffprobe) | degrau |
| Taxa de quadros trocada (30 × 29,97) | tempo do último quadro × quadros ÷ taxa | reta de 1.000 ppm: 60 ms por minuto |
| Relógio de dois gravadores | **correlação por janelas contra a outra gravação: `sync.py` já faz**; ajustar uma reta aos deslocamentos | inclinação; 50 ppm = 180 ms por hora |
| Defeito criado pelo nosso render | sinal de teste (`avsynctest`) ou som do original × som do resultado, por janelas | qualquer inclinação é erro nosso |

**Gravação única com desvio de origem.** Só dá para ver pela boca. O SyncNet (MIT) mede isso com um rosto falando de frente e aceita CPU. Modelos gerais ficam perto do acaso: num teste de 2026, 0,51 com 50 ms e 0,58 com 200 ms (acaso, por dedução, 0,50). Opção: mostrar três pontos (começo, meio, fim) para a pessoa comparar uma sílaba.

**Quanto incomoda (ITU-R BT.1359-1):** percebe-se com o som 45 ms adiantado ou 125 ms atrasado; deixa de ser aceitável em 90 e 185. Sugestão: aviso a partir de 1 quadro de inclinação no vídeo inteiro; erro acima de 45 ms.

**Correção:** reta → mudar a velocidade do som na mesma proporção (inaudível em ppm); degrau → preencher o buraco com silêncio.

**Prova:** estragar um arquivo de propósito (100 ppm, um buraco de 80 ms, taxa trocada) e o relatório dizer qual foi e quanto.

#### Fluxo 9
- Caso de uso: o som começa certo e vai se afastando da imagem
- Itens: D025
- P1. Há outra gravação do mesmo momento? → sim: OPÇÃO A / não: P2
- P2. O original já tem o problema? → sim: P3 / não: OPÇÃO B
- P3. Os tempos dos pacotes têm falha? → sim: OPÇÃO C / não: P4
- P4. Aparece um rosto falando de frente? → sim: OPÇÃO D / não: OPÇÃO E
- OPÇÃO A: Comparar os dois sons (recomendada) | sync.py por janelas, GCC-PHAT e reta | já temos | P | sim | precisa da segunda gravação
- OPÇÃO B: Som original x render | mesma correlação, no QC | já temos | P | sim | só acusa erro nosso
- OPÇÃO C: Conferir tempo dos pacotes | ffprobe, amostra x carimbo | já temos | P | sim | não vê relógio lento
- OPÇÃO D: Medir pela boca | SyncNet em janelas | MIT; pesos só para pesquisa | G | sim, na CPU; medir | pede autorização escrita; só rosto de frente
- OPÇÃO E: Conferir em três pontos | tela com começo, meio e fim | nosso | P | sim | depende da pessoa

## 3. Tabela de cobertura

| código | item | forma recomendada | alternativa | bloco | esforço | observação |
|---|---|---|---|---|---|---|
| D001 | Batida | partitura; em música pronta, Beat This! pequeno em ONNX | `music.py` com grade fixa | 1 | M | baixar 8 MB é decisão do usuário |
| D002 | Andamento | intervalo entre batidas da grade; `music.py` confere | valor declarado na nota | 1 | P | já existe no anúncio; falta a Edição ler |
| D003 | Marcadores de batida | camada `grid` desenhada na linha do tempo, com ímã | exportar WAV cue ou CSV | 1 | M | três densidades: seção, compasso, batida |
| D004 | Início do compasso | Beat This! + botão «o 1 é aqui» | marcar à mão | 1 | P | depois de D001; erra mais que a batida |
| D005 | Início de som | SuperFlux reescrito em numpy, passo de 5 ms | librosa 0.11 | 2 | P | som nosso já declara o instante |
| D006 | Ataque | energia curta × longa + arranque na onda | início só na faixa aguda | 2 | P | útil para impacto, não para fala |
| D007 | Pico | `ebur128=peak=true` por trecho, percentil da gravação | `true_peak` do estúdio | 2 | P | preencher `audioPeakPercentile` |
| D008 | Onde há música | classe Music do `frame_mn10` | vãos da transcrição + nível | 3 | M | inaSpeechSegmenter não vê música sob fala |
| D009 | Eventos sonoros | `frame_mn10`, 447 classes, 40 ms | CLAP com texto livre | 3 | M | mesmo modelo de D008 a D013 |
| D010 | Risada | classes de risada somadas + transcrição | energia fora da fala | 3 | P | depois de D009; só sugere |
| D011 | Aplauso | Applause + Clapping + Cheering | energia longa sem fala | 3 | P | depois de D009 |
| D012 | Grito | Screaming + Shout + salto de volume | só salto de volume | 3 | P | depois de D009; jogo confunde |
| D013 | Classificar som | média das classes por trecho | EfficientAT mn10 | 3 | P | depois de D009; etiqueta, não decisão |
| D014 | Impressão digital | Chromaprint do FFmpeg + `sync.py` | Olaf à parte (AGPL) | 4 | P | medido: acha 60 de 60 com voz 6 dB abaixo; com voz igual, usar trecho de 10 s ou mais |
| D015 | Cortes no ritmo | deslocar a música; depois mover só a imagem | programação dinâmica nas pausas | 5 | M | nunca corta palavra |
| D016 | Animação que reage | curva por faixa ou pulso por batida, lida por quadro | «Sound to Samples» do Blender | 6 | M | um ponto de leitura por motor |
| D017 | Quadros-chave do som | curva simplificada em pontos editáveis | valor em todo quadro | 6 | M | depois de D016 |
| D018 | Mudar a duração | regerar; em música pronta, caminho entre batidas | aparar em compasso + baixar | 7 | G | risco maior ao ouvido |
| D019 | Laço | par de batidas mais parecidas + emenda no ataque | PyMusicLooper 3.8 à parte | 7 | M | fazer antes de D018 |
| D020 | Espectro | média por terço de oitava em numpy, canvas | `showfreqs` | 8 | P | dizer «grave demais» em palavras |
| D021 | Espectrograma | `showspectrumpic` com escala log | wavesurfer.js 8 | 8 | P | interativo: M |
| D022 | Medidor de pico | pico real no QC, junto do pico de amostra | curva durante a prévia | 8 | P | curva durante a prévia: M |
| D023 | Medidor de fase | `aphasemeter=video=0:phasing=1`, com limites nossos | correlação em numpy | 8 | P | não usar AnalyserNode: junta canais |
| D024 | Faixa dinâmica | LRA + PLR do `ebur128` | `drmeter` só para música | 8 | P | |
| D025 | Deriva | `sync.py` por janelas com ajuste fino GCC-PHAT + reta; pacotes por ffprobe | SyncNet para rosto falando, só com autorização do autor | 9 | M | P para medir; M com aviso e correção |

Esforço é estimativa. D001, D008, D009 e D018 dependem dos testes da parte 5.

**Ordem sugerida:** Bloco 0 com a grade declarada → energia e pico nos candidatos → pico real, fase e LRA no QC → Beat This! e marcadores → deslocar a música → curvas na animação → detector de sons → laço → deriva → remontar.

## 4. O que este assunto diz sobre ter ou não um módulo de áudio

**A favor de um módulo, mas pequeno: um serviço que mede e grava, não um programa que faz tudo.**

- **Precisa ser comum:** o formato `audio-analysis`, a leitura e decodificação do som, a STFT, o pico e o volume, a grade e o cache por SHA-256. Hoje há cópias: envelope em `music.py`, `sync.py` e `comum/speech.py`; pico real em `som/base.py` e no `ebur128` do C#.
- **Precisa de um lugar só para os modelos** (Beat This!, `frame_mn10`): ONNX no `.venv` principal, pesos fixados por SHA-256, sem PyTorch.
- **Divide com os outros assuntos:** a emenda de som (seção 17), os números de volume e pico (18) e a partitura que declara a grade (32).
- **Fica onde está:** decidir cortes (Edição), mover elementos (animação, `scene3d`, pixel art), escolher a virada (anúncio), nota de candidato (Core). Todos só leem o arquivo.
- **Core:** ler e validar o contrato, escolher batidas, derivar o valor por quadro. **Fora do Core:** abrir som e rodar modelo.
- **Fila:** detector em gravação de horas passa pela fila da máquina. Medir uma música é curto, mas entra na mesma porta.

## 5. Perguntas em aberto

**Só um teste responde**
1. Tempo e memória do Beat This! pequeno e grande no 7600X. Teste: uma música de 4 min, três vezes, só CPU.
2. Acerto nas nossas músicas. Teste: 20 faixas geradas, detector × partitura; contar batida, «1» e erro de dobro.
3. Música brasileira pronta (samba, funk, sertanejo). O artigo tem 99,7 em candombe, mas não há número para esses estilos. Teste: 10 faixas licenciadas, ouvir com clique.
4. O `frame_mn10` converte para ONNX sem mudar o resultado? Quanto leva em 1 h de gravação? Teste: exportar no ambiente da narração, comparar notas e medir.
5. Quantos avisos de risada e grito prestam em podcast e live do usuário. Teste: 1 h marcada à mão; olhar os 20 primeiros.
6. Qualidade das emendas de D018. Teste de ouvido, 10 faixas.
7. Chromaprint acha trecho de 5, 10 e 20 s com voz por cima? Teste sintético.
8. SyncNet na CPU: tempo por minuto e erro em vídeo vertical com a pessoa de lado.

**Só o usuário responde**
1. Pode baixar o Beat This! pequeno (8 MB, MIT)? E o `frame_mn10` (15,5 MB, liberado pelo autor numa resposta pública)?
2. Basta a liberação do autor em resposta pública, ou prefere pedir uma licença escrita?
3. Risada e grito devem mudar a ordem dos candidatos ou só aparecer como marca?
4. Ao sincronizar, o programa pode mexer nas pausas da fala, ou só na música e na imagem? Recomendo só música e imagem no começo.
5. Medidor ao vivo durante a edição faz falta, ou basta o medidor sobre a prévia renderizada? Recomendo o segundo.
6. O programa será distribuído a outras pessoas? Muda o peso das patentes da Adobe e da AGPL.

## 6. Fontes
Todas acessadas em 28/12/2026. Licença, data de versão e último envio dos repositórios vieram da API do GitHub e do PyPI.

**Batida e início**
- https://github.com/CPJKU/beat_this : licença MIT do código e dos pesos, aviso sobre o treino, tamanhos, versão
- https://arxiv.org/html/2407.21658 : F-measure no GTZAN, 50 quadros/s, ±70 ms
- https://github.com/danigb/beat-this-rs : tempo na CPU (Apple M4), pré-processamento
- https://huggingface.co/musetric/beat-this-onnx : ONNX com o mesmo resultado do PyTorch
- https://arxiv.org/html/2611.14971 : madmom 0,870 e Beat This! 0,888 no GTZAN
- https://arxiv.org/html/2611.11137 : comparação em músicas de 59 países
- https://arxiv.org/html/2605.12287 : falhas no conjunto SMC
- https://github.com/CPJKU/madmom : BSD no código, CC BY-NC-SA nos modelos
- https://github.com/mjhydri/BeatNet e https://pypi.org/project/BeatNet/ : licença e dependências
- https://github.com/mir-aidj/all-in-one : NATTEN e madmom no Windows; tempo só em RTX 4090
- https://essentia.upf.edu/licensing_information.html e https://pypi.org/project/essentia/ : AGPL, modelos não comerciais, sem Windows
- https://pypi.org/project/librosa/ : versões e Python exigido
- http://phenicx.upf.edu/system/files/publications/Boeck_DAFx-13.pdf e https://github.com/CPJKU/SuperFlux : SuperFlux, ±25 ms, 5 ms, texto da licença

**Eventos**
- https://github.com/fschmid56/PretrainedSED : modelos, 40 ms, tamanhos; conversas 4 (PSDS1) e 9 (uso liberado)
- https://github.com/fschmid56/EfficientAT : conversa 44 (uso comercial), mAP, contas por modelo
- https://arxiv.org/html/2409.09546 : BEATs strong 46,5; 447 classes
- https://arxiv.org/html/2503.11373 : versões pequenas; tempo só em RTX 3090
- https://github.com/microsoft/unilm/tree/master/beats : licença do BEATs
- https://github.com/tensorflow/models/tree/master/research/audioset/yamnet : janela, passo, mAP
- https://zenodo.org/records/3987831 : pesos PANNs, CC BY 4.0
- https://huggingface.co/MIT/ast-finetuned-audioset-10-10-0.4593 e https://huggingface.co/laion/clap-htsat-unfused : licença dos pesos
- https://github.com/ina-foss/inaSpeechSegmenter : fala sobre música vira fala; TensorFlow
- https://github.com/omine-me/LaughterSegmentation : pesos só para pesquisa
- https://www.isca-archive.org/interspeech_2022/rennie22_interspeech.html : 14% de acerto em conversa espontânea
- https://arxiv.org/html/2609.12642 e https://arxiv.org/html/2605.06309 : comparação de detectores de risada

**Impressão digital**
- https://oxygene.sk/2011/01/how-does-chromaprint-work/ e https://github.com/acoustid/chromaprint : funcionamento, licença
- https://acoustid.org/webservice : uso não comercial, chave obrigatória em 2027
- https://github.com/JorenSix/Olaf e https://github.com/JorenSix/Panako : AGPL, aviso de patentes, programa para Windows
- https://github.com/bbc/audio-offset-finder : precisão de 0,01 s
- «Só para gravações quase idênticas» (Chromaprint): visto em resumo de busca de https://groups.google.com/g/acoustid/c/mkZ_eQ0vaFQ, página não aberta

**Remontar e cortar no ritmo**
- https://people.csail.mit.edu/changil/assets/scalable-music-automatic-music-retargeting-and-synthesis-eurographics-2013-wenner-et-al.pdf : caminho mais barato, menos de 3% de ajuste
- https://ar5iv.labs.arxiv.org/html/2305.07347 : um compasso no mínimo, teste com ouvintes, falha do Remix
- https://helpx.adobe.com/premiere/desktop/add-audio-effects/apply-audio-effects/remix-tool-considerations-in-premiere.html : Remix (aberto no navegador)
- https://helpx.adobe.com/premiere/mobile/audio-editing/use-beat-detection-for-music-synced-edits.html : batidas no Premiere para iPhone (aberto no navegador)
- https://www.capcut.com/resource/how-to-sync-music-to-video-beats-in-capcut : CapCut; o corte automático do computador foi visto só em resumo de busca (https://www.capcut.com/help/auto-cut-in-capcut)
- https://davinciresolveclub.com/davinci-resolve-beat-detection/ (terceiro) e https://forum.blackmagicdesign.com/viewtopic.php?p=1148847 : DaVinci; as quatro versões do editor de música vêm de resumo de busca
- https://github.com/arkrow/PyMusicLooper : licença, versão, pontuação
- https://arxiv.org/pdf/2605.27067 : cortes conforme a energia
- https://patents.google.com/patent/US9502017B1/en e https://patents.google.com/patent/US8319086B1/en : situação é suposição do Google
- https://musicmachinery.com/2012/11/12/the-infinite-jukebox/ : visto em resumo de busca

**Formato, curvas e medidores**
- https://jams.readthedocs.io/en/stable/jams_structure.html e https://jams.readthedocs.io/en/stable/namespace.html
- https://docs.blender.org/api/current/bpy.ops.graph.html : «sound_to_samples» (aberto no navegador)
- https://www.remotion.dev/docs/audio/visualization : espectro por número de quadro
- https://ffmpeg.org/ffmpeg-filters.html e `ffmpeg -h filter=…` do FFmpeg 9.0 local
- https://tech.ebu.ch/docs/tech/tech3342.pdf : LRA
- https://webaudio.github.io/web-audio-api/ : AnalyserNode mistura os canais em mono
- https://wavesurfer.xyz/docs/ e https://github.com/katspaugh/wavesurfer.js : recursos, licença, versão

**Deriva**
- https://www.itu.int/dms_pubrec/itu-r/rec/bt/R-REC-BT.1359-1-199811-I!!PDF-E.pdf : limites de percepção
- https://arxiv.org/html/2607.00726 : modelos gerais perto do acaso
- https://github.com/joonson/syncnet_python : MIT, CPU

**Código daqui (lido):** `verticalad/scripts/trilha/music.py` e `musicgen.py`, `verticalad/scripts/material/sync.py`, `pixelstudio/som/{base,compor,pista}.py`, `animation/src/audio/sonify.ts`, `scene3d/builder/camera.py`, `SequenceQuality.cs`, `EditorialRanking.cs`, `AnalysisExchangeService.cs`.

**Não confirmado:** licença dos pesos do YAMNet, do All-In-One, do inaSpeechSegmenter e do SyncNet; precisão do librosa e do aubio no GTZAN; definição formal de PLR (usada como conta simples); página atual do After Effects.

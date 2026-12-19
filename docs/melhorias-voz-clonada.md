# Melhorias da voz clonada

Plano de implementação a partir da pesquisa de 19/12/2026 sobre a área «Voz clonada» de
`docs/pendencias.md`: a voz pt-BR `voxcpm2:clone-user` (VoxCPM2 clonando o usuário) e a inglesa
(Kokoro `am_michael`). O módulo está descrito em `docs/index.html#animacao-voz`, e o fluxo
da narração, na Skill `clipforge-narration-producer`.

**Premissa do usuário (19/12), depois de ouvir o piloto N6:** a respiração repetida sumiu, mas o
erro de pronúncia mudou de palavra («rack» virou «REC»). Antes de otimizar mais o código, a
prioridade é uma **base de referência boa**. Por isso as fases começam pela gravação e pela
medição dela; as correções A1–A7 vêm depois e só com a autorização que `pendencias.md` já pede.

## O que a pesquisa concluiu

1. **A referência pesa mais que o código, e a qualidade pesa mais que a quantidade.** Os guias
   do VoxCPM, do F5-TTS e dos serviços de clonagem concordam: um trecho curto e limpo de fala
   corrida e expressiva basta; reverberação e ruído não estacionário estragam mais do que a
   falta de minutos. O ganho de «15 min de fala» não está em dar mais áudio ao zero-shot, e
   sim em ter **de onde escolher** a melhor referência por estilo e **onde medir** (trechos
   reservados que nunca servem de prompt). O LoRA continua fora da máquina.
2. **O VoxCPM2 do projeto usa o modo de maior fidelidade** («ultimate cloning»): o mesmo clipe
   como referência e como prompt, com a transcrição exata. Nesse modo o modelo *continua* o
   áudio da referência, então **o começo e o fim do clipe e a exatidão do texto** contam. A
   documentação oficial diz que o transcrito errado é a causa mais comum de som estranho no
   começo ou no fim (documentado para a série 1.x; para a 2 a ressalva é que ele serve para
   alinhar o prompt). **Hipótese a testar, não fato:** uma inspiração no fim do clipe de
   referência pode virar a inspiração do começo das falas. Nenhuma fonte confirma, e o teste é
   barato (fase VD).
3. **A faixa prática do VoxCPM2 é de 5 a 30 s de referência**; o roteiro de 15 a 20 s está
   dentro. O F5-TTS pede menos de ~12 s com ~1 s de silêncio no fim; o XTTS fala em 6 s ou
   mais. Valores diferentes por modelo mostram que o corte é parte do ajuste, não uma regra.
4. **O `denoise` do VoxCPM limpa só a referência**, pode alterar o timbre e baixa um modelo
   (o motor atual o desliga de propósito). Com uma gravação limpa, não é preciso.
5. **Medir objetivamente é padrão e barato:** WER (Whisper), similaridade de locutor (cosseno
   de embeddings de um verificador de locutor, o «SIM-o» do F5-TTS, com WavLM) e naturalidade
   (UTMOS) são as três métricas do protocolo do F5-TTS. Só vale comparar números do mesmo
   modelo verificador e do mesmo conjunto de teste. O teto honesto da similaridade vem de
   **comparar duas gravações reais do próprio usuário**, não de um número de artigo. O MOS
   continua sendo a audição cega do usuário.
6. **Para as correções, o que se faz na prática** (detalhe no relatório da pesquisa):
   - seed derivada por trecho, com nova tentativa só quando uma checagem automática reprova;
   - trechos de ~3–8 s emendados com silêncio explícito (o próprio VoxCPM recomenda dividir o
     texto longo e emendar as ondas, e avisa que entrada muito curta fica fraca);
   - léxico de pronúncia por respelling (o VoxCPM não tem entrada de fonemas que eu tenha
     confirmado), validado de ouvido, porque o Whisper erra «rack» sem que a voz esteja errada;
   - respiração tratada no pós (atenuar a detectada) e, se desejada, um banco de respirações
     reais gravadas, não uma só.

### O que muda no roteiro de gravação

O roteiro de `pendencias.md` já está acima do que os guias pedem (microfone, WAV 48 kHz,
sem processamento, duas leituras, manifesto, cópias novas). Faltam estes pontos, que viram a
fase VA:

| Ponto | Por que |
|---|---|
| **Conjunto de teste reservado:** 20 frases de estilos variados que nunca entram como prompt. | Sem ele não há como medir similaridade e WER do clone contra a voz real. |
| **Segundo teste de similaridade «real × real»:** 2 leituras reais da mesma frase, em momentos diferentes. | Dá o teto da métrica para esta voz e este microfone. |
| **30 s de «room tone»** (sala em silêncio) no começo de cada sessão. | Mede o piso de ruído e alimenta o ruído de sala do pós. |
| **Sessões: 2 ou 3 curtas, no mesmo horário e com a mesma voz**, com 1 referência-âncora (a mesma frase) gravada no começo de cada uma. | A voz muda de dia para dia e cansa; a âncora mostra a deriva. |
| **Cada referência termina limpa:** sem inspiração, estalo de boca ou cauda de ar nos últimos 0,3 s; o texto `.txt` só tem o que foi dito. | O modo de continuação usa o fim do clipe; texto diferente do áudio é a causa mais citada de som estranho. |
| **Estrangeirismos:** 10 palavras cada uma em 3 frases (início, meio e fim), com a pronúncia que o usuário **quer ouvir** marcada no roteiro (ex.: «rack» como «réqui» ou «rrék»). | Dá o léxico (VF) e mostra qual respelling o modelo acompanha. |
| **Cobertura de sons do pt-BR** (vogais nasais, «r» inicial e «rr», «lh», «nh», «x», ditongos, «s» final): checar por script que o roteiro cobre todos. | Evita lacuna em som que o modelo nunca ouviu da voz do usuário. |
| **Níveis:** média da fala entre −23 e −18 dBFS RMS, pico até −6 dBFS (o roteiro já fixa o pico). | Faixa citada por guia de clonagem; evita corte e fala baixa. |
| **Frases curtas de 2 a 3 s e longas de 12 a 15 s** além das de 4 a 15 s. | O compositor passa a pedir trechos de 3 a 8 s; o modelo precisa ouvir esse tamanho. |
| **Reduzir as segundas leituras:** a leitura «um pouco mais forte» só em 40 das 150 frases. | Corta ~25% do tempo de gravação sem perder variedade. |

O resto do roteiro (15 min, 6 estilos, 15 a 20 respirações, pastas, SHA-256, cópias novas)
fica como está.

## Fases

### Fase VA: roteiro de gravação revisado

- Problema: o roteiro atual não tem conjunto de teste, room tone, âncora, regra do fim do clipe,
  cobertura de sons nem pronúncia desejada.
- Solução: atualizar a seção «Roteiro de gravação» com a tabela acima (a edição de
  `pendencias.md` é da coordenação) e gerar, **dentro de `voices/pt-BR/roteiro/`
  (gitignorado)**, o texto das ~150 frases por estilo, com as frases de teste marcadas, as
  palavras estrangeiras sublinhadas e a pronúncia desejada. Um script confere a cobertura de
  sons e a numeração antes de o usuário gravar.
- Arquivos: script em `worker/narration/voicebase/` (`coverage.py`), testes em
  `worker/tests/`, `voices/README.md` (estrutura nova: `roteiro/`, `teste/`, `ancoras/`,
  `ruido-de-sala/`).
- Testes: o script de cobertura acusa um som faltando num roteiro de exemplo (fixture sintética,
  sem texto do usuário).
- Contrato: não. Dependência: nenhuma. Esforço: ~0,5 dia.

### Fase VB: gravação (usuário)

O usuário grava conforme o roteiro. Fora do código. Guardar só em `voices/` e não enviar a
lugar nenhum (`AGENTS.md`). Pode ser feita em partes, começando pelos estilos 1 e 6 (neutro e
anúncio), que servem a quase todas as peças.

### Fase VC: preparo das cópias e do manifesto

- Problema: sem ferramenta, o corte, a conversão para 24 kHz e a conferência são manuais e sem
  registro.
- Solução: comando local `python -m worker.narration.voicebase prepare` que, para cada WAV
  original (48 kHz, 24 bits):
  1. confere o formato, o pico, o clipping, o piso de ruído (pela gravação de sala) e o
     silêncio das pontas;
  2. gera **cópias novas** a 24 kHz mono, cortadas por regra (fim colado na última palavra
     mais ~0,3 s de silêncio, sem inspiração final), sem mexer no original;
  3. rascunha o `.txt` com o Whisper do pipeline (`small`, `pt`) e deixa em «para revisar»;
     só entra no manifesto depois da revisão do texto pelo usuário, palavra por palavra;
  4. grava o manifesto local com SHA-256, duração, níveis e status por arquivo.
- O fim do clipe é decidido pelo teste da fase VD: o comando aceita `--tail-ms` e `--tail-mode`
  (silêncio ou corte seco) para gerar as variantes que o teste compara.
- Arquivos: `worker/narration/voicebase/prepare.py` e `manifest.py`, usando o `audio_post.py`
  que já converte e corta; testes com WAV sintético (tom + ruído).
- Contrato: não. Dependência: VB (só para rodar de verdade). Esforço: ~1 dia.

### Fase VD: medição da base

- Problema: hoje não existe nota objetiva de um clone, só a audição.
- Solução: comando `voicebase evaluate` que, para cada referência candidata:
  1. gera o texto de teste (frases reservadas) com 3 seeds fixas pela **API de narração e a
     fila**, nunca direto no motor (`#fila-recursos`);
  2. calcula, sobre a saída: **WER** com o Whisper do pipeline (mesmo modelo da produção) e
     equivalências configuráveis (9 = nove, para = pra); **duração por palavra** (fala
     apressada ou esticada); **inspirações antes da fala** e **correlação entre começos**
     (a rotina de `medir_voz.py` do piloto N6, hoje fora do Git, passa a ser teste e
     ferramenta); **similaridade de locutor** contra as gravações reais de teste e contra o
     teto real × real, se o usuário autorizar o modelo verificador (decisão 1);
  3. grava um relatório JSON/Markdown em `voices/pt-BR/avaliacao/` (gitignorado), com a
     versão do perfil de voz, do modelo e das métricas.
- Testes: o WER e as métricas de respiração têm teste com áudios sintéticos (os do
  piloto N6 viram fixtures sintéticas equivalentes, nunca a voz do usuário); o motor roda só no
  teste de GPU opcional já usado pela Skill de benchmarks.
- O mesmo comando mede as **hipóteses abertas** da pesquisa com uma referência só variando um
  fator: fim com silêncio × corte seco; fim com inspiração × sem; texto do prompt exato × com
  um erro de uma palavra; 15 s × 25 s; `cfg` 1,7 × 2,0.
- Arquivos: `worker/narration/voicebase/evaluate.py`, `metrics.py`, `docs/index.html#animacao-voz`
  (as métricas e o critério), `skills/clipforge-animation-benchmarks/references/voice-workflow.md`
  (reuso do corpus de 30 frases).
- Contrato: não (mais um perfil de voz por candidata, como já acontece). Dependência: VC.
  Esforço: 1,5 a 2 dias; ~1 min de GPU por variante (`pendencias.md`, A5).

### Fase VE: escolha da referência por estilo

- Problema: o roteiro diz «audição cega», mas o fluxo (nomes aleatórios, planilha de notas,
  decisão por estilo) não está montado para as 6 referências.
- Solução: `voicebase blind` gera os áudios com nomes aleatórios e uma chave guardada à parte,
  e junta as notas do usuário com o relatório da VD. Regra de escolha (a de hoje, com um
  acréscimo): fica, por estilo, a candidata de melhor nota cujo WER e cujas métricas de
  respiração não piorem, **e cuja similaridade não caia mais que uma margem** do teto real ×
  real. Quem ouve: o usuário e, para o critério de adoção do `#animacao-voz` (≥ 3 ouvintes),
  duas pessoas nativas de pt-BR (decisão 2).
- Registrar a aprovação só com as palavras do usuário (`AGENTS.md`); nenhuma aprovação é
  inventada ou resumida.
- Arquivos: `voicebase/blind.py`, `references/voice-workflow.md`. Contrato: não.
  Dependência: VD. Esforço: ~0,5 dia.

### Fase VF: voz por estilo no perfil

- Problema: o perfil guarda **uma** referência (`clone-reference.24k.wav` + `.txt`); as seis não
  entram.
- Solução: a estrutura `voices/pt-BR/referencias/<estilo>-v1.wav` + `.txt` já está no
  roteiro; o perfil de voz passa a aceitar `style` entre as referências disponíveis. Estilo
  por **peça** (sem contrato novo: o estilo vai na requisição da narração) é o primeiro passo;
  estilo por **parágrafo** pede `clipforge.script-import` v3 e fica para depois (decisão do
  usuário já pedida em `pendencias.md`).
- Atenção: o perfil de voz muda (`voicesSha256`), então narrações antigas continuam a mesma
  voz antiga e novas ganham outra; nada migra em silêncio.
- Arquivos: `ClipForge.Api` (perfil de voz e configuração), `worker/narration/gpu_engine.py`
  (`reference` por estilo), `#animacao-voz` e `#contratos` se houver campo novo, Skill
  `clipforge-narration-producer`, testes de API.
- Contrato: aditivo se o estilo for só da requisição; v3 se for por parágrafo. Dependência: VE.
  Esforço: 1,5 a 2 dias.

As fases abaixo são as correções **A1–A7** de `pendencias.md`. Ficam paradas até o usuário
autorizar (decisão 1 de `pendencias.md`) e, pela premissa de 19/12, só depois de VE. VG, VH e VI mexem em arquivos diferentes e podem ir juntas.

### Fase VG: seed por trecho e trechos de 3 a 8 s (A1 e A2)

- Problema (medido no piloto N6): a mesma seed em todos os trechos copia a inspiração (NCC
  0,97); trechos de 1,7 a 2,1 s deixam o modelo instável; o roteiro exige 4 blocos mínimos
  (`invalid_script_sections`); o `composer.py` fixa a pausa em 0 ms; o motor re-semeia cada
  **frase** com a seed do trecho, então duas frases do mesmo trecho ainda repetem o começo.
- Soluções comparadas:

  | Opção | Ganho | Custo e risco |
  |---|---|---|
  | 1. Seed por frase = hash(seed da tomada, parágrafo, frase) | Acaba com a repetição, determinística | Muda todo o áudio das narrações novas: `PipelineVersion` 2 |
  | 2. Opção 1 + segunda tentativa automática só se uma checagem reprovar (duração por palavra fora da faixa, inspiração longa, WER alto) | Menos «palavra bugada» sem ouvir tudo | Mais GPU quando reprova; precisa dos limiares da VD |
  | 3. Várias seeds por trecho e escolher a melhor (best-of-N) | O mais robusto | N vezes a GPU e carga do modelo; fila |

  **Recomendação:** 1 sempre, mais 2 com no máximo 1 nova tentativa. Não faz sentido 3 antes de
  ter as métricas da VD. A seed derivada usa SHA-256 do trio, reduzido ao intervalo aceito
  pelo gerador, para ser estável entre máquinas.
- Trechos: o compositor junta frases consecutivas do mesmo parágrafo até ~3–8 s (cerca de 8 a
  20 palavras a 150 palavras por minuto), pausa de 150 a 300 ms entre frases emendadas e de 400
  a 700 ms entre parágrafos, e o motor passa a gerar o trecho inteiro em uma só chamada.
  O mínimo de 4 blocos do roteiro continua valendo para o formato; peça curta usa blocos com um
  parágrafo cada, juntando por bloco, **sem mudar o contrato**. Relaxar o mínimo só se a Fase
  não bastar, com `script-import` v3.
- Trade-off do trecho maior: menos controle de pausa por frase e mais risco de deriva
  (o VoxCPM avisa de aceleração e zumbido em texto longo), por isso o teto de 8 s.
- Arquivos: `ClipForge.Api` (`NarrationRendering.cs`), `worker/narration/gpu_engine.py` e
  `textprep.py`, compositor do motor de animação, Skill (`narration-api.md`), `#animacao-voz`,
  testes de determinismo.
- Contrato: `PipelineVersion` 2 (perfil); o `script-import` não muda. Dependência: VD (limiares).
  Esforço: 1 a 2 dias.

### Fase VH: pronúncia, léxico e texto (A3)

- Problema: «rack» virou «hack» e depois «REC» no Whisper; reticências provocam hesitação.
  Mas o Whisper não prova erro da voz (o «r» inicial em pt-BR soa [h]).
- Soluções comparadas:

  | Opção | Ganho | Custo e risco |
  |---|---|---|
  | 1. Glossário no roteiro (já existe no `script-import` v2) | Zero código | Fica por peça, não se acumula |
  | 2. Léxico versionado de anglicismos do projeto (arquivo com a grafia de falar, variantes e a escolhida), aplicado pelo `normalize_ptbr.py` | A pronúncia aprovada vale para todas as peças | Algumas horas; cada entrada precisa de audição |
  | 3. Fonemas (IPA/PLS, padrão W3C) | Preciso | O VoxCPM não tem essa entrada que eu tenha confirmado; só vale com outro motor |
  | 4. Verificador de fonemas sobre o áudio | Prova objetiva | Baixa um modelo; ainda não é de ouvido |

  **Recomendação:** 2, alimentado pelas frases dos estrangeirismos gravadas na VB: para cada
  palavra, 2 ou 3 respellings, geração com 3 seeds, o usuário escolhe de ouvido, e a escolha
  entra no léxico com a versão. Regra de texto: sem «…» (trocar por ponto ou vírgula), números
  por extenso (já feito pela normalização).
- Arquivos: `worker/narration/normalize_ptbr.py` e um `lexicon.pt-BR.json` versionado ao lado,
  testes, `#animacao-voz`, Skill. Mudar a normalização muda o áudio das narrações novas, e o
  próprio `normalize_ptbr.py` pede subir o `GpuModelSpec.PipelineVersion`
  (`NarrationWorker.Gpu.cs`), para os perfis antigos deixarem de casar em vez de misturar
  pronúncias. Contrato: não. Dependência: VB e VE. Esforço: meio dia de código mais a audição.

### Fase VI: respiração e cadeia de áudio da narração (A4, A6, A7)

- Problema: a respiração fica perto de −43 dBFS, acima do corte de silêncio (−50), e a cadeia do
  anúncio (redução de ruído, gate, compressor), feita para microfone real, a realça 2 a 4 dB.
- Soluções comparadas:

  | Opção | Ganho | Custo e risco |
  |---|---|---|
  | 1. Atenuar a inspiração detectada antes da fala em 10 a 15 dB, com rampas | Resolve o sintoma; feito no piloto N6 sem mexer na duração, então as palavras do Whisper continuam valendo | Detector pode errar em fala sussurrada |
  | 2. Cortar a inspiração | Silêncio limpo | Pode deixar um começo seco; precisa de fade |
  | 3. Pós com banco de respirações reais baixas (−30 a −40 dB) nos cortes de parágrafo | Naturalidade | O `breathPath` hoje aceita uma só; o banco com 15 a 20 gravadas evita repetição |
  | 4. Perfil de cadeia própria para voz sintética (sem redução de ruído, gate mais baixo) | Não realça a respiração | Perfil novo no anúncio; testar A/B |

  **Recomendação:** 1 como padrão no `audio_post.py` (a rotina do piloto, com os mesmos
  limiares, vira função com teste), 3 só se o usuário quiser respiração artificial, 4 junto.
  A7 (cópia da referência com a respiração do meio atenuada) fica **resolvida pela VC**: se a
  referência nova termina limpa, a cópia é desnecessária, e a VD mede o efeito antes de
  adotar.
- Arquivos: `worker/narration/audio_post.py` (função de detecção e atenuação, `breath_positions`
  usando um banco), a cadeia de voz do anúncio (`skills/clipforge-vertical-ad`), testes
  com áudio sintético, `#animacao-voz`. Contrato: não, mas muda o áudio final: versionar como
  o `finishing`. Dependência: VD. Esforço: meio dia a 1 dia.

### Fase VJ: parâmetros do motor (A5)

- Problema: o `cfg` e os passos de inferência foram escolhidos antes de existir base boa.
- Solução: rodada A/B pela fila, com o corpus de teste da VD: `cfg` 1,5 / 1,7 / 2,0 (o guia
  oficial fala de 1,0 a 3,0, e de 1,5 a 1,6 para texto longo ruidoso), passos 10 / 16 / 20;
  as mesmas 3 seeds; WER, similaridade, respiração e audição cega. O fp16 já é obrigatório
  no ROCm (bf16 não entra). Valor novo cria outro perfil de voz; só vira padrão com
  a decisão do usuário.
- Arquivos: configuração de narração, `voice-results.md`. Contrato: não. Dependência: VE e
  VG. Esforço: ~1 dia (a GPU roda sozinha).

### Fase VK: documentação e Skill

Atualizar `#animacao-voz` (critério de referência, métricas, léxico, perfil por estilo),
`voices/README.md`, a Skill `clipforge-narration-producer` (passo «avaliar a voz») e
`clipforge-animation-benchmarks`, e rodar `scripts/check_skills.py`. Junto de cada fase que
muda comportamento, não ao final.

## Ordem e paralelismo

```
VA ──► VB (usuário) ──► VC ──► VD ──► VE ──► VF
 │                        │
 └─ pode correr junto ────┘     (VC e o código da VD, sem a gravação, com WAV sintético)

VD ──► VG ┐
VB+VE ► VH ├─ juntas, arquivos distintos (motor/compositor × normalização × pós)
VD ──► VI ┘
VE+VG ──► VJ
```

- VC e o código de VD podem ser escritos enquanto o usuário grava, com áudio sintético; só a
  execução real espera VB.
- VG, VH e VI não tocam os mesmos arquivos (VG: compositor, API e motor; VH: normalização e
  léxico; VI: `audio_post.py` e cadeia do anúncio) e rodam juntas depois da autorização.
  Duas delas mexem no texto ou no áudio final, então a primeira narração depois delas
  deve ser comparada com a de antes (`voz-antes` × `voz-depois`).
- Toda geração de teste passa pela API e pela fila da máquina; nunca direto no GPU.

## O que fica de fora

- **LoRA / ajuste fino:** pede ~20 GB de VRAM e não roda na RX 9060 XT nem no ROCm do Windows
  (`pendencias.md`). A gravação já serve para ele no futuro.
- **XTTS-v2 e F5-TTS pt-BR:** entraram na pesquisa só como fonte de boas práticas; estão
  descartados por licença em `#animacao-voz`.
- **`denoise` do VoxCPM e outros modelos que baixam pesos em execução:** o motor segue sem eles.
- **Voz inglesa (Kokoro):** é uma voz pronta, sem clonagem; a normalização inglesa fica como está.
- **Fonemas IPA, verificador de fonemas, best-of-N:** só se as métricas da VD mostrarem que
  as soluções mais simples não bastam.
- **Gravação, geração e audição de áudio:** nada disso foi feito na pesquisa.

## Decisões do usuário antes de começar

1. **Modelos das métricas:** autorizar o download, com SHA-256 fixado e fora do repositório
   (`%USERPROFILE%\.cache\clipforge\`), de um verificador de locutor (o padrão do F5-TTS é
   WavLM) e, se quiser nota de naturalidade, do UTMOS. Sem eles a VD só mede WER, respiração e
   duração, e a similaridade fica de ouvido. Nome, origem e tamanho na hora do pedido.
2. **Quem ouve às cegas:** o critério de adoção do `#animacao-voz` pede ≥ 3 ouvintes nativos
   de pt-BR. Dizer se há duas pessoas dispostas, ou se, para a escolha das referências, vale só o
   usuário (e o critério fica registrado como relaxado).
3. **Respiração artificial (VI):** se o usuário quer o banco de respirações reais baixas nos
   cortes de parágrafo, ou só a atenuação.

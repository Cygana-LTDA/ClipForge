# Melhorias da voz clonada

Plano de 19/12/2026 para a voz pt-BR `voxcpm2:clone-user` (VoxCPM2 clonando o usuário). As ferramentas
da base de voz (VA, VC, VD e VE) foram entregues em 21 e 22/12/2026, e a gravação começou. Este
documento guarda as decisões, o que cada fase entregou e o que falta. O módulo está em
`docs/index.html#animacao-voz`; o uso das ferramentas, em
`skills/clipforge-narration-producer/references/voice-base.md`; o que gravar, em
`docs/roteiro-gravacao-voz.md`; as decisões do usuário, em `docs/pendencias.md`.

**Premissa do usuário (19/12), depois de ouvir o piloto N6:** a respiração repetida sumiu, mas o erro
de pronúncia mudou de palavra. A prioridade é uma base de referência boa; as correções A1 a A7 vêm
depois e só com a autorização dele.

## O que a pesquisa concluiu

1. **A referência pesa mais que o código, e a qualidade pesa mais que a quantidade.** Um trecho curto
   e limpo de fala corrida basta. Gravar mais serve para ter de onde escolher e onde medir.
2. **O motor continua o áudio da referência** (o mesmo clipe como referência e como prompt, com a
   transcrição exata). Por isso contam o começo e o fim do clipe e a exatidão do texto. Que uma
   inspiração no fim da referência vire a do começo das falas é hipótese a testar, não fato.
3. A faixa prática é de 5 a 30 s de referência.
4. O `denoise` do VoxCPM pode alterar o timbre e baixa um modelo: fica desligado.
5. **Só se comparam números da mesma métrica e do mesmo conjunto de teste.** O teto da similaridade
   vem de comparar duas gravações reais da própria voz, não de um artigo.
6. O Whisper erra «rack» sem que a voz esteja errada: pronúncia se decide de ouvido.

## O que está errado na narração de hoje

Medido no piloto do Cenário 3D, sem audição. É o que as correções A1 a A7 atacam.

- **A respiração repetida tem causa.** Todos os trechos usam a mesma seed, e o motor volta a ela a cada
  frase. Quando o modelo inspira antes de falar, a inspiração sai idêntica (correlação de 0,97 a 0,98
  entre começos).
- **Trechos curtos demais.** O compositor cria um parágrafo por frase, sem pausa. Trechos de 1,7 a
  2,1 s deixam o modelo instável, e é daí que vêm as palavras erradas.
- **Nada tira a respiração depois.** Ela fica perto de −43 dBFS e o corte de silêncio atua abaixo de
  −50. A cadeia de voz do anúncio, feita para microfone real, ainda a realça de 2 a 4 dB.
- **Texto.** As reticências provocam hesitação, e estrangeirismos não têm tratamento.

## Situação das fases

| Fase | O que é | Entrega |
|---|---|---|
| VA | Roteiro de gravação e conferência dos sons | `e7fd7db`, `d25c12b`, `bab0d75`, `8e07be8` |
| VB | Gravação, pelo usuário | parcial: neutro completo, Anúncio 01 a 08 e duas referências |
| VC | Preparo das cópias e do manifesto | `3217d35`; importação da sessão em `0cd5c79`, `3c0c21c`, `de72c07` |
| VD | Medição da base | `754a3ad`, `dcaceb9`; nunca rodou com a API e a GPU de verdade |
| VE | Audição cega | `f727ce8`, `43744f6`; falta a escolha |
| VF | Voz por estilo no perfil | não feita |
| VG | Seed por trecho e trechos de 3 a 8 s (A1, A2) | não feita |
| VH | Pronúncia, léxico e texto (A3) | não feita |
| VI | Respiração e cadeia de áudio (A4, A6, A7) | não feita |
| VJ | Parâmetros do motor (A5) | não feita |
| VK | Documentação e Skill | junto de cada fase |

## Fases entregues: decisões e limites

- **VA.** O texto das frases fica em `voices/pt-BR/roteiro/`, fora do Git. O script confere a cobertura
  dos sons do pt-BR pela escrita, não pelo áudio.
- **VC.** O original nunca é alterado. A cópia de 24 kHz termina colada na última palavra, com cerca de
  0,3 s de silêncio e sem inspiração. O texto rascunhado pelo Whisper só entra no manifesto depois da
  revisão do usuário.
- **VD.** A geração passa sempre pela API de narração e pela fila. Mede WER, duração por palavra,
  inspiração antes da fala e correlação entre começos. A similaridade de locutor só existe se um
  verificador for ligado, e nenhum está.
- **VE.** Os áudios saem com nomes aleatórios e a chave fica à parte. A aprovação é registrada só com as
  palavras do usuário.
- O critério de adoção de `#animacao-voz` pede três ouvintes nativos ou mais.

## Correções A1 a A7 (esperam o OK do usuário)

| # | Mudança | Ganho | Custo | Fase |
|---|---|---|---|---|
| A1 | Seed por frase, derivada da seed da tomada, do parágrafo e da frase. | Acaba com as respirações copiadas; continua reproduzível. | Poucas horas; `PipelineVersion` 2. | VG |
| A2 | Trechos de 3 a 8 s de fala e pausa de 400 a 700 ms entre parágrafos. | Trechos estáveis, menos palavras erradas. | 1 a 2 h. | VG |
| A3 | Sem «…» no roteiro; léxico pt-BR de estrangeirismos. | Menos hesitação, pronúncia controlada. | Algumas horas. | VH |
| A4 | Atenuar de 10 a 15 dB a inspiração antes da fala. | Trata o sintoma. | Meio dia, sem GPU. | VI |
| A5 | Rodada de parâmetros (`cfg`, passos) com 3 seeds, audição cega e WER. | Mais nitidez e menos falhas. | Cerca de 1 min de GPU por variante; cria outro perfil. | VJ |
| A6 | Cadeia de voz própria para narração sintética no anúncio. | Respiração não realçada. | 1 a 2 h. | VI |
| A7 | Cópia da referência com a respiração do meio atenuada. | Desnecessária se a referência nova terminar limpa. | Mínimo; cria outra voz. | VI |

A1, A2 e A3 juntas resolvem o grosso.

## Fases a fazer

### VF: voz por estilo no perfil

O perfil guarda uma referência só. Passa a aceitar as de `voices/pt-BR/referencias/<estilo>-v1`.
Primeiro por **peça**: o estilo vai na requisição da narração, sem contrato novo. Por **parágrafo** pede
`clipforge.script-import` v3 e fica para depois. O perfil muda (`voicesSha256`), então a narração
antiga continua com a voz antiga e nada migra em silêncio.

Arquivos: configuração de narração na API, `worker/narration/gpu_engine.py`, `#animacao-voz`,
`#contratos` se houver campo novo, Skill `clipforge-narration-producer`. Depende da VE. Esforço: 1,5 a
2 dias.

### VG: seed por trecho e trechos de 3 a 8 s (A1 e A2)

- Seed por frase com SHA-256 do trio (seed da tomada, parágrafo, frase), reduzido ao intervalo do
  gerador.
- Uma nova tentativa, no máximo, quando uma checagem reprova: duração por palavra fora da faixa,
  inspiração longa ou WER alto. Gerar várias e escolher a melhor só se isso não bastar.
- O compositor junta frases do mesmo parágrafo até 8 s (acima disso o modelo pode derivar), com pausa
  de 150 a 300 ms entre frases emendadas. O motor gera o trecho numa chamada só.
- O mínimo de 4 blocos do roteiro continua valendo, sem mudar o contrato.

Arquivos: `NarrationRendering.cs`, `gpu_engine.py`, `textprep.py`, compositor do motor, Skill,
`#animacao-voz`. Depende da VD, para os limites. Esforço: 1 a 2 dias.

### VH: pronúncia, léxico e texto (A3)

Léxico versionado (`lexicon.pt-BR.json`), aplicado pelo `normalize_ptbr.py`. Para cada palavra: duas ou
três grafias, três seeds, e o usuário escolhe de ouvido. O glossário por peça já existe no
`script-import` v2. Fonemas ficam de fora: não confirmei essa entrada no VoxCPM. Mudar a normalização
muda o áudio novo, então sobe o `PipelineVersion`.

Arquivos: `worker/narration/normalize_ptbr.py`, `NarrationWorker.Gpu.cs`, testes, Skill. Depende da VB
e da VE. Esforço: meio dia, mais a audição.

### VI: respiração e cadeia de áudio (A4, A6 e A7)

Atenuar a inspiração detectada antes da fala, com rampas e sem mudar a duração (as palavras do Whisper
continuam valendo), e um perfil de cadeia sem redução de ruído e com gate mais baixo no anúncio.
Respiração real nos cortes de parágrafo só se o usuário quiser; hoje o `breathPath` aceita um arquivo,
e repetir o mesmo se nota.

Arquivos: `worker/narration/audio_post.py`, cadeia de voz do anúncio, testes com áudio sintético,
`#animacao-voz`. Depende da VD. Esforço: meio dia a 1 dia.

### VJ: parâmetros do motor (A5)

Rodada pela fila com o conjunto de teste da VD: `cfg` 1,5, 1,7 e 2,0; passos 10, 16 e 20; as mesmas três
seeds. O fp16 é obrigatório no ROCm. Valor novo cria outro perfil e só vira padrão por decisão do
usuário. Depende da VE e da VG. Esforço: cerca de 1 dia.

**Ordem:** VB → VE → VF. VG, VH e VI mexem em arquivos diferentes e podem ir juntas depois da
autorização. VJ por último.

## Sobras da implementação de 21 e 22/12/2026

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S1 | Para ouvir a voz nova pelo caminho oficial, a API exige uma produção com briefing, pesquisa e roteiro aprovados. | Um tipo de narração de teste, sem produção, que nunca entra numa peça. | API de narração, `evaluate.py` | resposta «gerar direto» ou «caminho oficial» |
| S2 | A referência é uma só, fixada na configuração; comparar candidatas pede trocar o arquivo. | Referência por requisição, com `referenceSha256` no catálogo de vozes. | API, `gpu_engine.py` | junto da VF |
| S3 | O verificador de locutor não está ligado (`embedder=None`). | Ligar o modelo que o usuário autorizar, com pesos fixados por SHA-256. | `evaluate.py`, `metrics.py` | autorização do download |
| S4 | Os limites de fala e de inspiração não foram calibrados com voz real. | Ajustar com as gravações e subir `METRICS_VERSION`. | `analysis.py`, `metrics.py` | textos conferidos |
| S5 | Uma tomada longa com várias frases não é dividida. | Cortar pelas palavras do Whisper, com o texto do roteiro como guia. | `prepare.py` | mais gravações |
| S6 | O corte supõe que a primeira e a última palavra foram reconhecidas; se uma some, o corte erra. | Comparar com o texto do roteiro e recusar com mensagem. | `prepare.py`, `importer.py` | nenhuma |
| S7 | `prepare --whisper` transcreve um arquivo por vez e recarrega o modelo. | Usar o `transcribe_batch.py`, como a importação da sessão. | `prepare.py` | nenhuma |
| S8 | As respirações isoladas ainda não têm uso no motor. | Banco de respirações da VI. | `audio_post.py` | decisão da VI |
| S9 | Não se sabe se o filtro de ruído do microfone estava ligado nem o quanto ele muda a voz. | Gravar a mesma frase com e sem o filtro e comparar. | nenhum | gravação nova |
| S10 | Os formatos locais da base de voz estão só em `#animacao-voz`, não em `#contratos`. | Deixar assim enquanto nenhum outro módulo os ler. | nenhum | nenhuma |

### A conferir com trabalho real

- `evaluate` com a API e a GPU; `prepare --whisper` com gravação real.
- WAV exportado do Audacity; a página do `blind make` aberta num navegador.
- O caminho das «melhorias de áudio» do Windows citado no roteiro de gravação.
- Cobertura de sons: conferida só pela escrita.

## O que fica de fora

- **LoRA:** pede cerca de 20 GB de VRAM e não roda na RX 9060 XT nem no ROCm do Windows. A gravação já
  serve para ele no futuro.
- **XTTS-v2 e F5-TTS pt-BR:** descartados por licença em `#animacao-voz`.
- **Modelos que baixam pesos em execução**, o `denoise` do VoxCPM entre eles.
- **Voz inglesa (Kokoro):** é uma voz pronta, sem clonagem.
- **Fonemas, verificador de fonemas e várias tentativas por trecho:** só se as medidas da VD mostrarem
  que o simples não basta.

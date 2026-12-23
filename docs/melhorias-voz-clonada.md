# Voz clonada: o que falta

Só o que ainda não foi implementado na voz pt-BR `voxcpm2:clone-user` (VoxCPM2 clonando o usuário). O que está pronto
está descrito em `docs/index.html#animacao-voz` e em
`skills/clipforge-narration-producer/references/voice-base.md`; as decisões do usuário, em `docs/pendencias.md`.
Quando um item for feito, apague-o aqui no mesmo commit; quando não sobrar nenhum, apague o
arquivo. A numeração não é refeita, porque `docs/pendencias.md` cita os itens pelo número: um número que falta já foi
feito ou descartado.

**Premissa do usuário (19/12), depois de ouvir o piloto N6:** a respiração repetida sumiu, mas o erro de pronúncia mudou
de palavra. A prioridade é uma base de referência boa; as correções A1 a A7 vêm depois e só com a autorização dele.

## O que falta da gravação e da escolha

- **Gravação (VB), pelo usuário:** a amostra neutra 07 de novo, Anúncio 08 (o «link» do fim saiu fraco: ouvir e
  regravar se não der para entender), Anúncio 09 a 25, as leituras mais fortes, as Sessões 2 e
  3 e as respirações. O roteiro está em `docs/roteiro-gravacao-voz.md`.
- **Escolha às cegas (VE):** os quatro pares estão prontos para ouvir (`docs/pendencias.md`, «Voz clonada»). O critério
  de adoção pede três ouvintes nativos ou mais.
- **Medição pela API (VD):** `evaluate` nunca rodou com a API e a GPU de verdade.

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

**Ordem:** gravação e escolha da voz → VF. VG, VH e VI mexem em arquivos diferentes e podem ir juntas depois da
autorização. VJ por último.

## Itens em aberto

| # | Problema | Solução proposta | Arquivos | Dependência |
|---|---|---|---|---|
| S1 | Para ouvir uma voz nova pelo caminho oficial, a API exige uma produção com briefing, pesquisa e roteiro aprovados. A comparação de 22/12 foi gerada direto, por `clone_audition.py`. | Um tipo de narração de teste, sem produção, que nunca entra numa peça. | API de narração, `evaluate.py` | nenhuma |
| S2 | A referência é uma só, fixada na configuração; comparar candidatas pede trocar o arquivo. | Referência por requisição, com `referenceSha256` no catálogo de vozes. | API, `gpu_engine.py` | junto da VF |
| S3 | O verificador de locutor (ECAPA ou WavLM) não está ligado (`embedder=None`), e não há nota de naturalidade (UTMOS). | Ligar os modelos que o usuário autorizar, com pesos fixados por SHA-256. | `evaluate.py`, `metrics.py` | autorização do download |
| S4 | Os limites de fala e de inspiração não foram calibrados com voz real. | Ajustar com as gravações e subir `METRICS_VERSION`. | `analysis.py`, `metrics.py` | nenhuma |
| S5 | Uma tomada longa com várias frases não é dividida. | Cortar pelas palavras do Whisper, com o texto do roteiro como guia. | `prepare.py` | mais gravações |
| S6 | O corte supõe que a última palavra foi reconhecida; se ela some, o corte erra. A importação já confere a primeira palavra, e o preparo avisa quando o texto diverge. | Recusar com mensagem quando faltar a última. | `prepare.py`, `importer.py` | nenhuma |
| S7 | `prepare --whisper` transcreve um arquivo por vez e recarrega o modelo. | Usar o `transcribe_batch.py`, como a importação da sessão. | `prepare.py` | nenhuma |
| S8 | As respirações isoladas ainda não têm uso no motor. | Banco de respirações da VI. | `audio_post.py` | decisão da VI |
| S9 | Não se sabe se o filtro de ruído do microfone estava ligado nem o quanto ele muda a voz. | Gravar a mesma frase com e sem o filtro e comparar. | nenhum | gravação nova |
| S11 | A audição descarta fala boa quando o Whisper a escreve de outro jeito («9h30» no lugar de «nove e meia»). | `clone_audition.py` aceitar a lista de grafias equivalentes que a medição já aceita. | `clone_audition.py` | nenhuma |
| S12 | As gravações da sessão 1 e a importação só existem em `artifacts/`, fora do Git e fora de `voices/`. | Com a autorização dele, copiar para `voices/pt-BR/`, conferir por SHA-256 e só depois pensar em limpar a origem. | `voices/pt-BR/` (nunca no Git) | autorização |
| S13 | A voz clonada do usuário é a voz padrão do programa em pt-BR: sai na tela de narração e na API quando ninguém escolhe. A Skill de animação já só a usa a pedido dele. | Se ele confirmar: sem padrão em pt-BR, com a escolha obrigatória na tela e erro claro na API. | `NarrationWorker.cs` (`Narration:DefaultVoices`), `frontend/src/ProductionNarrationPanel.tsx`, `narration-api.md` | resposta do usuário |

### A conferir com trabalho real

- `evaluate` com a API e a GPU; `prepare --whisper` com gravação real.
- WAV exportado do Audacity; a página do `blind make` aberta num navegador.
- O caminho das «melhorias de áudio» do Windows citado no roteiro de gravação.

## O que fica de fora

- **LoRA:** pede cerca de 20 GB de VRAM e não roda na RX 9060 XT nem no ROCm do Windows. A gravação já
  serve para ele no futuro.
- **XTTS-v2 e F5-TTS pt-BR:** descartados por licença em `#animacao-voz`.
- **Modelos que baixam pesos em execução**, o `denoise` do VoxCPM entre eles.
- **Voz inglesa (Kokoro):** é uma voz pronta, sem clonagem.
- **Fonemas, verificador de fonemas e várias tentativas por trecho:** só se as medidas da VD mostrarem
  que o simples não basta.

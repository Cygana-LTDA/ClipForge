---
name: clipforge-narration-producer
description: Gera e retoma jobs locais de narração no ClipForge (Kokoro em inglês; Qwen3-TTS e VoxCPM2 na GPU, inclusive pt-BR). Use para criar perfis de voz, sintetizar um roteiro aprovado, regenerar parágrafos, ouvir uma voz num teste sem produção e preparar a audição humana de trechos e do áudio completo.
metadata:
  version: "1.13.0"
  requests: "narra esse roteiro; quero ouvir outra voz; refaz esse parágrafo da narração; que vozes a gente tem?; a voz falou essa palavra errado"
  creates: "no: lê um roteiro pronto; voz, estilo de fala e ritmo vêm da ficha do canal"
  why-own-skill: "Não é capítulo de clipforge-sound-and-music: aqui modelos de voz geram a fala, com perfis, revisões, transcrição e aceite humano."
---

# Produzir narração no ClipForge

Use a [referência da API e do navegador](references/narration-api.md). Para gravar, medir ou trocar a referência da voz clonada, siga a [base de referência](references/voice-base.md). Fixe a instância local e o ID da produção. Consulte estado, roteiro efetivamente aprovado, catálogo, perfis, revisões e jobs. A revisão histórica de roteiro e uma aprovação factual ou editorial antiga não liberam síntese.

Regras que não mudam (motores e voz em `docs/index.html#animacao-voz`; configuração em `docs/index.html#configuracao`):

- Os motores (Kokoro na CPU; Qwen3-TTS e VoxCPM2 na GPU ROCm) rodam só com pesos locais fixados e conferidos por SHA-256. Nunca baixe modelo durante um job; o venv e os pesos ficam em `%USERPROFILE%\.cache\clipforge\` (o repositório está no OneDrive), instalados por `scripts/setup-narration.ps1` com o OK do usuário.
- A referência da voz do usuário fica só em `voices/pt-BR/clone-reference.24k.wav` e `.txt`, ignorada pelo Git: nunca a copie, mova, faça commit ou push.
- **A voz clonada é de uma pessoa, o usuário.** Ela só narra, mesmo num teste, quando **ele** pede, para um vídeo dele. Para outro canal ou cliente, não a ofereça como padrão nem deixe a API escolhê-la por falta de `voice`: mostre as vozes disponíveis.
- A transcrição Whisper da revisão publicada (inglês: o modelo e o idioma do `Worker`; pt-BR: `pt`, com `Narration:Transcription:PortugueseModel`, o `medium` já instalado ou o `small`), não o texto do roteiro, é a autoridade temporal das cenas e legendas.

**Só para ouvir uma voz** ou comparar vozes com algumas falas, use o [teste de voz](references/narration-api.md#teste-de-voz-sem-produção): não precisa de produção nem de roteiro aprovado, e o resultado nunca entra numa peça. Os passos abaixo são para a narração de um vídeo.

**O que ela não faz.** As vozes são uma lista fechada, a de `GET /narration-models`: não há comando nem tela para acrescentar uma, e voz nova é mudança de código. Nas vozes com estilo, um `style` diferente muda o jeito da mesma voz; outra `seed` muda a tomada. Para comparar candidatas antes de pedir uma voz nova, use o [teste cego dos benchmarks](../clipforge-animation-benchmarks/references/voice-workflow.md). Voz de pessoa real só com a gravação e o sim dela, e nunca a partir de áudio de um serviço que proíba isso. Canto e efeito na voz são da [Skill de som](../clipforge-sound-and-music/SKILL.md), que diz o que existe.

1. Se a síntese precisar de perfil, mostre modelo, versão, voz, idioma, velocidade e, nas vozes de GPU, seed e estilo. Reaproveite o perfil compatível ou crie o perfil autorizado. A voz, o estilo e a velocidade são do canal: use os da ficha dele ([onde fica](../../canais/README.md#a-ficha)) ou ofereça as vozes do catálogo com uma amostra curta (o teste de voz a gera). Diga qual sai sem escolha: sem `modelId` e `voice` a API usa a voz padrão do idioma (`voxcpm2:clone-user` em pt-BR, Kokoro `am_michael` em inglês), então, se o vídeo não é do usuário, envie sempre a voz escolhida. Voz indisponível ou sem modelo instalado: informe a dependência que o erro descreve e pare antes de enviar o job.
2. Em `dry-run` consulte a prévia do job. Confira IDs de roteiro, perfil e narração-base, parágrafos pedidos e contagens estimadas de renderização e reuso. Para regenerar, relacione IDs de parágrafo do roteiro aos trechos da revisão atual. Fixe o mesmo roteiro e perfil e selecione apenas os parágrafos pedidos.
3. Em `apply` guarde rota, payload, chave e `requestId` antes de chamar a API. Use `actor.requestId` igual à `Idempotency-Key` e inclua `actor.agentRunId`, `actor.skill=clipforge-narration-producer` e `actor.skillVersion` com o `metadata.version` do cabeçalho deste arquivo, lido na hora. Leia o estado para conferir auditoria e ID de perfil ou job.
4. Acompanhe o job persistido. Após interrupção, procure seu ID no estado e no histórico. Se a resposta se perdeu, reenvie a mesma intenção com a mesma chave. Para um job finalizado com erro ou cancelamento, confira a causa e estado corrente antes de iniciar uma nova tentativa autorizada com outra chave.
5. Depois do job de narração, a API enfileira sozinha a transcrição Whisper do WAV master (`transcript.status` da revisão: `queued`, `running`, `completed`, `failed`, `cancelled` ou `missing`). Aguarde `completed` e guarde `transcript.transcriptRevisionId`: é a transcrição que um documento de animação cita em `audio.narration`, e os índices e tempos de `GET /revisions/{revisionId}/transcript` são a autoridade temporal das cenas e legendas. Compare as palavras com o roteiro para medir o WER, sem corrigir tempos à mão. Se a transcrição falhou, foi cancelada ou a revisão é anterior a ela, peça uma nova com `POST /revisions/{revisionId}/transcription`.
6. Leia a revisão materializada após conclusão. Compare IDs de parágrafo e hashes do áudio anterior e atual. Abra **Narração** em `/production/{id}` e entregue ao operador os trechos que precisam de audição, o WAV combinado e os desvios conhecidos. Pare antes de registrar decisão. Após o operador agir, consulte a API. Uma revisão final efetiva depende da aprovação humana dos trechos e da narração completa.

Relate produção, roteiro, perfil (motor, voz, seed), job e revisão, transcrição (ID, modelo, palavras, WER), trechos regenerados e reutilizados, duração, loudness, pico e gate seguinte. Se a execução ficar parcial, indique o estado observado e o ID exato para retomada.

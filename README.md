# ClipForge

Aplicativo local para Windows que transforma vídeos longos em cortes verticais. O MVP importa arquivos ou baixa vídeos autorizados do YouTube com yt-dlp, valida a mídia, transcreve com Whisper local, permite definir um intervalo manual e renderiza um MP4 9:16 com áudio e legendas.

Nenhuma API paga, telemetria ou hospedagem é necessária. Depois que dependências e o modelo forem baixados, o fluxo funciona sem internet.

## Requisitos

- Windows 10/11
- .NET SDK 10
- Node.js 22 ou superior
- Python 3.12
- FFmpeg e ffprobe no `PATH`
- Deno 2 ou superior no `PATH` (recomendado para o yt-dlp); Node.js também é aceito como fallback
- Ollama com `qwen3.5:4b` para a seleção local da Fase 2B; o fluxo manual continua disponível sem ele

Na máquina de desenvolvimento atual foram instalados .NET SDK 10.0.403 e Python 3.12.10. O FFmpeg 9 e o Node 26 já estavam disponíveis.

## Preparação

Abra um novo PowerShell após instalar runtimes e execute na raiz:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\setup.ps1
```

O script cria `.venv`, instala `faster-whisper`, PyAV compatível, `yt-dlp[default]` (incluindo `yt-dlp-ejs`) e pytest, restaura NuGet e instala os pacotes npm. O modelo Whisper `small.en` (aproximadamente 464 MB no cache) é baixado na primeira transcrição.

Instalação recomendada das dependências externas no Windows:

```powershell
winget install --id DenoLand.Deno --source winget
winget install --id Gyan.FFmpeg --source winget
winget install --id Ollama.Ollama --source winget
ollama pull qwen3.5:4b
```

O ClipForge executa o yt-dlp por `python -m yt_dlp`, evitando bloqueios do Windows Application Control sobre o launcher `yt-dlp.exe`. A tela de importação mostra o diagnóstico de yt-dlp, FFmpeg, ffprobe e runtimes JavaScript. Se Deno não estiver disponível, o backend seleciona Node explicitamente.

### Provedor local Ollama

A configuração fica na seção `Ollama` de `backend/src/ClipForge.Api/appsettings.json`.
O padrão usa `http://127.0.0.1:11434`, `qwen3.5:4b`, contexto de 8.192 tokens,
temperatura zero e raciocínio separado desativado. O endpoint
`GET /api/highlights/provider` informa se o servidor responde, quais modelos
estão instalados e se o modelo configurado está disponível.

O provider envia o JSON Schema v2 fechado ao Ollama, aceita somente o conteúdo
JSON exato e tenta uma única regeneração com erros determinísticos. Receitas e
elementos editoriais seguem a rubrica versionada; evidências são intervalos de
palavras cujo texto é materializado localmente, portanto o modelo não pode
inserir uma fala inventada nesse campo. Uma segunda resposta inválida falha
somente aquele chunk. Consulte [docs/OLLAMA.md](docs/OLLAMA.md).

### Fila e persistência de análise

A Fase 2C persiste `AnalysisRun`, checkpoints `AnalysisChunk` e
`ClipCandidate` sem duplicar a transcrição. `POST /api/projects/{id}/analyses`
cria ou reutiliza uma execução idempotente; `GET /api/analyses/{id}` acompanha
o estado e `GET /api/analyses/{id}/candidates` retorna os candidatos e informa
se ainda pertencem à revisão atual. O job de análise usa o mesmo consumidor
único de transcrição, render e download, retoma somente chunks pendentes e
propaga cancelamento ao Ollama.

O fingerprint fixa revisão, transcript, modelo/configuração, chunking,
`highlight-v3`, `narrative-rubric-v1`, JSON Schema v2, política, rubricas,
receitas, pesos e limiares do ranking. Respostas brutas são descartadas após
validação; ficam somente candidatos validados, erros
sanitizados e métricas de tokens/duração. A revisão visual e a promoção para
`Clip` são explícitas na interface e nunca acontecem durante a análise.

### Ranking editorial explicável

A Fase 2D executa o ranking depois do refinamento e da deduplicação. O request
de análise aceita `auto`, `podcast_interview`, `tutorial`, `vlog`, `stream`,
`sport` ou `generic`; uma escolha manual sempre prevalece, enquanto `auto`
persiste apenas uma sugestão substituível. A política `editorial-ranking-v1`
combina os sete scores estruturados do Ollama, coerência narrativa e sinais
medidos localmente, produz uma nota absoluta de 0 a 10, registra componentes e
motivos de rejeição e seleciona no máximo o Top N solicitado. A nota expressa
potencial editorial, não probabilidade de viralização.

Duração, cobertura/densidade de fala, confiança, pausas e repetição textual
são calculadas da revisão imutável. Quando existe áudio, o FFmpeg extrai uma
representação mono de 8 kHz uma única vez, calcula RMS em janelas de 100 ms e
persiste somente o envelope normalizado em
`data/projects/{id}/analysis/audio-signals-v1.json`. Falha ou ausência do sinal
acústico apenas repondera os componentes disponíveis. Política, rubricas,
receitas, limiares, pesos e versão dos sinais fazem parte do fingerprint.

### Revisar e transformar candidatos em cortes

A Fase 2E adiciona ao projeto uma área de seleção local. Escolha o tipo de
conteúdo e o Top N para iniciar ou reutilizar uma análise; depois consulte o
histórico, a nota editorial, seus componentes e pesos, evidências literais,
motivos de descarte e o estado de deduplicação. Candidatos de revisões antigas
continuam visíveis para auditoria, mas não podem ser promovidos.

O botão de preview posiciona e limita o player do vídeo original, sem criar um
render. Ajustes de início e fim são encaixados pelo backend em palavras reais da
mesma `TranscriptRevision`. Aprovar ou rejeitar apenas persiste a decisão do
revisor. **Transformar em corte** cria de forma idempotente um único `Clip`
`draft`; renderização, SRT, preview vertical e download continuam nas ações já
existentes da Fase 1. O formulário manual de cortes permanece disponível mesmo
sem Ollama.

### Benchmark editorial da Fase 2F

O harness local usa o mesmo provider, prompt, schema, chunking, refinamento,
deduplicação e ranking do aplicativo. O manifesto de exemplo compara
`qwen3.5:4b`, `qwen3:8b` e `gemma3:4b` no mesmo corpus:

```powershell
dotnet run --project backend/tools/ClipForge.Benchmark -- `
  run docs/PHASE2F_BENCHMARK.example.json `
  data/benchmarks/phase2f-calibrated/results.json
```

O comando gera resultados e um pacote cego em `data/benchmarks/phase2f-calibrated/`.
Depois de preencher os cinco campos editoriais de cada item, agregue as
métricas com:

```powershell
dotnet run --project backend/tools/ClipForge.Benchmark -- `
  score data/benchmarks/phase2f-calibrated/blind-review.json `
  data/benchmarks/phase2f-calibrated/review-score.json
```

A repetição calibrada reduziu as falhas de 17/18 para 6/18 chunks sem aceitar
candidatos inválidos. `qwen3.5:4b` atingiu 71,4% de precisão mas 71,4% de
boundaries; `qwen3:8b` cobriu 6/6 chunks porém teve 45,5% de precisão;
`gemma3:4b` produziu somente um item. O corpus continua limitado a uma fonte,
portanto o gate editorial falhou e a Fase 2G permanece bloqueada. Consulte
[docs/PHASE2F.md](docs/PHASE2F.md).

## Executar

```powershell
.\scripts\start.ps1
```

Abra [http://127.0.0.1:5173](http://127.0.0.1:5173). A API usa `http://127.0.0.1:5187` e aceita CORS somente de `localhost`/`127.0.0.1`.
O script compila a API em `%TEMP%\ClipForge-run-artifacts`, evitando bloqueios do Windows Defender Application Control sobre DLLs geradas dentro do OneDrive.

### Importar do YouTube

1. Clique em **Importar vídeo** e escolha **URL do YouTube**.
2. Cole uma URL de vídeo. A consulta usa `--dump-single-json --skip-download`, portanto não baixa a mídia.
3. Confira título, canal, duração e thumbnail; escolha a resolução máxima e confirme a autorização de uso.
4. Acompanhe percentual, bytes, velocidade, ETA e etapa. O botão **Cancelar download** encerra o processo e remove arquivos parciais.

O arquivo final fica em `data/projects/{id}/source.mp4` e entra automaticamente no mesmo pipeline de ffprobe, transcrição e geração de clips usado pelo upload. O ClipForge usa o ID canônico do vídeo para impedir importações duplicadas. Consulte [docs/YOUTUBE.md](docs/YOUTUBE.md) para contratos, atualização e solução de problemas.

### Configuração de transcrição

O perfil padrão atual é otimizado para o computador de desenvolvimento: inglês fixo, 10 threads de CPU, lote 8, `small.en/int8`, VAD e timestamps por palavra. As opções ficam em `backend/src/ClipForge.Api/appsettings.json`.

Projetos já transcritos exibem o botão **Retranscrever**. A versão anterior permanece disponível durante o processamento e é substituída somente quando o novo worker termina com sucesso.

Para desenvolvimento em terminais separados:

```powershell
dotnet run --artifacts-path "$env:TEMP\ClipForge-run-artifacts" --project backend/src/ClipForge.Api
```

```powershell
Set-Location frontend
npm run dev -- --host 127.0.0.1
```

## Testes

```powershell
dotnet test ClipForge.slnx --artifacts-path "$env:TEMP\ClipForge-test-artifacts"
.\.venv\Scripts\python.exe -m pytest worker/tests -q
Set-Location frontend
npm run build
```

Os testes de mídia criam vídeos sintéticos com FFmpeg; nenhum material protegido é usado.
Os testes do módulo YouTube usam um executor simulado para validar URLs, JSON de metadados/progresso, erros e cancelamento sem depender da rede. O teste manual documentado em `docs/YOUTUBE.md` usa a URL solicitada pelo projeto.
Os testes do núcleo determinístico usam fixtures locais modernas e legadas, sem
banco, FFmpeg, Whisper, Ollama, rede ou processos externos. Eles incluem um
golden de sobreposição no qual uma história começa numa janela e termina na
seguinte, além do contrato JSON estrito documentado em
[docs/CANDIDATE_CONTRACT.md](docs/CANDIDATE_CONTRACT.md).
Os testes do provider usam um servidor HTTP simulado e cobrem JSON estruturado,
reparo, cancelamento, timeout, servidor desligado, modelo ausente, falta de
memória e respostas interrompidas sem depender do Ollama instalado.
A regressão atual totaliza 180 testes .NET (86 API + 89 núcleo + 5 protocolo
de benchmark), além de 5 testes Python; ela inclui cancelamento durante e entre
chunks, retomada, fingerprints, preservação de revisão, promoção idempotente,
render com/sem áudio e legendas e validação mensurável do corpus editorial.
O diretório temporário de artefatos reduz bloqueios do Windows Application Control sobre DLLs de teste. Dependendo da política ativa do Defender, DLLs xUnit recém-geradas ainda podem ser bloqueadas mesmo em `%TEMP%`; isso não indica erro de compilação ou da aplicação.

## Dados locais

- `data/projects/`: fontes importadas e transcrições
- `data/exports/`: MP4 e SRT dos cortes
- `data/database/clipforge.db`: projetos, revisões, análises, candidatos,
  cortes e jobs
- `%USERPROFILE%\.cache\huggingface\hub`: pesos do Whisper

Vídeos, banco, cache, ambiente virtual e builds estão ignorados pelo Git.

## Limitações do MVP

- Processamento por CPU e uma tarefa pesada por vez.
- A análise por LLM possui fila, persistência, ranking explicável, revisão e
  promoção no frontend; a calibração recuperou cobertura, mas qualidade,
  boundaries e diversidade ainda bloqueiam a Fase 2G.
- Enquadramento usa imagem completa sobre fundo desfocado; ainda não há detecção de rosto.
- O perfil atual força inglês; ainda não há seletor de idioma/modelo no frontend.
- Nomes próprios ainda podem exigir correção; o campo opcional de contexto/hotwords está planejado.
- MOV/MKV são importados pelo backend, mas a reprodução do original depende do suporte do navegador aos codecs do arquivo.
- O cancelamento está disponível para downloads; transcrição e renderização ainda não expõem o botão na interface.
- Autorização de uso é registrada, mas não constitui garantia de originalidade ou monetização.

Consulte [docs/STATUS.md](docs/STATUS.md) para o estado detalhado.

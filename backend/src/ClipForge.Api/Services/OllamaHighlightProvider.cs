using System.Net;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Core.Transcripts;
using Microsoft.Extensions.Options;

namespace ClipForge.Api.Services;

public sealed class OllamaHighlightProvider(
    IHttpClientFactory httpClientFactory,
    IOptions<OllamaOptions> configuredOptions,
    ICandidateParserValidator validator,
    IHighlightPromptBuilder promptBuilder,
    ILogger<OllamaHighlightProvider> logger) : IHighlightProvider
{
    private const int MaximumEnvelopeCharacters = 1_048_576;
    private static readonly JsonSerializerOptions SerializerOptions = new(JsonSerializerDefaults.Web);
    private readonly OllamaOptions _options = ValidateOptions(configuredOptions.Value);

    public string Name => "ollama";
    public HighlightProviderDescriptor Descriptor
    {
        get
        {
            var configurationJson = JsonSerializer.Serialize(new
            {
                baseUrl = _options.BaseUrl,
                model = _options.Model,
                timeoutSeconds = _options.TimeoutSeconds,
                maximumCandidatesPerChunk = _options.MaximumCandidatesPerChunk,
                contextTokens = _options.ContextTokens,
                maximumOutputTokens = _options.MaximumOutputTokens,
                keepAlive = _options.KeepAlive,
                batchSize = _options.BatchSize,
                temperature = _options.Temperature,
                think = _options.Think
            }, SerializerOptions);
            var configurationFingerprint = Convert.ToHexString(
                SHA256.HashData(Encoding.UTF8.GetBytes(configurationJson))).ToLowerInvariant();
            return new(Name, _options.Model, promptBuilder.Version, promptBuilder.RubricVersion,
                promptBuilder.Fingerprint, CandidateJsonContract.SchemaVersion, configurationJson,
                configurationFingerprint);
        }
    }

    public async Task<HighlightProviderStatus> CheckHealthAsync(CancellationToken cancellationToken)
    {
        try
        {
            using var response = await SendAsync(HttpMethod.Get, "api/tags", null, cancellationToken);
            var body = await ReadBodyAsync(response, cancellationToken);
            if (!response.IsSuccessStatusCode)
                return new(Name, false, false, _options.Model, [], ActionableHttpError(response.StatusCode, body));

            var envelope = Deserialize<TagsEnvelope>(body, "A resposta de descoberta de modelos do Ollama é inválida.");
            var models = (envelope.Models ?? [])
                .Select(model => string.IsNullOrWhiteSpace(model.Name) ? model.Model : model.Name)
                .Where(model => !string.IsNullOrWhiteSpace(model))
                .Distinct(StringComparer.OrdinalIgnoreCase)
                .OrderBy(model => model, StringComparer.OrdinalIgnoreCase)
                .ToArray();
            var available = models.Any(model => ModelMatches(_options.Model, model));
            return new(Name, true, available, _options.Model, models,
                available
                    ? $"Ollama disponível com o modelo {_options.Model}."
                    : $"Ollama está disponível, mas o modelo {_options.Model} não está instalado. Execute: ollama pull {_options.Model}");
        }
        catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
        {
            throw;
        }
        catch (HighlightProviderException exception)
        {
            return new(Name, false, false, _options.Model, [], exception.Message);
        }
        catch (Exception exception) when (exception is HttpRequestException or JsonException)
        {
            return new(Name, false, false, _options.Model, [],
                "Não foi possível consultar o Ollama local. Confirme que o aplicativo está aberto em " + _options.BaseUrl + ".");
        }
    }

    public async Task<HighlightProviderResult> AnalyzeChunkAsync(
        TranscriptSnapshot snapshot,
        TranscriptChunk chunk,
        CandidateValidationOptions? validationOptions,
        CancellationToken cancellationToken)
    {
        ArgumentNullException.ThrowIfNull(snapshot);
        ArgumentNullException.ThrowIfNull(chunk);
        snapshot.EnsureWordAnalysisCompatible();
        validationOptions ??= new();
        var maximumCandidates = Math.Min(validationOptions.MaximumCandidates, _options.MaximumCandidatesPerChunk);
        var effectiveValidation = validationOptions with { MaximumCandidates = maximumCandidates };
        var firstPrompt = promptBuilder.BuildUserPrompt(chunk, effectiveValidation, maximumCandidates);

        var first = await CompleteAsync(firstPrompt, maximumCandidates, 1, "initial", cancellationToken);
        var firstValidation = validator.ParseAndValidate(first.Content, snapshot, chunk, effectiveValidation);
        if (firstValidation.IsValid)
            return Result(firstValidation.Candidates, 1, [], first.Usage);

        logger.LogWarning("Ollama retornou resposta inválida para o chunk {ChunkIndex}; tentando um reparo.", chunk.Index);
        var repairPrompt = promptBuilder.BuildRepairPrompt(
            chunk, effectiveValidation, maximumCandidates, firstValidation.Errors);
        Completion repaired;
        try
        {
            repaired = await CompleteAsync(repairPrompt, maximumCandidates, 2, "repair", cancellationToken);
        }
        catch (HighlightProviderException exception) when (exception.Usage is null)
        {
            throw new HighlightProviderException(exception.Failure, exception.Message, exception,
                attempts: 1, usage: first.Usage);
        }
        var repairedValidation = validator.ParseAndValidate(repaired.Content, snapshot, chunk, effectiveValidation);
        if (repairedValidation.IsValid || repairedValidation.HasUsableCandidateSubset ||
            firstValidation.HasUsableCandidateSubset)
        {
            var candidates = MergeVerifiedCandidates(
                firstValidation.HasUsableCandidateSubset ? firstValidation.Candidates : [],
                repairedValidation.IsValid || repairedValidation.HasUsableCandidateSubset
                    ? repairedValidation.Candidates
                    : [],
                maximumCandidates);
            logger.LogInformation(
                "O chunk {ChunkIndex} preservou {CandidateCount} candidatos verificados após isolar irmãos inválidos.",
                chunk.Index, candidates.Count);
            return Result(candidates, 2, firstValidation.Errors, Add(first.Usage, repaired.Usage));
        }

        throw new HighlightProviderException(
            HighlightProviderFailure.InvalidResponse,
            "O modelo retornou candidatos inválidos em duas tentativas. Somente este trecho deve ser ignorado. " +
            Summarize(repairedValidation.Errors),
            attempts: 2,
            usage: Add(first.Usage, repaired.Usage));
    }

    private static IReadOnlyList<ValidatedCandidate> MergeVerifiedCandidates(
        IReadOnlyList<ValidatedCandidate> first,
        IReadOnlyList<ValidatedCandidate> repaired,
        int maximumCandidates) =>
        repaired.Concat(first)
            .GroupBy(candidate => candidate.WordRange)
            .Select(group => group.First())
            .Take(maximumCandidates)
            .Select((candidate, index) => candidate with { SourceIndex = index })
            .ToArray();

    private HighlightProviderResult Result(
        IReadOnlyList<ValidatedCandidate> candidates,
        int attempts,
        IReadOnlyList<CandidateValidationError> firstErrors,
        HighlightProviderUsage usage) =>
        new(candidates, Name, _options.Model, promptBuilder.Version, promptBuilder.RubricVersion, promptBuilder.Fingerprint,
            attempts, firstErrors, usage);

    private async Task<Completion> CompleteAsync(
        string userPrompt,
        int maximumCandidates,
        int attempt,
        string kind,
        CancellationToken cancellationToken)
    {
        using var schema = JsonDocument.Parse(CandidateJsonContract.JsonSchemaForMaximumCandidates(maximumCandidates));
        var request = new ChatRequest(
            _options.Model,
            [new("system", promptBuilder.SystemPrompt), new("user", userPrompt)],
            false,
            schema.RootElement.Clone(),
            _options.Think,
            _options.KeepAlive,
            new(_options.Temperature, _options.ContextTokens, _options.MaximumOutputTokens, _options.BatchSize));

        using var response = await SendAsync(HttpMethod.Post, "api/chat", request, cancellationToken);
        var body = await ReadBodyAsync(response, cancellationToken);
        if (!response.IsSuccessStatusCode)
            throw MapHttpError(response.StatusCode, body);

        var envelope = Deserialize<ChatEnvelope>(body, "A resposta do Ollama não corresponde ao protocolo esperado.");
        var call = new HighlightProviderCallUsage(
            attempt,
            kind,
            envelope.TotalDuration,
            envelope.LoadDuration,
            envelope.PromptEvalDuration,
            envelope.EvalDuration,
            envelope.PromptEvalCount,
            envelope.PromptEvalCachedCount,
            envelope.EvalCount,
            envelope.DoneReason);
        var usage = HighlightProviderUsage.FromCall(call);
        if (!envelope.Done)
            throw new HighlightProviderException(HighlightProviderFailure.ProtocolError,
                "O Ollama encerrou a resposta antes de concluí-la. Tente novamente ou aumente o timeout configurado.",
                attempts: attempt, usage: usage);
        if (!string.Equals(envelope.DoneReason, "stop", StringComparison.OrdinalIgnoreCase) &&
            !string.IsNullOrWhiteSpace(envelope.DoneReason))
            throw new HighlightProviderException(HighlightProviderFailure.InvalidResponse,
                $"O Ollama encerrou a geração por '{envelope.DoneReason}' antes de produzir uma resposta completa.",
                attempts: attempt, usage: usage);
        if (string.IsNullOrWhiteSpace(envelope.Message?.Content))
            throw new HighlightProviderException(HighlightProviderFailure.InvalidResponse,
                "O Ollama concluiu a chamada sem retornar candidatos em message.content.",
                attempts: attempt, usage: usage);

        return new(envelope.Message.Content, usage);
    }

    private async Task<HttpResponseMessage> SendAsync(
        HttpMethod method,
        string relativeUrl,
        object? payload,
        CancellationToken cancellationToken)
    {
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(_options.TimeoutSeconds));
        using var linked = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken, timeout.Token);
        using var request = new HttpRequestMessage(method, new Uri(new Uri(EnsureTrailingSlash(_options.BaseUrl)), relativeUrl));
        if (payload is not null) request.Content = JsonContent.Create(payload, options: SerializerOptions);
        try
        {
            return await httpClientFactory.CreateClient("ollama").SendAsync(
                request, HttpCompletionOption.ResponseContentRead, linked.Token);
        }
        catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
        {
            throw;
        }
        catch (OperationCanceledException exception) when (timeout.IsCancellationRequested)
        {
            throw new HighlightProviderException(HighlightProviderFailure.Timeout,
                $"O Ollama não respondeu em {_options.TimeoutSeconds:0.###} segundos. Aumente Ollama:TimeoutSeconds ou use um modelo menor.", exception);
        }
        catch (HttpRequestException exception)
        {
            throw new HighlightProviderException(HighlightProviderFailure.ServerUnavailable,
                $"Não foi possível conectar ao Ollama em {_options.BaseUrl}. Abra o Ollama e confirme que o servidor local está ativo.", exception);
        }
    }

    private static async Task<string> ReadBodyAsync(HttpResponseMessage response, CancellationToken cancellationToken)
    {
        var body = await response.Content.ReadAsStringAsync(cancellationToken);
        if (body.Length > MaximumEnvelopeCharacters)
            throw new HighlightProviderException(HighlightProviderFailure.ProtocolError,
                "A resposta do Ollama excedeu o limite de segurança de 1 MiB.");
        return body;
    }

    private HighlightProviderException MapHttpError(HttpStatusCode statusCode, string body)
    {
        var error = TryReadError(body);
        if (Contains(error, "out of memory") || Contains(error, "memory") || Contains(error, "allocate"))
            return new(HighlightProviderFailure.OutOfMemory,
                "O Ollama ficou sem memória ao carregar ou executar o modelo. Feche outros modelos, reduza o contexto ou selecione um modelo menor.");
        if (statusCode == HttpStatusCode.NotFound || Contains(error, "model not found") ||
            Contains(error, "model does not exist") || Contains(error, "pull model"))
            return new(HighlightProviderFailure.ModelMissing,
                $"O modelo {_options.Model} não está disponível no Ollama. Execute: ollama pull {_options.Model}");
        return new(HighlightProviderFailure.ProtocolError,
            $"O Ollama respondeu HTTP {(int)statusCode}. {Sanitize(error)}");
    }

    private string ActionableHttpError(HttpStatusCode statusCode, string body) =>
        MapHttpError(statusCode, body).Message;

    private static T Deserialize<T>(string body, string message)
    {
        try
        {
            return JsonSerializer.Deserialize<T>(body, SerializerOptions)
                ?? throw new JsonException("A resposta está vazia.");
        }
        catch (JsonException exception)
        {
            throw new HighlightProviderException(HighlightProviderFailure.ProtocolError, message, exception);
        }
    }

    private static string TryReadError(string body)
    {
        try
        {
            return JsonSerializer.Deserialize<ErrorEnvelope>(body, SerializerOptions)?.Error ?? body;
        }
        catch (JsonException)
        {
            return body;
        }
    }

    private static bool ModelMatches(string configured, string installed) =>
        string.Equals(configured, installed, StringComparison.OrdinalIgnoreCase) ||
        (!configured.Contains(':') && string.Equals(configured + ":latest", installed, StringComparison.OrdinalIgnoreCase));

    private static HighlightProviderUsage Add(HighlightProviderUsage left, HighlightProviderUsage right) =>
        HighlightProviderUsage.Add(left, right);

    private static string Summarize(IReadOnlyList<CandidateValidationError> errors) =>
        string.Join("; ", errors.Take(5).Select(error => error.Code == "duration_out_of_range"
            ? $"{error.Code} em {error.Path}: {error.Message}"
            : $"{error.Code} em {error.Path}"));

    private static bool Contains(string value, string expected) =>
        value.Contains(expected, StringComparison.OrdinalIgnoreCase);

    private static string Sanitize(string value)
    {
        var singleLine = value.ReplaceLineEndings(" ").Trim();
        return singleLine.Length <= 500 ? singleLine : singleLine[..500];
    }

    private static string EnsureTrailingSlash(string value) => value.EndsWith('/') ? value : value + "/";

    private static OllamaOptions ValidateOptions(OllamaOptions options)
    {
        if (!Uri.TryCreate(options.BaseUrl, UriKind.Absolute, out var uri) || uri.Scheme is not ("http" or "https") ||
            string.IsNullOrWhiteSpace(options.Model) || !double.IsFinite(options.TimeoutSeconds) || options.TimeoutSeconds <= 0 ||
            options.MaximumCandidatesPerChunk is <= 0 or > CandidateJsonContract.MaximumCandidates ||
            options.ContextTokens < 1024 || options.MaximumOutputTokens <= 0 ||
            string.IsNullOrWhiteSpace(options.KeepAlive) || options.BatchSize is <= 0 ||
            !double.IsFinite(options.Temperature) || options.Temperature is < 0 or > 2)
            throw new InvalidOperationException("A configuração do provedor Ollama é inválida.");
        return options;
    }

    private sealed record ChatRequest(
        string Model,
        IReadOnlyList<ChatMessage> Messages,
        bool Stream,
        JsonElement Format,
        bool Think,
        [property: JsonPropertyName("keep_alive")] string KeepAlive,
        ChatOptions Options);

    private sealed record ChatMessage(string Role, string Content);

    private sealed record ChatOptions(
        double Temperature,
        [property: JsonPropertyName("num_ctx")] int ContextTokens,
        [property: JsonPropertyName("num_predict")] int MaximumOutputTokens,
        [property: JsonPropertyName("num_batch"), JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? BatchSize);

    private sealed record TagsEnvelope(IReadOnlyList<ModelEnvelope>? Models);
    private sealed record ModelEnvelope(string Name, string Model);
    private sealed record ErrorEnvelope(string Error);

    private sealed record ChatEnvelope(
        ChatMessage? Message,
        bool Done,
        [property: JsonPropertyName("done_reason")] string? DoneReason,
        [property: JsonPropertyName("total_duration")] long TotalDuration,
        [property: JsonPropertyName("load_duration")] long LoadDuration,
        [property: JsonPropertyName("prompt_eval_duration")] long PromptEvalDuration,
        [property: JsonPropertyName("eval_duration")] long EvalDuration,
        [property: JsonPropertyName("prompt_eval_count")] int PromptEvalCount,
        [property: JsonPropertyName("prompt_eval_cached_count")] int PromptEvalCachedCount,
        [property: JsonPropertyName("eval_count")] int EvalCount);

    private sealed record Completion(string Content, HighlightProviderUsage Usage);
}

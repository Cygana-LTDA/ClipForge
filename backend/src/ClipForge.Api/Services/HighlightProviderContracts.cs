using ClipForge.Core.Transcripts;

namespace ClipForge.Api.Services;

public sealed class OllamaOptions
{
    public const string SectionName = "Ollama";

    public string BaseUrl { get; set; } = "http://127.0.0.1:11434";
    public string Model { get; set; } = "qwen3.5:4b";
    public double TimeoutSeconds { get; set; } = 600;
    public int MaximumCandidatesPerChunk { get; set; } = 3;
    public int ContextTokens { get; set; } = 8192;
    public int MaximumOutputTokens { get; set; } = 2048;
    public string KeepAlive { get; set; } = "5m";
    public int? BatchSize { get; set; }
    public double Temperature { get; set; }
    public bool Think { get; set; }
}

public sealed record HighlightProviderStatus(
    string Provider,
    bool Available,
    bool ModelAvailable,
    string ConfiguredModel,
    IReadOnlyList<string> InstalledModels,
    string Detail);

public sealed record HighlightProviderCallUsage(
    int Attempt,
    string Kind,
    long TotalDurationNanoseconds,
    long LoadDurationNanoseconds,
    long PromptEvalDurationNanoseconds,
    long EvalDurationNanoseconds,
    int PromptTokens,
    int CachedPromptTokens,
    int OutputTokens,
    string? DoneReason)
{
    public int UncachedPromptTokens => Math.Max(0, PromptTokens - CachedPromptTokens);
    public double? CacheHitRatio => PromptTokens > 0 ? (double)CachedPromptTokens / PromptTokens : null;
    public double? PrefillTokensPerSecond => PromptEvalDurationNanoseconds > 0
        ? UncachedPromptTokens * 1_000_000_000d / PromptEvalDurationNanoseconds
        : null;
    public double? DecodeTokensPerSecond => EvalDurationNanoseconds > 0
        ? OutputTokens * 1_000_000_000d / EvalDurationNanoseconds
        : null;
    public double? DecodeMillisecondsPerToken => OutputTokens > 0
        ? EvalDurationNanoseconds / 1_000_000d / OutputTokens
        : null;
    public long OverheadDurationNanoseconds => Math.Max(0,
        TotalDurationNanoseconds - LoadDurationNanoseconds - PromptEvalDurationNanoseconds - EvalDurationNanoseconds);
}

public sealed record HighlightProviderUsage(
    long TotalDurationNanoseconds,
    long LoadDurationNanoseconds,
    long PromptEvalDurationNanoseconds,
    long EvalDurationNanoseconds,
    int PromptTokens,
    int CachedPromptTokens,
    int OutputTokens,
    IReadOnlyList<HighlightProviderCallUsage> Calls)
{
    public HighlightProviderUsage(
        long totalDurationNanoseconds,
        long loadDurationNanoseconds,
        int promptTokens,
        int cachedPromptTokens,
        int outputTokens)
        : this(totalDurationNanoseconds, loadDurationNanoseconds, 0, 0,
            promptTokens, cachedPromptTokens, outputTokens, [])
    {
    }

    public static HighlightProviderUsage Empty { get; } = new(0, 0, 0, 0, 0, 0, 0, []);

    public static HighlightProviderUsage FromCall(HighlightProviderCallUsage call) => new(
        call.TotalDurationNanoseconds, call.LoadDurationNanoseconds,
        call.PromptEvalDurationNanoseconds, call.EvalDurationNanoseconds,
        call.PromptTokens, call.CachedPromptTokens, call.OutputTokens, [call]);

    public static HighlightProviderUsage Add(HighlightProviderUsage left, HighlightProviderUsage right) => new(
        left.TotalDurationNanoseconds + right.TotalDurationNanoseconds,
        left.LoadDurationNanoseconds + right.LoadDurationNanoseconds,
        left.PromptEvalDurationNanoseconds + right.PromptEvalDurationNanoseconds,
        left.EvalDurationNanoseconds + right.EvalDurationNanoseconds,
        left.PromptTokens + right.PromptTokens,
        left.CachedPromptTokens + right.CachedPromptTokens,
        left.OutputTokens + right.OutputTokens,
        left.Calls.Concat(right.Calls).ToArray());
}

public sealed record HighlightProviderResult(
    IReadOnlyList<ValidatedCandidate> Candidates,
    string Provider,
    string Model,
    string PromptVersion,
    string RubricVersion,
    string PromptFingerprint,
    int Attempts,
    IReadOnlyList<CandidateValidationError> FirstAttemptErrors,
    HighlightProviderUsage Usage);

public sealed record HighlightProviderDescriptor(
    string Provider,
    string Model,
    string PromptVersion,
    string RubricVersion,
    string PromptFingerprint,
    int CandidateSchemaVersion,
    string ConfigurationJson,
    string ConfigurationFingerprint);

public enum HighlightProviderFailure
{
    ServerUnavailable,
    ModelMissing,
    Timeout,
    OutOfMemory,
    InvalidResponse,
    ProtocolError
}

public sealed class HighlightProviderException(
    HighlightProviderFailure failure,
    string message,
    Exception? innerException = null,
    int attempts = 0,
    HighlightProviderUsage? usage = null) : Exception(message, innerException)
{
    public HighlightProviderFailure Failure { get; } = failure;
    public int Attempts { get; } = attempts;
    public HighlightProviderUsage? Usage { get; } = usage;
}

public interface IHighlightProvider
{
    string Name { get; }
    HighlightProviderDescriptor Descriptor { get; }

    Task<HighlightProviderStatus> CheckHealthAsync(CancellationToken cancellationToken);

    Task<HighlightProviderResult> AnalyzeChunkAsync(
        TranscriptSnapshot snapshot,
        TranscriptChunk chunk,
        CandidateValidationOptions? validationOptions,
        CancellationToken cancellationToken);
}

public interface IHighlightPromptBuilder
{
    string Version { get; }
    string RubricVersion { get; }
    string Fingerprint { get; }
    string SystemPrompt { get; }

    string BuildUserPrompt(
        TranscriptChunk chunk,
        CandidateValidationOptions validationOptions,
        int maximumCandidates);

    string BuildRepairPrompt(
        TranscriptChunk chunk,
        CandidateValidationOptions validationOptions,
        int maximumCandidates,
        IReadOnlyList<CandidateValidationError> errors);
}

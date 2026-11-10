using ClipForge.Core.Transcripts;

namespace ClipForge.Api.Services;

public sealed class OllamaOptions
{
    public const string SectionName = "Ollama";

    public string BaseUrl { get; set; } = "http://127.0.0.1:11434";
    public string Model { get; set; } = "qwen3.5:4b";
    public double TimeoutSeconds { get; set; } = 600;
    public int MaximumCandidatesPerChunk { get; set; } = 5;
    public int ContextTokens { get; set; } = 8192;
    public int MaximumOutputTokens { get; set; } = 2048;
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

public sealed record HighlightProviderUsage(
    long TotalDurationNanoseconds,
    long LoadDurationNanoseconds,
    int PromptTokens,
    int CachedPromptTokens,
    int OutputTokens);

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

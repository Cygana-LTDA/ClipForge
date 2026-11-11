using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.Json.Serialization;

namespace ClipForge.InferenceBenchmarking;

public static class InferenceBenchmarkProtocol
{
    public const string CurrentVersion = "inference-benchmark-v1";
    public static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web)
    {
        WriteIndented = true,
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull
    };

    public static IReadOnlyList<string> Validate(InferenceBenchmarkManifest manifest, string? baseDirectory = null)
    {
        var errors = new List<string>();
        if (manifest.ProtocolVersion != CurrentVersion)
            errors.Add($"protocolVersion must be '{CurrentVersion}'.");
        if (!Uri.TryCreate(manifest.OllamaBaseUrl, UriKind.Absolute, out var uri) || uri.Scheme is not ("http" or "https"))
            errors.Add("ollamaBaseUrl must be an absolute HTTP(S) URL.");
        if (!IsSha256(manifest.ClipForgeCommit)) errors.Add("clipForgeCommit must be a 40 or 64 character hexadecimal revision/hash.");
        if (manifest.Cycles < 2) errors.Add("cycles must be at least 2 so regressions are not inferred from one cycle.");
        if (manifest.WarmupRuns < 1) errors.Add("warmupRuns must be at least 1.");
        if (manifest.TimeoutSeconds <= 0 || !double.IsFinite(manifest.TimeoutSeconds))
            errors.Add("timeoutSeconds must be positive and finite.");
        if (string.IsNullOrWhiteSpace(manifest.ArmId)) errors.Add("armId is required.");

        ValidateEnvironment(manifest.Environment, errors);
        ValidateModel(manifest.Model, errors);
        ValidateRunner(manifest.Runner, errors);

        if (manifest.Cases.Count == 0) errors.Add("At least one fixed case is required.");
        foreach (var duplicate in manifest.Cases.GroupBy(item => item.Id, StringComparer.Ordinal)
                     .Where(group => group.Count() > 1))
            errors.Add($"Case id '{duplicate.Key}' is duplicated.");
        foreach (var item in manifest.Cases)
        {
            if (string.IsNullOrWhiteSpace(item.Id)) errors.Add("Every case needs an id.");
            if (item.State is not (BenchmarkStates.Cold or BenchmarkStates.Warm))
                errors.Add($"Case '{item.Id}' state must be 'cold' or 'warm'.");
            var minimum = item.State == BenchmarkStates.Cold ? 3 : 5;
            if (item.Repetitions < minimum)
                errors.Add($"Case '{item.Id}' needs at least {minimum} repetitions for state '{item.State}'.");
            if (!IsSha256(item.PayloadSha256)) errors.Add($"Case '{item.Id}' payloadSha256 must be SHA-256 hex.");
            if (string.IsNullOrWhiteSpace(item.PayloadFile)) errors.Add($"Case '{item.Id}' payloadFile is required.");
            if (baseDirectory is null || string.IsNullOrWhiteSpace(item.PayloadFile)) continue;
            var path = Resolve(item.PayloadFile, baseDirectory);
            if (!File.Exists(path))
            {
                errors.Add($"Case '{item.Id}' payload file does not exist: {path}");
                continue;
            }
            var actual = Sha256(File.ReadAllBytes(path));
            if (!string.Equals(actual, item.PayloadSha256, StringComparison.OrdinalIgnoreCase))
                errors.Add($"Case '{item.Id}' payload hash mismatch: expected {item.PayloadSha256}, got {actual}.");
        }
        if (!manifest.Cases.Any(item => item.State == BenchmarkStates.Cold))
            errors.Add("At least one cold case is required.");
        if (!manifest.Cases.Any(item => item.State == BenchmarkStates.Warm))
            errors.Add("At least one warm case is required.");
        return errors;
    }

    public static IReadOnlyList<string> ValidateReport(InferenceBenchmarkReport report)
    {
        var errors = new List<string>();
        if (report.ProtocolVersion != CurrentVersion) errors.Add("Unexpected report protocolVersion.");
        if (!IsSha256(report.ManifestFingerprint)) errors.Add("manifestFingerprint is invalid.");
        if (report.Requests.Count == 0) errors.Add("Report has no measured requests.");
        foreach (var request in report.Requests)
        {
            if (!IsSha256(request.PayloadSha256)) errors.Add($"Request {request.CaseId} has an invalid payload hash.");
            if (request.ResponseSha256 is not null && !IsSha256(request.ResponseSha256))
                errors.Add($"Request {request.CaseId} has an invalid response hash.");
            if (request.WallDurationNanoseconds < 0 || request.TotalDurationNanoseconds < 0 ||
                request.LoadDurationNanoseconds < 0 || request.PromptEvalDurationNanoseconds < 0 ||
                request.EvalDurationNanoseconds < 0)
                errors.Add($"Request {request.CaseId} has a negative duration.");
            if (request.OverheadDurationNanoseconds < 0) errors.Add($"Request {request.CaseId} has negative overhead.");
        }
        var expected = report.Requests.GroupBy(item => new { item.CaseId, item.State })
            .Select(group => Summarize(group.Key.CaseId, group.Key.State, group.ToArray())).ToArray();
        if (expected.Length != report.Summaries.Count) errors.Add("Summary group count does not match requests.");
        return errors;
    }

    public static InferenceCaseSummary Summarize(
        string caseId,
        string state,
        IReadOnlyList<InferenceRequestMeasurement> requests)
    {
        var successful = requests.Where(item => item.HttpStatusCode is >= 200 and < 300 && item.Done).ToArray();
        return new(caseId, state, requests.Count, successful.Length,
            Distribution(successful.Select(item => item.WallDurationNanoseconds / 1_000_000d)),
            Distribution(successful.Where(item => item.PrefillTokensPerSecond is not null)
                .Select(item => item.PrefillTokensPerSecond!.Value)),
            Distribution(successful.Where(item => item.DecodeTokensPerSecond is not null)
                .Select(item => item.DecodeTokensPerSecond!.Value)),
            requests.Count(item => item.DoneReason == "length"),
            requests.Count(item => !item.JsonValid),
            requests.Count(item => item.RepairRequired),
            requests.Count(item => item.Error is not null));
    }

    public static DistributionSummary? Distribution(IEnumerable<double> source)
    {
        var values = source.Where(double.IsFinite).Order().ToArray();
        if (values.Length == 0) return null;
        var median = values.Length % 2 == 0
            ? (values[values.Length / 2 - 1] + values[values.Length / 2]) / 2d
            : values[values.Length / 2];
        var p95 = values[Math.Clamp((int)Math.Ceiling(values.Length * 0.95) - 1, 0, values.Length - 1)];
        var mean = values.Average();
        var deviation = Math.Sqrt(values.Average(value => Math.Pow(value - mean, 2)));
        return new(values.Length, values[0], median, p95, values[^1], mean == 0 ? 0 : deviation / mean);
    }

    public static string Fingerprint(InferenceBenchmarkManifest manifest)
    {
        var json = JsonSerializer.Serialize(manifest, JsonOptions);
        return Sha256(Encoding.UTF8.GetBytes(json));
    }

    public static string CanonicalJsonHash(string json)
    {
        var node = JsonNode.Parse(json) ?? throw new JsonException("JSON response was empty.");
        var canonical = Canonicalize(node).ToJsonString(new JsonSerializerOptions { WriteIndented = false });
        return Sha256(Encoding.UTF8.GetBytes(canonical));
    }

    public static string Sha256(byte[] value) => Convert.ToHexString(SHA256.HashData(value)).ToLowerInvariant();

    public static IReadOnlyList<string> ChangedDimensions(
        InferenceBenchmarkManifest baseline,
        InferenceBenchmarkManifest candidate)
    {
        var left = JsonSerializer.SerializeToNode(baseline, JsonOptions)!.AsObject();
        var right = JsonSerializer.SerializeToNode(candidate, JsonOptions)!.AsObject();
        left.Remove("armId");
        right.Remove("armId");
        var changes = new List<string>();
        CompareNodes(left, right, "", changes);
        return changes;
    }
    public static string Resolve(string path, string baseDirectory) =>
        Path.IsPathRooted(path) ? Path.GetFullPath(path) : Path.GetFullPath(path, baseDirectory);

    private static JsonNode Canonicalize(JsonNode node) => node switch
    {
        JsonObject obj => new JsonObject(obj.OrderBy(pair => pair.Key, StringComparer.Ordinal)
            .Select(pair => KeyValuePair.Create(pair.Key, pair.Value is null ? null : Canonicalize(pair.Value)))),
        JsonArray array => new JsonArray(array.Select(item => item is null ? null : Canonicalize(item)).ToArray()),
        _ => node.DeepClone()
    };

    private static void CompareNodes(JsonNode? left, JsonNode? right, string path, List<string> changes)
    {
        if (left is JsonObject leftObject && right is JsonObject rightObject)
        {
            foreach (var key in leftObject.Select(pair => pair.Key).Union(rightObject.Select(pair => pair.Key))
                         .Order(StringComparer.Ordinal))
                CompareNodes(leftObject[key], rightObject[key], string.IsNullOrEmpty(path) ? key : $"{path}.{key}", changes);
            return;
        }
        if (left is JsonArray leftArray && right is JsonArray rightArray)
        {
            if (!JsonNode.DeepEquals(leftArray, rightArray)) changes.Add(path);
            return;
        }
        if (!JsonNode.DeepEquals(left, right)) changes.Add(path);
    }

    private static void ValidateEnvironment(BenchmarkEnvironment value, List<string> errors)
    {
        if (string.IsNullOrWhiteSpace(value.OperatingSystem)) errors.Add("environment.operatingSystem is required.");
        if (string.IsNullOrWhiteSpace(value.Backend)) errors.Add("environment.backend is required.");
        if (string.IsNullOrWhiteSpace(value.DriverVersion)) errors.Add("environment.driverVersion is required.");
        if (string.IsNullOrWhiteSpace(value.Device)) errors.Add("environment.device is required.");
        if (string.IsNullOrWhiteSpace(value.RunnerVersion)) errors.Add("environment.runnerVersion is required.");
        if (value.TotalRamBytes <= 0) errors.Add("environment.totalRamBytes must be positive.");
        if (value.TotalVramBytes <= 0) errors.Add("environment.totalVramBytes must be positive.");
        if (string.IsNullOrWhiteSpace(value.GpuTelemetryUnavailableReason) &&
            (value.GpuClockMegahertz is null || value.GpuUtilizationPercent is null))
            errors.Add("GPU clocks/utilization or gpuTelemetryUnavailableReason must be recorded.");
    }

    private static void ValidateModel(BenchmarkModel value, List<string> errors)
    {
        if (string.IsNullOrWhiteSpace(value.Name)) errors.Add("model.name is required.");
        if (string.IsNullOrWhiteSpace(value.Digest)) errors.Add("model.digest is required.");
        if (string.IsNullOrWhiteSpace(value.Architecture)) errors.Add("model.architecture is required.");
        if (string.IsNullOrWhiteSpace(value.Quantization)) errors.Add("model.quantization is required.");
        if (value.ProjectorSizeBytes is < 0) errors.Add("model.projectorSizeBytes cannot be negative.");
    }

    private static void ValidateRunner(BenchmarkRunner value, List<string> errors)
    {
        if (value.ContextTokens != 8192) errors.Add("runner.contextTokens must remain 8192.");
        if (value.NumPredict is not (1280 or 1536 or 2048)) errors.Add("runner.numPredict must be 2048, 1536, or 1280.");
        if (value.BatchSize is <= 0) errors.Add("runner.batchSize must be null (auto) or positive.");
        if (value.UBatchSize is <= 0) errors.Add("runner.uBatchSize must be null (auto) or positive.");
        if (value.FlashAttention is not ("auto" or "1" or "0")) errors.Add("runner.flashAttention must be auto, 1, or 0.");
        if (string.IsNullOrWhiteSpace(value.KvCacheType)) errors.Add("runner.kvCacheType is required.");
        if (string.IsNullOrWhiteSpace(value.KeepAlive)) errors.Add("runner.keepAlive is required.");
        if (value.Parallel <= 0 || value.Slots <= 0) errors.Add("runner.parallel and runner.slots must be positive.");
        if (!double.IsFinite(value.Temperature) || value.Temperature != 0) errors.Add("runner.temperature must remain 0 for the baseline matrix.");
        if (value.Think) errors.Add("runner.think must remain false for the baseline matrix.");
        if (value.GpuLayers < 0 || value.CpuLayers < 0) errors.Add("runner GPU/CPU layers cannot be negative.");
    }

    private static bool IsSha256(string? value) => value is { Length: 40 or 64 } && value.All(Uri.IsHexDigit);
}

public static class BenchmarkStates
{
    public const string Cold = "cold";
    public const string Warm = "warm";
}

public sealed record InferenceBenchmarkManifest(
    string ProtocolVersion,
    string ArmId,
    string ClipForgeCommit,
    BenchmarkEnvironment Environment,
    BenchmarkModel Model,
    BenchmarkRunner Runner,
    IReadOnlyList<InferenceBenchmarkCase> Cases,
    int Cycles = 2,
    int WarmupRuns = 1,
    double TimeoutSeconds = 600,
    string OllamaBaseUrl = "http://127.0.0.1:11434");

public sealed record BenchmarkEnvironment(
    string OperatingSystem,
    string Backend,
    string DriverVersion,
    string Device,
    string RunnerVersion,
    long TotalRamBytes,
    long TotalVramBytes,
    double? GpuClockMegahertz,
    double? GpuUtilizationPercent,
    string? GpuTelemetryUnavailableReason,
    IReadOnlyList<string> ConcurrentProcesses);

public sealed record BenchmarkModel(
    string Name,
    string Digest,
    string Architecture,
    string Quantization,
    long? ProjectorSizeBytes);

public sealed record BenchmarkRunner(
    string FlashAttention,
    string KvCacheType,
    int ContextTokens,
    int? BatchSize,
    int? UBatchSize,
    int Parallel,
    int Slots,
    string KeepAlive,
    int NumPredict,
    double Temperature,
    bool Think,
    int GpuLayers,
    int CpuLayers);

public sealed record InferenceBenchmarkCase(
    string Id,
    string State,
    string PayloadFile,
    string PayloadSha256,
    int Repetitions,
    bool RepairRequired = false);

public sealed record FixedInferencePayload(
    string System,
    string User,
    JsonElement? Format = null);

public sealed record InferenceBenchmarkReport(
    string ProtocolVersion,
    DateTimeOffset CreatedAt,
    string ManifestFingerprint,
    string ArmId,
    string ClipForgeCommit,
    string? DetectedOllamaVersion,
    BenchmarkEnvironment Environment,
    BenchmarkModel Model,
    BenchmarkRunner Runner,
    ResourceSnapshot Before,
    ResourceSnapshot Peak,
    ResourceSnapshot After,
    IReadOnlyList<InferenceRequestMeasurement> Requests,
    IReadOnlyList<InferenceCaseSummary> Summaries);

public sealed record InferenceRequestMeasurement(
    string CaseId,
    string State,
    string PayloadSha256,
    int Cycle,
    int Repetition,
    long WallDurationNanoseconds,
    long TotalDurationNanoseconds,
    long LoadDurationNanoseconds,
    long PromptEvalDurationNanoseconds,
    long EvalDurationNanoseconds,
    long OverheadDurationNanoseconds,
    int PromptTokens,
    int CachedPromptTokens,
    int UncachedPromptTokens,
    int OutputTokens,
    double? CacheHitRatio,
    double? PrefillTokensPerSecond,
    double? DecodeTokensPerSecond,
    double? DecodeMillisecondsPerToken,
    int HttpStatusCode,
    bool Done,
    string? DoneReason,
    bool JsonValid,
    bool RepairRequired,
    string? ResponseSha256,
    string? Error);

public sealed record ResourceSnapshot(
    long WorkingSetBytes,
    long PrivateBytes,
    long ModelTotalBytes,
    long ModelVramBytes,
    int ProcessCount,
    string? UnavailableReason);

public sealed record InferenceCaseSummary(
    string CaseId,
    string State,
    int RequestCount,
    int SuccessfulRequestCount,
    DistributionSummary? WallMilliseconds,
    DistributionSummary? PrefillTokensPerSecond,
    DistributionSummary? DecodeTokensPerSecond,
    int TruncationCount,
    int InvalidJsonCount,
    int RepairCount,
    int ErrorCount);

public sealed record DistributionSummary(
    int Count,
    double Minimum,
    double Median,
    double P95,
    double Maximum,
    double CoefficientOfVariation);

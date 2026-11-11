using System.Diagnostics;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.Api.Services;
using ClipForge.Benchmarking;
using ClipForge.Core.Transcripts;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;

var options = new JsonSerializerOptions(JsonSerializerDefaults.Web)
{
    WriteIndented = true,
    Converters = { new JsonStringEnumConverter(JsonNamingPolicy.SnakeCaseLower) }
};

if (args.Length >= 2 && args[0] is "validate")
{
    var validateManifestPath = Path.GetFullPath(args[1]);
    var validateManifest = JsonSerializer.Deserialize<BenchmarkManifest>(await File.ReadAllTextAsync(validateManifestPath), options)
        ?? throw new InvalidOperationException("Manifesto de benchmark vazio.");
    var validation = ValidateManifestAndFiles(validateManifest, Path.GetDirectoryName(validateManifestPath)!);
    Console.WriteLine(JsonSerializer.Serialize(validation, options));
    return validation.Errors.Count == 0 ? 0 : 1;
}

if (args.Length >= 2 && args[0] is "score")
{
    var reviewPath = Path.GetFullPath(args[1]);
    var scorePath = args.Length >= 3
        ? Path.GetFullPath(args[2])
        : Path.Combine(Path.GetDirectoryName(reviewPath)!, "review-score.json");
    return await ScoreAsync(reviewPath, scorePath);
}

if (args.Length < 2 || args[0] is not "run")
{
    Console.Error.WriteLine("Uso: ClipForge.Benchmark validate <manifest.json> | run <manifest.json> [output.json] | score <blind-review.json> [score.json]");
    return 2;
}

var manifestPath = Path.GetFullPath(args[1]);
var outputPath = args.Length >= 3
    ? Path.GetFullPath(args[2])
    : Path.Combine(Path.GetDirectoryName(manifestPath)!, "results.json");
var manifest = JsonSerializer.Deserialize<BenchmarkManifest>(await File.ReadAllTextAsync(manifestPath), options)
    ?? throw new InvalidOperationException("Manifesto de benchmark vazio.");
var manifestDirectory = Path.GetDirectoryName(manifestPath)!;
var manifestValidation = ValidateManifestAndFiles(manifest, manifestDirectory);
if (manifestValidation.Errors.Count > 0)
    throw new InvalidOperationException("Manifesto inválido: " + string.Join(" ", manifestValidation.Errors));
if (!manifestValidation.Readiness.ReadyForEditorialGate && manifest.RequireEditorialGateReadiness)
    throw new InvalidOperationException("Corpus sem cobertura comparável; a inferência não será iniciada. " +
        string.Join("; ", manifestValidation.Readiness.Reasons) + ". Use o subcomando validate para inspecionar o manifesto.");
if (!manifestValidation.Readiness.ReadyForEditorialGate)
    Console.WriteLine("WARNING exploratory run below the editorial-gate corpus minimum: " +
        string.Join("; ", manifestValidation.Readiness.Reasons));
var sourceTranscript = Resolve(manifest.SourceTranscript, manifestDirectory);
var sources = new Dictionary<string, SourceTranscript>(StringComparer.OrdinalIgnoreCase);
async Task<SourceTranscript> LoadSourceAsync(string path)
{
    if (sources.TryGetValue(path, out var cached)) return cached;
    var loaded = await SourceTranscript.LoadAsync(path);
    sources[path] = loaded;
    return loaded;
}
var chunkingOptions = new TranscriptChunkingOptions(
    manifest.ChunkMaximumDurationSeconds,
    manifest.ChunkOverlapSeconds,
    manifest.ChunkMaximumEstimatedTokens,
    manifest.ChunkBoundarySearchWords,
    manifest.ChunkMinimumWindowFillRatio);
var validationOptions = new CandidateValidationOptions(
    manifest.MinimumCandidateDurationSeconds,
    manifest.MaximumCandidateDurationSeconds,
    manifest.MinimumSpokenWordCount,
    manifest.MinimumSpeechCoverageRatio,
    manifest.HookSearchWindowWords,
    manifest.MaximumCandidatesPerChunk);
var promptBuilder = new HighlightPromptBuilder();
var chunker = new TranscriptChunker();
var refiner = new BoundaryRefiner();
var deduplicator = new CandidateDeduplicator();
var ranking = new EditorialRankingPolicy();
using var httpClient = BenchmarkProtocol.CreateHttpClient();
var results = new List<ModelResult>();

foreach (var model in manifest.Models)
{
    Console.WriteLine($"MODEL {model}");
    var provider = new OllamaHighlightProvider(
        new SingleHttpClientFactory(httpClient),
        Options.Create(new OllamaOptions
        {
            BaseUrl = manifest.OllamaBaseUrl,
            Model = model,
            TimeoutSeconds = manifest.TimeoutSeconds,
            MaximumCandidatesPerChunk = manifest.MaximumCandidatesPerChunk,
            ContextTokens = manifest.ContextTokens,
            MaximumOutputTokens = manifest.MaximumOutputTokens,
            Temperature = 0,
            Think = false
        }),
        new CandidateParserValidator(),
        promptBuilder,
        NullLogger<OllamaHighlightProvider>.Instance);
    var health = await provider.CheckHealthAsync(default);
    if (!health.Available || !health.ModelAvailable)
        throw new InvalidOperationException(health.Detail);

    if (manifest.UnloadModelsBeforeRun)
        await UnloadModelsAsync(httpClient, manifest.OllamaBaseUrl, manifest.Models);
    await using var memorySampler = OllamaMemorySampler.Start(model);
    var stopwatch = Stopwatch.StartNew();
    var itemResults = new List<ItemResult>();
    var totalUsage = new HighlightProviderUsage(0, 0, 0, 0, 0);
    var totalChunks = 0;
    var repairedChunks = 0;
    var failedChunks = 0;
    var candidateBearingChunks = 0;
    var verifiedCandidates = 0;
    foreach (var item in manifest.Items)
    {
        if (!EditorialContentTypes.Supported.Contains(item.ContentType) || item.ContentType == EditorialContentTypes.Auto)
            throw new InvalidOperationException($"Tipo editorial inválido no item {item.Id}: {item.ContentType}");
        Console.WriteLine($"  ITEM {item.Id}");
        var itemTranscript = string.IsNullOrWhiteSpace(item.SourceTranscript)
            ? sourceTranscript
            : Resolve(item.SourceTranscript, manifestDirectory);
        var source = await LoadSourceAsync(itemTranscript);
        var snapshot = source.Slice(item.StartSeconds, item.EndSeconds);
        var chunks = chunker.Chunk(snapshot, chunkingOptions);
        var candidates = new List<BenchCandidate>();
        var itemFailures = new List<string>();
        foreach (var chunk in chunks)
        {
            totalChunks++;
            try
            {
                var result = await provider.AnalyzeChunkAsync(snapshot, chunk,
                    validationOptions, default);
                totalUsage = Add(totalUsage, result.Usage);
                if (result.Attempts > 1) repairedChunks++;
                if (result.Candidates.Count > 0) candidateBearingChunks++;
                verifiedCandidates += result.Candidates.Count;
                foreach (var candidate in result.Candidates)
                {
                    var range = refiner.Refine(snapshot, candidate.WordRange);
                    var time = WordTimestampMapper.Map(snapshot, range);
                    candidates.Add(new BenchCandidate(
                        $"{item.Id}-c{chunk.Index}-{candidate.SourceIndex}", range, time,
                        candidate.Title, candidate.Hook, candidate.Justification,
                        candidate.NarrativeElements, candidate.Evidence, candidate.Scores));
                }
            }
            catch (HighlightProviderException exception)
            {
                failedChunks++;
                if (exception.Attempts > 1) repairedChunks++;
                if (exception.Usage is { } usage) totalUsage = Add(totalUsage, usage);
                itemFailures.Add($"chunk {chunk.Index}: {exception.Failure} - {exception.Message}");
            }
        }

        var dedupeInput = candidates.Select(candidate => new CandidateForDeduplication(
            candidate.Id, candidate.Range, candidate.Time,
            Text(snapshot, candidate.Range), Mean(candidate.Scores))).ToArray();
        var dedupe = deduplicator.Deduplicate(dedupeInput);
        var keptIds = dedupe.Kept.Select(candidate => candidate.Id).ToHashSet(StringComparer.Ordinal);
        var ranked = candidates.Where(candidate => keptIds.Contains(candidate.Id)).Select(candidate =>
        {
            var objective = ObjectiveSignalCalculator.Calculate(snapshot, candidate.Range, candidate.Time);
            var score = ranking.Evaluate(item.ContentType,
                new(candidate.Scores, candidate.Elements, candidate.Evidence.Count, objective));
            return new RankedCandidate(candidate, score, Text(snapshot, candidate.Range));
        }).Where(candidate => candidate.Score.MeetsMinimumQuality)
            .OrderByDescending(candidate => candidate.Score.Score)
            .ThenBy(candidate => candidate.Candidate.Time.StartSeconds)
            .Take(5)
            .ToArray();

        itemResults.Add(new ItemResult(item.Id, item.Title, item.ContentType,
            item.StartSeconds, item.EndSeconds, snapshot.DurationSeconds, chunks.Count,
            candidates.Count, candidates.Count - dedupe.Kept.Count, itemFailures, ranked));
    }
    stopwatch.Stop();
    var memory = await ReadMemoryAsync(httpClient, manifest.OllamaBaseUrl, model);
    var peakProcessMemory = await memorySampler.StopAsync();
    var videoSeconds = itemResults.Sum(item => item.DurationSeconds);
    results.Add(new ModelResult(model, stopwatch.Elapsed.TotalSeconds,
        videoSeconds <= 0 ? null : stopwatch.Elapsed.TotalSeconds / (videoSeconds / 3600d),
        totalChunks, repairedChunks, failedChunks, candidateBearingChunks, verifiedCandidates,
        totalUsage, memory, peakProcessMemory, itemResults));
    Directory.CreateDirectory(Path.GetDirectoryName(outputPath)!);
    var checkpointPath = Path.Combine(Path.GetDirectoryName(outputPath)!,
        Path.GetFileNameWithoutExtension(outputPath) + ".checkpoint.json");
    await File.WriteAllTextAsync(checkpointPath, JsonSerializer.Serialize(new BenchmarkCheckpoint(
        DateTimeOffset.UtcNow, manifestPath, BenchmarkProtocol.CurrentVersion,
        manifestValidation.Readiness, results), options));
    Console.WriteLine($"CHECKPOINT {checkpointPath}");
}

var aliasOrder = results
    .OrderBy(result => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(manifest.BlindSeed + "\n" + result.Model))), StringComparer.Ordinal)
    .ToArray();
var aliases = aliasOrder.Select((result, index) => (result.Model, Alias: $"model-{(char)('A' + index)}"))
    .ToDictionary(pair => pair.Model, pair => pair.Alias, StringComparer.Ordinal);
var blindItems = results.SelectMany(result => result.Items.SelectMany(item => item.TopCandidates.Select((candidate, index) => new BlindReviewItem(
    $"{aliases[result.Model]}:{item.Id}:{index + 1}", aliases[result.Model], item.Id, item.Title, item.ContentType,
    index + 1, candidate.Candidate.Time.StartSeconds + item.SourceStartSeconds,
    candidate.Candidate.Time.EndSeconds + item.SourceStartSeconds, candidate.Candidate.Title,
    candidate.Candidate.Hook, candidate.Candidate.Justification, candidate.TranscriptText,
    null, null, null, null, null, null, null, null, null)))).ToArray();
var blindMoments = results.SelectMany(result => result.Items.SelectMany(item =>
{
    var corpusItem = manifest.Items.Single(source => string.Equals(source.Id, item.Id, StringComparison.Ordinal));
    return (corpusItem.ExpectedMoments ?? []).Select(moment =>
    {
        var overlappingIds = item.TopCandidates.Select((candidate, index) => new
        {
            Id = $"{aliases[result.Model]}:{item.Id}:{index + 1}",
            Start = candidate.Candidate.Time.StartSeconds + item.SourceStartSeconds,
            End = candidate.Candidate.Time.EndSeconds + item.SourceStartSeconds
        })
            .Where(candidate => candidate.End > moment.StartSeconds && candidate.Start < moment.EndSeconds)
            .Select(candidate => candidate.Id).ToArray();
        return new BlindExpectedMoment(
            $"{aliases[result.Model]}:{item.Id}:expected:{moment.Id}", aliases[result.Model], item.Id, item.Title,
            moment.Id, moment.Label, moment.Kind, moment.Description, moment.StartSeconds, moment.EndSeconds,
            overlappingIds, null, null, null);
    });
})).ToArray();
var report = new BenchmarkReport(DateTimeOffset.UtcNow, sourceTranscript, manifest.SourceVideo,
    promptBuilder.Version, promptBuilder.RubricVersion, CandidateJsonContract.SchemaVersion,
    BenchmarkProtocol.CurrentVersion, manifestValidation.Readiness,
    chunkingOptions, validationOptions, manifest.Items, results,
    aliases.OrderBy(pair => pair.Value).Select(pair => new BlindAlias(pair.Value, pair.Key)).ToArray());
Directory.CreateDirectory(Path.GetDirectoryName(outputPath)!);
await File.WriteAllTextAsync(outputPath, JsonSerializer.Serialize(report, options));
var blindPath = Path.Combine(Path.GetDirectoryName(outputPath)!, "blind-review.json");
await File.WriteAllTextAsync(blindPath, JsonSerializer.Serialize(new BlindReview(
    manifest.BlindSeed, blindItems, BenchmarkProtocol.CurrentReviewSchemaVersion,
    BenchmarkProtocol.CurrentVersion, BenchmarkProtocol.CreateRubric(), manifestValidation.Readiness, blindMoments), options));
Console.WriteLine($"RESULTS {outputPath}");
Console.WriteLine($"BLIND {blindPath}");
return 0;

static string Resolve(string path, string baseDirectory) =>
    Path.IsPathRooted(path) ? Path.GetFullPath(path) : Path.GetFullPath(path, baseDirectory);

static string Text(TranscriptSnapshot snapshot, WordRange range) => string.Join(' ', snapshot.Words
    .Skip(range.StartWordIndex).Take(range.Length).Select(word => word.Text));

static double Mean(CandidateEditorialScores scores) =>
    (scores.HookStrength + scores.SelfContainment + scores.Payoff + scores.Clarity +
     scores.Value + scores.Pacing + scores.ContentFit) / 7d;

static HighlightProviderUsage Add(HighlightProviderUsage left, HighlightProviderUsage right) => new(
    left.TotalDurationNanoseconds + right.TotalDurationNanoseconds,
    left.LoadDurationNanoseconds + right.LoadDurationNanoseconds,
    left.PromptTokens + right.PromptTokens,
    left.CachedPromptTokens + right.CachedPromptTokens,
    left.OutputTokens + right.OutputTokens);

static async Task<int> ScoreAsync(string reviewPath, string scorePath)
{
    var jsonOptions = new JsonSerializerOptions(JsonSerializerDefaults.Web) { WriteIndented = true };
    var review = JsonSerializer.Deserialize<BlindReview>(await File.ReadAllTextAsync(reviewPath), jsonOptions)
        ?? throw new InvalidOperationException("Revisão cega vazia.");
    var validation = BenchmarkProtocol.Score(review);
    if (validation.Errors.Count > 0)
        throw new InvalidOperationException($"A revisão está incompleta ou inválida: {string.Join(" ", validation.Errors)}");
    Directory.CreateDirectory(Path.GetDirectoryName(scorePath)!);
    await File.WriteAllTextAsync(scorePath, JsonSerializer.Serialize(validation.Report, jsonOptions));
    Console.WriteLine($"SCORE {scorePath}");
    return 0;
}

static ManifestValidation ValidateManifestAndFiles(BenchmarkManifest manifest, string manifestDirectory)
{
    var validation = BenchmarkProtocol.ValidateManifest(manifest);
    var errors = validation.Errors.ToList();
    if (!string.IsNullOrWhiteSpace(manifest.SourceTranscript) && !File.Exists(Resolve(manifest.SourceTranscript, manifestDirectory)))
        errors.Add($"sourceTranscript does not exist: {Resolve(manifest.SourceTranscript, manifestDirectory)}");
    if (!string.IsNullOrWhiteSpace(manifest.SourceVideo) && !File.Exists(Resolve(manifest.SourceVideo, manifestDirectory)))
        errors.Add($"sourceVideo does not exist: {Resolve(manifest.SourceVideo, manifestDirectory)}");
    foreach (var item in manifest.Items.Where(item => !string.IsNullOrWhiteSpace(item.SourceTranscript)))
    {
        var path = Resolve(item.SourceTranscript!, manifestDirectory);
        if (!File.Exists(path)) errors.Add($"sourceTranscript for item '{item.Id}' does not exist: {path}");
    }
    var sourceIdsByVideoHash = new Dictionary<string, HashSet<string>>(StringComparer.OrdinalIgnoreCase);
    foreach (var item in manifest.Items)
    {
        var declaredVideo = string.IsNullOrWhiteSpace(item.SourceVideo) ? manifest.SourceVideo : item.SourceVideo;
        if (string.IsNullOrWhiteSpace(declaredVideo))
        {
            errors.Add($"sourceVideo for item '{item.Id}' is required to verify independent source identity.");
            continue;
        }
        var path = Resolve(declaredVideo, manifestDirectory);
        if (!File.Exists(path))
        {
            errors.Add($"sourceVideo for item '{item.Id}' does not exist: {path}");
            continue;
        }
        using var stream = File.OpenRead(path);
        var hash = Convert.ToHexString(SHA256.HashData(stream));
        if (!sourceIdsByVideoHash.TryGetValue(hash, out var sourceIds))
            sourceIdsByVideoHash[hash] = sourceIds = new(StringComparer.Ordinal);
        sourceIds.Add(item.IndependentSourceId ?? "");
    }
    foreach (var duplicate in sourceIdsByVideoHash.Where(pair => pair.Value.Count > 1))
        errors.Add($"sourceVideo SHA-256 {duplicate.Key} is assigned to multiple independentSourceIds: " +
            string.Join(", ", duplicate.Value.Order(StringComparer.Ordinal)) + ".");
    return validation with { Errors = errors };
}

static async Task<ModelMemory?> ReadMemoryAsync(HttpClient client, string baseUrl, string model)
{
    try
    {
        var json = await client.GetStringAsync(new Uri(new Uri(baseUrl.TrimEnd('/') + "/"), "api/ps"));
        using var document = JsonDocument.Parse(json);
        foreach (var item in document.RootElement.GetProperty("models").EnumerateArray())
        {
            var name = item.GetProperty("name").GetString();
            if (!string.Equals(name, model, StringComparison.OrdinalIgnoreCase)) continue;
            return new(item.GetProperty("size").GetInt64(), item.GetProperty("size_vram").GetInt64());
        }
    }
    catch (Exception exception) when (exception is HttpRequestException or JsonException or KeyNotFoundException)
    {
    }
    return null;
}

static async Task UnloadModelsAsync(HttpClient client, string baseUrl, IReadOnlyList<string> models)
{
    var endpoint = new Uri(new Uri(baseUrl.TrimEnd('/') + "/"), "api/generate");
    foreach (var model in models)
    {
        using var response = await client.PostAsJsonAsync(endpoint, new
        {
            model,
            prompt = "",
            stream = false,
            keep_alive = 0
        });
        response.EnsureSuccessStatusCode();
    }
}

sealed class SingleHttpClientFactory(HttpClient client) : IHttpClientFactory
{
    public HttpClient CreateClient(string name) => client;
}

sealed record BenchCandidate(string Id, WordRange Range, TimestampRange Time, string Title, string Hook,
    string Justification, CandidateNarrativeElements Elements, IReadOnlyList<CandidateEvidence> Evidence,
    CandidateEditorialScores Scores);
sealed record RankedCandidate(BenchCandidate Candidate, EditorialRankingResult Score, string TranscriptText);
sealed record ItemResult(string Id, string Title, string ContentType, double SourceStartSeconds,
    double SourceEndSeconds, double DurationSeconds, int ChunkCount, int CandidateCount,
    int SuppressedDuplicateCount, IReadOnlyList<string> Failures, IReadOnlyList<RankedCandidate> TopCandidates);
sealed record ModelMemory(long TotalBytes, long VramBytes)
{
    public long RamBytes => Math.Max(0, TotalBytes - VramBytes);
}
sealed record PeakProcessMemory(
    long PeakWorkingSetBytes,
    long PeakPrivateBytes,
    long PeakDedicatedGpuBytes,
    int PeakProcessCount,
    int SampleCount,
    string Provider,
    string? UnavailableReason);
sealed record ModelResult(string Model, double WallSeconds, double? SecondsPerVideoHour, int ChunkCount,
    int RepairedChunkCount, int FailedChunkCount, int CandidateBearingChunkCount, int VerifiedCandidateCount,
    HighlightProviderUsage Usage, ModelMemory? Memory, PeakProcessMemory PeakProcessMemory,
    IReadOnlyList<ItemResult> Items);
sealed record BlindAlias(string Alias, string Model);
sealed record BenchmarkReport(DateTimeOffset CreatedAt, string SourceTranscript, string? SourceVideo,
    string PromptVersion, string RubricVersion, int CandidateSchemaVersion, string BenchmarkProtocolVersion,
    CorpusReadiness CorpusReadiness, TranscriptChunkingOptions Chunking,
    CandidateValidationOptions Validation,
    IReadOnlyList<BenchmarkItem> Corpus, IReadOnlyList<ModelResult> Models, IReadOnlyList<BlindAlias> BlindKey);
sealed record BenchmarkCheckpoint(DateTimeOffset UpdatedAt, string ManifestPath, string ProtocolVersion,
    CorpusReadiness CorpusReadiness, IReadOnlyList<ModelResult> CompletedModels);
sealed class OllamaMemorySampler : IAsyncDisposable
{
    private readonly Process? _process;
    private readonly string? _outputPath;
    private readonly string? _stopPath;
    private readonly string? _unavailableReason;
    private bool _stopped;

    private OllamaMemorySampler(Process? process, string? outputPath, string? stopPath, string? unavailableReason)
    {
        _process = process;
        _outputPath = outputPath;
        _stopPath = stopPath;
        _unavailableReason = unavailableReason;
    }

    public static OllamaMemorySampler Start(string model)
    {
        if (!OperatingSystem.IsWindows())
            return new(null, null, null, "Windows GPU Process Memory counters are unavailable on this OS.");
        var script = Path.Combine(AppContext.BaseDirectory, "sample-ollama-memory.ps1");
        if (!File.Exists(script))
            return new(null, null, null, $"Memory sampler script not found: {script}");
        var token = $"clipforge-{Environment.ProcessId}-{Guid.NewGuid():N}";
        var output = Path.Combine(Path.GetTempPath(), token + ".json");
        var stop = Path.Combine(Path.GetTempPath(), token + ".stop");
        try
        {
            var process = Process.Start(new ProcessStartInfo
            {
                FileName = "powershell.exe",
                UseShellExecute = false,
                CreateNoWindow = true,
                ArgumentList =
                {
                    "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script,
                    "-OutputPath", output, "-StopPath", stop, "-Model", model
                }
            });
            return process is null
                ? new(null, null, null, "PowerShell memory sampler did not start.")
                : new(process, output, stop, null);
        }
        catch (Exception exception) when (exception is InvalidOperationException or System.ComponentModel.Win32Exception)
        {
            return new(null, null, null, exception.Message);
        }
    }

    public async Task<PeakProcessMemory> StopAsync()
    {
        if (_stopped)
            return new(0, 0, 0, 0, 0, "Windows GPU Process Memory + Process", "Sampler was already stopped.");
        _stopped = true;
        if (_process is null || _outputPath is null || _stopPath is null)
            return new(0, 0, 0, 0, 0, "Windows GPU Process Memory + Process", _unavailableReason);
        await File.WriteAllTextAsync(_stopPath, "stop");
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(15));
        try
        {
            await _process.WaitForExitAsync(timeout.Token);
            if (!File.Exists(_outputPath))
                return new(0, 0, 0, 0, 0, "Windows GPU Process Memory + Process",
                    $"Sampler exited with code {_process.ExitCode} without output.");
            return JsonSerializer.Deserialize<PeakProcessMemory>(await File.ReadAllTextAsync(_outputPath),
                       new JsonSerializerOptions(JsonSerializerDefaults.Web))
                   ?? new(0, 0, 0, 0, 0, "Windows GPU Process Memory + Process", "Sampler output was empty.");
        }
        catch (OperationCanceledException)
        {
            try { _process.Kill(true); } catch (InvalidOperationException) { }
            return new(0, 0, 0, 0, 0, "Windows GPU Process Memory + Process", "Sampler did not stop within 15 seconds.");
        }
        finally
        {
            if (File.Exists(_outputPath)) File.Delete(_outputPath);
            if (File.Exists(_stopPath)) File.Delete(_stopPath);
            _process.Dispose();
        }
    }

    public async ValueTask DisposeAsync()
    {
        if (!_stopped) _ = await StopAsync();
    }
}

sealed class SourceTranscript(string? language, double duration, IReadOnlyList<SourceWord> words, string hash)
{
    public static async Task<SourceTranscript> LoadAsync(string path)
    {
        var bytes = await File.ReadAllBytesAsync(path);
        using var document = JsonDocument.Parse(bytes);
        var root = document.RootElement;
        var words = new List<SourceWord>();
        foreach (var segment in root.GetProperty("segments").EnumerateArray())
        {
            if (!segment.TryGetProperty("words", out var wordArray)) continue;
            foreach (var word in wordArray.EnumerateArray())
                words.Add(new(word.GetProperty("start").GetDouble(), word.GetProperty("end").GetDouble(),
                    word.GetProperty("text").GetString() ?? "", word.TryGetProperty("probability", out var probability) ? probability.GetDouble() : 1));
        }
        return new(root.TryGetProperty("language", out var languageElement) ? languageElement.GetString() : null,
            root.GetProperty("duration").GetDouble(), words,
            Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant());
    }

    public TranscriptSnapshot Slice(double start, double end)
    {
        if (!double.IsFinite(start) || !double.IsFinite(end) || start < 0 || end <= start || end > duration + 0.05)
            throw new InvalidOperationException($"Intervalo inválido: {start:R}-{end:R}.");
        var selected = words.Where(word => word.End > start && word.Start < end).ToArray();
        if (selected.Length == 0) throw new InvalidOperationException("O intervalo não contém palavras.");
        var durationSeconds = end - start;
        var snapshots = selected.Select((word, index) => new TranscriptWordSnapshot(index,
            Math.Max(0, word.Start - start), Math.Min(durationSeconds, word.End - start), word.Text, word.Probability)).ToArray();
        var text = string.Join(' ', snapshots.Select(word => word.Text));
        var contentHash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes($"{hash}\n{start:R}\n{end:R}"))).ToLowerInvariant();
        return new(1, language, durationSeconds,
            [new(0, durationSeconds, text, 0, snapshots.Length - 1)], snapshots, contentHash, true, null);
    }
}

sealed record SourceWord(double Start, double End, string Text, double Probability);

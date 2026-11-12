using System.Diagnostics;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using ClipForge.InferenceBenchmarking;

if (args is ["compare", _, _])
{
    var left = JsonSerializer.Deserialize<InferenceBenchmarkManifest>(
        await File.ReadAllTextAsync(Path.GetFullPath(args[1])), InferenceBenchmarkProtocol.JsonOptions)
        ?? throw new InvalidOperationException("Baseline manifest is empty.");
    var right = JsonSerializer.Deserialize<InferenceBenchmarkManifest>(
        await File.ReadAllTextAsync(Path.GetFullPath(args[2])), InferenceBenchmarkProtocol.JsonOptions)
        ?? throw new InvalidOperationException("Candidate manifest is empty.");
    var changes = InferenceBenchmarkProtocol.ChangedDimensions(left, right);
    if (changes.Count != 1)
    {
        Console.Error.WriteLine($"ERROR expected exactly one changed dimension, found {changes.Count}: {string.Join(", ", changes)}");
        return 1;
    }
    Console.WriteLine($"ONE-VARIABLE {changes[0]}");
    return 0;
}

if (args.Length is < 2 or > 3 || args[0] is not ("validate" or "run"))
{
    Console.Error.WriteLine("Usage: ClipForge.InferenceBenchmark validate <manifest.json> | run <manifest.json> [report.json] | compare <baseline.json> <candidate.json>");
    return 2;
}

var manifestPath = Path.GetFullPath(args[1]);
var manifestDirectory = Path.GetDirectoryName(manifestPath)!;
var manifest = JsonSerializer.Deserialize<InferenceBenchmarkManifest>(
    await File.ReadAllTextAsync(manifestPath), InferenceBenchmarkProtocol.JsonOptions)
    ?? throw new InvalidOperationException("Inference benchmark manifest is empty.");
var errors = InferenceBenchmarkProtocol.Validate(manifest, manifestDirectory);
if (errors.Count > 0)
{
    foreach (var error in errors) Console.Error.WriteLine($"ERROR {error}");
    return 1;
}

Console.WriteLine($"VALID {manifest.ArmId} {InferenceBenchmarkProtocol.Fingerprint(manifest)}");
if (args[0] == "validate") return 0;

var outputPath = args.Length == 3
    ? Path.GetFullPath(args[2])
    : Path.Combine(manifestDirectory, $"{manifest.ArmId}.inference-report.json");
using var client = new HttpClient { Timeout = TimeSpan.FromSeconds(manifest.TimeoutSeconds) };
var endpoint = new Uri(manifest.OllamaBaseUrl.TrimEnd('/') + "/");
var detectedVersion = await DetectVersionAsync(client, endpoint);
await UnloadAndConfirmAsync(client, endpoint, manifest.Model.Name);
var before = await ReadResourcesAsync(client, endpoint, manifest.Model.Name);
await using var sampler = new ResourceSampler(
    () => ReadResourcesAsync(client, endpoint, manifest.Model.Name), before);
var requests = new List<InferenceRequestMeasurement>();

try
{
    var cases = manifest.Cases.Select(item => new LoadedCase(item, LoadPayload(item, manifestDirectory))).ToArray();
    foreach (var item in cases)
    {
        for (var warmup = 0; warmup < manifest.WarmupRuns; warmup++)
        {
            if (item.Configuration.State == BenchmarkStates.Cold)
                await UnloadAndConfirmAsync(client, endpoint, manifest.Model.Name);
            _ = await MeasureAsync(client, endpoint, manifest, item, 0, warmup + 1);
        }
    }

    for (var cycle = 1; cycle <= manifest.Cycles; cycle++)
    {
        var maximum = cases.Max(item => item.Configuration.Repetitions);
        for (var repetition = 1; repetition <= maximum; repetition++)
        {
            var ordered = repetition % 2 == 0 ? cases.Reverse() : cases;
            foreach (var item in ordered)
            {
                if (repetition > item.Configuration.Repetitions) continue;
                if (item.Configuration.State == BenchmarkStates.Cold)
                    await UnloadAndConfirmAsync(client, endpoint, manifest.Model.Name);
                requests.Add(await MeasureAsync(client, endpoint, manifest, item, cycle, repetition));
            }
        }
    }
}
finally
{
    await sampler.StopAsync();
    await UnloadAndConfirmAsync(client, endpoint, manifest.Model.Name);
}

var after = await ReadResourcesAsync(client, endpoint, manifest.Model.Name);
var report = new InferenceBenchmarkReport(
    InferenceBenchmarkProtocol.CurrentVersion,
    DateTimeOffset.UtcNow,
    InferenceBenchmarkProtocol.Fingerprint(manifest),
    manifest.ArmId,
    manifest.ClipForgeCommit,
    detectedVersion,
    manifest.Environment,
    manifest.Model,
    manifest.Runner,
    before,
    sampler.Peak,
    after,
    requests,
    requests.GroupBy(item => new { item.CaseId, item.State })
        .Select(group => InferenceBenchmarkProtocol.Summarize(group.Key.CaseId, group.Key.State, group.ToArray()))
        .OrderBy(item => item.CaseId, StringComparer.Ordinal).ToArray());
var reportErrors = InferenceBenchmarkProtocol.ValidateReport(report);
if (reportErrors.Count > 0)
    throw new InvalidOperationException("Generated report is invalid: " + string.Join(" ", reportErrors));
Directory.CreateDirectory(Path.GetDirectoryName(outputPath)!);
await File.WriteAllTextAsync(outputPath, JsonSerializer.Serialize(report, InferenceBenchmarkProtocol.JsonOptions));
Console.WriteLine($"REPORT {outputPath}");
return 0;

static FixedInferencePayload LoadPayload(InferenceBenchmarkCase item, string baseDirectory)
{
    var path = InferenceBenchmarkProtocol.Resolve(item.PayloadFile, baseDirectory);
    return JsonSerializer.Deserialize<FixedInferencePayload>(File.ReadAllText(path), InferenceBenchmarkProtocol.JsonOptions)
           ?? throw new InvalidOperationException($"Payload '{item.Id}' is empty.");
}

static async Task<InferenceRequestMeasurement> MeasureAsync(
    HttpClient client,
    Uri endpoint,
    InferenceBenchmarkManifest manifest,
    LoadedCase item,
    int cycle,
    int repetition)
{
    var request = new ChatRequest(
        manifest.Model.Name,
        [new("system", item.Payload.System), new("user", item.Payload.User)],
        false,
        item.Payload.Format,
        manifest.Runner.Think,
        manifest.Runner.KeepAlive,
        new(manifest.Runner.Temperature, manifest.Runner.ContextTokens,
            manifest.Runner.NumPredict, manifest.Runner.BatchSize));
    var started = Stopwatch.GetTimestamp();
    try
    {
        using var response = await client.PostAsJsonAsync(new Uri(endpoint, "api/chat"), request,
            InferenceBenchmarkProtocol.JsonOptions);
        var body = await response.Content.ReadAsStringAsync();
        var elapsed = Stopwatch.GetElapsedTime(started);
        if (!response.IsSuccessStatusCode)
            return Failed(item, cycle, repetition, elapsed, (int)response.StatusCode, $"http_{(int)response.StatusCode}");
        ChatEnvelope? envelope;
        try
        {
            envelope = JsonSerializer.Deserialize<ChatEnvelope>(body, InferenceBenchmarkProtocol.JsonOptions);
        }
        catch (JsonException)
        {
            return Failed(item, cycle, repetition, elapsed, (int)response.StatusCode, "invalid_ollama_envelope");
        }
        if (envelope is null)
            return Failed(item, cycle, repetition, elapsed, (int)response.StatusCode, "empty_ollama_envelope");
        var content = envelope.Message?.Content ?? "";
        var jsonValid = true;
        string? responseHash = null;
        try { responseHash = InferenceBenchmarkProtocol.CanonicalJsonHash(content); }
        catch (JsonException) { jsonValid = false; }
        var uncached = Math.Max(0, envelope.PromptEvalCount - envelope.PromptEvalCachedCount);
        return new(item.Configuration.Id, item.Configuration.State, item.Configuration.PayloadSha256,
            cycle, repetition, elapsed.Ticks * 100L,
            envelope.TotalDuration, envelope.LoadDuration, envelope.PromptEvalDuration, envelope.EvalDuration,
            Math.Max(0, envelope.TotalDuration - envelope.LoadDuration - envelope.PromptEvalDuration - envelope.EvalDuration),
            envelope.PromptEvalCount, envelope.PromptEvalCachedCount, uncached, envelope.EvalCount,
            envelope.PromptEvalCount > 0 ? (double)envelope.PromptEvalCachedCount / envelope.PromptEvalCount : null,
            envelope.PromptEvalDuration > 0 ? uncached * 1_000_000_000d / envelope.PromptEvalDuration : null,
            envelope.EvalDuration > 0 ? envelope.EvalCount * 1_000_000_000d / envelope.EvalDuration : null,
            envelope.EvalCount > 0 ? envelope.EvalDuration / 1_000_000d / envelope.EvalCount : null,
            (int)response.StatusCode, envelope.Done, envelope.DoneReason, jsonValid,
            item.Configuration.RepairRequired, responseHash, null);
    }
    catch (OperationCanceledException)
    {
        return Failed(item, cycle, repetition, Stopwatch.GetElapsedTime(started), 0, "timeout_or_cancelled");
    }
    catch (HttpRequestException)
    {
        return Failed(item, cycle, repetition, Stopwatch.GetElapsedTime(started), 0, "connection_failure");
    }
}

static InferenceRequestMeasurement Failed(
    LoadedCase item, int cycle, int repetition, TimeSpan elapsed, int status, string error) =>
    new(item.Configuration.Id, item.Configuration.State, item.Configuration.PayloadSha256,
        cycle, repetition, elapsed.Ticks * 100L, 0, 0, 0, 0, 0,
        0, 0, 0, 0, null, null, null, null, status, false, null, false,
        item.Configuration.RepairRequired, null, error);

static async Task<string?> DetectVersionAsync(HttpClient client, Uri endpoint)
{
    try
    {
        using var document = JsonDocument.Parse(await client.GetStringAsync(new Uri(endpoint, "api/version")));
        return document.RootElement.TryGetProperty("version", out var version) ? version.GetString() : null;
    }
    catch (Exception exception) when (exception is HttpRequestException or JsonException)
    {
        return null;
    }
}

static async Task UnloadAndConfirmAsync(HttpClient client, Uri endpoint, string model)
{
    using var response = await client.PostAsJsonAsync(new Uri(endpoint, "api/generate"), new
    {
        model,
        prompt = "",
        stream = false,
        keep_alive = 0
    });
    response.EnsureSuccessStatusCode();
    for (var attempt = 0; attempt < 20; attempt++)
    {
        var resource = await ReadResourcesAsync(client, endpoint, model);
        if (resource.ModelTotalBytes == 0) return;
        await Task.Delay(250);
    }
    throw new InvalidOperationException($"Ollama did not unload model '{model}' within five seconds.");
}

static async Task<ResourceSnapshot> ReadResourcesAsync(HttpClient client, Uri endpoint, string model)
{
    long working = 0, privateBytes = 0, modelTotal = 0, modelVram = 0;
    var processCount = 0;
    string? unavailable = null;
    try
    {
        foreach (var process in Process.GetProcesses().Where(process =>
                     process.ProcessName.Contains("ollama", StringComparison.OrdinalIgnoreCase)))
        {
            using (process)
            {
                processCount++;
                working += process.WorkingSet64;
                privateBytes += process.PrivateMemorySize64;
            }
        }
    }
    catch (Exception exception) when (exception is InvalidOperationException or System.ComponentModel.Win32Exception)
    {
        unavailable = "process_memory:" + exception.GetType().Name;
    }
    try
    {
        using var document = JsonDocument.Parse(await client.GetStringAsync(new Uri(endpoint, "api/ps")));
        foreach (var item in document.RootElement.GetProperty("models").EnumerateArray())
        {
            if (!string.Equals(item.GetProperty("name").GetString(), model, StringComparison.OrdinalIgnoreCase)) continue;
            modelTotal = item.GetProperty("size").GetInt64();
            modelVram = item.GetProperty("size_vram").GetInt64();
        }
    }
    catch (Exception exception) when (exception is HttpRequestException or JsonException or KeyNotFoundException)
    {
        unavailable = string.Join(';', new[] { unavailable, "ollama_ps:" + exception.GetType().Name }
            .Where(value => value is not null));
    }
    return new(working, privateBytes, modelTotal, modelVram, processCount, unavailable);
}

sealed record LoadedCase(InferenceBenchmarkCase Configuration, FixedInferencePayload Payload);
sealed record ChatMessage(string Role, string Content);
sealed record ChatRequest(
    string Model,
    IReadOnlyList<ChatMessage> Messages,
    bool Stream,
    JsonElement? Format,
    bool Think,
    [property: JsonPropertyName("keep_alive")] string KeepAlive,
    ChatOptions Options);
sealed record ChatOptions(
    double Temperature,
    [property: JsonPropertyName("num_ctx")] int ContextTokens,
    [property: JsonPropertyName("num_predict")] int NumPredict,
    [property: JsonPropertyName("num_batch"), JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? BatchSize);
sealed record ChatEnvelope(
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

sealed class ResourceSampler : IAsyncDisposable
{
    private readonly CancellationTokenSource _stop = new();
    private readonly Task _task;
    private readonly object _gate = new();
    private ResourceSnapshot _peak;

    public ResourceSampler(Func<Task<ResourceSnapshot>> read, ResourceSnapshot initial)
    {
        _peak = initial;
        _task = Task.Run(async () =>
        {
            // /api/ps is intentionally sampled at a low rate. Faster polling
            // adds server/log contention to the workload being measured.
            using var timer = new PeriodicTimer(TimeSpan.FromSeconds(1));
            try
            {
                while (await timer.WaitForNextTickAsync(_stop.Token))
                {
                    var sample = await read();
                    lock (_gate)
                    {
                        _peak = new(Math.Max(_peak.WorkingSetBytes, sample.WorkingSetBytes),
                            Math.Max(_peak.PrivateBytes, sample.PrivateBytes),
                            Math.Max(_peak.ModelTotalBytes, sample.ModelTotalBytes),
                            Math.Max(_peak.ModelVramBytes, sample.ModelVramBytes),
                            Math.Max(_peak.ProcessCount, sample.ProcessCount),
                            _peak.UnavailableReason ?? sample.UnavailableReason);
                    }
                }
            }
            catch (OperationCanceledException) when (_stop.IsCancellationRequested) { }
        });
    }

    public ResourceSnapshot Peak { get { lock (_gate) return _peak; } }

    public async Task StopAsync()
    {
        if (_stop.IsCancellationRequested) return;
        _stop.Cancel();
        await _task;
    }

    public async ValueTask DisposeAsync()
    {
        await StopAsync();
        _stop.Dispose();
    }
}

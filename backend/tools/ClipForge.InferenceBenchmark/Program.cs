using System.Diagnostics;
using System.Net.Http.Json;
using System.Runtime.InteropServices;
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
var engineKind = manifest.Engine?.Kind ?? BenchmarkEngineKinds.Ollama;
var endpoint = new Uri((manifest.Engine?.BaseUrl ?? manifest.OllamaBaseUrl).TrimEnd('/') + "/");
var detectedVersion = engineKind == BenchmarkEngineKinds.Ollama
    ? await DetectVersionAsync(client, endpoint)
    : await DetectLlamaCppVersionAsync(client, endpoint);
if (engineKind == BenchmarkEngineKinds.Ollama)
    await UnloadAndConfirmAsync(client, endpoint, manifest.Model.Name);
var before = await ReadResourcesAsync(client, endpoint, manifest.Model.Name, engineKind);
await using var sampler = new ResourceSampler(
    () => ReadResourcesAsync(client, endpoint, manifest.Model.Name, engineKind), before);
await using var systemTelemetry = await SystemTelemetrySampler.StartAsync(manifestDirectory);
var requests = new List<InferenceRequestMeasurement>();

try
{
    var cases = manifest.Cases.Select(item => new LoadedCase(item, LoadPayload(item, manifestDirectory))).ToArray();
    foreach (var item in cases)
    {
        for (var warmup = 0; warmup < manifest.WarmupRuns; warmup++)
        {
            if (engineKind == BenchmarkEngineKinds.Ollama && item.Configuration.State == BenchmarkStates.Cold)
                await UnloadAndConfirmAsync(client, endpoint, manifest.Model.Name);
            _ = await MeasureAsync(client, endpoint, manifest, item, 0, warmup + 1, engineKind);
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
                if (engineKind == BenchmarkEngineKinds.Ollama && item.Configuration.State == BenchmarkStates.Cold)
                    await UnloadAndConfirmAsync(client, endpoint, manifest.Model.Name);
                requests.Add(await MeasureAsync(client, endpoint, manifest, item, cycle, repetition, engineKind));
            }
        }
    }
}
finally
{
    await sampler.StopAsync();
    await systemTelemetry.StopAsync();
    if (engineKind == BenchmarkEngineKinds.Ollama)
        await UnloadAndConfirmAsync(client, endpoint, manifest.Model.Name);
}

var after = await ReadResourcesAsync(client, endpoint, manifest.Model.Name, engineKind);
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
        .OrderBy(item => item.CaseId, StringComparer.Ordinal).ToArray(),
    systemTelemetry.Capture);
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
    int repetition,
    string engineKind)
{
    if (engineKind == BenchmarkEngineKinds.LlamaCppOpenAi)
        return await MeasureLlamaCppAsync(client, endpoint, manifest, item, cycle, repetition);

    var sampler = manifest.Runner.Sampler ?? new BenchmarkSampler();
    var request = new ChatRequest(
        manifest.Model.Name,
        [new("system", item.Payload.System), new("user", item.Payload.User)],
        false,
        item.Payload.Format,
        manifest.Runner.Think,
        manifest.Runner.KeepAlive,
        new(manifest.Runner.Temperature, manifest.Runner.ContextTokens,
            manifest.Runner.NumPredict, manifest.Runner.BatchSize, sampler.TopK, sampler.TopP,
            sampler.MinP, sampler.PresencePenalty, sampler.RepeatPenalty, sampler.RepeatLastN, sampler.Seed));
    var startedAt = DateTimeOffset.UtcNow;
    var started = Stopwatch.GetTimestamp();
    try
    {
        using var response = await client.PostAsJsonAsync(new Uri(endpoint, "api/chat"), request,
            InferenceBenchmarkProtocol.JsonOptions);
        var body = await response.Content.ReadAsStringAsync();
        var elapsed = Stopwatch.GetElapsedTime(started);
        if (!response.IsSuccessStatusCode)
            return Failed(item, cycle, repetition, elapsed, (int)response.StatusCode, $"http_{(int)response.StatusCode}", startedAt);
        ChatEnvelope? envelope;
        try
        {
            envelope = JsonSerializer.Deserialize<ChatEnvelope>(body, InferenceBenchmarkProtocol.JsonOptions);
        }
        catch (JsonException)
        {
            return Failed(item, cycle, repetition, elapsed, (int)response.StatusCode, "invalid_ollama_envelope", startedAt);
        }
        if (envelope is null)
            return Failed(item, cycle, repetition, elapsed, (int)response.StatusCode, "empty_ollama_envelope", startedAt);
        var content = envelope.Message?.Content ?? "";
        var jsonValid = true;
        string? responseHash = null;
        try { responseHash = InferenceBenchmarkProtocol.CanonicalJsonHash(content); }
        catch (JsonException) { jsonValid = false; }
        var semanticValid = ValidateSyntheticCase(item.Configuration.Id, content, jsonValid);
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
            item.Configuration.RepairRequired, responseHash, null, startedAt, DateTimeOffset.UtcNow, semanticValid);
    }
    catch (OperationCanceledException)
    {
        return Failed(item, cycle, repetition, Stopwatch.GetElapsedTime(started), 0, "timeout_or_cancelled", startedAt);
    }
    catch (HttpRequestException)
    {
        return Failed(item, cycle, repetition, Stopwatch.GetElapsedTime(started), 0, "connection_failure", startedAt);
    }
}

static async Task<InferenceRequestMeasurement> MeasureLlamaCppAsync(
    HttpClient client,
    Uri endpoint,
    InferenceBenchmarkManifest manifest,
    LoadedCase item,
    int cycle,
    int repetition)
{
    var sampler = manifest.Runner.Sampler ?? new BenchmarkSampler();
    var schema = item.Payload.Format ?? JsonDocument.Parse("{\"type\":\"object\"}").RootElement.Clone();
    var request = new
    {
        model = manifest.Model.Name,
        messages = new[] { new { role = "system", content = item.Payload.System }, new { role = "user", content = item.Payload.User } },
        stream = false,
        max_tokens = manifest.Runner.NumPredict,
        temperature = manifest.Runner.Temperature,
        top_k = sampler.TopK,
        top_p = sampler.TopP,
        min_p = sampler.MinP,
        presence_penalty = sampler.PresencePenalty,
        repeat_penalty = sampler.RepeatPenalty,
        repeat_last_n = sampler.RepeatLastN,
        seed = sampler.Seed,
        response_format = new { type = "json_schema", json_schema = new { name = item.Configuration.Id.Replace('-', '_'), strict = true, schema } }
    };
    var startedAt = DateTimeOffset.UtcNow;
    var started = Stopwatch.GetTimestamp();
    try
    {
        using var response = await client.PostAsJsonAsync(new Uri(endpoint, "v1/chat/completions"), request,
            InferenceBenchmarkProtocol.JsonOptions);
        var body = await response.Content.ReadAsStringAsync();
        var elapsed = Stopwatch.GetElapsedTime(started);
        if (!response.IsSuccessStatusCode)
            return Failed(item, cycle, repetition, elapsed, (int)response.StatusCode,
                $"http_{(int)response.StatusCode}", startedAt);
        using var document = JsonDocument.Parse(body);
        var root = document.RootElement;
        var content = root.GetProperty("choices")[0].GetProperty("message").GetProperty("content").GetString() ?? "";
        var finishReason = root.GetProperty("choices")[0].GetProperty("finish_reason").GetString();
        var usage = root.GetProperty("usage");
        var timings = root.GetProperty("timings");
        var promptTokens = usage.GetProperty("prompt_tokens").GetInt32();
        var outputTokens = usage.GetProperty("completion_tokens").GetInt32();
        var promptMilliseconds = timings.GetProperty("prompt_ms").GetDouble();
        var predictedMilliseconds = timings.GetProperty("predicted_ms").GetDouble();
        var promptNanoseconds = (long)Math.Round(promptMilliseconds * 1_000_000d);
        var predictedNanoseconds = (long)Math.Round(predictedMilliseconds * 1_000_000d);
        var wallNanoseconds = elapsed.Ticks * 100L;
        var jsonValid = true;
        string? responseHash = null;
        try { responseHash = InferenceBenchmarkProtocol.CanonicalJsonHash(content); }
        catch (JsonException) { jsonValid = false; }
        var semanticValid = ValidateSyntheticCase(item.Configuration.Id, content, jsonValid);
        return new(item.Configuration.Id, item.Configuration.State, item.Configuration.PayloadSha256,
            cycle, repetition, wallNanoseconds, promptNanoseconds + predictedNanoseconds, 0,
            promptNanoseconds, predictedNanoseconds,
            Math.Max(0, wallNanoseconds - promptNanoseconds - predictedNanoseconds),
            promptTokens, 0, promptTokens, outputTokens, 0,
            promptMilliseconds > 0 ? promptTokens * 1_000d / promptMilliseconds : null,
            predictedMilliseconds > 0 ? outputTokens * 1_000d / predictedMilliseconds : null,
            outputTokens > 0 ? predictedMilliseconds / outputTokens : null,
            (int)response.StatusCode, true, finishReason, jsonValid, item.Configuration.RepairRequired,
            responseHash, null, startedAt, DateTimeOffset.UtcNow, semanticValid);
    }
    catch (OperationCanceledException)
    {
        return Failed(item, cycle, repetition, Stopwatch.GetElapsedTime(started), 0, "timeout_or_cancelled", startedAt);
    }
    catch (Exception exception) when (exception is HttpRequestException or JsonException or KeyNotFoundException)
    {
        return Failed(item, cycle, repetition, Stopwatch.GetElapsedTime(started), 0,
            "invalid_llama_cpp_response:" + exception.GetType().Name, startedAt);
    }
}

static bool? ValidateSyntheticCase(string caseId, string content, bool jsonValid)
{
    if (caseId != "decode-fixed") return null;
    if (!jsonValid) return false;
    try
    {
        using var document = JsonDocument.Parse(content);
        if (!document.RootElement.TryGetProperty("values", out var values) ||
            values.ValueKind != JsonValueKind.Array || values.GetArrayLength() != 256)
            return false;
        var expected = 0;
        foreach (var value in values.EnumerateArray())
        {
            if (value.ValueKind != JsonValueKind.Number || !value.TryGetInt32(out var actual) || actual != expected++)
                return false;
        }
        return expected == 256;
    }
    catch (JsonException)
    {
        return false;
    }
}

static InferenceRequestMeasurement Failed(
    LoadedCase item, int cycle, int repetition, TimeSpan elapsed, int status, string error,
    DateTimeOffset? startedAt = null) =>
    new(item.Configuration.Id, item.Configuration.State, item.Configuration.PayloadSha256,
        cycle, repetition, elapsed.Ticks * 100L, 0, 0, 0, 0, 0,
        0, 0, 0, 0, null, null, null, null, status, false, null, false,
        item.Configuration.RepairRequired, null, error, startedAt, DateTimeOffset.UtcNow);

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

static async Task<string?> DetectLlamaCppVersionAsync(HttpClient client, Uri endpoint)
{
    try
    {
        using var document = JsonDocument.Parse(await client.GetStringAsync(new Uri(endpoint, "props")));
        return document.RootElement.TryGetProperty("build_info", out var build) ? build.GetString() : null;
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

static async Task<ResourceSnapshot> ReadResourcesAsync(
    HttpClient client,
    Uri endpoint,
    string model,
    string engineKind = BenchmarkEngineKinds.Ollama)
{
    long working = 0, privateBytes = 0, modelTotal = 0, modelVram = 0;
    var processCount = 0;
    string? unavailable = null;
    try
    {
        foreach (var process in Process.GetProcesses().Where(process =>
                     process.ProcessName.Contains("ollama", StringComparison.OrdinalIgnoreCase) ||
                     process.ProcessName.Contains("llama", StringComparison.OrdinalIgnoreCase)))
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
    if (engineKind == BenchmarkEngineKinds.Ollama) try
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
    else
    {
        unavailable = string.Join(';', new[] { unavailable, "model_allocation:llama_cpp_api_unavailable" }
            .Where(value => value is not null));
    }
    var memory = new MemoryStatusEx();
    var memoryRead = NativeMethods.GlobalMemoryStatusEx(memory);
    long? memoryAvailable = memoryRead ? (long)memory.AvailPhys : null;
    long? committed = memoryRead ? (long)(memory.TotalPageFile - memory.AvailPageFile) : null;
    long? commitLimit = memoryRead ? (long)memory.TotalPageFile : null;
    return new(working, privateBytes, modelTotal, modelVram, processCount, unavailable,
        memoryAvailable, committed, commitLimit);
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
    [property: JsonPropertyName("num_batch"), JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? BatchSize,
    [property: JsonPropertyName("top_k")] int TopK,
    [property: JsonPropertyName("top_p")] double TopP,
    [property: JsonPropertyName("min_p")] double MinP,
    [property: JsonPropertyName("presence_penalty")] double PresencePenalty,
    [property: JsonPropertyName("repeat_penalty")] double RepeatPenalty,
    [property: JsonPropertyName("repeat_last_n")] int RepeatLastN,
    [property: JsonPropertyName("seed"), JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] int? Seed);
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

[StructLayout(LayoutKind.Sequential, CharSet = CharSet.Auto)]
sealed class MemoryStatusEx
{
    public uint Length = (uint)Marshal.SizeOf<MemoryStatusEx>();
    public uint MemoryLoad;
    public ulong TotalPhys;
    public ulong AvailPhys;
    public ulong TotalPageFile;
    public ulong AvailPageFile;
    public ulong TotalVirtual;
    public ulong AvailVirtual;
    public ulong AvailExtendedVirtual;
}

static class NativeMethods
{
    [DllImport("kernel32.dll", CharSet = CharSet.Auto, SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    public static extern bool GlobalMemoryStatusEx([In, Out] MemoryStatusEx buffer);
}

sealed class SystemTelemetrySampler : IAsyncDisposable
{
    private readonly Process? _process;
    private Task? _reader;
    private readonly List<TelemetryCounterStatus> _availability = [];
    private readonly List<SystemTelemetrySample> _samples = [];
    private readonly object _gate = new();
    private string? _error;

    private SystemTelemetrySampler(Process? process, Task? reader, string? error)
    {
        _process = process;
        _reader = reader;
        _error = error;
    }

    public SystemTelemetryCapture Capture
    {
        get
        {
            lock (_gate)
                return new("Windows WDDM and performance counters via CIM", 1000,
                    _availability.ToArray(), _samples.ToArray(), _error);
        }
    }

    public static Task<SystemTelemetrySampler> StartAsync(string manifestDirectory)
    {
        var script = FindTelemetryScript(manifestDirectory);
        if (script is null)
            return Task.FromResult(new SystemTelemetrySampler(null, null,
                "scripts/sample-inference-system-state.ps1 was not found."));
        try
        {
            var start = new ProcessStartInfo
            {
                FileName = "powershell.exe",
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true
            };
            start.ArgumentList.Add("-NoProfile");
            start.ArgumentList.Add("-ExecutionPolicy");
            start.ArgumentList.Add("Bypass");
            start.ArgumentList.Add("-File");
            start.ArgumentList.Add(script);
            start.ArgumentList.Add("-IntervalMilliseconds");
            start.ArgumentList.Add("1000");
            var process = Process.Start(start) ?? throw new InvalidOperationException("Telemetry process did not start.");
            var sampler = new SystemTelemetrySampler(process, null, null);
            sampler._reader = Task.Run(async () =>
            {
                while (await process.StandardOutput.ReadLineAsync() is { } line)
                {
                    if (string.IsNullOrWhiteSpace(line)) continue;
                    try
                    {
                        using var document = JsonDocument.Parse(line);
                        var root = document.RootElement;
                        var kind = root.GetProperty("kind").GetString();
                        lock (sampler._gate)
                        {
                            if (kind == "availability")
                            {
                                var values = root.GetProperty("metrics").Deserialize<IReadOnlyList<TelemetryCounterStatus>>(
                                    InferenceBenchmarkProtocol.JsonOptions);
                                if (values is not null) sampler._availability.AddRange(values);
                            }
                            else if (kind == "sample")
                            {
                                var value = root.Deserialize<SystemTelemetryEnvelope>(InferenceBenchmarkProtocol.JsonOptions);
                                if (value is not null)
                                    sampler._samples.Add(new(value.Timestamp, value.Memory, value.GpuAdapters,
                                        value.GpuEngines, value.Processes));
                            }
                        }
                    }
                    catch (JsonException exception)
                    {
                        lock (sampler._gate) sampler._error ??= "telemetry_json:" + exception.GetType().Name;
                    }
                }
            });
            return Task.FromResult(sampler);
        }
        catch (Exception exception) when (exception is InvalidOperationException or System.ComponentModel.Win32Exception)
        {
            return Task.FromResult(new SystemTelemetrySampler(null, null,
                "telemetry_start:" + exception.GetType().Name));
        }
    }

    public async Task StopAsync()
    {
        if (_process is null) return;
        try
        {
            if (!_process.HasExited) _process.Kill(entireProcessTree: true);
            if (_reader is not null) await _reader;
            var stderr = await _process.StandardError.ReadToEndAsync();
            if (!string.IsNullOrWhiteSpace(stderr))
            {
                lock (_gate) _error ??= "telemetry_stderr:" + stderr.Trim().Split('\n')[0];
            }
        }
        catch (InvalidOperationException) { }
    }

    public async ValueTask DisposeAsync()
    {
        await StopAsync();
        _process?.Dispose();
    }

    private static string? FindTelemetryScript(string startDirectory)
    {
        var directory = new DirectoryInfo(startDirectory);
        while (directory is not null)
        {
            var candidate = Path.Combine(directory.FullName, "scripts", "sample-inference-system-state.ps1");
            if (File.Exists(candidate)) return candidate;
            directory = directory.Parent;
        }
        return null;
    }
}

sealed record SystemTelemetryEnvelope(
    string Kind,
    DateTimeOffset Timestamp,
    MemoryTelemetry Memory,
    IReadOnlyList<GpuAdapterTelemetry> GpuAdapters,
    IReadOnlyList<GpuEngineTelemetry> GpuEngines,
    IReadOnlyList<ConcurrentProcessTelemetry> Processes);

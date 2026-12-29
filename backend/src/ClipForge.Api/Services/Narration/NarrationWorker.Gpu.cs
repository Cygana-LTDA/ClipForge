using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.NarrationVoices;

namespace ClipForge.Api.Services.Narration;

/// <summary>
/// A GPU narration model: a pinned checkpoint the F0 voice benchmark verified (repository revision and the SHA-256
/// Hugging Face published for its large files) and how its voice is made (<paramref name="Mode"/>: <c>custom</c> built-in
/// speakers, <c>design</c> from a text description, <c>clone</c> from the user's reference clip).
/// </summary>
/// <param name="Engine">Adapter in audio/narracao/gpu_engine.py (<c>qwen</c> or <c>voxcpm2</c>).</param>
/// <param name="Files">Weight files under <paramref name="Directory"/> with their pinned SHA-256.</param>
/// <param name="Voices">Profile voice → engine speaker (the speaker is only used by <c>custom</c>).</param>
/// <param name="Package">Package folder in the venv's site-packages that the engine imports.</param>
internal sealed record GpuModelSpec(
    string Id, string Engine, string Directory, string Revision, IReadOnlyList<(string Path, string Sha256)> Files, string Mode,
    IReadOnlyDictionary<string, string> Voices, IReadOnlyList<string> Languages, string Package, bool SupportsStyle)
{
    /// <summary>
    /// Bump when the text normalizers, sentence pauses, engine settings or post-processing of audio/narracao change:
    /// the version is part of every profile, so existing profiles stop matching instead of mixing old and new audio in
    /// one narration.
    /// </summary>
    public const int PipelineVersion = 1;

    public string Version => $"{Revision[..12]}/pipeline-{PipelineVersion}";

    private const string QwenTokenizer = "836b7b357f5ea43e889936a3709af68dfe3751881acefe4ecf0dbd30ba571258";
    private const string VoxCpmRevision = "7936080b41163874f38610f46f438e2c0757f9fd";
    private static readonly (string, string)[] VoxCpmFiles =
    [
        ("model.safetensors", "f7f964cfa9da23653baec6e6f7750719977ad944ed9f95fe52fe3a620506891d"),
        ("audiovae.pth", "94b5d51e107e0507d4acc976cfdadb64edd6fd06d1f751dadbf2fd1594274bf1"),
    ];

    private static Dictionary<string, string> Voice(string voice) => new() { [voice] = "" };

    // Same revisions and hashes as skills/clipforge-animation-benchmarks/scripts/voice/models.json.
    public static readonly IReadOnlyList<GpuModelSpec> Pinned =
    [
        new(NarrationEngines.VoxCpmCloneModelId, "voxcpm2", "voxcpm2", VoxCpmRevision, VoxCpmFiles, "clone",
            Voice(NarrationEngines.VoxCpmCloneUser), NarrationEngines.PortugueseLanguages, "voxcpm", SupportsStyle: false),
        new(NarrationEngines.VoxCpmDesignModelId, "voxcpm2", "voxcpm2", VoxCpmRevision, VoxCpmFiles, "design",
            Voice(NarrationEngines.VoxCpmDesignedPtBr), NarrationEngines.PortugueseLanguages, "voxcpm", SupportsStyle: true),
        new(NarrationEngines.QwenCustomVoiceModelId, "qwen", "qwen3-tts-1.7b-customvoice", "0c0e3051f131929182e2c023b9537f8b1c68adfe",
            [("model.safetensors", "38b1d5971bdbd982b561cccec982669a53b0537c3cf5e9bd4778ed07bb2f5137"),
                ("speech_tokenizer/model.safetensors", QwenTokenizer)], "custom",
            new Dictionary<string, string> { [NarrationEngines.QwenAiden] = "Aiden", [NarrationEngines.QwenRyan] = "Ryan" },
            NarrationEngines.EnglishLanguages, "qwen_tts", SupportsStyle: true),
        new(NarrationEngines.QwenVoiceDesignModelId, "qwen", "qwen3-tts-1.7b-voicedesign", "5ecdb67327fd37bb2e042aab12ff7391903235d3",
            [("model.safetensors", "391e8db219f292c515297cdceeb43e4eae67cdde35fa57e79a6a8a532fca0522"),
                ("speech_tokenizer/model.safetensors", QwenTokenizer)], "design",
            Voice(NarrationEngines.QwenDesignedPtBr), NarrationEngines.PortugueseLanguages, "qwen_tts", SupportsStyle: true),
        new(NarrationEngines.QwenBaseModelId, "qwen", "qwen3-tts-1.7b-base", "fd4b254389122332181a7c3db7f27e918eec64e3",
            [("model.safetensors", "38fc7fc51c5e776e840414b6fd443962e9411b9654888fd7913e4da643cb857c"),
                ("speech_tokenizer/model.safetensors", QwenTokenizer)], "clone",
            Voice(NarrationEngines.QwenCloneUser), NarrationEngines.PortugueseLanguages, "qwen_tts", SupportsStyle: false),
    ];

    /// <summary>
    /// Built-in and designed voices accept a style instruction (Qwen <c>instruct</c>, or an extension of the design
    /// description). Clones follow only their reference clip and transcript: neither engine's cloning mode has an
    /// instruction input.
    /// </summary>
    public static bool TakesStyle(string modelId) =>
        Pinned.FirstOrDefault(spec => spec.Id == modelId)?.SupportsStyle == true;
}

/// <summary>
/// Configuration section <c>Narration:Gpu</c>, shared by every GPU engine, with <c>Narration:Gpu:Qwen</c> and
/// <c>Narration:Gpu:VoxCpm</c> for engine settings. The clone reference and the design description are the same for
/// both engines: one user voice, one designed narrator. Paths accept environment variables such as %USERPROFILE%.
/// <paramref name="CloneFromConvention"/> is true when neither clone key is configured and the reference comes from the
/// repository convention (<c>voices/pt-BR/</c>); <paramref name="CloneProblem"/> then says what is missing there.
/// </summary>
internal sealed record GpuNarrationOptions(
    string? ModelsRoot, string Python, string DeviceName, string HipVisibleDevices, int GenerationTimeoutSeconds,
    int LoadTimeoutSeconds, string AllocConf, string? DesignedVoiceDescription, string? CloneReferenceWav,
    string? CloneReferenceText, decimal RoomToneDbfs, string? BreathSample, string QwenAttention, int QwenMaxNewTokens,
    decimal VoxCpmCfgValue, int VoxCpmInferenceTimesteps, bool CloneFromConvention = false, string? CloneProblem = null)
{
    /// <summary>Settings that change the audio of one engine; they are part of its voice identity hash.</summary>
    public object Settings(string engine) => engine == "qwen"
        ? new { attention = QwenAttention, maxNewTokens = QwenMaxNewTokens }
        : new { cfgValue = VoxCpmCfgValue, inferenceTimesteps = VoxCpmInferenceTimesteps };
}

public sealed partial class NarrationWorker
{
    private readonly Dictionary<string, (FileStamp Stamp, string Hash)> weightHashes = new(StringComparer.OrdinalIgnoreCase);
    private bool weightHashesLoaded;

    /// <summary>Data-root file that keeps the weight hashes across API restarts (<see cref="WeightHashAsync"/>).</summary>
    internal string WeightHashCachePath =>
        paths.SafeUnderRoot(Path.Combine(paths.Root, "production", "narration", "weight-hashes.json"));

    /// <summary>
    /// Repository convention of the user's clone reference (F6, user decision of 15/12/2026): a 24 kHz WAV and its exact
    /// transcript (UTF-8) in <c>voices/pt-BR/</c> at the repository root. The folder is gitignored (<c>voices/*</c>,
    /// only its README is tracked): the user's voice is never committed or pushed. Used only when neither
    /// <c>Narration:Gpu:CloneReferenceWav</c> nor <c>Narration:Gpu:CloneReferenceText</c> is configured.
    /// </summary>
    internal string CloneConventionWav => Path.Combine(paths.RepositoryRoot, "voices", "pt-BR", "clone-reference.24k.wav");

    internal string CloneConventionText => Path.Combine(paths.RepositoryRoot, "voices", "pt-BR", "clone-reference.txt");

    /// <summary>
    /// The convention reference: the WAV path and the transcript with surrounding whitespace (and a BOM) removed, or the
    /// reason it cannot be used, naming both paths. The transcript is part of the voice identity hash, so a stray newline
    /// must not create another voice.
    /// </summary>
    private (string? Wav, string? Text, string? Problem) CloneConvention()
    {
        var wav = CloneConventionWav;
        var transcript = CloneConventionText;
        string? text = null;
        if (File.Exists(transcript))
        {
            text = File.ReadAllText(transcript, System.Text.Encoding.UTF8).Trim();
            if (text.Length == 0)
                text = null;
        }
        if (File.Exists(wav) && text is not null)
            return (wav, text, null);
        return (null, null,
            $"A voz clonada não tem referência. Procurado na convenção do repositório (pasta voices/, ignorada pelo Git): "
            + $"{wav} ({(File.Exists(wav) ? "encontrado" : "ausente")}) e {transcript} "
            + $"({(File.Exists(transcript) ? text is null ? "vazio" : "encontrado" : "ausente")}, transcrição exata em UTF-8). "
            + "Ou configure Narration:Gpu:CloneReferenceWav e Narration:Gpu:CloneReferenceText.");
    }

    internal GpuNarrationOptions GpuOptions()
    {
        var section = configuration.GetSection("Narration:Gpu");
        string? FullPath(string key) => section[key] is { } value && !string.IsNullOrWhiteSpace(value)
            ? Path.GetFullPath(Environment.ExpandEnvironmentVariables(value.Trim()), paths.RepositoryRoot)
            : null;
        string? Text(string key) => section[key] is { } value && !string.IsNullOrWhiteSpace(value) ? value.Trim() : null;
        // Configuration always wins: the convention applies only when NEITHER clone key is set, so a configured WAV is
        // never paired with the convention's transcript (or the reverse).
        var (cloneWav, cloneText) = (FullPath("CloneReferenceWav"), Text("CloneReferenceText"));
        var fromConvention = cloneWav is null && cloneText is null;
        string? cloneProblem = null;
        if (fromConvention)
            (cloneWav, cloneText, cloneProblem) = CloneConvention();
        return new(
            FullPath("ModelsRoot"), FullPath("PythonExecutable") ?? Python, Text("DeviceName") ?? "RX 9060 XT",
            Text("HipVisibleDevices") ?? "0",
            Math.Clamp(section.GetValue("GenerationTimeoutSeconds", 120), 5, 1800),
            Math.Clamp(section.GetValue("LoadTimeoutSeconds", 600), 5, 3600),
            section["AllocConf"] ?? "expandable_segments:True",
            Text("DesignedVoiceDescription"), cloneWav, cloneText,
            Math.Clamp(section.GetValue("RoomToneDbfs", -62m), -90m, -40m), FullPath("BreathSample"),
            Text("Qwen:Attention") is "eager" ? "eager" : "sdpa",
            Math.Clamp(section.GetValue("Qwen:MaxNewTokens", 2048), 64, 8192),
            Math.Clamp(section.GetValue("VoxCpm:CfgValue", 2.0m), 0.5m, 10m),
            Math.Clamp(section.GetValue("VoxCpm:InferenceTimesteps", 10), 1, 100), fromConvention, cloneProblem);
    }

    /// <summary>
    /// GPU models whose pinned weights are present with the published SHA-256 in <c>Narration:Gpu:ModelsRoot</c> and whose
    /// engine package is installed in the narration venv. Weight hashes are cached by (full path, size, modification time),
    /// in memory and in <see cref="WeightHashCachePath"/>: only the very first read hashes every installed checkpoint
    /// (about 18 GB with both engines); a restart reuses the result, and any change of path, size or time re-hashes.
    /// </summary>
    private async Task<IReadOnlyList<NarrationModel>> GpuCatalogAsync(CancellationToken ct)
    {
        var options = GpuOptions();
        var models = new List<NarrationModel>();
        foreach (var (spec, directory) in InstalledGpuModels(options))
        {
            var verified = true;
            foreach (var (file, sha) in spec.Files)
            {
                var path = Path.Combine(directory, file);
                if (!File.Exists(path) || await WeightHashAsync(path, ct) != sha)
                {
                    verified = false;
                    break;
                }
            }
            if (!verified)
                continue;
            var (voicesHash, unavailable) = await GpuVoiceAsync(spec, options, ct);
            models.Add(new NarrationModel(spec.Id, spec.Version, $"{spec.Engine}-rocm", spec.Files[0].Sha256, voicesHash,
                unavailable is null ? spec.Voices.Keys.Order(StringComparer.Ordinal).ToArray() : [], spec.Languages,
                unavailable is null ? null : spec.Voices.Keys.ToDictionary(voice => voice, _ => unavailable),
                SupportsSeed: true, SupportsStyle: spec.SupportsStyle));
        }
        return models;
    }

    // Present on disk, not verified yet.
    private List<(GpuModelSpec Spec, string Directory)> InstalledGpuModels(GpuNarrationOptions options) =>
        options.ModelsRoot is not { } root || !File.Exists(options.Python) || !File.Exists(Script)
            ? []
            : gpuModels.Select(spec => (Spec: spec, Directory: Path.Combine(root, spec.Directory)))
                .Where(row => GpuPackageInstalled(options.Python, row.Spec.Package) && File.Exists(Path.Combine(row.Directory, "config.json")))
                .ToList();

    // Windows venv layout (the only platform with the ROCm build in use). Importing torch to probe would take seconds.
    private static bool GpuPackageInstalled(string python, string package) =>
        File.Exists(Path.Combine(Path.GetDirectoryName(python)!, "..", "Lib", "site-packages", package, "__init__.py"));

    /// <summary>
    /// The voice identity hash and, when the voice cannot be used, why. The hash covers what defines the voice (speaker
    /// names, the design description, or the clone reference bytes and transcript) and the engine settings, so a profile
    /// created with one description or reference can never be rendered with another.
    /// </summary>
    private static async Task<(string Hash, string? Unavailable)> GpuVoiceAsync(
        GpuModelSpec spec, GpuNarrationOptions options, CancellationToken ct)
    {
        var settings = options.Settings(spec.Engine);
        switch (spec.Mode)
        {
            case "custom":
                return (JsonHash(new { engine = spec.Engine, mode = spec.Mode, settings,
                    speakers = spec.Voices.OrderBy(pair => pair.Key, StringComparer.Ordinal) }), null);
            case "design":
                return options.DesignedVoiceDescription is { } description
                    ? (JsonHash(new { engine = spec.Engine, mode = spec.Mode, settings, description }), null)
                    : (JsonHash(new { engine = spec.Engine, mode = spec.Mode, settings, description = (string?)null }),
                        "Configure Narration:Gpu:DesignedVoiceDescription com a descrição da voz desenhada.");
            default:
                if (options.CloneReferenceWav is not { } wav || options.CloneReferenceText is not { } text || !File.Exists(wav))
                {
                    return (JsonHash(new { engine = spec.Engine, mode = spec.Mode, settings, reference = (string?)null }),
                        options.CloneProblem
                        ?? "A voz clonada configurada está incompleta: Narration:Gpu:CloneReferenceWav precisa apontar um WAV existente "
                        + $"({options.CloneReferenceWav ?? "não configurado"}) e Narration:Gpu:CloneReferenceText ter a transcrição exata "
                        + $"({(options.CloneReferenceText is null ? "não configurada" : "configurada")}). Sem as duas chaves, a API usa "
                        + "voices/pt-BR/clone-reference.24k.wav e voices/pt-BR/clone-reference.txt na raiz do repositório.");
                }
                return (JsonHash(new { engine = spec.Engine, mode = spec.Mode, settings, referenceSha256 = await HashAsync(wav, ct),
                    referenceText = text }), null);
        }
    }

    // Callers hold catalogLock, so the dictionary and the cache file have a single writer.
    private async Task<string> WeightHashAsync(string path, CancellationToken ct)
    {
        path = Path.GetFullPath(path);
        if (!weightHashesLoaded)
        {
            await LoadWeightHashesAsync(ct);
            weightHashesLoaded = true;
        }
        var stamp = Stamp(path);
        if (weightHashes.TryGetValue(path, out var known) && known.Stamp == stamp)
            return known.Hash;
        var hash = await HashAsync(path, ct);
        if (Stamp(path) != stamp)
            throw new IOException("Os pesos do modelo mudaram durante a leitura do catálogo.");
        weightHashes[path] = (stamp, hash);
        await SaveWeightHashesAsync(ct);
        return hash;
    }

    /// <summary>
    /// Reads the persisted weight hashes. The file is a cache, not a contract: a missing, unreadable or malformed file
    /// (or entry) is ignored and the weights are hashed again. It only lives in the local data root; the pinned hashes
    /// they are compared with stay in <see cref="GpuModelSpec.Pinned"/>.
    /// </summary>
    private async Task LoadWeightHashesAsync(CancellationToken ct)
    {
        try
        {
            if (!File.Exists(WeightHashCachePath))
                return;
            await using var stream = File.OpenRead(WeightHashCachePath);
            var cache = await JsonSerializer.DeserializeAsync<WeightHashCache>(stream, ProductionJson.Options, ct);
            if (cache is not { Version: WeightHashCache.CurrentVersion, Entries: { } entries })
                return;
            foreach (var entry in entries)
            {
                if (entry is { Path: { Length: > 0 } entryPath, Sha256: { Length: 64 } sha, Length: >= 0 } && Path.IsPathFullyQualified(entryPath)
                    && sha.All(char.IsAsciiHexDigitLower))
                    weightHashes[Path.GetFullPath(entryPath)] = (new FileStamp(entry.Length, entry.LastWriteUtc), sha);
            }
        }
        catch (Exception error) when (error is JsonException or IOException or UnauthorizedAccessException or NotSupportedException)
        {
            weightHashes.Clear();
        }
    }

    /// <summary>Writes the cache atomically (temporary file, then replace). A failed write only costs a future re-hash.</summary>
    private async Task SaveWeightHashesAsync(CancellationToken ct)
    {
        var target = WeightHashCachePath;
        var temporary = $"{target}.{Guid.NewGuid():N}.tmp";
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(target)!);
            var cache = new WeightHashCache(WeightHashCache.CurrentVersion, weightHashes
                .OrderBy(pair => pair.Key, StringComparer.OrdinalIgnoreCase)
                .Select(pair => new WeightHashEntry(pair.Key, pair.Value.Stamp.Length, pair.Value.Stamp.LastWriteUtc, pair.Value.Hash))
                .ToArray());
            await File.WriteAllBytesAsync(temporary, JsonSerializer.SerializeToUtf8Bytes(cache, ProductionJson.Options), ct);
            File.Move(temporary, target, overwrite: true);
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException)
        {
        }
        finally
        {
            try { File.Delete(temporary); }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException) { }
        }
    }

    private sealed record WeightHashCache(int Version, IReadOnlyList<WeightHashEntry>? Entries)
    {
        public const int CurrentVersion = 1;
    }

    private sealed record WeightHashEntry(string? Path, long Length, DateTime LastWriteUtc, string? Sha256);

    private static string JsonHash<T>(T value) =>
        Convert.ToHexStringLower(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(value, ProductionJson.Options)));

    /// <summary>
    /// A GPU engine renders a job's paragraphs in one worker process. The worker supervises the GPU process: 120 s
    /// without progress is a hang, a hung or failed paragraph is retried once in a fresh process, and a failure deletes
    /// the batch's files. Cancellation kills the whole process tree (ProcessRunner).
    /// </summary>
    public async Task<IReadOnlyList<NarrationAudioMeasurement>> RenderBatchAsync(NarrationVoiceProfileDocument profile,
        IReadOnlyList<NarrationRenderItem> items, Action<int>? onRendered, CancellationToken ct)
    {
        if (!NarrationEngines.IsGpu(profile.ModelId))
        {
            var results = new List<NarrationAudioMeasurement>(items.Count);
            foreach (var item in items)
            {
                ct.ThrowIfCancellationRequested();
                results.Add(await RenderAsync(profile, item.Text, item.OutputPath, ct));
                onRendered?.Invoke(results.Count);
            }
            return results;
        }
        if (items.Count == 0)
            return [];
        RequireInstalled(await GetCatalogAsync(ct), profile);
        var options = GpuOptions();
        var spec = gpuModels.Single(row => row.Id == profile.ModelId);
        var workspace = paths.SafeUnderRoot(Path.GetDirectoryName(Path.GetFullPath(items[0].OutputPath))!);
        foreach (var item in items)
        {
            if (!string.Equals(Path.GetDirectoryName(paths.SafeUnderRoot(item.OutputPath)), workspace, StringComparison.OrdinalIgnoreCase)
                || item.Seed is not >= 0)
                throw new InvalidOperationException("Os trechos da GPU precisam de seed e da mesma pasta de trabalho.");
        }

        object voice = spec.Mode switch
        {
            "custom" => new { mode = "custom", speaker = spec.Voices[profile.Voice] },
            "design" => new { mode = "design", description = options.DesignedVoiceDescription },
            _ => new { mode = "clone", reference = new { wav = options.CloneReferenceWav, text = options.CloneReferenceText } },
        };
        var runtime = new Dictionary<string, object>
        {
            ["deviceName"] = options.DeviceName, ["hipVisibleDevices"] = options.HipVisibleDevices,
            ["generationTimeoutSeconds"] = options.GenerationTimeoutSeconds, ["loadTimeoutSeconds"] = options.LoadTimeoutSeconds,
            ["allocConf"] = options.AllocConf,
        };
        if (spec.Engine == "qwen")
        {
            runtime["attention"] = options.QwenAttention;
            runtime["maxNewTokens"] = options.QwenMaxNewTokens;
        }
        else
        {
            runtime["cfgValue"] = options.VoxCpmCfgValue;
            runtime["inferenceTimesteps"] = options.VoxCpmInferenceTimesteps;
        }
        var command = new
        {
            action = "render-batch", engine = spec.Engine, language = profile.Language,
            modelPath = Path.Combine(options.ModelsRoot!, spec.Directory), voice, style = profile.Style,
            items = items.Select(item => new { text = item.Text, output = Path.GetFullPath(item.OutputPath), seed = item.Seed }),
            runtime, ffmpeg = "ffmpeg",
        };
        var input = Path.Combine(workspace, $"{Guid.NewGuid():N}.worker.json");
        var parser = new GpuOutputParser(items.Count, onRendered);
        try
        {
            await File.WriteAllBytesAsync(input, JsonSerializer.SerializeToUtf8Bytes(command, ProductionJson.Options), ct);
            // The worker enforces the per-generation limits; this outer limit only bounds a wedged supervisor.
            var timeout = TimeSpan.FromMinutes(Math.Min(360, 15 + 5 * items.Count));
            await runner.RunStreamingAsync(options.Python, [Script, input, workspace], parser.Accept, null, ct, workspace, timeout);
        }
        finally
        {
            File.Delete(input);
        }
        var measurements = parser.Result;
        if (measurements is null || measurements.Count != items.Count
            || measurements.Zip(items).Any(pair => pair.First is null || !IsValidSegment(pair.First, pair.Second.OutputPath)))
            throw new InvalidDataException("O worker de GPU retornou uma medição de áudio inválida.");
        return measurements;
    }

    /// <summary>
    /// Reads the worker's stdout lines. Only <c>progress</c> lines with a growing count within the batch and a single
    /// <c>result</c> line are accepted; any other line is ignored, and a second result invalidates the batch.
    /// </summary>
    internal sealed class GpuOutputParser(int total, Action<int>? onRendered)
    {
        private int completed;
        private int results;
        private IReadOnlyList<NarrationAudioMeasurement>? result;

        public IReadOnlyList<NarrationAudioMeasurement>? Result => results == 1 ? result : null;

        public void Accept(string line)
        {
            if (!line.StartsWith('{'))
                return;
            try
            {
                using var document = JsonDocument.Parse(line);
                var root = document.RootElement;
                if (root.ValueKind != JsonValueKind.Object || !root.TryGetProperty("type", out var type))
                    return;
                if (type.ValueEquals("progress") && root.TryGetProperty("completed", out var count)
                    && count.TryGetInt32(out var value) && value > completed && value <= total)
                {
                    completed = value;
                    onRendered?.Invoke(value);
                }
                else if (type.ValueEquals("result") && root.TryGetProperty("items", out var rows) && rows.ValueKind == JsonValueKind.Array)
                {
                    results++;
                    result = rows.Deserialize<NarrationAudioMeasurement[]>(ProductionJson.Options);
                }
            }
            catch (JsonException)
            {
            }
        }
    }
}

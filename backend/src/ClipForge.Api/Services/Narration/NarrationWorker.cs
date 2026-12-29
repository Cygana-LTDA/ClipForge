using System.IO.Compression;
using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.NarrationVoices;

namespace ClipForge.Api.Services.Narration;

/// <summary>
/// Runs <c>audio/narracao/narrate.py</c> in the narration venv. Kokoro renders one paragraph per process on the CPU;
/// the GPU engines (Qwen3-TTS, VoxCPM2) render a whole job per process (<see cref="RenderBatchAsync"/>,
/// NarrationWorker.Gpu.cs). The catalog also marks the configured default voice of each language (Narration:DefaultVoices).
/// </summary>
public sealed partial class NarrationWorker : INarrationWorker
{
    private const string ModelId = NarrationEngines.KokoroModelId;
    private const string ModelVersion = "1.0";
    private const string Provider = "kokoro-onnx-cpu";
    private const string ValidatedModelHash = "beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a";
    private const string ValidatedVoicesHash = "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d";
    private readonly SemaphoreSlim catalogLock = new(1);
    private readonly AppPaths paths;
    private readonly IExternalProcessRunner runner;
    private readonly IConfiguration configuration;
    private readonly IReadOnlyList<GpuModelSpec> gpuModels;
    private readonly string userProfile;
    private CatalogEntry? cached;
    private readonly Lock verificationLock = new();
    private Task<IReadOnlyList<NarrationModel>>? verification;

    /// <summary>The verification started by <see cref="PeekCatalogAsync"/>, for tests to await. Watching the cache file
    /// instead would hold it open, and Windows refuses to replace an open file: the last hashes would be lost.</summary>
    internal Task? Verification { get { lock (verificationLock) return verification; } }

    /// <summary>How long <see cref="PeekCatalogAsync"/> waits for the verified catalog; with the hashes known it takes
    /// well under a second. Settable for tests.</summary>
    internal TimeSpan PeekWait { get; init; } = TimeSpan.FromSeconds(2);

    public NarrationWorker(AppPaths paths, IExternalProcessRunner runner, IConfiguration configuration)
        : this(paths, runner, configuration, GpuModelSpec.Pinned) { }

    /// <summary>
    /// Tests substitute the pinned GPU weights with small files of known hash, and the user profile folder with a temp
    /// folder, so they never read the real per-user narration venv.
    /// </summary>
    internal NarrationWorker(AppPaths paths, IExternalProcessRunner runner, IConfiguration configuration,
        IReadOnlyList<GpuModelSpec> gpuModels, string? userProfile = null)
    {
        this.paths = paths;
        this.runner = runner;
        this.configuration = configuration;
        this.gpuModels = gpuModels;
        this.userProfile = userProfile ?? Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
    }

    /// <summary>Repository default of the narration venv (scripts/setup-narration.ps1).</summary>
    internal string RepositoryPython => Path.GetFullPath(".venv-narration/Scripts/python.exe", paths.RepositoryRoot);

    /// <summary>
    /// Per-user convention of the narration venv (F6, 15/12/2026): <c>%USERPROFILE%\.cache\clipforge\narration\venv-narration</c>.
    /// The venv and the GPU weights (~20 GB) live there and not in the repository because the repository sits inside
    /// OneDrive, which would sync them; only the small voice reference lives in the repository (<see cref="CloneConventionWav"/>).
    /// </summary>
    internal string UserPython => Path.Combine(userProfile, ".cache", "clipforge", "narration", "venv-narration", "Scripts", "python.exe");

    /// <summary>
    /// The narration Python, without persistent environment variables: <c>Narration:PythonExecutable</c> when configured
    /// (configuration always wins), else the repository <c>.venv-narration</c> when it exists, else the per-user venv
    /// (<see cref="UserPython"/>) when it exists. When none exists the repository path is returned and the catalog is
    /// empty, as before.
    /// </summary>
    private string Python
    {
        get
        {
            if (configuration["Narration:PythonExecutable"] is { } configured && !string.IsNullOrWhiteSpace(configured))
                return Path.GetFullPath(configured.Trim(), paths.RepositoryRoot);
            var repository = RepositoryPython;
            return !File.Exists(repository) && File.Exists(UserPython) ? UserPython : repository;
        }
    }

    /// <summary>The program of the narration, in this repository.</summary>
    internal const string RepositoryScript = "audio/narracao/narrate.py";

    private string Script => Resolve("WorkerScript", RepositoryScript);

    /// <summary>
    /// A configured program that is not there is an error with its name, and never another file in its place: the
    /// narration left the worker folder on 28/12/2026, and a local configuration written before that would only
    /// empty the catalog. Without configuration a missing program still means no voices, as in a disposable data root.
    /// </summary>
    private void RequireConfiguredScript()
    {
        if (configuration["Narration:WorkerScript"] is not null && !File.Exists(Script))
            throw new ProductionRequestException(StatusCodes.Status503ServiceUnavailable, "narration_worker_script_missing",
                $"Narration:WorkerScript aponta para {Script}, que não existe. O programa da narração fica em {RepositoryScript}: "
                + "apague essa chave da configuração local, ou corrija o caminho, e reinicie a API.");
    }

    private string Model => Resolve("ModelPath", "models/kokoro/kokoro-v1.0.onnx");
    private string Voices => Resolve("VoicesPath", "models/kokoro/voices-v1.0.bin");

    public async Task<IReadOnlyList<NarrationModel>> GetCatalogAsync(CancellationToken ct)
    {
        RequireConfiguredScript();
        await catalogLock.WaitAsync(ct);
        try
        {
            var models = new List<NarrationModel>();
            if (await KokoroCatalogAsync(ct) is { } kokoro)
                models.Add(kokoro);
            models.AddRange(await GpuCatalogAsync(ct));
            return WithDefaults(models);
        }
        finally
        {
            catalogLock.Release();
        }
    }

    /// <summary>
    /// The verified catalog when it is ready within <see cref="PeekWait"/>; otherwise the GPU models that are installed,
    /// marked <see cref="NarrationModel.Checking"/>, while the verification goes on by itself.
    /// </summary>
    public async Task<IReadOnlyList<NarrationModel>> PeekCatalogAsync(CancellationToken ct)
    {
        RequireConfiguredScript();
        Task<IReadOnlyList<NarrationModel>> running;
        lock (verificationLock)
        {
            // Detached from the request on purpose: a screen that gives up must not throw away minutes of hashing.
            // It only reads the weights and writes the hash cache atomically, so ending the process midway is safe.
            if (verification is not { IsCompleted: false })
                verification = Task.Run(() => GetCatalogAsync(CancellationToken.None), CancellationToken.None);
            running = verification;
        }
        if (await Task.WhenAny(running, Task.Delay(PeekWait, ct)) == running)
            return await running;
        ct.ThrowIfCancellationRequested();
        // Kokoro is verified first; when it is not there yet, the next read brings it.
        var models = new List<NarrationModel>();
        if (cached is { } kokoro)
            models.Add(kokoro.Model);
        models.AddRange(InstalledGpuModels(GpuOptions()).Select(row => new NarrationModel(row.Spec.Id, row.Spec.Version,
            $"{row.Spec.Engine}-rocm", row.Spec.Files[0].Sha256, "", [], row.Spec.Languages,
            row.Spec.Voices.Keys.ToDictionary(voice => voice, _ => "Conferindo os arquivos desta voz."),
            SupportsSeed: true, SupportsStyle: row.Spec.SupportsStyle, Checking: true)));
        return WithDefaults(models);
    }

    private async Task<NarrationModel?> KokoroCatalogAsync(CancellationToken ct)
    {
        if (!File.Exists(Python) || !File.Exists(Script) || !File.Exists(Model) || !File.Exists(Voices))
            return null;
        var stamps = (Stamp(Model), Stamp(Voices));
        if (cached is not { } current || current.Stamps != stamps)
        {
            using var voicesFile = ZipFile.OpenRead(Voices);
            var voices = voicesFile.Entries.Where(entry => entry.Name == entry.FullName && entry.Name.EndsWith(".npy", StringComparison.Ordinal))
                .Select(entry => Path.GetFileNameWithoutExtension(entry.Name))
                .Where(voice => voice.Length is > 3 and <= 40 && voice[..3] is ("af_" or "am_" or "bf_" or "bm_")
                    && voice.All(ch => char.IsAsciiLetterOrDigit(ch) || ch == '_'))
                .Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).ToArray();
            if (voices.Length == 0)
                return null;

            var modelHash = await HashAsync(Model, ct);
            var voicesHash = await HashAsync(Voices, ct);
            if (stamps != (Stamp(Model), Stamp(Voices)))
                throw new IOException("Os arquivos do modelo mudaram durante a leitura do catálogo.");
            if (modelHash != ValidatedModelHash || voicesHash != ValidatedVoicesHash)
                return null;
            current = new CatalogEntry(stamps, new NarrationModel(ModelId, ModelVersion, Provider, modelHash, voicesHash, voices,
                NarrationEngines.KokoroLanguages));
            cached = current;
        }
        return current.Model;
    }

    public async Task<NarrationAudioMeasurement> RenderAsync(
        NarrationVoiceProfileDocument profile, string text, string outputPath, CancellationToken ct)
    {
        if (NarrationEngines.IsGpu(profile.ModelId))
            return (await RenderBatchAsync(profile, [new NarrationRenderItem(text, outputPath, profile.Seed)], null, ct)).Single();
        var catalog = await GetCatalogAsync(ct);
        RequireInstalled(catalog, profile);
        return await RunAsync(new
        {
            action = "render", model = Model, voices = Voices, profile.Voice, profile.Speed, profile.Language, text,
        }, outputPath, normalized: false, ct);
    }

    public Task<NarrationAudioMeasurement> AssembleAsync(
        IReadOnlyList<NarrationAssemblyPart> segments, NarrationFinishing? finishing, string outputPath, CancellationToken ct)
    {
        foreach (var segment in segments)
            paths.SafeUnderRoot(segment.Path);
        // Kokoro masters get no finishing, so their assembly command and bytes stay as before F4.
        object? finish = null;
        if (finishing is not null)
        {
            if (finishing.Seed < 0)
                throw new ArgumentOutOfRangeException(nameof(finishing), "A seed do acabamento precisa ser positiva.");
            var options = GpuOptions();
            finish = new { seed = finishing.Seed, roomToneDbfs = options.RoomToneDbfs, breathPath = options.BreathSample };
        }
        return RunAsync(new { action = "assemble", ffmpeg = "ffmpeg", segments, finishing = finish }, outputPath, normalized: true, ct);
    }

    /// <summary>
    /// Marks each language's default voice (Narration:DefaultVoices:&lt;language&gt; = { ModelId, Voice }) on its model. The
    /// mark is set even when the voice is unavailable, so a request for the default gets the precise reason.
    /// </summary>
    private List<NarrationModel> WithDefaults(List<NarrationModel> models)
    {
        var defaults = new Dictionary<string, Dictionary<string, string>>(StringComparer.Ordinal);
        foreach (var language in NarrationEngines.KokoroLanguages.Concat(NarrationEngines.PortugueseLanguages))
        {
            var section = configuration.GetSection($"Narration:DefaultVoices:{language}");
            if (section["ModelId"] is { Length: > 0 } model && section["Voice"] is { Length: > 0 } voice)
            {
                if (!defaults.TryGetValue(model, out var byLanguage))
                    defaults[model] = byLanguage = new Dictionary<string, string>(StringComparer.Ordinal);
                byLanguage[language] = voice;
            }
        }
        return models.Select(model => defaults.TryGetValue(model.Id, out var marks) ? model with { DefaultVoices = marks } : model).ToList();
    }

    private static void RequireInstalled(IReadOnlyList<NarrationModel> catalog, NarrationVoiceProfileDocument profile)
    {
        if (!catalog.Any(model => model.Id == profile.ModelId && model.Version == profile.ModelVersion
            && model.ModelSha256 == profile.ModelSha256 && model.VoicesSha256 == profile.VoicesSha256 && model.Voices.Contains(profile.Voice)))
            throw new InvalidOperationException("O modelo exato e a voz deste perfil precisam estar instalados localmente.");
    }

    private async Task<NarrationAudioMeasurement> RunAsync(object command, string outputPath, bool normalized, CancellationToken ct)
    {
        RequireConfiguredScript();
        var path = paths.SafeUnderRoot(outputPath);
        var input = paths.SafeUnderRoot(Path.Combine(Path.GetDirectoryName(path)!, $"{Guid.NewGuid():N}.worker.json"));
        try
        {
            await File.WriteAllBytesAsync(input, JsonSerializer.SerializeToUtf8Bytes(command, ProductionJson.Options), ct);
            var result = await runner.RunAsync(Python, [Script, input, path], ct,
                workingDirectory: Path.GetDirectoryName(path), timeout: TimeSpan.FromMinutes(20));
            var measurement = JsonSerializer.Deserialize<NarrationAudioMeasurement>(result.StandardOutput, ProductionJson.Options);
            if (measurement is null || !IsValidSegment(measurement, path)
                || normalized && (measurement.LoudnessLufs is not (>= -17.5m and <= -14.5m) || measurement.TruePeakDb is not (<= -1.2m)))
                throw new InvalidDataException("O worker retornou uma medição de áudio inválida.");
            return measurement;
        }
        finally
        {
            // Each command uses a unique file with private script text. The job owns the audio paths.
            File.Delete(input);
            if (normalized)
            {
                File.Delete(Path.ChangeExtension(path, ".assembly.pcm.wav"));
                File.Delete(Path.ChangeExtension(path, ".assembly.finished.wav"));
            }
        }
    }

    // Worker output is untrusted process output: the measurement must describe a 24 kHz WAV that exists with at least
    // the bytes its frame count implies. NarrationService re-reads the header before staging.
    private static bool IsValidSegment(NarrationAudioMeasurement measurement, string path) =>
        measurement.Frames is >= 1 and <= 24_000L * 86_400 && measurement.SampleRate == 24_000
        && File.Exists(path) && new FileInfo(path).Length >= measurement.Frames * 2 + 44;

    private string Resolve(string key, string fallback) =>
        Path.GetFullPath(configuration[$"Narration:{key}"] ?? fallback, paths.RepositoryRoot);

    private static FileStamp Stamp(string path)
    {
        var file = new FileInfo(path);
        return new FileStamp(file.Length, file.LastWriteTimeUtc);
    }

    private static async Task<string> HashAsync(string path, CancellationToken ct)
    {
        await using var file = File.OpenRead(path);
        return Convert.ToHexStringLower(await SHA256.HashDataAsync(file, ct));
    }

    private sealed record FileStamp(long Length, DateTime LastWriteUtc);
    private sealed record CatalogEntry((FileStamp Model, FileStamp Voices) Stamps, NarrationModel Model);
}

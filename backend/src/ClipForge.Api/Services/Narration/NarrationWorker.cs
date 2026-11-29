using System.IO.Compression;
using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Services.Production;

namespace ClipForge.Api.Services.Narration;

public sealed class NarrationWorker(
    AppPaths paths, IExternalProcessRunner runner, IConfiguration configuration) : INarrationWorker
{
    private const string ModelId = "kokoro-fp32";
    private const string ModelVersion = "1.0";
    private const string Provider = "kokoro-onnx-cpu";
    private const string ValidatedModelHash = "beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a";
    private const string ValidatedVoicesHash = "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d";
    private readonly SemaphoreSlim catalogLock = new(1);
    private CatalogEntry? cached;

    private string Python => Resolve("PythonExecutable", ".venv-narration/Scripts/python.exe");
    private string Script => Resolve("WorkerScript", "worker/narration/narrate.py");
    private string Model => Resolve("ModelPath", "models/kokoro/kokoro-v1.0.onnx");
    private string Voices => Resolve("VoicesPath", "models/kokoro/voices-v1.0.bin");

    public async Task<IReadOnlyList<NarrationModel>> GetCatalogAsync(CancellationToken ct)
    {
        if (!File.Exists(Python) || !File.Exists(Script) || !File.Exists(Model) || !File.Exists(Voices))
            return [];

        await catalogLock.WaitAsync(ct);
        try
        {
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
                    return [];

                var modelHash = await HashAsync(Model, ct);
                var voicesHash = await HashAsync(Voices, ct);
                if (stamps != (Stamp(Model), Stamp(Voices)))
                    throw new IOException("Os arquivos do modelo mudaram durante a leitura do catálogo.");
                if (modelHash != ValidatedModelHash || voicesHash != ValidatedVoicesHash)
                    return [];
                current = new CatalogEntry(stamps, new NarrationModel(ModelId, ModelVersion, Provider, modelHash, voicesHash, voices));
                cached = current;
            }
            return [current.Model];
        }
        finally
        {
            catalogLock.Release();
        }
    }

    public async Task<NarrationAudioMeasurement> RenderAsync(
        NarrationVoiceProfileDocument profile, string text, string outputPath, CancellationToken ct)
    {
        var catalog = await GetCatalogAsync(ct);
        if (!catalog.Any(model => model.Id == profile.ModelId && model.Version == profile.ModelVersion
            && model.ModelSha256 == profile.ModelSha256 && model.VoicesSha256 == profile.VoicesSha256 && model.Voices.Contains(profile.Voice)))
            throw new InvalidOperationException("O modelo exato e a voz deste perfil precisam estar instalados localmente.");
        return await RunAsync(new
        {
            action = "render", model = Model, voices = Voices, profile.Voice, profile.Speed, profile.Language, text,
        }, outputPath, normalized: false, ct);
    }

    public Task<NarrationAudioMeasurement> AssembleAsync(
        IReadOnlyList<NarrationAssemblyPart> segments, string outputPath, CancellationToken ct)
    {
        foreach (var segment in segments)
            paths.SafeUnderRoot(segment.Path);
        return RunAsync(new { action = "assemble", ffmpeg = "ffmpeg", segments }, outputPath, normalized: true, ct);
    }

    private async Task<NarrationAudioMeasurement> RunAsync(object command, string outputPath, bool normalized, CancellationToken ct)
    {
        var path = paths.SafeUnderRoot(outputPath);
        var input = paths.SafeUnderRoot(Path.Combine(Path.GetDirectoryName(path)!, $"{Guid.NewGuid():N}.worker.json"));
        try
        {
            await File.WriteAllBytesAsync(input, JsonSerializer.SerializeToUtf8Bytes(command, ProductionJson.Options), ct);
            var result = await runner.RunAsync(Python, [Script, input, path], ct,
                workingDirectory: Path.GetDirectoryName(path), timeout: TimeSpan.FromMinutes(20));
            var measurement = JsonSerializer.Deserialize<NarrationAudioMeasurement>(result.StandardOutput, ProductionJson.Options);
            if (measurement is null || measurement.Frames is < 1 or > 24_000L * 86_400 || measurement.SampleRate != 24_000
                || !File.Exists(path) || new FileInfo(path).Length < measurement.Frames * 2 + 44
                || normalized && (measurement.LoudnessLufs is not (>= -17.5m and <= -14.5m) || measurement.TruePeakDb is not (<= -1.2m)))
                throw new InvalidDataException("O worker retornou uma medição de áudio inválida.");
            return measurement;
        }
        finally
        {
            // Each command uses a unique file with private script text. The job owns the audio paths.
            File.Delete(input);
            if (normalized)
                File.Delete(Path.ChangeExtension(path, ".assembly.pcm.wav"));
        }
    }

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

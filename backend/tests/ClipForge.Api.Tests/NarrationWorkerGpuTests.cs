using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Narration;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.NarrationVoices;
using Microsoft.Extensions.Configuration;

namespace ClipForge.Api.Tests;

/// <summary>GPU catalog (VoxCPM2 and Qwen), voice identity hashes, defaults and the render-batch command, with stand-in weights.</summary>
public sealed class NarrationWorkerGpuTests : IDisposable
{
    private static readonly CancellationToken Ct = CancellationToken.None;
    private readonly DirectoryInfo root = Directory.CreateTempSubdirectory("clipforge-narration-gpu-");
    private readonly AppPaths paths;
    private readonly string models;
    private readonly string python;
    private readonly IReadOnlyList<GpuModelSpec> specs;

    public NarrationWorkerGpuTests()
    {
        paths = new AppPaths(Path.Combine(root.FullName, "data"));
        models = Directory.CreateDirectory(Path.Combine(root.FullName, "models")).FullName;
        var venv = Directory.CreateDirectory(Path.Combine(root.FullName, "venv", "Scripts")).FullName;
        python = Path.Combine(venv, "python.exe");
        File.WriteAllText(python, "");
        foreach (var package in new[] { "voxcpm", "qwen_tts" })
        {
            Directory.CreateDirectory(Path.Combine(root.FullName, "venv", "Lib", "site-packages", package));
            File.WriteAllText(Path.Combine(root.FullName, "venv", "Lib", "site-packages", package, "__init__.py"), "");
        }
        Directory.CreateDirectory(Path.Combine(root.FullName, "worker"));
        File.WriteAllText(Path.Combine(root.FullName, "worker", "narrate.py"), "");
        // Every pinned file gets small stand-in bytes named after it; the specs are rewritten with their hashes.
        specs = GpuModelSpec.Pinned.Select(spec =>
        {
            var folder = Directory.CreateDirectory(Path.Combine(models, spec.Directory)).FullName;
            File.WriteAllText(Path.Combine(folder, "config.json"), "{}");
            var files = spec.Files.Select(file =>
            {
                var (bytes, hash) = Weights(file.Path);
                var path = Path.Combine(folder, file.Path);
                Directory.CreateDirectory(Path.GetDirectoryName(path)!);
                File.WriteAllBytes(path, bytes);
                return (file.Path, hash);
            }).ToArray();
            return spec with { Files = files };
        }).ToArray();
    }

    public void Dispose() => root.Delete(recursive: true);

    [Fact]
    public async Task Catalog_lists_verified_models_and_explains_the_clone_voice_without_a_reference()
    {
        var catalog = await Worker(Settings()).GetCatalogAsync(Ct);
        Assert.Equal([NarrationEngines.VoxCpmCloneModelId, NarrationEngines.VoxCpmDesignModelId, NarrationEngines.QwenCustomVoiceModelId,
            NarrationEngines.QwenVoiceDesignModelId, NarrationEngines.QwenBaseModelId], catalog.Select(model => model.Id));
        var clone = catalog[0];
        Assert.Empty(clone.Voices);
        Assert.Equal(["pt-br"], clone.Languages!);
        Assert.Contains("CloneReferenceWav", clone.UnavailableVoices![NarrationEngines.VoxCpmCloneUser]);
        Assert.Equal($"7936080b4116/pipeline-{GpuModelSpec.PipelineVersion}", clone.Version);
        Assert.Equal("voxcpm2-rocm", clone.Provider);
        // The default of each language is marked on its model even when the voice is unavailable.
        Assert.Equal("voxcpm2:clone-user", clone.DefaultVoices!["pt-br"]);
        Assert.Equal([NarrationEngines.VoxCpmDesignedPtBr], catalog[1].Voices);
        Assert.Null(catalog[1].UnavailableVoices);
        Assert.Equal(["qwen:aiden", "qwen:ryan"], catalog[2].Voices);
        Assert.Equal(["en-us", "en-gb"], catalog[2].Languages!);
        Assert.Null(catalog[2].DefaultVoices);
        Assert.Contains("CloneReferenceWav", catalog[4].UnavailableVoices![NarrationEngines.QwenCloneUser]);
        // The Studio offers seed for every GPU voice and style only where the engine accepts it (not for clones).
        Assert.All(catalog, model => Assert.True(model.SupportsSeed));
        Assert.Equal([false, true, true, true, false], catalog.Select(model => model.SupportsStyle == true));
    }

    [Fact]
    public async Task Voice_identity_hashes_follow_the_description_the_clone_reference_and_the_engine_settings()
    {
        var reference = Path.Combine(root.FullName, "reference.wav");
        File.WriteAllBytes(reference, [1, 2, 3]);
        var clone = new Dictionary<string, string?> { ["Narration:Gpu:CloneReferenceWav"] = reference, ["Narration:Gpu:CloneReferenceText"] = "Olá." };
        var first = await Worker(Settings(clone)).GetCatalogAsync(Ct);
        Assert.Equal([NarrationEngines.VoxCpmCloneUser], first[0].Voices);
        Assert.Null(first[0].UnavailableVoices);
        Assert.Equal([NarrationEngines.QwenCloneUser], first[4].Voices);
        // The same reference is a different voice identity in each engine.
        Assert.NotEqual(first[0].VoicesSha256, first[4].VoicesSha256);

        var otherText = await Worker(Settings(new(clone) { ["Narration:Gpu:CloneReferenceText"] = "Oi." })).GetCatalogAsync(Ct);
        Assert.NotEqual(first[0].VoicesSha256, otherText[0].VoicesSha256);
        var otherSettings = await Worker(Settings(new(clone) { ["Narration:Gpu:VoxCpm:InferenceTimesteps"] = "12" })).GetCatalogAsync(Ct);
        Assert.NotEqual(first[0].VoicesSha256, otherSettings[0].VoicesSha256);
        Assert.Equal(first[4].VoicesSha256, otherSettings[4].VoicesSha256);
        File.WriteAllBytes(reference, [9]);
        var otherAudio = await Worker(Settings(clone)).GetCatalogAsync(Ct);
        Assert.NotEqual(first[0].VoicesSha256, otherAudio[0].VoicesSha256);

        var described = await Worker(Settings(new() { ["Narration:Gpu:DesignedVoiceDescription"] = "Outra voz." })).GetCatalogAsync(Ct);
        Assert.NotEqual(first[1].VoicesSha256, described[1].VoicesSha256);
        var undescribed = await Worker(Settings(new() { ["Narration:Gpu:DesignedVoiceDescription"] = " " })).GetCatalogAsync(Ct);
        Assert.Empty(undescribed[1].Voices);
        Assert.Contains("DesignedVoiceDescription", undescribed[1].UnavailableVoices![NarrationEngines.VoxCpmDesignedPtBr]);
    }

    [Fact]
    public async Task Weights_with_another_hash_or_a_venv_without_the_engine_package_hide_the_models()
    {
        File.WriteAllBytes(Path.Combine(models, "voxcpm2", "audiovae.pth"), [0]);
        Assert.DoesNotContain(await Worker(Settings()).GetCatalogAsync(Ct), model => model.Provider == "voxcpm2-rocm");
        File.WriteAllBytes(Path.Combine(models, "voxcpm2", "audiovae.pth"), Weights("audiovae.pth").Bytes);
        Assert.Equal(5, (await Worker(Settings()).GetCatalogAsync(Ct)).Count);
        Directory.Delete(Path.Combine(root.FullName, "venv", "Lib", "site-packages", "qwen_tts"), recursive: true);
        Assert.Equal(2, (await Worker(Settings()).GetCatalogAsync(Ct)).Count);
        Directory.Delete(Path.Combine(root.FullName, "venv", "Lib"), recursive: true);
        Assert.Empty(await Worker(Settings()).GetCatalogAsync(Ct));
    }

    [Fact]
    public async Task A_configured_program_that_left_its_address_is_an_error_that_names_it_and_not_an_empty_catalog()
    {
        Assert.True(File.Exists(RepositoryRoot.PathOf(NarrationWorker.RepositoryScript)));
        var moved = Worker(Settings(new() { ["Narration:WorkerScript"] = "worker/antigo/narrate.py" }));
        foreach (var read in new Func<Task>[] { () => moved.GetCatalogAsync(Ct), () => moved.PeekCatalogAsync(Ct),
            () => moved.AssembleAsync([], null, Path.Combine(paths.Root, "master.wav"), Ct) })
        {
            var error = await Assert.ThrowsAsync<ProductionRequestException>(read);
            Assert.Equal((503, "narration_worker_script_missing"), (error.StatusCode, error.Code));
            Assert.Contains(NarrationWorker.RepositoryScript, error.Message);
            Assert.Contains(Path.Combine("worker", "antigo", "narrate.py"), error.Message);
        }
        // Without configuration, a data root with no program beside it has no voices, as before.
        Assert.Empty(await Worker(Settings(new() { ["Narration:WorkerScript"] = null })).GetCatalogAsync(Ct));
    }

    [Fact]
    public async Task Qwen_custom_voices_send_their_speaker_and_engine_settings()
    {
        var runner = new FakeRunner();
        var worker = Worker(Settings(), runner);
        var model = (await worker.GetCatalogAsync(Ct)).Single(row => row.Id == NarrationEngines.QwenCustomVoiceModelId);
        var profile = new NarrationVoiceProfileDocument(model.Id, model.Version, model.ModelSha256, model.VoicesSha256,
            NarrationEngines.QwenAiden, 1m, "en-us", 1, null);
        var workspace = Directory.CreateDirectory(Path.Combine(paths.Root, "production", "narration", "work", "qwen")).FullName;
        await worker.RenderBatchAsync(profile, [new("Hello.", Path.Combine(workspace, "a.wav"), 1)], null, Ct);
        var command = runner.Commands.Single().RootElement;
        Assert.Equal("qwen", command.GetProperty("engine").GetString());
        Assert.Equal("Aiden", command.GetProperty("voice").GetProperty("speaker").GetString());
        Assert.Equal("sdpa", command.GetProperty("runtime").GetProperty("attention").GetString());
        Assert.Equal(2048, command.GetProperty("runtime").GetProperty("maxNewTokens").GetInt32());
        Assert.False(command.GetProperty("runtime").TryGetProperty("cfgValue", out _));
        Assert.Equal(Path.Combine(models, "qwen3-tts-1.7b-customvoice"), command.GetProperty("modelPath").GetString());
    }

    [Fact]
    public async Task Render_batch_writes_one_pinned_command_and_accepts_only_valid_worker_output()
    {
        var runner = new FakeRunner();
        var worker = Worker(Settings(), runner);
        var model = (await worker.GetCatalogAsync(Ct))[1];
        var profile = new NarrationVoiceProfileDocument(model.Id, model.Version, model.ModelSha256, model.VoicesSha256,
            NarrationEngines.VoxCpmDesignedPtBr, 1m, "pt-br", 5, "Calmo e caloroso.");
        var workspace = Directory.CreateDirectory(Path.Combine(paths.Root, "production", "narration", "work", "job")).FullName;
        NarrationRenderItem[] items = [new("Primeiro.", Path.Combine(workspace, "a.wav"), 5), new("Segundo.", Path.Combine(workspace, "b.wav"), 5)];
        var progress = new List<int>();
        var results = await worker.RenderBatchAsync(profile, items, progress.Add, Ct);

        Assert.Equal([1, 2], progress);
        Assert.Equal([4800L, 4800L], results.Select(row => row.Frames));
        var command = runner.Commands.Single().RootElement;
        Assert.Equal("render-batch", command.GetProperty("action").GetString());
        Assert.Equal("voxcpm2", command.GetProperty("engine").GetString());
        Assert.Equal("pt-br", command.GetProperty("language").GetString());
        Assert.Equal("design", command.GetProperty("voice").GetProperty("mode").GetString());
        Assert.Equal("Um narrador brasileiro caloroso.", command.GetProperty("voice").GetProperty("description").GetString());
        Assert.Equal("Calmo e caloroso.", command.GetProperty("style").GetString());
        var runtime = command.GetProperty("runtime");
        Assert.Equal("0", runtime.GetProperty("hipVisibleDevices").GetString());
        Assert.Equal("RX 9060 XT", runtime.GetProperty("deviceName").GetString());
        Assert.Equal("expandable_segments:True", runtime.GetProperty("allocConf").GetString());
        Assert.Equal(120, runtime.GetProperty("generationTimeoutSeconds").GetInt32());
        Assert.Equal(10, runtime.GetProperty("inferenceTimesteps").GetInt32());
        Assert.Equal([5, 5], command.GetProperty("items").EnumerateArray().Select(item => item.GetProperty("seed").GetInt32()));
        Assert.Equal(Path.Combine(models, "voxcpm2"), command.GetProperty("modelPath").GetString());
        Assert.Empty(Directory.GetFiles(workspace, "*.worker.json"));

        runner.SkipFile = "b.wav";
        File.Delete(items[0].OutputPath);
        File.Delete(items[1].OutputPath);
        await Assert.ThrowsAsync<InvalidDataException>(() => worker.RenderBatchAsync(profile, items, null, Ct));
        var changed = profile with { VoicesSha256 = new string('0', 64) };
        await Assert.ThrowsAsync<InvalidOperationException>(() => worker.RenderBatchAsync(changed, items, null, Ct));
    }

    [Fact]
    public async Task Weight_hashes_survive_a_restart_and_are_recomputed_when_path_size_or_time_change()
    {
        var first = Worker(Settings());
        Assert.Equal(5, (await first.GetCatalogAsync(Ct)).Count);
        var cachePath = first.WeightHashCachePath;
        var cache = JsonDocument.Parse(File.ReadAllBytes(cachePath)).RootElement;
        Assert.Equal(1, cache.GetProperty("version").GetInt32());
        var vae = Path.Combine(models, "voxcpm2", "audiovae.pth");
        var entry = cache.GetProperty("entries").EnumerateArray().Single(row => row.GetProperty("path").GetString() == vae);
        Assert.Equal(Weights("audiovae.pth").Hash, entry.GetProperty("sha256").GetString());

        // A new worker (an API restart) trusts the persisted (path, size, time) entry instead of hashing again: a planted
        // wrong hash for unchanged bytes hides VoxCPM2, which proves the file was read and nothing was re-hashed.
        File.WriteAllText(cachePath, File.ReadAllText(cachePath).Replace(Weights("audiovae.pth").Hash, new string('0', 64)));
        Assert.DoesNotContain(await Worker(Settings()).GetCatalogAsync(Ct), model => model.Provider == "voxcpm2-rocm");

        // A new modification time re-hashes and repairs the entry; so does a size change.
        File.SetLastWriteTimeUtc(vae, File.GetLastWriteTimeUtc(vae).AddMinutes(1));
        Assert.Equal(5, (await Worker(Settings()).GetCatalogAsync(Ct)).Count);
        Assert.Contains(Weights("audiovae.pth").Hash, File.ReadAllText(cachePath));
        File.WriteAllBytes(vae, [1, 2]);
        Assert.Equal(3, (await Worker(Settings()).GetCatalogAsync(Ct)).Count);

        // A corrupt cache is ignored and rebuilt.
        File.WriteAllBytes(vae, Weights("audiovae.pth").Bytes);
        File.WriteAllText(cachePath, "{not json");
        Assert.Equal(5, (await Worker(Settings()).GetCatalogAsync(Ct)).Count);
        Assert.Equal(1, JsonDocument.Parse(File.ReadAllBytes(cachePath)).RootElement.GetProperty("version").GetInt32());
    }

    [Fact]
    public async Task A_screen_gets_the_voices_as_being_verified_and_the_verification_outlives_its_request()
    {
        // No wait at all: the answer comes before the verification that the same call started.
        var worker = Worker(Settings(), peekWait: TimeSpan.Zero);
        using var screen = new CancellationTokenSource();
        var first = await worker.PeekCatalogAsync(screen.Token);
        await screen.CancelAsync();
        Assert.Equal(5, first.Count);
        Assert.All(first, model =>
        {
            Assert.True(model.Checking);
            Assert.Empty(model.Voices);
            Assert.NotEmpty(model.UnavailableVoices!);
        });

        // Nobody asks again, and the hashes of every checkpoint still reach the cache.
        var weights = specs.SelectMany(spec => spec.Files.Select(file => Path.GetFullPath(Path.Combine(models, spec.Directory, file.Path))))
            .Distinct(StringComparer.OrdinalIgnoreCase).Count();
        await worker.Verification!.WaitAsync(TimeSpan.FromSeconds(30), Ct);
        Assert.Equal(weights, JsonDocument.Parse(File.ReadAllBytes(worker.WeightHashCachePath)).RootElement.GetProperty("entries").GetArrayLength());

        var verified = await Worker(Settings()).PeekCatalogAsync(Ct);
        Assert.Equal((await worker.GetCatalogAsync(Ct)).Select(model => (model.Id, model.VoicesSha256)), verified.Select(model => (model.Id, model.VoicesSha256)));
        Assert.All(verified, model => Assert.Null(model.Checking));
        Assert.DoesNotContain("checking", JsonSerializer.Serialize(verified, ClipForge.Api.Services.Production.ProductionJson.Options));
    }

    [Fact]
    public void Output_parser_ignores_noise_and_refuses_a_second_result()
    {
        var progress = new List<int>();
        var parser = new NarrationWorker.GpuOutputParser(2, progress.Add);
        foreach (var line in new[]
        {
            "loading model", "{\"type\":\"progress\",\"completed\":1,\"total\":2}", "{\"type\":\"progress\",\"completed\":1}",
            "{\"type\":\"progress\",\"completed\":5}", "{broken", "{\"type\":\"progress\",\"completed\":2}",
            "{\"type\":\"result\",\"items\":[{\"frames\":10,\"sampleRate\":24000,\"loudnessLufs\":null,\"truePeakDb\":null}]}",
        })
            parser.Accept(line);
        Assert.Equal([1, 2], progress);
        Assert.Equal(10, Assert.Single(parser.Result!).Frames);
        parser.Accept("{\"type\":\"result\",\"items\":[]}");
        Assert.Null(parser.Result);
    }

    [Fact]
    public async Task Without_clone_keys_the_reference_comes_from_the_repository_voices_folder()
    {
        // F6 (15/12/2026): no persistent environment variables; the reference lives in the gitignored voices/pt-BR/.
        var worker = Worker(Settings());
        Assert.Equal(Path.Combine(root.FullName, "voices", "pt-BR", "clone-reference.24k.wav"), worker.CloneConventionWav);
        Assert.Equal(Path.Combine(root.FullName, "voices", "pt-BR", "clone-reference.txt"), worker.CloneConventionText);
        var missing = (await worker.GetCatalogAsync(Ct))[0].UnavailableVoices![NarrationEngines.VoxCpmCloneUser];
        // The reason names where it looked, and the configuration keys that override it.
        Assert.Contains(worker.CloneConventionWav, missing);
        Assert.Contains(worker.CloneConventionText, missing);
        Assert.Contains("CloneReferenceWav", missing);

        Directory.CreateDirectory(Path.GetDirectoryName(worker.CloneConventionWav)!);
        File.WriteAllBytes(worker.CloneConventionWav, [1, 2, 3]);
        var noText = (await worker.GetCatalogAsync(Ct))[0].UnavailableVoices![NarrationEngines.VoxCpmCloneUser];
        Assert.Contains("ausente", noText);
        File.WriteAllText(worker.CloneConventionText, " \r\n");
        Assert.Contains("vazio", (await worker.GetCatalogAsync(Ct))[0].UnavailableVoices![NarrationEngines.VoxCpmCloneUser]);

        // UTF-8 with BOM and a trailing newline (as Notepad writes it): trimmed, so it is the same voice as "Olá.".
        File.WriteAllText(worker.CloneConventionText, "  Olá.\r\n", new System.Text.UTF8Encoding(encoderShouldEmitUTF8Identifier: true));
        var convention = await worker.GetCatalogAsync(Ct);
        Assert.Equal([NarrationEngines.VoxCpmCloneUser], convention[0].Voices);
        Assert.Null(convention[0].UnavailableVoices);
        Assert.Equal("Olá.", worker.GpuOptions().CloneReferenceText);
        var copy = Path.Combine(root.FullName, "copy.wav");
        File.WriteAllBytes(copy, [1, 2, 3]);
        var configured = await Worker(Settings(new()
        {
            ["Narration:Gpu:CloneReferenceWav"] = copy, ["Narration:Gpu:CloneReferenceText"] = "Olá.",
        })).GetCatalogAsync(Ct);
        Assert.Equal(configured[0].VoicesSha256, convention[0].VoicesSha256);
    }

    [Fact]
    public async Task Configured_clone_keys_always_win_over_the_voices_folder()
    {
        var worker = Worker(Settings());
        Directory.CreateDirectory(Path.GetDirectoryName(worker.CloneConventionWav)!);
        File.WriteAllBytes(worker.CloneConventionWav, [1, 2, 3]);
        File.WriteAllText(worker.CloneConventionText, "Olá.");
        var conventionHash = (await worker.GetCatalogAsync(Ct))[0].VoicesSha256;

        var other = Path.Combine(root.FullName, "other.wav");
        File.WriteAllBytes(other, [7, 7]);
        var configured = Worker(Settings(new() { ["Narration:Gpu:CloneReferenceWav"] = other, ["Narration:Gpu:CloneReferenceText"] = "Oi." }));
        Assert.Equal((other, "Oi.", false), (configured.GpuOptions().CloneReferenceWav, configured.GpuOptions().CloneReferenceText,
            configured.GpuOptions().CloneFromConvention));
        Assert.NotEqual(conventionHash, (await configured.GetCatalogAsync(Ct))[0].VoicesSha256);

        // Half a configuration is never completed from the convention: the voice is unavailable and says why.
        var half = Worker(Settings(new() { ["Narration:Gpu:CloneReferenceWav"] = other }));
        var reason = (await half.GetCatalogAsync(Ct))[0].UnavailableVoices![NarrationEngines.VoxCpmCloneUser];
        Assert.Contains("incompleta", reason);
        Assert.Contains(other, reason);
        Assert.Null(half.GpuOptions().CloneReferenceText);
    }

    [Fact]
    public void Without_PythonExecutable_the_repository_venv_wins_then_the_per_user_venv()
    {
        var profile = Path.Combine(root.FullName, "profile");
        var settings = Settings(new() { ["Narration:PythonExecutable"] = null });
        var worker = Worker(settings);
        Assert.Equal(Path.Combine(profile, ".cache", "clipforge", "narration", "venv-narration", "Scripts", "python.exe"), worker.UserPython);
        // Nothing exists: the repository default is reported (and the catalog stays empty).
        Assert.Equal(worker.RepositoryPython, worker.GpuOptions().Python);
        Directory.CreateDirectory(Path.GetDirectoryName(worker.UserPython)!);
        File.WriteAllText(worker.UserPython, "");
        Assert.Equal(worker.UserPython, worker.GpuOptions().Python);
        Directory.CreateDirectory(Path.GetDirectoryName(worker.RepositoryPython)!);
        File.WriteAllText(worker.RepositoryPython, "");
        Assert.Equal(worker.RepositoryPython, worker.GpuOptions().Python);
        // Configuration always wins (Narration:PythonExecutable, and Narration:Gpu:PythonExecutable for the GPU engines).
        Assert.Equal(python, Worker(Settings()).GpuOptions().Python);
        var gpu = Path.Combine(root.FullName, "gpu", "python.exe");
        Assert.Equal(gpu, Worker(Settings(new() { ["Narration:Gpu:PythonExecutable"] = gpu })).GpuOptions().Python);
    }

    [Fact]
    public async Task The_per_user_venv_serves_the_gpu_catalog_without_configuration()
    {
        var worker = Worker(Settings(new() { ["Narration:PythonExecutable"] = null }));
        Assert.Empty(await worker.GetCatalogAsync(Ct));
        // The per-user venv with the engine packages (the layout GpuPackageInstalled probes).
        var venv = Path.GetDirectoryName(Path.GetDirectoryName(worker.UserPython)!)!;
        Directory.CreateDirectory(Path.GetDirectoryName(worker.UserPython)!);
        File.WriteAllText(worker.UserPython, "");
        foreach (var package in new[] { "voxcpm", "qwen_tts" })
        {
            Directory.CreateDirectory(Path.Combine(venv, "Lib", "site-packages", package));
            File.WriteAllText(Path.Combine(venv, "Lib", "site-packages", package, "__init__.py"), "");
        }
        Assert.Equal(5, (await worker.GetCatalogAsync(Ct)).Count);
    }

    private NarrationWorker Worker(IConfiguration configuration, IExternalProcessRunner? runner = null, TimeSpan? peekWait = null) =>
        // The user profile is a temp folder: tests never read the real per-user venv.
        new(paths, runner ?? new FakeRunner(), configuration, specs, Path.Combine(root.FullName, "profile")) { PeekWait = peekWait ?? TimeSpan.FromSeconds(30) };

    private IConfiguration Settings(Dictionary<string, string?>? extra = null)
    {
        var values = new Dictionary<string, string?>
        {
            ["Narration:PythonExecutable"] = python,
            ["Narration:WorkerScript"] = Path.Combine(root.FullName, "worker", "narrate.py"),
            ["Narration:Gpu:ModelsRoot"] = models,
            ["Narration:Gpu:DesignedVoiceDescription"] = "Um narrador brasileiro caloroso.",
            ["Narration:DefaultVoices:pt-br:ModelId"] = NarrationEngines.VoxCpmCloneModelId,
            ["Narration:DefaultVoices:pt-br:Voice"] = NarrationEngines.VoxCpmCloneUser,
        };
        foreach (var (key, value) in extra ?? [])
            values[key] = value;
        return new ConfigurationBuilder().AddInMemoryCollection(values).Build();
    }

    private static (byte[] Bytes, string Hash) Weights(string seed)
    {
        var bytes = System.Text.Encoding.UTF8.GetBytes($"weights-{seed}");
        return (bytes, Convert.ToHexStringLower(SHA256.HashData(bytes)));
    }

    /// <summary>Stands in for narrate.py render-batch: writes 0.2 s WAVs and prints progress and the result.</summary>
    private sealed class FakeRunner : IExternalProcessRunner
    {
        public List<JsonDocument> Commands { get; } = [];
        public string? SkipFile { get; set; }

        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null) => throw new NotSupportedException();

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput,
            Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            var command = JsonDocument.Parse(File.ReadAllBytes(arguments.ElementAt(1)));
            Commands.Add(command);
            var outputs = command.RootElement.GetProperty("items").EnumerateArray().Select(item => item.GetProperty("output").GetString()!).ToArray();
            for (var index = 0; index < outputs.Length; index++)
            {
                if (Path.GetFileName(outputs[index]) != SkipFile)
                    WriteWav(outputs[index], 4800);
                onStandardOutput?.Invoke($"{{\"type\":\"progress\",\"completed\":{index + 1},\"total\":{outputs.Length}}}");
            }
            var rows = string.Join(',', outputs.Select(_ => "{\"frames\":4800,\"sampleRate\":24000,\"loudnessLufs\":null,\"truePeakDb\":null}"));
            onStandardOutput?.Invoke($"{{\"type\":\"result\",\"items\":[{rows}]}}");
            return Task.FromResult(new ProcessResult(0, "", ""));
        }

        private static void WriteWav(string path, int frames)
        {
            using var writer = new BinaryWriter(File.Create(path));
            writer.Write("RIFF"u8);
            writer.Write(36 + frames * 2);
            writer.Write("WAVEfmt "u8);
            writer.Write(16);
            writer.Write((ushort)1);
            writer.Write((ushort)1);
            writer.Write(24000);
            writer.Write(48000);
            writer.Write((ushort)2);
            writer.Write((ushort)16);
            writer.Write("data"u8);
            writer.Write(frames * 2);
            writer.Write(new byte[frames * 2]);
        }
    }
}

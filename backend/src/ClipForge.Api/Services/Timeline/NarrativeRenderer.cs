using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Scriptwriting;
using static ClipForge.Api.Services.Timeline.NarrativeSceneComposition;

namespace ClipForge.Api.Services.Timeline;

/// <summary>Materializes validated, content-addressed scenes before composing an immutable output.</summary>
public sealed class NarrativeRenderer(AppPaths paths, IExternalProcessRunner processes, IConfiguration config) : INarrativeRenderer
{
    private const int PipelineVersion = 1;
    private const string SceneVideo = "scene.mp4";
    private const string SceneAudio = "scene.pcm";
    private const string OutputVideo = "output.mp4";
    private const string ReceiptName = "receipt.json";
    private readonly SemaphoreSlim renderSlot = new(1);
    private readonly NarrativeRenderVerification verification = new(processes);

    public async Task<NarrativeRenderResult> RenderAsync(NarrativeRenderRequest request,
        Func<int, CancellationToken, Task> progress, CancellationToken ct)
    {
        ValidateRequest(request);
        await renderSlot.WaitAsync(ct);
        try
        {
            return await RenderLockedAsync(request, progress, ct);
        }
        finally { renderSlot.Release(); }
    }

    private async Task<NarrativeRenderResult> RenderLockedAsync(NarrativeRenderRequest request,
        Func<int, CancellationToken, Task> progress, CancellationToken ct)
    {
        await VerifySourcesAsync(request, ct);
        var font = FindFont();
        var fontHash = await FileHashAsync(font, ct);
        var engine = await processes.RunAsync("ffmpeg", ["-version"], ct, timeout: TimeSpan.FromSeconds(10));
        if (string.IsNullOrWhiteSpace(engine.StandardOutput) || engine.StandardOutput.Length > 32768)
            throw new InvalidDataException("A versão do FFmpeg não pôde ser identificada.");
        var environment = Hash(new { PipelineVersion, ffmpeg = engine.StandardOutput, fontHash });
        var sceneKeys = request.Scenes.Select(scene => SceneKey(scene, environment)).ToArray();
        var frames = request.Scenes.Sum(scene => scene.FrameCount);
        var preview = request.Mode == "preview";
        var width = preview ? Width / 2 : Width;
        var height = preview ? Height / 2 : Height;
        var outputKey = Hash(new { environment, request.DocumentSha256, request.Mode, scenes = sceneKeys,
            music = request.Music?.Media.Sha256, volume = request.Music?.Volume });
        var outputDirectory = StoragePath("outputs", outputKey);
        var outputPath = Path.Combine(outputDirectory, OutputVideo);
        if (Directory.Exists(outputDirectory))
        {
            var cached = await ReadOutputAsync(outputDirectory, frames, width, height, ct);
            await progress(95, ct);
            return new NarrativeRenderResult(outputPath, cached.Sha256, frames, request.Scenes.Count, width, height);
        }

        var attempt = Directory.CreateDirectory(StoragePath("work", Guid.NewGuid().ToString("N"))).FullName;
        try
        {
            var materialized = new string[sceneKeys.Length];
            var reused = 0;
            for (var index = 0; index < sceneKeys.Length; index++)
            {
                var cached = await MaterializeSceneAsync(request.Scenes[index], sceneKeys[index], font, attempt, ct);
                materialized[index] = cached.Directory;
                if (cached.Reused) reused++;
                await progress(5 + 70 * (index + 1) / sceneKeys.Length, ct);
            }

            var final = Directory.CreateDirectory(Path.Combine(attempt, "output")).FullName;
            await AssembleAsync(request.Music, materialized, frames, preview, attempt, ct);
            var result = Path.Combine(final, OutputVideo);
            await progress(86, ct);
            await verification.VerifyVideoAsync(result, frames, width, height, withAudio: true, ct);
            var receipt = new OutputReceipt(await FileHashAsync(result, ct), frames, width, height);
            await WriteReceiptAsync(final, receipt, ct);
            Directory.CreateDirectory(Path.GetDirectoryName(outputDirectory)!);
            if (!await PublishDirectoryAsync(final, outputDirectory, ct))
            {
                // Parallel local hosts may race an identical job. A completed output is immutable.
                receipt = await ReadOutputAsync(outputDirectory, frames, width, height, ct);
            }
            await progress(95, ct);
            return new NarrativeRenderResult(outputPath, receipt.Sha256, frames, reused, width, height);
        }
        finally
        {
            // Only the randomly named attempt belongs to this invocation. Published caches survive cancellation.
            try { Directory.Delete(paths.SafeUnderRoot(attempt), recursive: true); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
    }

    private async Task<(string Directory, bool Reused)> MaterializeSceneAsync(TimelineRenderScene scene, string key, string font,
        string attempt, CancellationToken ct)
    {
        var destination = StoragePath("scenes", key);
        var expectedAudioLength = (long)scene.FrameCount * SamplesPerFrame * 2;
        if (Directory.Exists(destination))
        {
            await VerifySceneReceiptAsync(destination, expectedAudioLength, scene.FrameCount, ct);
            return (destination, true);
        }

        // Part of the key is enough inside one attempt, and it keeps the folder short: FFmpeg's drawtext opens the font through
        // FreeType, which stops at 260 characters on Windows; the filter then falls back to fontconfig and crashes.
        var work = Directory.CreateDirectory(Path.Combine(attempt, key[..12])).FullName;
        await verification.VerifyNarrationAsync(scene, ct);
        await CompileAsync(processes, scene, font, work, ct);
        var video = Path.Combine(work, SceneVideo);
        var voice = Path.Combine(work, SceneAudio);
        await verification.VerifyVideoAsync(video, scene.FrameCount, Width, Height, withAudio: false, ct);
        if (!File.Exists(voice) || new FileInfo(voice).Length != expectedAudioLength)
            throw new InvalidDataException("A composição de cena perdeu amostras da narração aprovada.");

        // Captions remain in the rendered frames. Publish only validated media and its receipt.
        File.Delete(Path.Combine(work, "caption.ttf"));
        File.Delete(Path.Combine(work, "caption.txt"));
        await WriteReceiptAsync(work, new SceneReceipt(await FileHashAsync(video, ct), await FileHashAsync(voice, ct), scene.FrameCount), ct);
        Directory.CreateDirectory(Path.GetDirectoryName(destination)!);
        if (!await PublishDirectoryAsync(work, destination, ct))
        {
            await VerifySceneReceiptAsync(destination, expectedAudioLength, scene.FrameCount, ct);
            return (destination, true);
        }
        return (destination, false);
    }

    private static async Task<bool> PublishDirectoryAsync(string source, string destination, CancellationToken ct)
    {
        for (var attempt = 0; ; attempt++)
        {
            ct.ThrowIfCancellationRequested();
            try { Directory.Move(source, destination); return true; }
            catch (Exception error) when (error is IOException or UnauthorizedAccessException)
            {
                if (Directory.Exists(destination)) return false;
                if (attempt >= 6) throw;
                // Windows indexers can retain a handle briefly after the encoder and hash readers close their files.
                await Task.Delay(75 * (attempt + 1), ct);
            }
        }
    }

    private async Task AssembleAsync(TimelineRenderMusic? music, IReadOnlyList<string> scenes, int frameCount, bool preview,
        string work, CancellationToken ct)
    {
        var list = new List<string> { "ffconcat version 1.0" };
        await using (var pcm = File.Create(Path.Combine(work, "voice.pcm")))
        {
            foreach (var scene in scenes)
            {
                // Every scene path is server-owned and validated. FFconcat single quote escaping preserves spaces and apostrophes.
                var video = Path.Combine(scene, SceneVideo).Replace('\\', '/').Replace("'", "'\\''", StringComparison.Ordinal);
                list.Add($"file '{video}'");
                await using var fragment = File.OpenRead(Path.Combine(scene, SceneAudio));
                await fragment.CopyToAsync(pcm, ct);
            }
        }
        await File.WriteAllLinesAsync(Path.Combine(work, "scenes.ffconcat"), list, ct);
        var args = new List<string>(Head)
        {
            "-protocol_whitelist", "file", "-safe", "0", "-f", "concat", "-i", "scenes.ffconcat",
            "-f", "s16le", "-ar", SampleRate.ToString(), "-ac", "1", "-i", "voice.pcm",
        };
        var samples = (long)frameCount * (48000 / Fps);
        const string voice = "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,aformat=channel_layouts=stereo";
        var align = $"apad=whole_len={samples},atrim=end_sample={samples},asetpts=N/SR/TB";
        var audio = $"[1:a:0]{voice},{align}[audio]";
        if (music is not null)
        {
            // Music is always a pinned authorized local file. Never let FFmpeg resolve external data references.
            args.AddRange(["-stream_loop", "-1", "-protocol_whitelist", "file", .. MusicInput(music.Media.AbsolutePath), "-i", music.Media.AbsolutePath]);
            audio = $"[1:a:0]{voice},{align},asplit[voice][detector];"
                + $"[2:a:0]aresample=48000,aformat=channel_layouts=stereo,atrim=end_sample={samples},asetpts=N/SR/TB,volume={Number(music.Volume)}[bed];"
                + "[bed][detector]sidechaincompress=threshold=0.035:ratio=8:attack=8:release=170[ducked];"
                + $"[voice][ducked]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.84:level=0:latency=1,{align}[audio]";
        }
        args.AddRange(["-filter_complex", audio, "-map", "0:v:0", "-map", "[audio]"]);
        if (preview)
        {
            // Only delivery settings differ. The same scene frames are composed before the preview downscale.
            args.AddRange(["-vf", $"scale={Width / 2}:{Height / 2}:flags=bicubic,setpts=N/({Fps}*TB)", .. VideoEncoding, "-crf", "26"]);
        }
        else args.AddRange(["-c:v", "copy", "-video_track_timescale", "48000", "-movie_timescale", "48000"]);
        args.AddRange(["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-map_metadata", "-1", "-movflags", "+faststart", "output/output.mp4"]);
        await processes.RunAsync("ffmpeg", args, ct, work, timeout: TimeSpan.FromHours(2));
    }

    private static string[] MusicInput(string path) => Path.GetExtension(path).ToLowerInvariant() switch
    {
        ".mp4" or ".m4a" or ".mov" => ["-f", "mov", "-enable_drefs", "0"],
        ".wav" => ["-f", "wav"],
        ".mp3" => ["-f", "mp3"],
        _ => throw new InvalidDataException("O formato da trilha musical local não é suportado."),
    };

    private async Task VerifySourcesAsync(NarrativeRenderRequest request, CancellationToken ct)
    {
        var inputs = request.Scenes.SelectMany(scene => new[] { scene.Visual, scene.Narration });
        if (request.Music is { } music) inputs = inputs.Append(music.Media);
        foreach (var input in inputs.Distinct())
        {
            var path = paths.SafeUnderRoot(input.AbsolutePath);
            if (!Path.IsPathFullyQualified(input.AbsolutePath) || !IsSha256(input.Sha256) || !File.Exists(path)
                || await FileHashAsync(path, ct) != input.Sha256)
                throw new InvalidDataException("Um arquivo local diverge da origem registrada na revisão da timeline.");
        }
    }

    private static void ValidateRequest(NarrativeRenderRequest request)
    {
        if (request.RevisionId == Guid.Empty || !IsSha256(request.DocumentSha256) || request.Mode is not ("preview" or "final")
            || request.Scenes.Count < 1 || request.Scenes.Count > EnglishScriptLimits.Production.Paragraphs
            || request.Music?.Volume is < 0.01m or > 0.35m)
            throw new InvalidDataException("O plano de composição da timeline é inválido.");

        foreach (var scene in request.Scenes)
        {
            if (scene.VisualKind is not ("image" or "video") || scene.FrameCount < 1 || scene.NarrationFrames < 1
                || scene.NarrationFrames > 24_000L * 86_400 || scene.PauseAfterMilliseconds is < 0 or > 10_000
                || string.IsNullOrWhiteSpace(scene.Text) || scene.FrameCount !=
                (scene.NarrationFrames + scene.PauseAfterMilliseconds * 24L + SamplesPerFrame - 1) / SamplesPerFrame)
                throw new InvalidDataException("A cena deve preservar a duração de fala e a pausa da narração aprovada.");
        }
        if (request.Scenes.Sum(scene => (long)scene.FrameCount) > 86_400 * Fps)
            throw new InvalidDataException("A timeline narrativa excede 24 horas.");
    }

    private async Task VerifySceneReceiptAsync(string directory, long audioLength, int frames, CancellationToken ct)
    {
        var receipt = await ReadReceiptAsync<SceneReceipt>(directory, ct);
        var video = Path.Combine(directory, SceneVideo);
        var audio = Path.Combine(directory, SceneAudio);
        if (receipt.Frames != frames || !File.Exists(video) || !File.Exists(audio) || new FileInfo(audio).Length != audioLength
            || await FileHashAsync(video, ct) != receipt.VideoSha256 || await FileHashAsync(audio, ct) != receipt.AudioSha256)
            throw new InvalidDataException("A cena do cache local diverge do recibo. Restaure a cópia íntegra do cache.");
    }

    private async Task<OutputReceipt> ReadOutputAsync(string directory, int frames, int width, int height, CancellationToken ct)
    {
        var receipt = await ReadReceiptAsync<OutputReceipt>(directory, ct);
        var video = Path.Combine(directory, OutputVideo);
        if (receipt.Frames != frames || receipt.Width != width || receipt.Height != height || !File.Exists(video)
            || await FileHashAsync(video, ct) != receipt.Sha256)
            throw new InvalidDataException("A saída narrativa local diverge do recibo. Restaure a cópia íntegra do vídeo.");
        return receipt;
    }

    private static async Task<T> ReadReceiptAsync<T>(string directory, CancellationToken ct) where T : class
    {
        var path = Path.Combine(directory, ReceiptName);
        if (!File.Exists(path) || new FileInfo(path).Length > 4096)
            throw new InvalidDataException("Recibo de cache narrativo ausente ou inválido.");
        await using var stream = File.OpenRead(path);
        return await JsonSerializer.DeserializeAsync<T>(stream, ProductionJson.Options, ct)
            ?? throw new InvalidDataException("Recibo de cache narrativo inválido.");
    }

    private static Task WriteReceiptAsync<T>(string directory, T receipt, CancellationToken ct) =>
        File.WriteAllBytesAsync(Path.Combine(directory, ReceiptName), JsonSerializer.SerializeToUtf8Bytes(receipt, ProductionJson.Options), ct);

    private string StoragePath(string area, string name) => paths.SafeUnderRoot(Path.Combine(paths.Root, "production", "timeline", area, name));

    private string FindFont()
    {
        var configured = config["TimelineRender:CaptionFontPath"];
        if (!string.IsNullOrWhiteSpace(configured))
        {
            var absolute = Path.GetFullPath(configured, paths.RepositoryRoot);
            if (File.Exists(absolute)) return absolute;
            throw new InvalidOperationException("A fonte de legendas configurada não está disponível.");
        }
        var systemFont = OperatingSystem.IsWindows() ? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Fonts), "arial.ttf")
            : "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf";
        return File.Exists(systemFont) ? systemFont : throw new InvalidOperationException("Configure TimelineRender:CaptionFontPath para renderizar legendas.");
    }

    private static string SceneKey(TimelineRenderScene scene, string environment) => Hash(new
    {
        environment, visual = scene.Visual.Sha256, scene.VisualKind, voice = scene.Narration.Sha256, scene.Text, scene.FrameCount,
        scene.NarrationFrames, scene.PauseAfterMilliseconds, scene.Settings.ImageMotion, scene.Settings.Crop, scene.Settings.Keyframes,
        scene.Settings.SourceInMilliseconds, scene.Settings.Transition, scene.Settings.TransitionFrames,
    });

    private static bool IsSha256(string value) => value.Length == 64 && value.All(char.IsAsciiHexDigitLower);
    private static string Hash<T>(T value) => Convert.ToHexStringLower(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(value, ProductionJson.Options)));
    private static async Task<string> FileHashAsync(string path, CancellationToken ct)
    {
        await using var stream = File.OpenRead(path);
        return Convert.ToHexStringLower(await SHA256.HashDataAsync(stream, ct));
    }

    private sealed record SceneReceipt(string VideoSha256, string AudioSha256, int Frames);
    private sealed record OutputReceipt(string Sha256, int Frames, int Width, int Height);
}

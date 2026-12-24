using System.Diagnostics;
using System.Text;
using System.Text.Json.Nodes;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Animation;
using ClipForge.Core;
using ClipForge.Core.Animation;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>
/// The animation project asset store (F5): import, idempotency, kinds, limits and cancellation; the project's assets in
/// the validation context and in the render input; and the Studio Player's video frame cache, with real FFmpeg when it
/// is on PATH (a tiny generated video in a disposable data root).
/// </summary>
public sealed class AnimationAssetTests
{
    private static readonly byte[] PngBytes = [0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A, 0, 0, 0, 13, 0x49, 0x48, 0x44, 0x52, 1, 2, 3];
    private const string VideoProbe = """{"streams":[{"codec_type":"video","width":160,"height":284},{"codec_type":"audio"}],"format":{"duration":"2.000000"}}""";

    /// <summary>The sandbox with an asset store wired into the context builder and the renderer, and a manifest with media elements.</summary>
    private sealed class AssetSandbox : IDisposable
    {
        public AnimationSandbox Sandbox { get; } = new();
        public AnimationAssetStore Assets { get; }
        public AnimationStore Store { get; }
        public AnimationRendering Renderer { get; }

        public AssetSandbox()
        {
            WriteMediaManifest(Sandbox);
            Assets = new AnimationAssetStore(Sandbox.Paths, Sandbox.Tools, Sandbox.Processes);
            Store = new AnimationStore(Sandbox.Paths, new AnimationContextBuilder(Sandbox.Tools, Sandbox.Narrations, null, Assets));
            Renderer = new AnimationRendering(Store, Sandbox.Tools, Sandbox.Factory, Sandbox.Processes, Sandbox.Processes, Sandbox.Progress, Assets);
        }

        public async Task<AnimationAsset> ImportAsync(Guid project, string name, byte[] bytes)
        {
            using var body = new MemoryStream(bytes);
            return (await Assets.ImportAsync(project, name, body, bytes.Length, default)).Asset;
        }

        public void Dispose() => Sandbox.Dispose();
    }

    /// <summary>The sandbox manifest plus media.video, media.image and a template with an optional B-roll object.</summary>
    private static void WriteMediaManifest(AnimationSandbox sandbox)
    {
        var manifest = JsonNode.Parse(File.ReadAllText(Path.Combine(sandbox.RepositoryRoot, "animation", "dist", "animation.manifest.json")))!.AsObject();
        JsonNode Entry(string id, string props, int maxFrames = 5400) => JsonNode.Parse($$"""
            { "id": "{{id}}", "version": 1, "name": "{{id}}", "description": "Teste.", "category": "media",
              "durationRule": { "kind": "range", "minFrames": 1, "maxFrames": {{maxFrames}} },
              "constraints": { "sizes": [{ "width": 1080, "height": 1920 }], "alpha": false, "requiresGpu": false },
              "props": {{props}} }
            """)!;
        manifest["elements"]!.AsArray().Add(Entry("media.video", """
            { "asset": { "type": "asset", "required": true, "kinds": ["video"] },
              "startSeconds": { "type": "number", "required": false, "default": 0, "min": 0, "max": 3600 },
              "loop": { "type": "boolean", "required": false, "default": true } }
            """));
        manifest["elements"]!.AsArray().Add(Entry("media.image", """{ "asset": { "type": "asset", "required": true, "kinds": ["image"] } }"""));
        manifest["elements"]!.AsArray().Add(Entry("media.lottie", """{ "asset": { "type": "asset", "required": true, "kinds": ["lottie"] } }"""));
        manifest["templates"]!.AsArray().Add(Entry("test.broll", """
            { "broll": { "type": "object", "required": false, "fields": {
                "asset": { "type": "asset", "required": true, "kinds": ["image", "video"] },
                "startSeconds": { "type": "number", "required": false, "default": 0, "min": 0, "max": 3600 },
                "loop": { "type": "boolean", "required": false, "default": true } } } }
            """));
        sandbox.Write("animation/dist/animation.manifest.json", manifest.ToJsonString());
    }

    /// <summary>A layers scene per entry: (element, asset, frames, startSeconds).</summary>
    private static byte[] LayersDocument(params (string Element, Guid Asset, int Frames, double StartSeconds)[] layers)
    {
        var duration = layers.Max(layer => layer.Frames);
        var items = string.Join(",", layers.Select((layer, index) => $$"""
            { "id": "b0000000-0000-4000-8000-{{index + 1:000000000000}}", "element": { "id": "{{layer.Element}}", "version": 1 },
              "startFrame": 0, "endFrame": {{layer.Frames}}, "z": {{index}},
              "props": { "asset": "{{layer.Asset}}"{{(layer.Element == "media.video" ? $", \"startSeconds\": {layer.StartSeconds.ToString(System.Globalization.CultureInfo.InvariantCulture)}" : "")}} } }
            """));
        return Encoding.UTF8.GetBytes($$"""
            { "contract": "clipforge.animation-document", "version": 1, "width": 1080, "height": 1920, "fps": 30, "brand": "pixel",
              "scenes": [{ "id": "a0000000-0000-4000-8000-000000000001", "name": "Vídeo", "kind": "layers",
                "timing": { "durationFrames": {{duration}} }, "layers": [{{items}}] }] }
            """);
    }

    private static string Incoming(AnimationAssetStore assets, Guid project) => Path.Combine(assets.AssetsRoot(project), ".incoming");

    [Fact]
    public async Task Import_stores_the_bytes_once_per_project_and_hash()
    {
        using var context = new AssetSandbox();
        var project = await context.Store.CreateAsync("Assets", default);
        var first = await context.Assets.ImportAsync(project.Id, "capa.png", new MemoryStream(PngBytes), PngBytes.Length, default);
        Assert.True(first.Created);
        Assert.Equal(("image", "image/png", ".png", "capa.png", (long)PngBytes.Length, AnimationSandbox.Sha(PngBytes)),
            (first.Asset.Kind, first.Asset.MediaType, first.Asset.Extension, first.Asset.FileName, first.Asset.Bytes, first.Asset.Sha256));
        Assert.Equal(PngBytes, await File.ReadAllBytesAsync(context.Assets.ContentPath(first.Asset)));

        // Same bytes, other name: the existing asset, nothing new on disk.
        var again = await context.Assets.ImportAsync(project.Id, "outra.PNG", new MemoryStream(PngBytes), null, default);
        Assert.False(again.Created);
        Assert.Equal(first.Asset.AssetId, again.Asset.AssetId);
        Assert.Single(await context.Assets.ListAsync(project.Id, default));
        Assert.Empty(Directory.EnumerateFileSystemEntries(Incoming(context.Assets, project.Id)));

        // Another project gets its own copy: idempotency is per (project, sha256).
        var other = await context.Store.CreateAsync("Outro", default);
        Assert.True((await context.Assets.ImportAsync(other.Id, "capa.png", new MemoryStream(PngBytes), null, default)).Created);
        Assert.Equal(first.Asset, await context.Assets.RequireAsync(project.Id, first.Asset.AssetId, default));
        await Assert.ThrowsAsync<KeyNotFoundException>(() => context.Assets.RequireAsync(other.Id, first.Asset.AssetId, default));
    }

    [Fact]
    public async Task Kind_comes_from_the_extension_whitelist_and_the_content_must_match()
    {
        using var context = new AssetSandbox();
        var project = await context.Store.CreateAsync("Tipos", default);
        var unsupported = await Assert.ThrowsAsync<AnimationAssetRefusedException>(() =>
            context.Assets.ImportAsync(project.Id, "script.exe", new MemoryStream([1, 2, 3]), 3, default));
        Assert.Equal(("animation.asset_unsupported", 415), (unsupported.Code, unsupported.Status));
        foreach (var name in new[] { "", "../x.png", "a/b.png", "nome\u0001.png" })
            await Assert.ThrowsAsync<ArgumentException>(() => context.Assets.ImportAsync(project.Id, name, new MemoryStream(PngBytes), null, default));

        var fake = await Assert.ThrowsAsync<AnimationAssetRefusedException>(() =>
            context.Assets.ImportAsync(project.Id, "foto.jpg", new MemoryStream(Encoding.UTF8.GetBytes("não é jpeg")), null, default));
        Assert.Equal(("animation.asset_invalid", 422), (fake.Code, fake.Status));
        var empty = await Assert.ThrowsAsync<AnimationAssetRefusedException>(() =>
            context.Assets.ImportAsync(project.Id, "vazio.png", new MemoryStream(), 0, default));
        Assert.Equal("animation.asset_invalid", empty.Code);

        // ffprobe (untrusted) must report a video stream with a size for a video.
        context.Sandbox.Processes.Probe = _ => """{"streams":[{"codec_type":"audio"}]}""";
        var noVideo = await Assert.ThrowsAsync<AnimationAssetRefusedException>(() =>
            context.Assets.ImportAsync(project.Id, "clip.mp4", new MemoryStream([0, 0, 0, 24]), null, default));
        Assert.Equal("animation.asset_invalid", noVideo.Code);
        context.Sandbox.Processes.Probe = _ => "isto não é json";
        Assert.Equal("animation.asset_invalid", (await Assert.ThrowsAsync<AnimationAssetRefusedException>(() =>
            context.Assets.ImportAsync(project.Id, "clip.mov", new MemoryStream([0, 0, 0, 25]), null, default))).Code);
        context.Sandbox.Processes.Probe = _ => VideoProbe;
        var video = await context.ImportAsync(project.Id, "clip.mp4", [0, 0, 0, 26]);
        Assert.Equal(("video", "video/mp4", new AnimationAssetVideo(160, 284, 2)), (video.Kind, video.MediaType, video.Video));
        var audio = await context.ImportAsync(project.Id, "voz.wav", [0, 0, 0, 27]);
        Assert.Equal("audio", audio.Kind);

        Assert.Equal(2, (await context.Assets.ListAsync(project.Id, default)).Count);
        Assert.Empty(Directory.EnumerateFileSystemEntries(Incoming(context.Assets, project.Id)));
    }

    [Fact]
    public async Task Size_limit_and_cancellation_leave_nothing_behind()
    {
        using var context = new AssetSandbox();
        var project = await context.Store.CreateAsync("Limites", default);
        var large = await Assert.ThrowsAsync<AnimationAssetRefusedException>(() =>
            context.Assets.ImportAsync(project.Id, "grande.mp4", new MemoryStream(), AnimationAssetStore.MaxAssetBytes + 1, default));
        Assert.Equal(("animation.asset_too_large", 413), (large.Code, large.Status));

        using var source = new CancellationTokenSource();
        var body = new CancellingStream(PngBytes, source);
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => context.Assets.ImportAsync(project.Id, "capa.png", body, null, source.Token));
        Assert.Empty(await context.Assets.ListAsync(project.Id, default));
        Assert.Empty(Directory.EnumerateFileSystemEntries(Incoming(context.Assets, project.Id)));
    }

    /// <summary>Returns the bytes once, then cancels the request and throws like Kestrel does.</summary>
    private sealed class CancellingStream(byte[] bytes, CancellationTokenSource source) : MemoryStream(bytes)
    {
        private bool _served;

        public override async ValueTask<int> ReadAsync(Memory<byte> buffer, CancellationToken ct = default)
        {
            if (!_served)
            {
                _served = true;
                return await base.ReadAsync(buffer, ct);
            }
            await source.CancelAsync();
            ct.ThrowIfCancellationRequested();
            return 0;
        }
    }

    /// <summary>A Lottie written here: one solid that lasts 2 s at 30 fps.</summary>
    private const string LottieText = """
        {"v":"5.7.4","fr":30,"ip":0,"op":60,"w":100,"h":50,"layers":[{"ty":1,"ip":0,"op":60,"st":0,"ks":{},"sw":100,"sh":50,"sc":"#2f6fb5"}]}
        """;

    [Fact]
    public async Task Lottie_is_validated_at_import_and_goes_to_the_player_as_data()
    {
        using var context = new AssetSandbox();
        var project = await context.Store.CreateAsync("Lottie", default);
        var lottie = await context.ImportAsync(project.Id, "visto.json", Encoding.UTF8.GetBytes("\uFEFF" + LottieText));
        Assert.Equal(("lottie", "application/json", new AnimationLottieInfo(100, 50, 30, 60)), (lottie.Kind, lottie.MediaType, lottie.Lottie));
        Assert.Equal(lottie, await context.Assets.RequireAsync(project.Id, lottie.AssetId, default));

        var refused = await Assert.ThrowsAsync<AnimationAssetRefusedException>(() => context.Assets.ImportAsync(project.Id, "efeito.json",
            new MemoryStream(Encoding.UTF8.GetBytes(LottieText.Replace("\"ks\":{}", "\"ks\":{\"o\":{\"a\":0,\"k\":100,\"x\":\"time\"}},\"ef\":[{\"ty\":29}]"))), null, default));
        Assert.Equal(("animation.asset_invalid", 422), (refused.Code, refused.Status));
        Assert.Equal(["lottie.expression /layers/0/ks/o/x", "lottie.feature_unsupported /layers/0/ef/0"], refused.Issues!.Select(issue => $"{issue.Code} {issue.Path}"));
        foreach (var length in new long?[] { AnimationLottie.MaxBytes + 4, null })
        {
            var large = await Assert.ThrowsAsync<AnimationAssetRefusedException>(() => context.Assets.ImportAsync(project.Id, "grande.json",
                new MemoryStream(new byte[AnimationLottie.MaxBytes + 4]), length, default));
            Assert.Equal(("animation.asset_too_large", 413), (large.Code, large.Status));
        }

        Assert.Single(await context.Assets.ListAsync(project.Id, default));
        Assert.Empty(Directory.EnumerateFileSystemEntries(Incoming(context.Assets, project.Id)));

        // The kind came with document v2; the Player gets the animation itself, without the BOM of the file.
        var document = Encoding.UTF8.GetString(LayersDocument(("media.lottie", lottie.AssetId, 30, 0)));
        var (first, _) = await context.Store.ValidateAsync(Encoding.UTF8.GetBytes(document), project.Id, default);
        Assert.Equal(AnimationIssueCodes.PropsAssetKindNotAllowed, Assert.Single(first.Issues).Code);
        var (second, built) = await context.Store.ValidateAsync(Encoding.UTF8.GetBytes(document.Replace("\"version\": 1, \"width\"", "\"version\": 2, \"width\"")), project.Id, default);
        Assert.True(second.Valid, string.Join("; ", second.Issues.Select(issue => issue.Code + " " + issue.Path)));
        var cache = new AnimationVideoFrameCache(context.Assets, context.Sandbox.Tools, context.Sandbox.Processes);
        var player = (await cache.PlayerAssetsAsync(project.Id, second.Composition!, built.ProjectAssets, default)).Assets[lottie.AssetId.ToString()];
        Assert.Equal(("lottie", null), (player.Kind, player.Frames));
        Assert.True(JsonNode.DeepEquals(JsonNode.Parse(LottieText), JsonNode.Parse(player.Data!.Value.GetRawText())));
    }

    [Fact]
    public async Task The_validation_context_has_the_project_assets_and_their_kinds()
    {
        using var context = new AssetSandbox();
        var project = await context.Store.CreateAsync("Contexto", default);
        context.Sandbox.Processes.Probe = _ => VideoProbe;
        var video = await context.ImportAsync(project.Id, "clip.mp4", [0, 0, 0, 30]);
        var image = await context.ImportAsync(project.Id, "capa.png", PngBytes);

        var document = LayersDocument(("media.video", video.AssetId, 30, 0));
        // Without a project there are no assets; with it the asset is found.
        var (outside, _) = await context.Store.ValidateAsync(document, default);
        Assert.Contains(outside.Issues, issue => issue.Code == AnimationIssueCodes.PropsAssetNotFound);
        var (inside, built) = await context.Store.ValidateAsync(document, project.Id, default);
        Assert.True(inside.Valid, string.Join("; ", inside.Issues.Select(issue => issue.Code + " " + issue.Path)));
        Assert.Equal(2, built.ProjectAssets.Count);
        Assert.Equal(context.Assets.AssetsRoot(project.Id), built.AssetsRoot);
        await Assert.ThrowsAsync<KeyNotFoundException>(() => context.Store.ValidateAsync(document, Guid.NewGuid(), default));

        // Kind: an image in a video prop is refused by the Core with the project's kinds.
        var (wrongKind, _) = await context.Store.ValidateAsync(LayersDocument(("media.video", image.AssetId, 30, 0)), project.Id, default);
        Assert.Contains(wrongKind.Issues, issue => issue.Code == AnimationIssueCodes.PropsAssetKindNotAllowed);

        // Saving and loading a revision use the same context.
        var saved = await context.Store.SaveRevisionAsync(project.Id, document, false, null, default);
        var loaded = await context.Store.LoadValidatedAsync(project.Id, saved.Revision.Id, default);
        Assert.Equal(2, loaded.Context.ProjectAssets.Count);
    }

    [Fact]
    public async Task Render_inputs_list_the_used_assets_and_their_folder_only_when_used()
    {
        using var context = new AssetSandbox();
        var project = await context.Store.CreateAsync("Render", default);
        context.Sandbox.Processes.Probe = _ => VideoProbe;
        var video = await context.ImportAsync(project.Id, "clip.mp4", [0, 0, 0, 31]);
        await context.ImportAsync(project.Id, "nao-usada.png", PngBytes);
        var environment = await context.Sandbox.Tools.ResolveAsync(default);

        var saved = await context.Store.SaveRevisionAsync(project.Id, LayersDocument(("media.video", video.AssetId, 30, 0)), false, null, default);
        var revision = await context.Store.LoadValidatedAsync(project.Id, saved.Revision.Id, default);
        var input = context.Renderer.BuildInput(null, revision, AnimationRenderProfiles.Draft, environment, Path.Combine(context.Sandbox.Folder, "w"),
            null, null, null);
        var asset = Assert.Single(input.Assets);
        Assert.Equal((video.AssetId.ToString(), "video", context.Assets.ContentPath(video), video.Sha256), (asset.AssetId, asset.Kind, asset.Path, asset.Sha256));
        Assert.Contains(context.Assets.AssetsRoot(project.Id), input.AllowedRoots);
        var json = JsonNode.Parse(AnimationCanonicalJson.Serialize(input))!;
        Assert.Equal(video.AssetId.ToString(), json["assets"]![0]!["assetId"]!.GetValue<string>());

        // A document without assets in the same project: no assets and the same roots as without an asset store.
        var plain = await context.Store.SaveRevisionAsync(project.Id, AnimationSandbox.Document(30), false, null, default);
        var plainInput = context.Renderer.BuildInput(null, await context.Store.LoadValidatedAsync(project.Id, plain.Revision.Id, default),
            AnimationRenderProfiles.Draft, environment, Path.Combine(context.Sandbox.Folder, "w"), null, null, null);
        Assert.Empty(plainInput.Assets);
        Assert.DoesNotContain(context.Assets.AssetsRoot(project.Id), plainInput.AllowedRoots);
        var (legacyProject, legacyRevision) = await context.Sandbox.SavedAsync(30);
        var legacy = context.Sandbox.Renderer.BuildInput(null, await context.Sandbox.Store.LoadValidatedAsync(legacyProject.Id, legacyRevision.Id, default),
            AnimationRenderProfiles.Draft, environment, Path.Combine(context.Sandbox.Folder, "w"), null, null, null);
        Assert.Equal(legacy.AllowedRoots, plainInput.AllowedRoots);

        // A file changed on disk after import is refused before the renderer sees it.
        await File.AppendAllTextAsync(context.Assets.ContentPath(video), "x");
        await Assert.ThrowsAsync<InvalidDataException>(() => context.Renderer.CreateAsync(project.Id, saved.Revision.Id, AnimationRenderProfiles.Draft, default));
    }

    [Fact]
    public async Task Too_many_video_frames_are_refused_before_a_job_exists()
    {
        using var context = new AssetSandbox();
        var project = await context.Store.CreateAsync("Limite", default);
        context.Sandbox.Processes.Probe = _ => VideoProbe;
        var ids = new List<Guid>();
        for (byte i = 0; i < 3; i++) ids.Add((await context.ImportAsync(project.Id, $"v{i}.mp4", [0, 0, 1, i])).AssetId);
        var saved = await context.Store.SaveRevisionAsync(project.Id,
            LayersDocument(ids.Select(id => ("media.video", id, 3601, 0d)).ToArray()), false, null, default);
        var error = await Assert.ThrowsAsync<AnimationVideoFramesException>(() =>
            context.Renderer.CreateAsync(project.Id, saved.Revision.Id, AnimationRenderProfiles.Draft, default));
        Assert.Equal(AnimationVideoFramesException.FramesLimit, error.Code);
        Assert.Equal(0, context.Sandbox.Processes.RendererCalls);
        var response = await ExecuteAsync(AnimationEndpoints.Handle(() => throw error));
        Assert.Equal((422, "animation.video_frames_limit"), (response.Status, response.Body["code"]!.GetValue<string>()));
        // A frame request shows one frame per video: far below the bound, so the same revision still gets PNGs.
        var loaded = await context.Store.LoadValidatedAsync(project.Id, saved.Revision.Id, default);
        Assert.Equal(3, context.Renderer.RenderAssets(loaded, loaded.Composition, AnimationRenderProfiles.Frame, [0], null).Count);

        var refused = await ExecuteAsync(AnimationEndpoints.Handle(() =>
            throw new AnimationAssetRefusedException("animation.asset_unsupported", "não", 415)));
        Assert.Equal((415, "animation.asset_unsupported"), (refused.Status, refused.Body["code"]!.GetValue<string>()));
    }

    [Fact]
    public async Task Player_frames_of_a_horizontal_need_room_on_the_disk()
    {
        using var context = new AssetSandbox();
        var project = await context.Store.CreateAsync("Disco", default);
        context.Sandbox.Processes.Probe = _ => VideoProbe;
        var asset = await context.ImportAsync(project.Id, "v.mp4", [0, 0, 1, 9]);
        var cache = new AnimationVideoFrameCache(context.Assets, context.Sandbox.Tools, context.Sandbox.Processes) { FreeBytes = _ => 1_000_000_000 };
        AnimationVideoUsage[] usages = [new(asset.AssetId.ToString(), 0, 20_000, false)];
        var refused = await Assert.ThrowsAsync<AnimationEnvironmentException>(() =>
            cache.EnsureAsync(new(asset, context.Assets.ContentPath(asset)), usages, FrameFormat.Horizontal, default));
        Assert.Equal("environment.disk_space", refused.Code);
        Assert.Contains("até 13,0 GB", refused.Message);
        Assert.False(Directory.Exists(cache.FramesFolder(project.Id, asset.AssetId, FrameFormat.Horizontal)));
    }

    private static string? FindOnPath(string name)
    {
        foreach (var folder in (Environment.GetEnvironmentVariable("PATH") ?? "").Split(Path.PathSeparator, StringSplitOptions.RemoveEmptyEntries))
        {
            var candidate = Path.Combine(folder.Trim('"'), OperatingSystem.IsWindows() ? name + ".exe" : name);
            if (File.Exists(candidate)) return candidate;
        }
        return null;
    }

    /// <summary>The asset store and frame cache with the real FFmpeg of the machine; null when it is not on PATH.</summary>
    private static (AnimationAssetStore Assets, AnimationVideoFrameCache Cache, AnimationStore Store)? RealFfmpeg(AnimationSandbox sandbox,
        IExternalProcessRunner? runner = null)
    {
        if (FindOnPath("ffmpeg") is not { } ffmpeg || FindOnPath("ffprobe") is not { } ffprobe) return null;
        var real = new ProcessRunner(NullLogger<ProcessRunner>.Instance);
        var tools = new AnimationTools(sandbox.RepositoryRoot, new AnimationToolsOptions { Ffmpeg = ffmpeg, Ffprobe = ffprobe }, real);
        var assets = new AnimationAssetStore(sandbox.Paths, tools, real);
        var store = new AnimationStore(sandbox.Paths, new AnimationContextBuilder(tools, sandbox.Narrations, null, assets));
        return (assets, new AnimationVideoFrameCache(assets, tools, runner ?? real), store);
    }

    private static async Task<byte[]> TinyVideoAsync(string folder, int seconds)
    {
        var file = Path.Combine(folder, "tiny.mp4");
        using var process = Process.Start(new ProcessStartInfo("ffmpeg",
            ["-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i", $"testsrc2=s=160x284:d={seconds}:r=30", "-pix_fmt", "yuv420p", "-c:v", "libx264", file])
            { UseShellExecute = false, CreateNoWindow = true })!;
        await process.WaitForExitAsync();
        Assert.Equal(0, process.ExitCode);
        return await File.ReadAllBytesAsync(file);
    }

    [Fact]
    public async Task Player_frames_are_extracted_with_real_ffmpeg_cached_and_served_by_strict_name()
    {
        using var sandbox = new AnimationSandbox();
        WriteMediaManifest(sandbox);
        if (RealFfmpeg(sandbox) is not var (assets, cache, store)) return; // FFmpeg absent: covered by the fake-process tests
        var project = await store.CreateAsync("Player", default);
        var bytes = await TinyVideoAsync(sandbox.Folder, 2);
        var video = (await assets.ImportAsync(project.Id, "tiny.mp4", new MemoryStream(bytes), bytes.Length, default)).Asset;
        Assert.Equal((160, 284), (video.Video!.Width, video.Video.Height));

        async Task<(IReadOnlyDictionary<string, AnimationPlayerAsset> Assets, int Extracted)> PlayerAsync(int frames, double startSeconds)
        {
            var (result, built) = await store.ValidateAsync(LayersDocument(("media.video", video.AssetId, frames, startSeconds)), project.Id, default);
            Assert.True(result.Valid, string.Join("; ", result.Issues.Select(issue => issue.Code + " " + issue.Path)));
            return await cache.PlayerAssetsAsync(project.Id, result.Composition!, built.ProjectAssets, default);
        }

        var first = await PlayerAsync(40, 0);
        var entry = first.Assets[video.AssetId.ToString()];
        Assert.Equal(("video", $"/api/animation/projects/{project.Id}/assets/{video.AssetId}/content"), (entry.Kind, entry.Url));
        Assert.Equal(new AnimationPlayerFrames($"/api/animation/projects/{project.Id}/assets/{video.AssetId}/frames/f-%06d.jpg", 40, 30), entry.Frames);
        Assert.Equal(40, first.Extracted);
        var folder = cache.FramesFolder(project.Id, video.AssetId);
        Assert.Equal(40, Directory.GetFiles(folder, "f-*.jpg").Length);
        Assert.NotNull(cache.FramePath(project.Id, video.AssetId, "f-000039.jpg"));

        // Cache hit: the same document extracts nothing.
        Assert.Equal(0, (await PlayerAsync(40, 0)).Extracted);

        // Past the end of the 60-frame video with loop: N becomes exact (60) and the wrap needs no new frame beyond it.
        var looped = await PlayerAsync(90, 0);
        Assert.Equal(60, looped.Assets[video.AssetId.ToString()].Frames!.Count);
        Assert.Equal(20, looped.Extracted);
        Assert.Equal(60, Directory.GetFiles(folder, "f-*.jpg").Length);
        // Every marker names frames that exist; no temporary file or folder is left.
        foreach (var marker in Directory.GetFiles(Path.Combine(folder, "ranges")))
        {
            var range = JsonNode.Parse(await File.ReadAllTextAsync(marker))!;
            for (var index = range["start"]!.GetValue<int>(); index < range["start"]!.GetValue<int>() + range["produced"]!.GetValue<int>(); index++)
                Assert.True(File.Exists(Path.Combine(folder, $"f-{index:D6}.jpg")));
        }
        Assert.Empty(Directory.GetFiles(folder, "*.tmp", SearchOption.AllDirectories));
        Assert.Empty(Directory.EnumerateFileSystemEntries(Path.Combine(assets.AssetFolder(project.Id, video.AssetId), "frames-tmp")));

        // The same index is the same image whatever range extracted it: a range from frame 45 adds nothing new.
        var late = await PlayerAsync(10, 1.5);
        Assert.Equal(0, late.Extracted);

        // Starting after the end of the video: 422 code.
        var after = await Assert.ThrowsAsync<AnimationVideoFramesException>(() => PlayerAsync(10, 30));
        Assert.Equal(AnimationVideoFramesException.StartAfterEnd, after.Code);
        Assert.Equal(60, looped.Assets[video.AssetId.ToString()].Frames!.Count);

        foreach (var name in new[] { "../asset.json", "f-1.jpg", "f-000001.png", "F-000001.jpg", "f-000001.jpg/..", "f-0000001.jpg", "f-999999.jpg" })
            Assert.Null(cache.FramePath(project.Id, video.AssetId, name));
    }

    [Fact]
    public async Task Cancelling_an_extraction_kills_it_and_leaves_no_frame_or_marker()
    {
        using var sandbox = new AnimationSandbox();
        WriteMediaManifest(sandbox);
        var blocking = new BlockingFfmpeg();
        if (RealFfmpeg(sandbox, blocking) is not var (assets, cache, store)) return;
        var project = await store.CreateAsync("Cancelar", default);
        var bytes = await TinyVideoAsync(sandbox.Folder, 1);
        var video = (await assets.ImportAsync(project.Id, "tiny.mp4", new MemoryStream(bytes), bytes.Length, default)).Asset;
        var (result, built) = await store.ValidateAsync(LayersDocument(("media.video", video.AssetId, 20, 0)), project.Id, default);

        using var source = new CancellationTokenSource();
        var pending = cache.PlayerAssetsAsync(project.Id, result.Composition!, built.ProjectAssets, source.Token);
        await blocking.Started.Task.WaitAsync(TimeSpan.FromSeconds(30));
        await source.CancelAsync();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => pending);
        var folder = cache.FramesFolder(project.Id, video.AssetId);
        Assert.False(Directory.Exists(folder) && Directory.EnumerateFiles(folder, "*", SearchOption.AllDirectories).Any());
        Assert.Empty(Directory.EnumerateFileSystemEntries(Path.Combine(assets.AssetFolder(project.Id, video.AssetId), "frames-tmp")));
        Assert.True(blocking.SawCancellation);
    }

    /// <summary>A process runner whose FFmpeg writes two frames and then waits until the request is cancelled.</summary>
    private sealed class BlockingFfmpeg : IExternalProcessRunner
    {
        public TaskCompletionSource Started { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);
        public bool SawCancellation { get; private set; }

        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null,
            TimeSpan? timeout = null) => RunStreamingAsync(executable, arguments, null, null, ct, workingDirectory, timeout);

        public async Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput,
            Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            var output = Path.GetDirectoryName(arguments.Last())!;
            await File.WriteAllBytesAsync(Path.Combine(output, "f-000000.jpg"), [0xFF, 0xD8, 0xFF], CancellationToken.None);
            await File.WriteAllBytesAsync(Path.Combine(output, "f-000001.jpg"), [0xFF, 0xD8, 0xFF], CancellationToken.None);
            Started.TrySetResult();
            try { await Task.Delay(Timeout.Infinite, ct); }
            catch (OperationCanceledException) { SawCancellation = true; throw; }
            return new ProcessResult(0, "", "");
        }
    }

    [Fact]
    public void Player_arguments_mirror_the_renderer()
    {
        var args = AnimationVideoFrameCache.Arguments(@"C:\v\clip.mp4", @"C:\w\out", 905, 120);
        string After(string flag) => args[args.ToList().IndexOf(flag) + 1];
        Assert.Equal("29", After("-ss"));
        Assert.True(args.ToList().IndexOf("-ss") < args.ToList().IndexOf("-i"));
        Assert.Contains("-noaccurate_seek", args);
        Assert.Contains("-copyts", args);
        Assert.Equal("120", After("-frames:v"));
        Assert.Equal("905", After("-start_number"));
        Assert.Equal("passthrough", After("-fps_mode"));
        Assert.StartsWith(@"fps=30:start_time=29,trim=start_frame=35,setpts=PTS-STARTPTS,scale=w=min(1080\,iw):h=min(1920\,ih)", After("-vf"));
        Assert.EndsWith("out_color_matrix=bt601:out_range=pc:flags=bicubic+accurate_rnd,format=yuvj420p", After("-vf"));
        Assert.EndsWith("f-%06d.jpg", args[^1]);
    }

    private static async Task<(int Status, JsonObject Body)> ExecuteAsync(Task<IResult> pending)
    {
        var result = await pending;
        var context = new DefaultHttpContext { RequestServices = new ServiceCollection().AddLogging().BuildServiceProvider() };
        using var body = new MemoryStream();
        context.Response.Body = body;
        await result.ExecuteAsync(context);
        return (context.Response.StatusCode, JsonNode.Parse(Encoding.UTF8.GetString(body.ToArray()))!.AsObject());
    }
}

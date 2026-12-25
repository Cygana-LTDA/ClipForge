using System.Text;
using System.Text.Json.Nodes;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Animation;
using ClipForge.Api.Services.Editing;
using ClipForge.Core;
using ClipForge.Core.Editing;
using ClipForge.Core.Transcripts;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>
/// The overlay mode end to end (F5): the real renderer captures a range of an animation with alpha, the API promotes the
/// MOV, a sequence inserts it with <c>put-graphics</c> (v5) and the sequence render composes it with FFmpeg. Checked by
/// pixels: outside the item the frame is the v1 frame byte for byte; inside, transparent overlay pixels keep the video,
/// opaque ones show the overlay colour and the soft edges blend. Opt-in like <see cref="AnimationEndToEndTests"/>
/// (<c>CLIPFORGE_ANIMATION_E2E=1</c>); <c>CLIPFORGE_F5_ARTIFACTS</c> names a folder for the review frames and the MP4.
/// </summary>
public sealed class SequenceGraphicsEndToEndTests
{
    private const int OverlayStart = 0;
    private const int OverlayEnd = 60;
    private const long SequenceStart = 30;

    [AnimationEndToEndFact]
    [Trait("Category", "Render")]
    public Task An_overlay_rendered_with_alpha_is_composed_over_the_sequence_by_ffmpeg() => ComposeAsync(FrameFormat.Vertical);

    /// <summary>The same journey on the lying screen: every pixel of the overlay falls on the pixel it was drawn for.</summary>
    [AnimationEndToEndFact]
    [Trait("Category", "Render")]
    public Task A_horizontal_overlay_is_composed_over_a_horizontal_sequence() => ComposeAsync(FrameFormat.Horizontal);

    private static async Task ComposeAsync(FrameFormat format)
    {
        var lying = format == FrameFormat.Horizontal;
        var root = AnimationEndToEndFactAttribute.Root()!;
        var folder = Directory.CreateTempSubdirectory("clipforge-graphics-e2e-").FullName;
        var artifacts = Environment.GetEnvironmentVariable("CLIPFORGE_F5_ARTIFACTS");
        try
        {
            var runner = new ProcessRunner(NullLogger<ProcessRunner>.Instance);
            var paths = new AppPaths(Path.Combine(folder, "data"));
            var factory = new SqliteFactory(Path.Combine(folder, "e2e.db"));
            await using (var db = factory.CreateDbContext()) await db.Database.MigrateAsync();

            // Animation side: a layers scene with three alpha-capable elements, rendered as an overlay of frames [0, 60). The
            // hand annotation (F5 diagram.*) draws a full-frame SVG whose guard rect is fully transparent: it must keep the
            // video visible everywhere except its own stroke.
            var tools = new AnimationTools(root, new AnimationToolsOptions(), runner);
            var store = new AnimationStore(paths, new AnimationContextBuilder(tools, new FakeNarrationSource()));
            var rendering = new AnimationRendering(store, tools, factory, runner,
                new AnimationRendererProcess(NullLogger<AnimationRendererProcess>.Instance), new DownloadProgressStore());
            var project = await store.CreateAsync("Overlay E2E", default);
            var revision = (await store.SaveRevisionAsync(project.Id, Encoding.UTF8.GetBytes(lying ? LyingDocument : Document), false, null, default)).Revision;
            // The overlay has no lint gate, but the example itself must pass the layout lint (no errors). The lint and the repeated
            // render below do not depend on the format: the vertical run proves them, and the horizontal one stays within its time.
            var lint = lying ? null : (await rendering.LintAsync(project.Id, revision.Id, default)).Report;
            Assert.True(lint is null or { Errors: 0 }, string.Join("; ", lint?.Issues.Select(issue => $"{issue.Code} {issue.Path}") ?? []));
            var overlayJob = await RenderOverlayAsync(rendering, factory, project.Id, revision.Id);
            var status = (await rendering.GetStatusAsync(overlayJob, default))!;
            Assert.Equal(("png", "rgba", 60L, 0), (status.Output!.Probe.VideoCodec, status.Output.Probe.PixelFormat, status.Output.Probe.Frames,
                status.Output.Probe.AudioStreams));

            // Determinism: a second overlay job of the same range captures identical PNG bytes.
            static JsonNode Frames(string file) => JsonNode.Parse(File.ReadAllText(file))!["frames"]!;
            var firstHashes = Frames((await rendering.GetFrameHashesAsync(overlayJob, default))!);
            Assert.Equal(60, firstHashes.AsArray().Count);
            var repeated = overlayJob;
            if (!lying)
            {
                await using (var db = factory.CreateDbContext())
                {
                    (await db.Jobs.SingleAsync(job => job.Id == overlayJob)).Status = JobStatus.Failed; // forces a new job for the same range
                    await db.SaveChangesAsync();
                }
                repeated = await RenderOverlayAsync(rendering, factory, project.Id, revision.Id);
                Assert.True(JsonNode.DeepEquals(firstHashes, Frames((await rendering.GetFrameHashesAsync(repeated, default))!)),
                    "Dois overlays do mesmo trecho diferem.");
            }

            // Sequence side: a synthetic 4 s source, its v1 revision and a v5 revision with the overlay at frame 30.
            var source = Path.Combine(folder, "source.mp4");
            await runner.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", $"testsrc2=s={format.Width}x{format.Height}:r=30:d=4", "-f", "lavfi", "-i",
                "sine=f=440:sample_rate=48000:d=4", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", source], default);
            var projectId = Guid.NewGuid();
            await using (var db = factory.CreateDbContext())
            {
                db.Projects.Add(new() { Id = projectId, Name = "Overlay", OriginalFileName = "source.mp4", SourcePath = source, DurationSeconds = 4 });
                await db.SaveChangesAsync();
            }
            var broll = new SequenceBrollAssets(factory, paths, new(paths, runner), TimeProvider.System);
            var graphics = new SequenceGraphicsAssets(store, rendering);
            var sequences = new SequenceService(factory, new(runner), TimeProvider.System, new TranscriptSnapshotReader(), broll, graphics);
            var v1 = await sequences.SaveAsync(projectId, new(Guid.NewGuid(), null, "Original", [new(Guid.NewGuid(), null)], format.Name), default);
            var itemId = Guid.NewGuid();
            var put = new PutGraphics(itemId, project.Id, revision.Id, OverlayStart, OverlayEnd, SequenceStart);
            var v5 = await sequences.AssembleAsync(projectId, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(),
                v1.Revision.Id, "Com gráfico", [put]), dryRun: false, default);
            Assert.Equal((lying ? 6 : 5, 1), (v5.Document.Version, v5.Document.Graphics!.BaseVersion));
            Assert.Equal(repeated, v5.Document.Graphics.Items[0].Overlay.RenderJobId);

            var reviews = new SequenceReviewService(factory, paths, new SequenceReviewRenderer(runner), NullLogger<SequenceReviewService>.Instance,
                sequences, new Microsoft.Extensions.Configuration.ConfigurationBuilder().Build(), broll, graphics);
            var inside = SequenceStart + 15;
            var before = await ReviewAsync(reviews, factory, projectId, v1.Revision.Id, "frame", 10, folder, "v1-10.png");
            var after = await ReviewAsync(reviews, factory, projectId, v5.Revision!.Id, "frame", 10, folder, "v5-10.png");
            var plain = await ReviewAsync(reviews, factory, projectId, v1.Revision.Id, "frame", inside, folder, "v1-45.png");
            var composed = await ReviewAsync(reviews, factory, projectId, v5.Revision.Id, "frame", inside, folder, "v5-45.png");
            var export = await ReviewAsync(reviews, factory, projectId, v5.Revision.Id, "export", null, folder, "sequencia-com-grafico.mp4");
            var board = Path.Combine(folder, "prancha-das-bordas.png");
            await File.WriteAllBytesAsync(board, await reviews.RenderGraphicsPreviewAsync(v5.Document, v5.Document.Graphics.Items[0], default));

            // Outside the item the frame is exactly the v1 frame.
            Assert.Equal(await RgbAsync(runner, before, folder), await RgbAsync(runner, after, folder));

            // Inside: overlay frame 15 decides, pixel by pixel, what the composed frame shows.
            var overlayPng = Path.Combine(folder, "overlay-15.png");
            await runner.RunAsync("ffmpeg", ["-v", "error", "-y", "-i", rendering.OverlayOutput(repeated), "-vf", "select=eq(n\\,15)",
                "-frames:v", "1", overlayPng], default);
            var alpha = await DecodeAsync(runner, overlayPng, "rgba", folder);
            var basis = await RgbAsync(runner, plain, folder);
            var result = await RgbAsync(runner, composed, folder);
            var check = Compare(alpha, basis, result, format.Width, format.Height);
            if (!string.IsNullOrEmpty(artifacts))
            {
                Directory.CreateDirectory(artifacts);
                foreach (var file in new[] { before, after, plain, composed, export, board, overlayPng })
                    File.Copy(file, Path.Combine(artifacts, Path.GetFileName(file)), overwrite: true);
                if (lint is not null) await File.WriteAllTextAsync(Path.Combine(artifacts, "lint.txt"), $"erros {lint.Errors}, avisos {lint.Warnings}\n" +
                    string.Join("\n", lint.Issues.Select(issue => $"{issue.Severity} {issue.Code} {issue.Path}: {issue.Message}")) + "\n");
                await File.WriteAllTextAsync(Path.Combine(artifacts, "pixel-check.txt"),
                    $"transparentes {check.Transparent} px, erro médio {check.TransparentError:0.000}\n" +
                    $"opacos {check.Opaque} px, erro médio {check.OpaqueError:0.000}\n" +
                    $"bordas {check.Edge} px, {check.EdgeBetween:P1} entre vídeo e gráfico\n");
            }
            Assert.True(check.Transparent > 100_000 && check.TransparentError < 0.01,
                $"Pixels transparentes alterados: {check.Transparent} px, erro médio {check.TransparentError:0.000}.");
            Assert.True(check.Opaque > 10_000 && check.OpaqueError < 3,
                $"Pixels opacos longe da cor do overlay: {check.Opaque} px, erro médio {check.OpaqueError:0.000}.");
            Assert.True(check.Edge > 100 && check.EdgeBetween > 0.9,
                $"Bordas suaves não misturam vídeo e gráfico: {check.Edge} px, {check.EdgeBetween:P0} entre os dois.");

            // The export carries the composed frames, the source audio and the review's usual streams.
            var probe = await runner.RunAsync("ffprobe", ["-v", "error", "-show_entries", "stream=codec_name,nb_frames", "-of", "csv=p=0", export], default);
            Assert.Contains("h264,120", probe.StandardOutput, StringComparison.Ordinal);
            Assert.Contains("aac", probe.StandardOutput, StringComparison.Ordinal);

        }
        finally
        {
            SqliteConnection.ClearAllPools();
            await AnimationRendering.DeleteDirectoryAsync(folder);
        }
    }

    private const string Document = """
        {"contract":"clipforge.animation-document","version":1,"width":1080,"height":1920,"fps":30,"brand":"pixel",
         "scenes":[{"id":"a0000000-0000-4000-8000-000000000001","name":"Pílula","kind":"layers","timing":{"durationFrames":90},
           "layers":[
             {"id":"b0000000-0000-4000-8000-000000000011","element":{"id":"text.pill","version":1},"startFrame":0,"endFrame":90,"z":0,
              "props":{"text":"Overlay com alpha","y":420}},
             {"id":"b0000000-0000-4000-8000-000000000012","element":{"id":"label.chip","version":1},"startFrame":10,"endFrame":90,"z":1,
              "props":{"text":"Modo overlay","y":1200,"size":40}},
             {"id":"b0000000-0000-4000-8000-000000000013","element":{"id":"diagram.hand-annotation","version":1},"startFrame":0,"endFrame":90,"z":2,
              "props":{"kind":"circle","x":180,"y":340,"width":720,"height":160}}]}]}
        """;

    private static readonly string LyingDocument = Document.Replace("\"version\":1,\"width\":1080,\"height\":1920", "\"version\":2,\"width\":1920,\"height\":1080")
        .Replace("\"y\":420", "\"y\":330").Replace("\"y\":1200", "\"y\":760").Replace("\"x\":180,\"y\":340", "\"x\":600,\"y\":250");

    private static async Task<Guid> RenderOverlayAsync(AnimationRendering rendering, SqliteFactory factory, Guid project, Guid revision)
    {
        var job = await rendering.CreateOverlayAsync(project, revision, OverlayStart, OverlayEnd, default);
        await rendering.ProcessAsync(job.Id, default);
        await using var db = factory.CreateDbContext();
        (await db.Jobs.SingleAsync(item => item.Id == job.Id)).Status = JobStatus.Completed;
        await db.SaveChangesAsync();
        return job.Id;
    }

    private static async Task<string> ReviewAsync(SequenceReviewService reviews, SqliteFactory factory, Guid projectId, Guid revisionId,
        string mode, long? start, string folder, string name)
    {
        var scheduled = await reviews.ScheduleAsync(projectId, revisionId,
            new(SequenceReviewRequest.Contract, 1, Guid.NewGuid(), mode, start, null, null, null, null, null), default);
        await using (var db = factory.CreateDbContext())
        {
            var job = await db.Jobs.SingleAsync(item => item.Id == scheduled.Id);
            await reviews.ProcessAsync(db, job, default);
            job.Status = JobStatus.Completed;
            await db.SaveChangesAsync();
        }
        var (stream, _) = await reviews.OpenAsync(projectId, revisionId, scheduled.Id, default);
        var path = Path.Combine(folder, name);
        await using (stream)
        await using (var output = File.Create(path))
            await stream.CopyToAsync(output);
        return path;
    }

    private static Task<byte[]> RgbAsync(ProcessRunner runner, string png, string folder) => DecodeAsync(runner, png, "rgb24", folder);

    private static async Task<byte[]> DecodeAsync(ProcessRunner runner, string png, string format, string folder)
    {
        var raw = Path.Combine(folder, Guid.NewGuid().ToString("N") + ".raw");
        await runner.RunAsync("ffmpeg", ["-v", "error", "-y", "-i", png, "-frames:v", "1", "-pix_fmt", format, "-f", "rawvideo", raw], default);
        return await File.ReadAllBytesAsync(raw);
    }

    private sealed record PixelCheck(int Transparent, double TransparentError, int Opaque, double OpaqueError, int Edge, double EdgeBetween);

    /// <summary>
    /// Pixels away from any edge (a 5 × 5 neighbourhood of the same alpha) are compared to the video (alpha 0) or to the
    /// overlay colour (alpha 255); chroma subsampling makes the 2 px around an edge legitimately mixed. Soft edge pixels must
    /// land between the video and the overlay colour on every channel (±4 for the YUV round trip).
    /// </summary>
    private static PixelCheck Compare(byte[] rgba, byte[] video, byte[] result, int width, int height)
    {
        Assert.Equal(width * height * 4, rgba.Length);
        Assert.Equal(width * height * 3, video.Length);
        Assert.Equal(video.Length, result.Length);
        int transparent = 0, opaque = 0, edge = 0, between = 0;
        double transparentError = 0, opaqueError = 0;
        bool Uniform(int x, int y, byte value)
        {
            for (var dy = -2; dy <= 2; dy++)
                for (var dx = -2; dx <= 2; dx++)
                {
                    var nx = Math.Clamp(x + dx, 0, width - 1);
                    var ny = Math.Clamp(y + dy, 0, height - 1);
                    if (rgba[(ny * width + nx) * 4 + 3] != value) return false;
                }
            return true;
        }
        for (var y = 0; y < height; y++)
            for (var x = 0; x < width; x++)
            {
                var pixel = y * width + x;
                var a = rgba[pixel * 4 + 3];
                if (a == 0 && Uniform(x, y, 0))
                {
                    transparent++;
                    for (var c = 0; c < 3; c++) transparentError += Math.Abs(result[pixel * 3 + c] - video[pixel * 3 + c]);
                }
                else if (a == 255 && Uniform(x, y, 255))
                {
                    opaque++;
                    for (var c = 0; c < 3; c++) opaqueError += Math.Abs(result[pixel * 3 + c] - rgba[pixel * 4 + c]);
                }
                else if (a is > 32 and < 224)
                {
                    edge++;
                    var inside = true;
                    for (var c = 0; c < 3; c++)
                    {
                        var low = Math.Min(video[pixel * 3 + c], rgba[pixel * 4 + c]) - 4;
                        var high = Math.Max(video[pixel * 3 + c], rgba[pixel * 4 + c]) + 4;
                        inside &= result[pixel * 3 + c] >= low && result[pixel * 3 + c] <= high;
                    }
                    if (inside) between++;
                }
            }
        return new(transparent, transparentError / Math.Max(1, transparent * 3), opaque, opaqueError / Math.Max(1, opaque * 3),
            edge, edge == 0 ? 0 : between / (double)edge);
    }

    private sealed class SqliteFactory(string path) : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext() => new(new DbContextOptionsBuilder<AppDbContext>()
            .UseSqlite(new SqliteConnectionStringBuilder { DataSource = path, Pooling = false }.ToString()).Options);
    }
}

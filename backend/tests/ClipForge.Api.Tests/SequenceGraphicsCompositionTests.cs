using System.Text;
using System.Text.Json;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>
/// The FFmpeg graph of the sequence render with a graphics track (v5), and the regression guarantee that documents without
/// one (v1–v4) compile to exactly the arguments and graph they had before the graphics track existed.
/// </summary>
public sealed class SequenceGraphicsCompositionTests : IDisposable
{
    private static readonly SequenceSource Source = new(Guid.Parse("11111111-1111-4111-8111-111111111111"), "source.mp4", "hash", 0, 4_000_000,
        [new(0, "video", new(1, 15_360), 0, 61_440, null), new(1, "audio", new(1, 48_000), 0, 192_000, 48_000)]);
    private static readonly SequenceBrollAsset Asset = new("asset-1", new(new string('b', 64), "png", 10, 1080, 1920, null),
        new("Título", "Autor", "CC0", "Autorizado", new DateOnly(2026, 12, 1), null, null, null, []));
    private static readonly SequenceGraphicsOverlay Overlay = new(Guid.Parse("33333333-3333-4333-8333-333333333333"), new string('c', 64), 5);
    private readonly string folder = Directory.CreateTempSubdirectory("clipforge-graphics-plan-").FullName;

    [Fact]
    public async Task Documents_without_graphics_compile_to_the_recorded_pre_graphics_graph()
    {
        var v1 = V1();
        var v4 = SequenceBroll.Project(v1, "B-roll", [new(Guid.Parse("44444444-4444-4444-8444-444444444444"), 10, 40, Asset)]);
        var record = Environment.GetEnvironmentVariable("CLIPFORGE_RECORD_SEQUENCE_GOLDEN");
        var snapshots = new[] { ("v1", await SnapshotAsync(v1)), ("v4", await SnapshotAsync(v4)) };
        if (!string.IsNullOrEmpty(record))
        {
            // Recording mode: run against the code before the graphics track to capture the reference (see the report of F5).
            foreach (var (name, text) in snapshots) await File.WriteAllTextAsync(Path.Combine(record, name + ".txt"), text);
            return;
        }
        Assert.Equal(SequenceGraphicsGolden.V1, snapshots[0].Item2);
        Assert.Equal(SequenceGraphicsGolden.V4, snapshots[1].Item2);

        // A v5 document whose graphics are removed is the v4 document again, with the same graph.
        var v5 = SequenceGraphics.Project(v4, "B-roll", [Item(10, 70, 20)]);
        Assert.Equal(SequenceGraphicsGolden.V4, await SnapshotAsync(SequenceGraphics.Project(v5, "B-roll", null)));
    }

    [Fact]
    public async Task Graphics_compose_above_broll_with_alpha_in_the_video_colorspace_and_the_exact_frames()
    {
        var v4 = SequenceBroll.Project(V1(), "B-roll", [new(Guid.Parse("44444444-4444-4444-8444-444444444444"), 10, 40, Asset)]);
        var v5 = SequenceGraphics.Project(v4, "Gráficos", [Item(from: 100, to: 160, start: 20) with { Opacity = .8 }]);
        var (arguments, graph) = await CompileAsync(v5, new("export", 0, 120, [], null, null, null));

        var lines = graph.Split(";\n");
        var broll = Array.FindIndex(lines, line => line.Contains("[broll", StringComparison.Ordinal) && line.Contains("overlay=", StringComparison.Ordinal));
        var source = Array.FindIndex(lines, line => line.Contains("[graphics", StringComparison.Ordinal) && !line.Contains("overlay=", StringComparison.Ordinal));
        var compose = Array.FindIndex(lines, line => line.Contains("[graphics", StringComparison.Ordinal) && line.Contains("overlay=", StringComparison.Ordinal));
        Assert.True(broll >= 0 && source > broll && compose > source, graph);
        // Overlay frames 0..59 are animation frames 100..159, shown at sequence frames 20..79.
        Assert.Contains("trim=start_frame=0:end_frame=60", lines[source], StringComparison.Ordinal);
        // No forced matrix: the overlay takes the video's colorspace in FFmpeg's negotiation, so the video is never converted.
        Assert.Contains("format=rgba,colorchannelmixer=aa=0.8,scale,format=yuva420p,settb", lines[source], StringComparison.Ordinal);
        Assert.DoesNotContain("color_matrix", graph, StringComparison.Ordinal);
        Assert.DoesNotContain("setparams", graph, StringComparison.Ordinal);
        Assert.Contains("settb=1/30,setpts=N+20", lines[source], StringComparison.Ordinal);
        Assert.Contains("overlay=x=0:y=0:format=auto:alpha=straight:eof_action=pass:repeatlast=0:enable='between(t,(20-0.5)/30,(80-0.5)/30)'",
            lines[compose], StringComparison.Ordinal);
        // Captions and titles are burned after every overlay, so they stay above the graphics.
        var output = Array.FindIndex(lines, line => line.EndsWith("[video]", StringComparison.Ordinal));
        Assert.True(output > compose, graph);
        Assert.Contains("subtitles=sequence.ass", lines[output], StringComparison.Ordinal);
        var input = arguments.ToList().IndexOf(OverlayPath);
        Assert.Equal(["-f", "mov", "-enable_drefs", "0", "-i"], arguments.Skip(input - 5).Take(5));

        // A window that starts inside the item trims the overlay from the matching frame; one outside never opens it.
        var (_, window) = await CompileAsync(v5, new("segment", 50, 70, [], null, null, null));
        Assert.Contains("trim=start_frame=30:end_frame=50", window, StringComparison.Ordinal);
        Assert.Contains("setpts=N+0", window, StringComparison.Ordinal);
        var (outside, _) = await CompileAsync(v5, new("segment", 90, 100, [], null, null, null));
        Assert.DoesNotContain(OverlayPath, outside);
        // Audio-only renders never touch the overlay.
        var (audioOnly, audioGraph) = await CompileAsync(v5, new("audio", 0, 120, [], null, null, null), video: false);
        Assert.DoesNotContain(OverlayPath, audioOnly);
        Assert.DoesNotContain("graphics", audioGraph, StringComparison.Ordinal);
    }

    [Fact]
    public void The_operations_contract_parses_graphics_operations_strictly()
    {
        var revision = Guid.NewGuid();
        using var json = JsonDocument.Parse($$"""
            {"contract":"clipforge.sequence-operations","version":1,"name":"Gráfico","requestId":"{{Guid.NewGuid()}}",
             "expectedCurrentRevisionId":"{{Guid.NewGuid()}}","operations":[
              {"op":"put-graphics","id":"{{Guid.NewGuid()}}","animationProjectId":"{{Guid.NewGuid()}}","animationRevisionId":"{{revision}}",
               "fromFrame":0,"toFrame":30,"startFrame":15,"opacity":0.5},
              {"op":"delete-graphics","id":"{{Guid.NewGuid()}}"}]}
            """);
        var request = SequenceAssemblyContract.Parse(json.RootElement);
        var put = Assert.IsType<PutGraphics>(request.Operations[0]);
        Assert.Equal((revision, 0, 30, 15L, (double?)0.5), (put.AnimationRevisionId, put.FromFrame, put.ToFrame, put.StartFrame, put.Opacity));
        Assert.IsType<DeleteGraphics>(request.Operations[1]);

        using var unknown = JsonDocument.Parse($$"""
            {"contract":"clipforge.sequence-operations","version":1,"name":"Gráfico","requestId":"{{Guid.NewGuid()}}",
             "expectedCurrentRevisionId":"{{Guid.NewGuid()}}","operations":[
              {"op":"put-graphics","id":"{{Guid.NewGuid()}}","animationProjectId":"{{Guid.NewGuid()}}","animationRevisionId":"{{revision}}",
               "fromFrame":0,"toFrame":30,"startFrame":15,"audio":true}]}
            """);
        Assert.Equal(0, Assert.Throws<AssemblyOperationException>(() => SequenceAssemblyContract.Parse(unknown.RootElement)).Index);
    }

    private string OverlayPath => Path.Combine(folder, "overlay.mov");

    private static SequenceDocument V1() => SequenceProjection.Build(Guid.Parse("22222222-2222-4222-8222-222222222222"), "Original", Source,
        [new(Guid.Parse("55555555-5555-4555-8555-555555555555"), null, null, "source.mp4", 0, 4, null,
            [new("cue-1", 0.5m, 1.5m, "Legenda")])]);

    private static SequenceGraphicsItem Item(int from, int to, long start) =>
        new(Guid.Parse("66666666-6666-4666-8666-666666666666"), Guid.Parse("77777777-7777-4777-8777-777777777777"),
            Guid.Parse("88888888-8888-4888-8888-888888888888"), new string('d', 64), from, to, start, start + to - from, Overlay);

    /// <summary>Arguments with the B-roll temp path normalized, then the graph: the bytes a v1–v4 render depends on.</summary>
    private async Task<string> SnapshotAsync(SequenceDocument document)
    {
        var (arguments, graph) = await CompileAsync(document, new("export", 0, document.DurationFrames, [], null, null, null));
        return string.Join("\n", arguments.Select(argument => argument.Replace(folder, "<work>", StringComparison.Ordinal))) + "\n---\n" + graph;
    }

    private async Task<(IReadOnlyList<string> Arguments, string Graph)> CompileAsync(SequenceDocument document, SequenceReviewSpec spec,
        bool video = true)
    {
        var brollPath = Path.Combine(folder, "broll.png");
        if (!File.Exists(brollPath)) await File.WriteAllBytesAsync(brollPath, Encoding.UTF8.GetBytes("png"));
        await using var broll = new SequenceBrollInputs();
        if (document.Broll is not null) broll.Add(Asset.Media, File.OpenRead(brollPath));
        var plan = document.Graphics is null
            ? new SequenceRenderPlan(document, new Dictionary<Guid, EditDocument>(), null, broll)
            : await GraphicsPlanAsync(document, broll);
        try
        {
            var (arguments, graph) = plan.Compile("source.mp4", spec, "out.mp4", video, audio: true, measure: false, image: false, wave: false);
            return (arguments, graph);
        }
        finally
        {
            if (plan.GraphicsInputs is { } inputs) await inputs.DisposeAsync();
        }
    }

    private async Task<SequenceRenderPlan> GraphicsPlanAsync(SequenceDocument document, SequenceBrollInputs broll)
    {
        if (!File.Exists(OverlayPath)) await File.WriteAllBytesAsync(OverlayPath, Encoding.UTF8.GetBytes("mov"));
        var graphics = new SequenceGraphicsInputs();
        graphics.Add(Overlay, File.OpenRead(OverlayPath));
        return new SequenceRenderPlan(document, new Dictionary<Guid, EditDocument>(), null, broll, graphics);
    }

    public void Dispose()
    {
        try { Directory.Delete(folder, true); }
        catch (IOException) { }
    }
}

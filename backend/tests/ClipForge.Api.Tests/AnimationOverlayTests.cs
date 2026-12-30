using System.Text;
using System.Text.Json.Nodes;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Animation;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services;
using ClipForge.Core.Animation;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

/// <summary>
/// Overlay jobs of the animation engine (render-input v3, profile <c>overlay</c>) and their bridge to the sequence graphics
/// track, with the simulated renderer and ffprobe of <see cref="AnimationSandbox"/>.
/// </summary>
public sealed class AnimationOverlayTests
{
    [Fact]
    public async Task An_overlay_job_writes_a_v3_input_with_the_range_plan_and_no_audio_or_encoder()
    {
        using var sandbox = Sandbox();
        var (project, revision) = await SavedLayersAsync(sandbox, 600);

        var job = await sandbox.Renderer.CreateOverlayAsync(project.Id, revision.Id, 100, 500, default);

        Assert.Equal((JobKinds.AnimationRender, JobStatus.Queued), (job.Kind, job.Status));
        var input = JsonNode.Parse(await File.ReadAllTextAsync(sandbox.Renderer.InputFile(job.Id)))!.AsObject();
        Assert.Equal((3, "overlay"), (input["version"]!.GetValue<int>(), input["profile"]!.GetValue<string>()));
        Assert.Equal((100, 500), (input["overlay"]!["startFrame"]!.GetValue<int>(), input["overlay"]!["endFrame"]!.GetValue<int>()));
        Assert.Equal(("png", 1080), (input["capture"]!["format"]!.GetValue<string>(), input["capture"]!["outputWidth"]!.GetValue<int>()));
        Assert.Null(input["encoder"]);
        Assert.Null(input["audio"]);
        Assert.False(input.ContainsKey("frames"));
        Assert.Equal([(100, 400, 0), (400, 500, 1)], input["plan"]!["chunks"]!.AsArray()
            .Select(chunk => (chunk!["startFrame"]!.GetValue<int>(), chunk["endFrame"]!.GetValue<int>(), chunk["worker"]!.GetValue<int>())));
        Assert.EndsWith("partial.mov", input["output"]!["partialPath"]!.GetValue<string>());
        Assert.Equal(sandbox.Renderer.OverlayOutput(job.Id), input["output"]!["finalPath"]!.GetValue<string>());

        // Idempotent per (revision, range); another range is another job.
        Assert.Equal(job.Id, (await sandbox.Renderer.CreateOverlayAsync(project.Id, revision.Id, 100, 500, default)).Id);
        Assert.NotEqual(job.Id, (await sandbox.Renderer.CreateOverlayAsync(project.Id, revision.Id, 100, 499, default)).Id);
    }

    [Fact]
    public async Task Draft_and_delivery_inputs_keep_writing_v2()
    {
        using var sandbox = Sandbox();
        var (project, revision) = await SavedLayersAsync(sandbox, 60);
        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, AnimationRenderProfiles.Draft, default);
        var input = JsonNode.Parse(await File.ReadAllTextAsync(sandbox.Renderer.InputFile(job.Id)))!.AsObject();
        Assert.Equal(2, input["version"]!.GetValue<int>());
        Assert.False(input.ContainsKey("overlay"));
        var request = await File.ReadAllTextAsync(Path.Combine(sandbox.Paths.Root, "animation", "renders", job.Id.ToString("N"), "request.json"));
        Assert.DoesNotContain("overlay", request, StringComparison.Ordinal);
    }

    [Fact]
    public async Task Ranges_audio_and_entries_without_alpha_are_refused_before_any_job_exists()
    {
        using var sandbox = Sandbox();
        var (layers, layersRevision) = await SavedLayersAsync(sandbox, 60);
        var range = await Assert.ThrowsAsync<AnimationOverlayRefusedException>(() =>
            sandbox.Renderer.CreateOverlayAsync(layers.Id, layersRevision.Id, 0, 61, default));
        Assert.Equal(AnimationOverlay.RangeInvalid, Assert.Single(range.Issues).Code);

        var (titled, titledRevision) = await sandbox.SavedAsync(60); // basic.title-card: alpha false in the manifest
        var alpha = await Assert.ThrowsAsync<AnimationOverlayRefusedException>(() =>
            sandbox.Renderer.CreateOverlayAsync(titled.Id, titledRevision.Id, 0, 30, default));
        Assert.Equal((AnimationOverlay.AlphaUnsupported, "/scenes/0/template"), (alpha.Issues[0].Code, alpha.Issues[0].Path));
        await using var db = sandbox.Factory.CreateDbContext();
        Assert.Empty(db.Jobs);
    }

    [Fact]
    public async Task The_api_probes_png_rgba_promotes_overlay_mov_and_the_sequence_pins_its_hash()
    {
        using var sandbox = Sandbox();
        var (project, revision) = await SavedLayersAsync(sandbox, 90);
        var graphics = new SequenceGraphicsAssets(sandbox.Store, sandbox.Renderer);
        var put = new PutGraphics(Guid.NewGuid(), project.Id, revision.Id, 10, 40, 0);
        // Without the overlay the source still comes, with the size of the animation, and the sequence refuses the operation.
        var without = await graphics.ResolveAsync(put, default);
        var missing = Assert.Throws<AssemblyOperationException>(() => SequenceAssembler.Apply(
            new SequenceAssembly(120, SequenceAssembler.DefaultTracks, []), [put], true, new Dictionary<int, AssemblySegment>(),
            new Dictionary<int, AssemblyTranscript>(), graphicsSources: new Dictionary<int, SequenceGraphicsSource> { [0] = without! }));
        Assert.EndsWith($"({SequenceGraphics.OverlayMissing})", missing.Message);

        var job = await sandbox.Renderer.CreateOverlayAsync(project.Id, revision.Id, 10, 40, default);
        sandbox.Processes.Probe = _ => OverlayProbe(30, "rgb24");
        var flat = await Assert.ThrowsAsync<AnimationRenderFailedException>(() => sandbox.Renderer.ProcessAsync(job.Id, default));
        Assert.Equal("render.probe_mismatch", flat.Failure.Code);
        Assert.Contains("rgba", flat.Failure.Message);
        Assert.False(File.Exists(sandbox.Renderer.OverlayOutput(job.Id)));

        await sandbox.SetStatusAsync(job.Id, JobStatus.Failed);
        job = await sandbox.Renderer.CreateOverlayAsync(project.Id, revision.Id, 10, 40, default);
        sandbox.Processes.Probe = _ => OverlayProbe(30, "rgba");
        await sandbox.Renderer.ProcessAsync(job.Id, default);
        await sandbox.SetStatusAsync(job.Id, JobStatus.Completed);

        Assert.True(File.Exists(sandbox.Renderer.OverlayOutput(job.Id)));
        Assert.Equal(sandbox.Renderer.OverlayOutput(job.Id), await sandbox.Renderer.GetOutputAsync(job.Id, default));
        var status = (await sandbox.Renderer.GetStatusAsync(job.Id, default))!;
        Assert.Equal(("overlay", 30, new AnimationRenderOverlay(10, 40)), (status.Profile, status.Output!.DurationFrames, status.Overlay));
        var source = await graphics.ResolveAsync(put, default);
        Assert.Equal((job.Id, AnimationSandbox.Sha("mp4"u8.ToArray()), 10, 40),
            (source.Overlay.RenderJobId, source.Overlay.Sha256, source.OverlayStartFrame, source.OverlayEndFrame));
        Assert.Equal(revision.DocumentSha256, source.DocumentSha256);

        // The render opens the pinned file and refuses changed bytes.
        var item = new SequenceGraphicsItem(put.Id, project.Id, revision.Id, source.DocumentSha256, 10, 40, 0, 30, source.Overlay);
        await using (var inputs = await graphics.VerifyAsync([item], default))
            Assert.Equal(sandbox.Renderer.OverlayOutput(job.Id), inputs.PathFor(source.Overlay));
        await File.WriteAllTextAsync(sandbox.Renderer.OverlayOutput(job.Id), "other");
        var changed = await Assert.ThrowsAsync<SequenceMediaException>(() => graphics.VerifyAsync([item], default));
        Assert.Contains(SequenceGraphics.OverlayMissing, changed.Message);

        var unknown = await Assert.ThrowsAsync<ArgumentException>(() => graphics.ResolveAsync(put with { AnimationRevisionId = Guid.NewGuid() }, default));
        Assert.EndsWith($"({SequenceGraphics.RevisionNotFound})", unknown.Message);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task A_render_asked_again_while_its_job_is_being_cancelled_is_another_job(bool overlay)
    {
        using var sandbox = Sandbox();
        var (project, revision) = await SavedLayersAsync(sandbox, 60);
        Task<Job> Ask() => overlay ? sandbox.Renderer.CreateOverlayAsync(project.Id, revision.Id, 10, 40, default)
            : sandbox.Renderer.CreateAsync(project.Id, revision.Id, AnimationRenderProfiles.Draft, default);
        var (started, stopped) = (new TaskCompletionSource(), new TaskCompletionSource());
        sandbox.Processes.Renderer = async (_, _, _, ct) =>
        {
            started.TrySetResult();
            try { await Task.Delay(Timeout.Infinite, ct); }
            // The program takes a while to end, and the row is still running meanwhile.
            finally { await stopped.Task; }
            return 0;
        };
        var queue = AnimationRenderingTests.Queue(sandbox);
        await queue.StartAsync(default);
        try
        {
            var job = await Ask();
            Assert.True(queue.Enqueue(job.Id));
            await started.Task.WaitAsync(TimeSpan.FromSeconds(10));
            Assert.Equal(job.Id, (await Ask()).Id);
            Assert.Equal(JobStatus.Running, (await queue.CancelAsync(job.Id, default))!.Status);
            var again = await Ask();
            stopped.SetResult();
            Assert.Equal(JobStatus.Cancelled, await AnimationRenderingTests.WaitForStatusAsync(sandbox, job.Id));
            Assert.NotEqual(job.Id, again.Id);
            Assert.Equal(JobStatus.Queued, again.Status);
        }
        finally { stopped.TrySetResult(); await queue.StopAsync(default); }
    }

    /// <summary>The sandbox manifest with <c>basic.solid</c> accepting alpha, so a layers document may become an overlay.</summary>
    private static AnimationSandbox Sandbox()
    {
        var sandbox = new AnimationSandbox();
        var path = Path.Combine(sandbox.RepositoryRoot, "animation", "dist", "animation.manifest.json");
        var manifest = File.ReadAllText(path);
        var solid = manifest.IndexOf("\"basic.solid\"", StringComparison.Ordinal);
        var alpha = manifest.IndexOf("\"alpha\": false", solid, StringComparison.Ordinal);
        File.WriteAllText(path, manifest[..alpha] + "\"alpha\": true" + manifest[(alpha + "\"alpha\": false".Length)..]);
        return sandbox;
    }

    private static async Task<(AnimationProject Project, AnimationRevision Revision)> SavedLayersAsync(AnimationSandbox sandbox, int frames)
    {
        var project = await sandbox.Store.CreateAsync("Overlay", default);
        var document = $$"""
            {
              "contract": "clipforge.animation-document", "version": 1, "width": 1080, "height": 1920, "fps": 30, "brand": "pixel",
              "scenes": [{ "id": "a0000000-0000-4000-8000-000000000001", "name": "Gráfico", "kind": "layers",
                "timing": { "durationFrames": {{frames}} },
                "layers": [{ "id": "b0000000-0000-4000-8000-000000000001", "element": { "id": "basic.solid", "version": 1 },
                  "startFrame": 0, "endFrame": {{frames}}, "z": 0, "props": { "color": "accent" } }] }]
            }
            """;
        var saved = await sandbox.Store.SaveRevisionAsync(project.Id, Encoding.UTF8.GetBytes(document), false, null, default);
        return (saved.Project, saved.Revision);
    }

    private static string OverlayProbe(int frames, string pixelFormat) => $$"""
        {"streams":[{"codec_name":"png","codec_type":"video","width":1080,"height":1920,"pix_fmt":"{{pixelFormat}}",
          "r_frame_rate":"30/1","avg_frame_rate":"30/1","nb_read_packets":"{{frames}}"}],
         "format":{"duration":"{{(frames / 30d).ToString("0.000000", System.Globalization.CultureInfo.InvariantCulture)}}"} }
        """;
}

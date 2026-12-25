using System.Text;
using ClipForge.Api.Services.Animation;
using ClipForge.Core;
using ClipForge.Core.Animation;

namespace ClipForge.Api.Tests;

/// <summary>What the API does with a 1920 × 1080 document (docs/index.html#formato-video): captures, checks and refusals.</summary>
public sealed class AnimationHorizontalTests(AnimationHorizontalTests.Saved saved) : IClassFixture<AnimationHorizontalTests.Saved>
{
    /// <summary>A database and a saved horizontal revision, made once for the file: creating them is not what the tests check.</summary>
    public sealed class Saved : IDisposable
    {
        internal AnimationSandbox Sandbox { get; } = Sandbox();
        internal AnimationProject Project { get; }
        internal AnimationRevision Revision { get; }
        public Saved() => (Project, Revision) = SavedAsync(Sandbox).GetAwaiter().GetResult();
        public void Dispose() => Sandbox.Dispose();
    }

    [Fact]
    public async Task Frames_are_asked_and_checked_in_the_size_of_the_document()
    {
        var (sandbox, project, revision) = (saved.Sandbox, saved.Project, saved.Revision);
        await sandbox.Renderer.RenderFramesAsync(project.Id, revision.Id, [0], default);
        var capture = sandbox.Processes.LastInput!["capture"]!;
        Assert.Equal((1920, 1080), (capture["outputWidth"]!.GetValue<int>(), capture["outputHeight"]!.GetValue<int>()));

        sandbox.Processes.Renderer = async (input, stdout, stderr, ct) =>
        {
            await FakeAnimationProcesses.CompleteAsync(input, stdout, stderr, ct);
            foreach (var png in Directory.EnumerateFiles(input["output"]!["framesDir"]!.GetValue<string>()))
                await File.WriteAllBytesAsync(png, AnimationSandbox.Png(1080, 1920), ct);
            return 0;
        };
        var wrong = await Assert.ThrowsAsync<AnimationRenderFailedException>(() =>
            sandbox.Renderer.RenderFramesAsync(project.Id, revision.Id, [1], default));
        Assert.Contains("1920 × 1080", wrong.Failure.Message);
    }

    [Fact]
    public void The_overlay_probe_and_the_player_frames_follow_the_size()
    {
        var probe = AnimationProbe.Parse("""
            {"streams":[{"codec_name":"png","codec_type":"video","width":1920,"height":1080,"pix_fmt":"rgba",
              "r_frame_rate":"30/1","avg_frame_rate":"30/1","nb_read_packets":"30"}],"format":{"duration":"1.000000"} }
            """);
        Assert.Empty(AnimationProbe.OverlayProblems(probe, 1920, 1080, 30));
        Assert.Equal("tamanho 1920×1080, esperado 1080×1920", Assert.Single(AnimationProbe.OverlayProblems(probe, 1080, 1920, 30)));
        Assert.Contains(@"scale=w=min(1920\,iw):h=min(1080\,ih)",
            string.Join(' ', AnimationVideoFrameCache.Arguments("a.mp4", "out", 0, 1, FrameFormat.Horizontal)));
    }

    internal static AnimationSandbox Sandbox()
    {
        var sandbox = new AnimationSandbox();
        var path = Path.Combine(sandbox.RepositoryRoot, "animation", "dist", "animation.manifest.json");
        File.WriteAllText(path, File.ReadAllText(path).Replace("""{ "width": 1080, "height": 1920 }""",
            """{ "width": 1080, "height": 1920 }, { "width": 1920, "height": 1080 }"""));
        return sandbox;
    }

    internal static async Task<(AnimationProject Project, AnimationRevision Revision)> SavedAsync(AnimationSandbox sandbox, params int[] scenes)
    {
        var project = await sandbox.Store.CreateAsync("Horizontal", default);
        var document = AnimationSandbox.DocumentText(scenes is [] ? [30] : scenes).Replace("\"version\": 1, \"width\": 1080, \"height\": 1920",
            "\"version\": 2, \"width\": 1920, \"height\": 1080");
        var saved = await sandbox.Store.SaveRevisionAsync(project.Id, Encoding.UTF8.GetBytes(document), false, null, default);
        return (saved.Project, saved.Revision);
    }
}

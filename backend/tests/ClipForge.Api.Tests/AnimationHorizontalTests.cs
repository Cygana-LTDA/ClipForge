using System.Text;
using ClipForge.Api.Services.Animation;
using ClipForge.Core;
using ClipForge.Core.Animation;

namespace ClipForge.Api.Tests;

/// <summary>What the API does with a 1920 × 1080 document (docs/index.html#formato-video): captures, checks and refusals.</summary>
public sealed class AnimationHorizontalTests
{
    [Fact]
    public async Task Frames_are_asked_and_checked_in_the_size_of_the_document()
    {
        using var sandbox = Sandbox();
        var (project, revision) = await SavedAsync(sandbox);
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
    public async Task An_overlay_is_refused_while_the_sequence_does_not_compare_sizes()
    {
        using var sandbox = Sandbox();
        var (project, revision) = await SavedAsync(sandbox);
        var refused = await Assert.ThrowsAsync<AnimationOverlayRefusedException>(() =>
            sandbox.Renderer.CreateOverlayAsync(project.Id, revision.Id, 0, 30, default));
        Assert.Contains(refused.Issues, issue => issue.Code == AnimationOverlay.SizeUnsupported && issue.Message.Contains("1920 × 1080"));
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

    private static AnimationSandbox Sandbox()
    {
        var sandbox = new AnimationSandbox();
        var path = Path.Combine(sandbox.RepositoryRoot, "animation", "dist", "animation.manifest.json");
        File.WriteAllText(path, File.ReadAllText(path).Replace("""{ "width": 1080, "height": 1920 }""",
            """{ "width": 1080, "height": 1920 }, { "width": 1920, "height": 1080 }"""));
        return sandbox;
    }

    private static async Task<(AnimationProject Project, AnimationRevision Revision)> SavedAsync(AnimationSandbox sandbox)
    {
        var project = await sandbox.Store.CreateAsync("Horizontal", default);
        var document = AnimationSandbox.DocumentText(30).Replace("\"version\": 1, \"width\": 1080, \"height\": 1920",
            "\"version\": 2, \"width\": 1920, \"height\": 1080");
        var saved = await sandbox.Store.SaveRevisionAsync(project.Id, Encoding.UTF8.GetBytes(document), false, null, default);
        return (saved.Project, saved.Revision);
    }
}

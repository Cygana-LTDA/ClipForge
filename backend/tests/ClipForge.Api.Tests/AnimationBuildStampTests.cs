using ClipForge.Api.Services.Animation;

namespace ClipForge.Api.Tests;

/// <summary>
/// <c>animation/dist</c> behind <c>animation/src</c>: a warning that says what to run, never an error. The case and its hash
/// are the ones of animation/tests/source-stamp.test.ts, which writes the record this reads.
/// </summary>
public sealed class AnimationBuildStampTests
{
    private const string Expected = "aca0cdb0b4f901bae48e3a64e2d9eff20ed45bd81471f0eb525099baedac349b";

    [Fact]
    public async Task A_build_behind_the_code_is_said_and_does_not_block()
    {
        using var sandbox = new AnimationSandbox();
        Assert.Empty(sandbox.Tools.StaleBuild()); // no sources to compare: an installation without them
        sandbox.Write("animation/src/a/b.ts", "linha 1\r\nlinha 2\r\n");
        sandbox.Write("animation/src/Z.ts", "ação\n");
        Assert.Equal(["manifest", "runtime"], sandbox.Tools.StaleBuild()); // built before the record existed
        sandbox.Write("animation/dist/animation.sources.json", $$"""{ "manifest": "{{Expected}}", "runtime": "{{Expected}}" }""");
        Assert.Empty(sandbox.Tools.StaleBuild());
        Assert.Null(sandbox.Tools.BuildNotice());

        sandbox.Write("animation/dist/animation.sources.json", $$"""{ "manifest": "{{new string('0', 64)}}", "runtime": "{{Expected}}" }""");
        Assert.Contains("npm run build", sandbox.Tools.BuildNotice());
        var report = await sandbox.Tools.ReportAsync(default);
        var manifest = Assert.Single(report.Components, component => component.Name == "manifest");
        Assert.Equal((true, "environment.build_stale"), (manifest.Ok, manifest.Code));
        Assert.Null(Assert.Single(report.Components, component => component.Name == "runtime").Code);

        sandbox.Write("animation/src/Z.ts", "ação e mais\n");
        Assert.Equal(["manifest", "runtime"], sandbox.Tools.StaleBuild()); // the cached hash follows the files
        sandbox.Write("animation/dist/animation.sources.json", "{ cortado");
        Assert.Equal(["manifest", "runtime"], sandbox.Tools.StaleBuild());
    }
}

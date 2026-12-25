using System.Text.Json.Nodes;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Animation;
using ClipForge.Core.Animation;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Http.HttpResults;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

/// <summary>The layout lint through the API with a simulated renderer: input, cache, validation of the result and the render gate.</summary>
public sealed class AnimationLintApiTests
{
    private const string SafeAreaError = """
        [{"severity":"error","code":"lint.safe_area.minimum","path":"/scenes/0/props/title","message":"Texto fora da área mínima.","frame":10,
          "expected":"topo 120, base 340, esquerda 48, direita 130 px ou mais","actual":"base 268 px","hint":"Altere /scenes/0/props/title."}]
        """;

    private const string StaticWarning = """
        [{"severity":"warning","code":"lint.static_segment","path":"/scenes/0","message":"Parado por 4 s.","frame":0}]
        """;

    private static FakeAnimationProcesses.RendererBehavior LintWith(string issues) => async (input, stdout, stderr, ct) =>
    {
        if (input["profile"]!.GetValue<string>() != "lint") return await FakeAnimationProcesses.CompleteAsync(input, stdout, stderr, ct);
        await FakeAnimationProcesses.WriteLintAsync(input, stdout, issues, ct);
        stdout("{\"event\":\"result\",\"status\":\"completed\",\"profile\":\"lint\",\"captureMethod\":\"beginFrame\",\"environment\":{\"renderer\":\"0.1.0\"}}");
        return 0;
    };

    [Fact]
    public async Task A_lint_runs_the_lint_profile_once_per_revision_and_environment()
    {
        using var sandbox = new AnimationSandbox();
        var (project, revision) = await sandbox.SavedAsync(45, 30);
        JsonObject? seen = null;
        sandbox.Processes.Renderer = async (input, stdout, stderr, ct) =>
        {
            seen = input;
            return await FakeAnimationProcesses.CompleteAsync(input, stdout, stderr, ct);
        };

        var (report, cached) = await sandbox.Renderer.LintAsync(project.Id, revision.Id, default);

        Assert.False(cached);
        Assert.Equal((false, 0, 0, revision.DocumentSha256), (report.Blocking, report.Errors, report.Warnings, report.DocumentSha256));
        Assert.Equal(("lint", 1, 75), (seen!["profile"]!.GetValue<string>(), seen["plan"]!["workers"]!.GetValue<int>(), report.MotionFrames));
        Assert.Null(seen["jobId"]);
        Assert.Null(seen["encoder"]);
        Assert.Null(seen["audio"]);
        Assert.Equal(("png", 1080), (seen["capture"]!["format"]!.GetValue<string>(), seen["capture"]!["outputWidth"]!.GetValue<int>()));
        var validated = await sandbox.Store.LoadValidatedAsync(project.Id, revision.Id, default);
        var frames = seen["frames"]!.AsArray().Select(node => node!.GetValue<int>()).ToArray();
        Assert.Equal(AnimationLint.SampleFrames(validated.Composition), frames);
        Assert.Equal(frames.Length, report.LayoutFrames);
        Assert.Equal(["lintPath", "frameHashesPath"], seen["output"]!.AsObject().Select(property => property.Key));
        Assert.StartsWith(seen["workDir"]!.GetValue<string>(), seen["output"]!["lintPath"]!.GetValue<string>());

        var again = await sandbox.Renderer.LintAsync(project.Id, revision.Id, default);
        Assert.True(again.Cached);
        Assert.Equal(1, sandbox.Processes.RendererCalls);
        Assert.NotNull(await sandbox.Renderer.CachedLintAsync(project.Id, revision.Id, default));
        sandbox.WriteRuntime("console.log('rebuilt runtime');"); // another bundle may measure other pixels
        Assert.Null(await sandbox.Renderer.CachedLintAsync(project.Id, revision.Id, default));
        Assert.False((await sandbox.Renderer.LintAsync(project.Id, revision.Id, default)).Cached);
        Assert.Equal(2, sandbox.Processes.RendererCalls);
        sandbox.Write("animation/src/lint/math.ts", "export const MIN_TEXT_PX = 30;"); // other lint rules, other results
        Assert.False((await sandbox.Renderer.LintAsync(project.Id, revision.Id, default)).Cached);
        Assert.Equal(3, sandbox.Processes.RendererCalls);
    }

    [Fact]
    public async Task Lint_errors_block_a_new_delivery_job_with_the_issues_but_not_a_draft()
    {
        using var sandbox = new AnimationSandbox();
        var (project, revision) = await sandbox.SavedAsync(30);
        sandbox.Processes.Renderer = LintWith(SafeAreaError);
        await sandbox.Renderer.LintAsync(project.Id, revision.Id, default);

        var blocked = await Assert.ThrowsAsync<AnimationLintBlockedException>(() => sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default));

        var issue = Assert.Single(blocked.Report.Issues);
        Assert.Equal(("error", "lint.safe_area.minimum", "/scenes/0/props/title", 10), (issue.Severity, issue.Code, issue.Path, issue.Frame));
        Assert.Equal("base 268 px", issue.Actual!.GetValue<string>());
        Assert.True(blocked.Report.Blocking);
        await using (var db = sandbox.Factory.CreateDbContext()) Assert.Equal(0, await db.Jobs.CountAsync());

        var draft = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "draft", default);
        Assert.Equal(JobStatus.Queued, draft.Status);
        Assert.Equal(1, sandbox.Processes.RendererCalls); // only the lint above: neither the draft nor the refused delivery linted

        var response = await AnimationEndpoints.Handle(async () =>
        {
            await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default);
            return Results.Ok();
        });
        Assert.Equal(StatusCodes.Status422UnprocessableEntity, ((IStatusCodeHttpResult)response).StatusCode);
        var body = JsonNode.Parse(System.Text.Json.JsonSerializer.Serialize(((IValueHttpResult)response).Value,
            new System.Text.Json.JsonSerializerOptions(System.Text.Json.JsonSerializerDefaults.Web)))!; // as ASP.NET writes it
        Assert.Equal("animation.lint_blocking", body["code"]!.GetValue<string>());
        Assert.Equal("lint.safe_area.minimum", body["issues"]![0]!["code"]!.GetValue<string>());
        Assert.Equal(1, sandbox.Processes.RendererCalls); // the second attempt read the cached lint
    }

    [Fact]
    public async Task Warnings_do_not_block_and_an_existing_delivery_job_is_reused_without_linting_again()
    {
        using var sandbox = new AnimationSandbox();
        var (project, revision) = await sandbox.SavedAsync(30);
        sandbox.Processes.Renderer = LintWith(StaticWarning);

        var (report, _) = await sandbox.Renderer.LintAsync(project.Id, revision.Id, default);
        var job = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default);

        Assert.Null(await sandbox.Renderer.LintTurnAsync(job.Id, default)); // the lint is known: nothing to wait for
        Assert.Equal((false, 0, 1), (report.Blocking, report.Errors, report.Warnings));
        Assert.Equal(JobStatus.Queued, job.Status);
        var reused = await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "delivery", default);
        Assert.Equal(job.Id, reused.Id);
        Assert.Equal(1, sandbox.Processes.RendererCalls);
    }

    [Theory]
    [InlineData("""[{"severity":"error","code":"lint.made_up","path":"/scenes/0","message":"m","frame":0}]""")]
    [InlineData("""[{"severity":"error","code":"lint.flash","path":"/scenes/0","message":"m","frame":9999}]""")]
    [InlineData("""[{"severity":"error","code":"lint.flash","path":"C:/Windows","message":"m","frame":0}]""")]
    public async Task A_lint_file_outside_the_contract_fails_and_is_not_cached(string issues)
    {
        using var sandbox = new AnimationSandbox();
        var (project, revision) = await sandbox.SavedAsync(30);
        sandbox.Processes.Renderer = LintWith(issues);

        var error = await Assert.ThrowsAsync<AnimationRenderFailedException>(() => sandbox.Renderer.LintAsync(project.Id, revision.Id, default));

        Assert.Equal("render.lint_invalid", error.Failure.Code);
        Assert.Null(await sandbox.Renderer.CachedLintAsync(project.Id, revision.Id, default));
    }

    [Fact]
    public async Task A_lint_without_its_file_or_with_a_renderer_error_fails_with_the_code()
    {
        using var sandbox = new AnimationSandbox();
        var (project, revision) = await sandbox.SavedAsync(30);
        sandbox.Processes.Renderer = (input, stdout, stderr, ct) =>
        {
            stdout("{\"event\":\"result\",\"status\":\"completed\",\"profile\":\"lint\"}");
            return Task.FromResult(0);
        };
        Assert.Equal("render.output_missing",
            (await Assert.ThrowsAsync<AnimationRenderFailedException>(() => sandbox.Renderer.LintAsync(project.Id, revision.Id, default))).Failure.Code);

        sandbox.Processes.Renderer = (input, stdout, stderr, ct) =>
        {
            stdout("{\"event\":\"error\",\"code\":\"render.runtime_error\",\"message\":\"O bundle não tem window.__clipforgeLint v1.\"}");
            return Task.FromResult(1);
        };
        Assert.Equal("render.runtime_error",
            (await Assert.ThrowsAsync<AnimationRenderFailedException>(() => sandbox.Renderer.LintAsync(project.Id, revision.Id, default))).Failure.Code);
    }
}

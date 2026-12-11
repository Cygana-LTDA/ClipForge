using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Api.Services.Animation;
using ClipForge.Core.Animation;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.DependencyInjection;

namespace ClipForge.Api.Tests;

public sealed class AnimationStoreTests
{
    [Fact]
    public async Task Revisions_keep_the_received_bytes_and_only_the_pointer_moves()
    {
        using var sandbox = new AnimationSandbox();
        var store = sandbox.Store;
        var project = await store.CreateAsync("  Peça  ", default);
        Assert.Equal("Peça", project.Name);
        // BOM, odd indentation and key order are part of the revision: nothing is reformatted.
        var first = new byte[] { 0xEF, 0xBB, 0xBF }.Concat(Encoding.UTF8.GetBytes(AnimationSandbox.DocumentText(30).Replace("  ", "\t"))).ToArray();
        var saved = await store.SaveRevisionAsync(project.Id, first, true, null, default);
        Assert.True(saved.Created);
        Assert.Equal(1, saved.Revision.Number);
        Assert.Equal(AnimationSandbox.Sha(first), saved.Revision.DocumentSha256);
        Assert.Equal(AnimationSandbox.Sha(first), saved.Composition.DocumentSha256);
        Assert.Equal(saved.Revision.Id, saved.Composition.RevisionId);
        Assert.Equal(sandbox.Tools.GetManifest().Sha256, saved.Revision.ManifestSha256);

        var second = await store.SaveRevisionAsync(project.Id, AnimationSandbox.Document(30, 45), true, saved.Revision.Id, default);
        Assert.Equal((2, 75, 2), (second.Revision.Number, second.Revision.DurationFrames, second.Revision.SceneCount));
        Assert.Equal(first, await store.ReadDocumentAsync(project.Id, saved.Revision.Id, default));

        var detail = await store.GetAsync(project.Id, default);
        Assert.Equal(second.Revision.Id, detail.Project.CurrentRevisionId);
        Assert.Equal([1, 2], detail.Revisions.Select(revision => revision.Number));

        var restored = await store.SetCurrentAsync(project.Id, saved.Revision.Id, true, second.Revision.Id, default);
        Assert.Equal(saved.Revision.Id, restored.CurrentRevisionId);
        Assert.Equal(2, (await store.RevisionsAsync(project.Id, default)).Count);
        Assert.Equal(first, await store.ReadDocumentAsync(project.Id, saved.Revision.Id, default));
    }

    [Fact]
    public async Task Sending_the_current_bytes_again_returns_the_same_revision()
    {
        using var sandbox = new AnimationSandbox();
        var (project, revision) = await sandbox.SavedAsync(30);
        var retry = await sandbox.Store.SaveRevisionAsync(project.Id, AnimationSandbox.Document(30), false, null, default);
        Assert.False(retry.Created);
        Assert.Equal(revision.Id, retry.Revision.Id);
        Assert.Equal(revision.Id, retry.Composition.RevisionId);
        Assert.Single(await sandbox.Store.RevisionsAsync(project.Id, default));
    }

    [Fact]
    public async Task A_stale_pointer_is_a_conflict_and_writes_nothing()
    {
        using var sandbox = new AnimationSandbox();
        var (project, revision) = await sandbox.SavedAsync(30);
        var conflict = await Assert.ThrowsAsync<AnimationConflictException>(() =>
            sandbox.Store.SaveRevisionAsync(project.Id, AnimationSandbox.Document(40), true, null, default));
        Assert.Null(conflict.Expected);
        Assert.Equal(revision.Id, conflict.Actual);
        await Assert.ThrowsAsync<AnimationConflictException>(() =>
            sandbox.Store.SetCurrentAsync(project.Id, revision.Id, true, Guid.NewGuid(), default));
        Assert.Single(await sandbox.Store.RevisionsAsync(project.Id, default));
    }

    [Fact]
    public async Task An_invalid_document_is_refused_with_the_core_issues_and_never_stored()
    {
        using var sandbox = new AnimationSandbox();
        var project = await sandbox.Store.CreateAsync("Inválido", default);
        var text = AnimationSandbox.DocumentText(5).Replace("basic.title-card", "basic.nope");
        var error = await Assert.ThrowsAsync<AnimationValidationFailedException>(() =>
            sandbox.Store.SaveRevisionAsync(project.Id, Encoding.UTF8.GetBytes(text), false, null, default));
        var issue = Assert.Single(error.Issues, issue => issue.Code == AnimationIssueCodes.TemplateNotFound);
        Assert.Equal(("error", "/scenes/0/template/id"), (issue.Severity, issue.Path));
        Assert.Empty(await sandbox.Store.RevisionsAsync(project.Id, default));
        Assert.Null((await sandbox.Store.RequireProjectAsync(project.Id, default)).CurrentRevisionId);
        Assert.False(Directory.Exists(Path.Combine(sandbox.Paths.Root, "animation", "projects", project.Id.ToString("N"), "revisions")));
    }

    [Fact]
    public async Task Validation_failures_map_to_422_with_the_issue_list_unchanged()
    {
        using var sandbox = new AnimationSandbox();
        var (result, _) = await sandbox.Store.ValidateAsync(Encoding.UTF8.GetBytes("{\"contract\":\"clipforge.animation-document\",\"version\":1}"), default);
        Assert.False(result.Valid);
        var response = await ExecuteAsync(AnimationEndpoints.Handle(() =>
            throw new AnimationValidationFailedException("O documento não passou na validação; nada foi gravado.", result.Issues)));
        Assert.Equal(422, response.Status);
        Assert.Equal("animation.document_invalid", response.Body["code"]!.GetValue<string>());
        var issues = response.Body["issues"]!.AsArray();
        Assert.Equal(result.Issues.Count, issues.Count);
        var required = issues.Select(node => node!.AsObject()).First(node => node["code"]!.GetValue<string>() == "schema.required");
        Assert.Equal("error", required["severity"]!.GetValue<string>());
        Assert.StartsWith("/", required["path"]!.GetValue<string>());
        Assert.False(string.IsNullOrWhiteSpace(required["message"]!.GetValue<string>()));

        var environment = await ExecuteAsync(AnimationEndpoints.Handle(() =>
            throw new AnimationEnvironmentException("environment.runtime_missing", "Sem bundle.", "Rode npm run build.")));
        Assert.Equal((503, "environment.runtime_missing", "Rode npm run build."),
            (environment.Status, environment.Body["code"]!.GetValue<string>(), environment.Body["hint"]!.GetValue<string>()));
        var conflict = await ExecuteAsync(AnimationEndpoints.Handle(() => throw new AnimationConflictException("mudou", null, Guid.Empty)));
        Assert.Equal((409, "animation.revision_conflict"), (conflict.Status, conflict.Body["code"]!.GetValue<string>()));
    }

    [Fact]
    public async Task A_revision_that_no_longer_validates_cannot_be_loaded_for_rendering()
    {
        using var sandbox = new AnimationSandbox();
        var (project, revision) = await sandbox.SavedAsync(30);
        var before = sandbox.Tools.GetManifest();
        Assert.Same(before, sandbox.Tools.GetManifest()); // parsed once while the file is unchanged
        sandbox.WriteManifest(maxFrames: 20);
        Assert.NotEqual(before.Sha256, sandbox.Tools.GetManifest().Sha256);
        var error = await Assert.ThrowsAsync<AnimationValidationFailedException>(() =>
            sandbox.Store.LoadValidatedAsync(project.Id, revision.Id, default));
        Assert.Contains(error.Issues, issue => issue.Code == AnimationIssueCodes.DurationRuleViolation);
        Assert.Equal(1, (await sandbox.Store.RequireProjectAsync(project.Id, default)).RevisionCount);
    }

    [Fact]
    public async Task A_document_changed_on_disk_is_detected_by_its_hash()
    {
        using var sandbox = new AnimationSandbox();
        var (project, revision) = await sandbox.SavedAsync(30);
        var file = Path.Combine(sandbox.Paths.Root, "animation", "projects", project.Id.ToString("N"), "revisions",
            revision.Id.ToString("N"), "document.json");
        await File.WriteAllTextAsync(file, AnimationSandbox.DocumentText(31));
        await Assert.ThrowsAsync<InvalidDataException>(() => sandbox.Store.ReadDocumentAsync(project.Id, revision.Id, default));
    }

    [Fact]
    public async Task A_narration_without_a_transcript_of_its_own_audio_explains_what_is_missing()
    {
        using var sandbox = new AnimationSandbox();
        var narration = Guid.NewGuid();
        sandbox.Narrations.Narrations[narration] = new(new(narration, null, 3),
            new(Path.Combine(sandbox.Folder, "n.wav"), new string('a', 64), 3));
        var text = AnimationSandbox.DocumentText(30).Replace("\"brand\": \"pixel\",", $$"""
            "brand": "pixel", "audio": { "narration": { "narrationRevisionId": "{{narration}}",
              "transcriptRevisionId": "d1000000-0000-4000-8000-000000000001", "transcriptContentHash": "{{new string('b', 64)}}" } },
            """);
        var (result, built) = await sandbox.Store.ValidateAsync(Encoding.UTF8.GetBytes(text), default);
        var issue = Assert.Single(result.Issues);
        Assert.Equal((AnimationIssueCodes.NarrationTranscriptMissing, "/audio/narration/transcriptRevisionId"), (issue.Code, issue.Path));
        Assert.Null(issue.Expected);
        Assert.Contains("transcrição do próprio áudio", issue.Message);
        Assert.NotNull(built.NarrationAudio);
    }

    [Fact]
    public void Missing_or_stale_tools_are_reported_with_the_command_that_fixes_them()
    {
        using var sandbox = new AnimationSandbox();
        Assert.Equal(64, sandbox.Tools.RequireRuntime().BundleSha256.Length);
        File.AppendAllText(Path.Combine(sandbox.RepositoryRoot, "animation", "dist", "runtime", "runtime.js"), "// edited");
        var stale = Assert.Throws<AnimationEnvironmentException>(() => sandbox.Tools.RequireRuntime());
        Assert.Equal("environment.runtime_stale", stale.Code);
        Assert.Contains("npm run build", stale.Hint);

        Directory.Delete(Path.Combine(sandbox.RepositoryRoot, "animation", "dist", "runtime"), true);
        Assert.Equal("environment.runtime_missing", Assert.Throws<AnimationEnvironmentException>(() => sandbox.Tools.RequireRuntime()).Code);

        var browser = Directory.EnumerateFiles(Path.Combine(sandbox.Folder, "browser"), "*.exe", SearchOption.AllDirectories).Single();
        File.WriteAllText(browser, "other build");
        var mismatch = Assert.Throws<AnimationEnvironmentException>(() => sandbox.Tools.RequireBrowser(new("software", null, null)));
        Assert.Equal("environment.browser_mismatch", mismatch.Code);

        Directory.Delete(Path.Combine(sandbox.RepositoryRoot, "animation", "render", "node_modules"), true);
        Assert.Equal("environment.renderer_not_installed", Assert.Throws<AnimationEnvironmentException>(() => sandbox.Tools.RequireRenderer()).Code);
        Assert.Throws<InvalidDataException>(() => sandbox.Tools.RepositoryFile("../outside.ttf"));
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

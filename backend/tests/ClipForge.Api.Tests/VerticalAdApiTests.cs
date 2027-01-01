using System.Diagnostics;
using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.VerticalAds;
using ClipForge.Core.VerticalAds;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace ClipForge.Api.Tests;

public sealed class VerticalAdApiTests
{
    private const string Slug = "demo";

    [Fact]
    public async Task Lists_workspaces_and_reads_detail_and_legacy_speaker_map()
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync();

        using var list = await sandbox.GetJsonAsync("/api/vertical-ads");
        var slugs = list.RootElement.EnumerateArray().Select(item => item.GetProperty("slug").GetString()!).ToArray();
        Assert.Equal(["broken", "demo"], slugs);
        var demo = list.RootElement.EnumerateArray().Single(item => item.GetProperty("slug").GetString() == Slug);
        Assert.Equal("001 - Demo", demo.GetProperty("title").GetString());
        Assert.Equal(1, demo.GetProperty("version").GetInt32());
        Assert.Equal("Clips/Lote/001 - Demo.mp4", demo.GetProperty("outputPath").GetString());
        Assert.True(demo.GetProperty("outputExists").GetBoolean());
        Assert.True(demo.GetProperty("hasSpeakerMap").GetBoolean());
        Assert.False(demo.GetProperty("hasStems").GetBoolean());
        Assert.False(demo.GetProperty("hasPreview").GetBoolean());
        Assert.True(demo.GetProperty("listening").GetProperty("available").GetBoolean());
        Assert.Equal(3, demo.GetProperty("listening").GetProperty("total").GetInt32());
        Assert.Equal(2, demo.GetProperty("listening").GetProperty("pending").GetInt32());
        Assert.Equal(JsonValueKind.Null, demo.GetProperty("error").ValueKind);
        var broken = list.RootElement.EnumerateArray().Single(item => item.GetProperty("slug").GetString() == "broken");
        Assert.Contains("edit.json", broken.GetProperty("error").GetString());

        using var detail = await sandbox.GetJsonAsync($"/api/vertical-ads/{Slug}");
        var root = detail.RootElement;
        Assert.Equal("artifacts/vertical-ad/demo/build", root.GetProperty("workPath").GetString());
        var source = Assert.Single(root.GetProperty("sources").EnumerateArray());
        Assert.Equal("main", source.GetProperty("id").GetString());
        Assert.False(source.GetProperty("exists").GetBoolean());
        var takes = root.GetProperty("takes").EnumerateArray().ToArray();
        Assert.Equal(["R1", "D"], takes.Select(take => take.GetProperty("id").GetString()));
        Assert.All(takes, take => Assert.Equal("main", take.GetProperty("source").GetString()));
        Assert.Equal(2.0, takes[0].GetProperty("out").GetDouble(), 6);
        Assert.Equal(JsonValueKind.Null, root.GetProperty("music").ValueKind);
        Assert.True(root.GetProperty("output").GetProperty("exists").GetBoolean());
        Assert.Equal(JsonValueKind.Null, root.GetProperty("stems").ValueKind);
        var items = root.GetProperty("listening").GetProperty("items").EnumerateArray().ToArray();
        Assert.Equal(3, items.Length);
        Assert.All(items, item => Assert.Equal(JsonValueKind.Null, item.GetProperty("decision").ValueKind));

        // Default: the newest map (v1 in a per-raw subfolder, batch layout); the legacy one stays selectable by id.
        using var speakers = await sandbox.GetJsonAsync($"/api/vertical-ads/{Slug}/speakers");
        Assert.Equal("clipforge.speaker-map", speakers.RootElement.GetProperty("schema").GetString());
        Assert.Equal("spk2/IMG_0001", speakers.RootElement.GetProperty("mapId").GetString());
        Assert.Equal(1, speakers.RootElement.GetProperty("sourceVersion").GetInt32());
        Assert.Equal(["spk2/IMG_0001", "."], speakers.RootElement.GetProperty("maps").EnumerateArray().Select(map => map.GetProperty("id").GetString()!));
        var stripUrl = speakers.RootElement.GetProperty("phrases")[0].GetProperty("gazeStripUrl").GetString()!;
        Assert.Equal($"/api/vertical-ads/{Slug}/speakers/gaze?map=spk2%2FIMG_0001&path=gaze%2Fp_0000.png", stripUrl);
        var strip = await sandbox.Client.GetAsync(stripUrl);
        Assert.Equal(HttpStatusCode.OK, strip.StatusCode);
        Assert.Equal("image/png", strip.Content.Headers.ContentType?.MediaType);
        Assert.Equal(VerticalAdSandbox.Png, await strip.Content.ReadAsByteArrayAsync());

        using var legacy = await sandbox.GetJsonAsync($"/api/vertical-ads/{Slug}/speakers?map=.");
        Assert.Equal(1, legacy.RootElement.GetProperty("version").GetInt32());
        Assert.Equal(0, legacy.RootElement.GetProperty("sourceVersion").GetInt32());
        Assert.Equal(JsonValueKind.Null, legacy.RootElement.GetProperty("floorDb").ValueKind);
        Assert.Equal(JsonValueKind.Null, legacy.RootElement.GetProperty("split").ValueKind);
        Assert.Equal(2, legacy.RootElement.GetProperty("words").GetArrayLength());
        Assert.Equal(JsonValueKind.Null, legacy.RootElement.GetProperty("words")[0].GetProperty("gaze").ValueKind);
        Assert.Equal(JsonValueKind.Null, legacy.RootElement.GetProperty("phrases")[0].GetProperty("gazeStripUrl").ValueKind);

        var gaze = $"/api/vertical-ads/{Slug}/speakers/gaze?map=spk2%2FIMG_0001&path=";
        await sandbox.AssertErrorAsync(await sandbox.Client.GetAsync(gaze + "..%2Fspeakers.json"), HttpStatusCode.BadRequest, "invalid_gaze_path");
        await sandbox.AssertErrorAsync(await sandbox.Client.GetAsync(gaze + "..%2F..%2F..%2Fedit.png"), HttpStatusCode.BadRequest, "invalid_gaze_path");
        await sandbox.AssertErrorAsync(await sandbox.Client.GetAsync(gaze + "C%3A%2Fx.png"), HttpStatusCode.BadRequest, "invalid_gaze_path");
        await sandbox.AssertErrorAsync(await sandbox.Client.GetAsync(gaze + "gaze%2Fp_0000.txt"), HttpStatusCode.BadRequest, "invalid_gaze_path");
        await sandbox.AssertErrorAsync(await sandbox.Client.GetAsync(gaze + "gaze%2Fp_9999.png"), HttpStatusCode.NotFound, "gaze_strip_not_found");
        await sandbox.AssertErrorAsync(await sandbox.Client.GetAsync($"/api/vertical-ads/{Slug}/speakers?map=..%2F..%2Fdata"), HttpStatusCode.NotFound, "speaker_map_not_found");

        await sandbox.AssertErrorAsync(await sandbox.Client.GetAsync("/api/vertical-ads/broken"), HttpStatusCode.UnprocessableEntity, "invalid_edit");
        await sandbox.AssertErrorAsync(await sandbox.Client.GetAsync("/api/vertical-ads/empty"), HttpStatusCode.NotFound, "workspace_not_found");
        await sandbox.AssertErrorAsync(await sandbox.Client.GetAsync("/api/vertical-ads/_ignored"), HttpStatusCode.NotFound, "workspace_not_found");
        await sandbox.AssertErrorAsync(await sandbox.Client.GetAsync($"/api/vertical-ads/{Slug}/preview"), HttpStatusCode.NotFound, "preview_not_found");

        using var tracks = await sandbox.GetJsonAsync("/api/vertical-ads/tracks");
        var entries = tracks.RootElement.GetProperty("tracks").EnumerateArray().ToArray();
        Assert.True(entries.Single(track => track.GetProperty("id").GetString() == "faixa-boa").GetProperty("applicable").GetBoolean());
        Assert.False(entries.Single(track => track.GetProperty("id").GetString() == "faixa-sem-licenca").GetProperty("applicable").GetBoolean());
    }

    [Fact]
    public async Task Track_catalog_absence_is_a_friendly_404()
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync(withCatalog: false);
        await sandbox.AssertErrorAsync(await sandbox.Client.GetAsync("/api/vertical-ads/tracks"), HttpStatusCode.NotFound, "track_catalog_not_found");
    }

    [Fact]
    public async Task Listening_decisions_are_idempotent_append_only_and_safe_under_concurrency()
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync();
        var route = $"/api/vertical-ads/{Slug}/listening/R1:caption:0/decision";
        var decisionsFile = Path.Combine(sandbox.WorkspaceFolder, "build", "review", "listen-decisions.json");

        await sandbox.AssertErrorAsync(await sandbox.PostAsync(route, new { decision = "confirmed" }), HttpStatusCode.BadRequest, "invalid_idempotency_key");
        Assert.False(File.Exists(decisionsFile));

        using var first = await sandbox.ReadJsonAsync(await sandbox.PostAsync(route, new { decision = "confirmed" }, "listen-1"), HttpStatusCode.OK);
        Assert.Equal("confirmed", first.RootElement.GetProperty("decision").GetString());
        Assert.Equal("Olá mundo tudo bem?", first.RootElement.GetProperty("expected").GetString());
        Assert.False(first.RootElement.GetProperty("replayed").GetBoolean());
        var decidedAt = first.RootElement.GetProperty("decidedAt").GetDateTimeOffset();

        using var replay = await sandbox.ReadJsonAsync(await sandbox.PostAsync(route, new { decision = "confirmed" }, "listen-1"), HttpStatusCode.OK);
        Assert.True(replay.RootElement.GetProperty("replayed").GetBoolean());
        Assert.Equal(decidedAt, replay.RootElement.GetProperty("decidedAt").GetDateTimeOffset());
        Assert.Single(ReadDecisions(decisionsFile).Decisions);

        await sandbox.AssertErrorAsync(await sandbox.PostAsync(route, new { decision = "replace-caption", caption = "Olá mundo" }, "listen-1"),
            HttpStatusCode.Conflict, "idempotency_conflict");
        await sandbox.AssertErrorAsync(await sandbox.PostAsync(route, new { decision = "replace-caption" }, "listen-2"),
            HttpStatusCode.BadRequest, "caption_required");
        await sandbox.AssertErrorAsync(await sandbox.PostAsync(route, new { decision = "confirmed", extra = true }, "listen-3"),
            HttpStatusCode.BadRequest, "invalid_json");
        await sandbox.AssertErrorAsync(await sandbox.PostAsync($"/api/vertical-ads/{Slug}/listening/R9:caption:0/decision", new { decision = "confirmed" }, "listen-4"),
            HttpStatusCode.NotFound, "listening_item_not_found");

        using var replaced = await sandbox.ReadJsonAsync(
            await sandbox.PostAsync(route, new { decision = "replace-caption", caption = "Olá, mundo! Tudo bem?" }, "listen-5"), HttpStatusCode.OK);
        Assert.Equal("Olá, mundo! Tudo bem?", replaced.RootElement.GetProperty("caption").GetString());

        // Ten writers at once on the same workspace: every decision must survive the read-append-replace cycle.
        var responses = await Task.WhenAll(Enumerable.Range(0, 10).Select(index =>
            sandbox.PostAsync($"/api/vertical-ads/{Slug}/listening/_:cover:0/decision", new { decision = "confirmed" }, $"cover-{index}")));
        Assert.All(responses, response => Assert.Equal(HttpStatusCode.OK, response.StatusCode));
        var stored = ReadDecisions(decisionsFile);
        Assert.Equal(12, stored.Decisions.Count);
        Assert.Equal(12, stored.Decisions.Select(decision => decision.RequestId).Distinct().Count());
        Assert.Empty(Directory.EnumerateFiles(Path.GetDirectoryName(decisionsFile)!, "*.tmp"));

        using var detail = await sandbox.GetJsonAsync($"/api/vertical-ads/{Slug}");
        var items = detail.RootElement.GetProperty("listening").GetProperty("items").EnumerateArray().ToArray();
        var caption = items.Single(item => item.GetProperty("id").GetString() == "R1:caption:0");
        Assert.Equal("replace-caption", caption.GetProperty("decision").GetProperty("decision").GetString());
        Assert.False(caption.GetProperty("pending").GetBoolean());
        Assert.Equal(0, detail.RootElement.GetProperty("listening").GetProperty("pending").GetInt32());

        // A history damaged outside the API is reported and left untouched, never rewritten.
        await File.WriteAllTextAsync(decisionsFile, """{"schema":"clipforge.listening-decisions","version":1,"decisions":[{"itemId":"R1:caption:0"}]}""");
        var damaged = await File.ReadAllBytesAsync(decisionsFile);
        await sandbox.AssertErrorAsync(await sandbox.PostAsync(route, new { decision = "confirmed" }, "listen-6"),
            HttpStatusCode.Conflict, "invalid_listening_decisions");
        Assert.Equal(damaged, await File.ReadAllBytesAsync(decisionsFile));
    }

    [Fact]
    public async Task Paths_outside_the_repository_are_refused()
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync();
        foreach (var route in new[]
        {
            "/api/vertical-ads/..%2F..%2Fdata/video",
            "/api/vertical-ads/..%5C..%5Cdata/video",
            "/api/vertical-ads/demo%2F..%2F..%2Fdata",
            "/api/vertical-ads/%2E%2E/video",
        })
        {
            var response = await sandbox.Client.GetAsync(route);
            Assert.True(response.StatusCode is HttpStatusCode.BadRequest or HttpStatusCode.NotFound, $"{route}: {response.StatusCode}");
        }

        // An edit whose output points outside the repository is never served, even though the file exists.
        var outside = Path.Combine(sandbox.OutsideFolder, "fora.mp4");
        await File.WriteAllBytesAsync(outside, new byte[512]);
        string From(string folder) => VerticalAdSandbox.EditJson(output: Path.GetRelativePath(folder, outside).Replace('\\', '/'));
        sandbox.WriteWorkspace("escape", From(Path.Combine(sandbox.WorkspaceRoot, "escape")));
        await sandbox.AssertErrorAsync(await sandbox.Client.GetAsync("/api/vertical-ads/escape/video"), HttpStatusCode.Forbidden, "path_outside_repository");
        // Written from the repository root, where a relative output started until 24/12/2026: the old place does not open it either.
        sandbox.WriteWorkspace("escape", From(sandbox.Root));
        await sandbox.AssertErrorAsync(await sandbox.Client.GetAsync("/api/vertical-ads/escape/video"), HttpStatusCode.NotFound, "video_not_found");

        // A junction (or symlink) inside the workspace root that leads outside is neither listed nor readable.
        var target = Path.Combine(sandbox.OutsideFolder, "linked");
        Directory.CreateDirectory(target);
        await File.WriteAllTextAsync(Path.Combine(target, "edit.json"), VerticalAdSandbox.EditJson());
        var linked = sandbox.TryCreateDirectoryLink(Path.Combine(sandbox.WorkspaceRoot, "linked"), target);
        // Junctions need no privilege on Windows, so the check must really run there; elsewhere symlinks may be blocked.
        if (OperatingSystem.IsWindows()) Assert.True(linked, "Não foi possível criar a junction de teste.");
        if (linked)
        {
            using var list = await sandbox.GetJsonAsync("/api/vertical-ads");
            Assert.DoesNotContain(list.RootElement.EnumerateArray(), item => item.GetProperty("slug").GetString() == "linked");
            await sandbox.AssertErrorAsync(await sandbox.Client.GetAsync("/api/vertical-ads/linked"), HttpStatusCode.Forbidden, "path_outside_repository");
        }
    }

    [Fact]
    public async Task Video_is_served_with_range_support()
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync();
        var bytes = await File.ReadAllBytesAsync(sandbox.DeliveredVideo);

        var full = await sandbox.Client.GetAsync($"/api/vertical-ads/{Slug}/video");
        Assert.Equal(HttpStatusCode.OK, full.StatusCode);
        Assert.Equal("video/mp4", full.Content.Headers.ContentType?.MediaType);
        Assert.Contains("bytes", full.Headers.AcceptRanges);
        Assert.Equal(bytes, await full.Content.ReadAsByteArrayAsync());

        using var request = new HttpRequestMessage(HttpMethod.Get, $"/api/vertical-ads/{Slug}/video");
        request.Headers.Range = new RangeHeaderValue(100, 199);
        var partial = await sandbox.Client.SendAsync(request);
        Assert.Equal(HttpStatusCode.PartialContent, partial.StatusCode);
        Assert.Equal(100, partial.Content.Headers.ContentLength);
        Assert.Equal($"bytes 100-199/{bytes.Length}", partial.Content.Headers.ContentRange?.ToString());
        Assert.Equal(bytes[100..200], await partial.Content.ReadAsByteArrayAsync());

        await sandbox.AssertErrorAsync(await sandbox.Client.GetAsync($"/api/vertical-ads/{Slug}/video?output={Guid.NewGuid()}"),
            HttpStatusCode.NotFound, "music_output_not_found");
    }

    [Fact]
    public async Task Music_dry_run_only_validates()
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync();
        var route = $"/api/vertical-ads/{Slug}/music-jobs?dryRun=true";

        using var ok = await sandbox.ReadJsonAsync(await sandbox.PostAsync(route,
            new { trackId = "faixa-boa", dropOn = "R1:mundo", dropAt = 30.5, outputName = "002 - Com trilha.mp4" }), HttpStatusCode.OK);
        Assert.True(ok.RootElement.GetProperty("dryRun").GetBoolean());
        Assert.Equal("Clips/Lote/002 - Com trilha.mp4", ok.RootElement.GetProperty("outputPath").GetString());
        Assert.Equal("delivered", ok.RootElement.GetProperty("videoSource").GetString());

        await Expect(new { trackId = "faixa-boa", outputName = "001 - Demo.mp4" }, HttpStatusCode.Conflict, "output_exists");
        await Expect(new { trackId = "faixa-boa", outputName = "002 - a/b.mp4" }, HttpStatusCode.BadRequest, "invalid_output_name");
        await Expect(new { trackId = "faixa-boa", outputName = "..\\002 - fora.mp4" }, HttpStatusCode.BadRequest, "invalid_output_name");
        await Expect(new { trackId = "faixa-boa", outputName = "com trilha.mp4" }, HttpStatusCode.BadRequest, "invalid_output_name");
        await Expect(new { trackId = "nao-existe", outputName = "002 - X.mp4" }, HttpStatusCode.NotFound, "track_not_found");
        await Expect(new { trackId = "faixa-sem-licenca", outputName = "002 - X.mp4" }, HttpStatusCode.UnprocessableEntity, "track_unlicensed");
        await Expect(new { trackId = "faixa-boa", dropOn = "R9:mundo", outputName = "002 - X.mp4" }, HttpStatusCode.BadRequest, "invalid_drop_on");
        await Expect(new { trackId = "faixa-boa", dropOn = "R1:inexistente", outputName = "002 - X.mp4" }, HttpStatusCode.BadRequest, "invalid_drop_on");
        await Expect(new { trackId = "faixa-boa", dropAt = 500.0, outputName = "002 - X.mp4" }, HttpStatusCode.BadRequest, "invalid_drop_at");
        await Expect(new { trackId = "faixa-boa", dropAt = -1.0, outputName = "002 - X.mp4" }, HttpStatusCode.BadRequest, "invalid_drop_at");
        // R1 starts at 2.0 s in the output, so a drop at 1.0 s of the track would need the track to start before the video.
        await Expect(new { trackId = "faixa-boa", dropOn = "R1:mundo", dropAt = 1.0, outputName = "002 - X.mp4" }, HttpStatusCode.BadRequest, "drop_before_anchor");
        // Exact resolution from timing.js: "mundo" starts at 2.45 s, later than the take start (2.0 s) a lower bound would use.
        await Expect(new { trackId = "faixa-boa", dropOn = "R1:mundo", dropAt = 2.2, outputName = "002 - X.mp4" }, HttpStatusCode.BadRequest, "drop_before_anchor");
        using (var exact = await sandbox.ReadJsonAsync(await sandbox.PostAsync(route,
            new { trackId = "faixa-boa", dropOn = "R1:mundo", dropAt = 2.5, outputName = "002 - X.mp4" }), HttpStatusCode.OK))
            Assert.Equal(2.5, exact.RootElement.GetProperty("dropAt").GetDouble());

        File.Delete(Path.Combine(sandbox.WorkspaceFolder, "build", "sfx.wav"));
        await Expect(new { trackId = "faixa-boa", outputName = "002 - X.mp4" }, HttpStatusCode.Conflict, "music_inputs_missing");

        Assert.Equal(0, await sandbox.CountJobsAsync());
        Assert.False(File.Exists(Path.Combine(sandbox.Root, "Clips", "Lote", "002 - Com trilha.mp4")));

        async Task Expect(object body, HttpStatusCode status, string code) =>
            await sandbox.AssertErrorAsync(await sandbox.PostAsync(route, body), status, code);
    }

    [Fact]
    public async Task Music_job_reports_progress_registers_output_and_replays_by_key()
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync();
        var release = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        sandbox.Runner.Behavior = async (invocation, output, ct) =>
        {
            output("PROGRESS 10");
            output("PROGRESS 50");
            await release.Task.WaitAsync(ct);
            var target = FakeMusicRunner.OutputOf(invocation);
            await File.WriteAllBytesAsync(target, Encoding.ASCII.GetBytes("remixed-video"), ct);
            output("PROGRESS 100");
            output(JsonSerializer.Serialize(new { output = target, lufs = -14.1, truePeak = -1.6, trackId = "faixa-boa", dropOn = 2.5, dropAt = 30.0 }));
            return new(0, [], "");
        };
        var route = $"/api/vertical-ads/{Slug}/music-jobs";
        var body = new { trackId = "faixa-boa", dropOn = "R1:mundo", outputName = "002 - Com trilha.mp4" };

        await sandbox.AssertErrorAsync(await sandbox.PostAsync(route, body), HttpStatusCode.BadRequest, "invalid_idempotency_key");
        using var created = await sandbox.ReadJsonAsync(await sandbox.PostAsync(route, body, "music-1"), HttpStatusCode.OK);
        var jobId = created.RootElement.GetProperty("jobId").GetGuid();
        using var again = await sandbox.ReadJsonAsync(await sandbox.PostAsync(route, body, "music-1"), HttpStatusCode.OK);
        Assert.Equal(jobId, again.RootElement.GetProperty("jobId").GetGuid());
        await sandbox.AssertErrorAsync(await sandbox.PostAsync(route, body with { outputName = "003 - Outra.mp4" }, "music-1"),
            HttpStatusCode.Conflict, "idempotency_conflict");
        await sandbox.AssertErrorAsync(await sandbox.PostAsync(route, body, "music-2"), HttpStatusCode.Conflict, "output_in_progress");

        await sandbox.WaitForAsync(async () => (await sandbox.GetJobAsync(jobId)) is { Status: JobStatus.Running, Progress: >= 50 });
        release.SetResult();
        var job = await sandbox.WaitForJobAsync(jobId, JobStatus.Completed);
        Assert.Equal(100, job.Progress);

        var final = Path.Combine(sandbox.Root, "Clips", "Lote", "002 - Com trilha.mp4");
        Assert.Equal("remixed-video", await File.ReadAllTextAsync(final));
        Assert.Empty(Directory.EnumerateFiles(Path.GetDirectoryName(final)!, ".*"));
        var invocation = Assert.Single(sandbox.Runner.Invocations);
        Assert.Equal("apply", invocation.Arguments[1]);
        Assert.Equal(Path.Combine(sandbox.WorkspaceFolder, "edit.json"), invocation.Arguments[2]);
        Assert.Contains("--work=" + Path.Combine(sandbox.WorkspaceFolder, "build"), invocation.Arguments);
        Assert.Contains("--track=faixa-boa", invocation.Arguments);
        Assert.Contains("--drop-on=R1:mundo", invocation.Arguments);
        Assert.Contains("--dir=" + Path.Combine(sandbox.Root, "Clips", "_trilhas"), invocation.Arguments);
        Assert.Contains("--json", invocation.Arguments);
        Assert.Equal(sandbox.Root, invocation.WorkingDirectory);

        using var jobs = await sandbox.GetJsonAsync(route);
        var listed = Assert.Single(jobs.RootElement.EnumerateArray());
        Assert.Equal("completed", listed.GetProperty("status").GetString());
        var output = listed.GetProperty("output");
        Assert.True(output.GetProperty("exists").GetBoolean());
        Assert.Equal(-14.1, output.GetProperty("lufs").GetDouble());
        Assert.Equal("Clips/Lote/002 - Com trilha.mp4", output.GetProperty("path").GetString());
        var video = await sandbox.Client.GetAsync(output.GetProperty("videoUrl").GetString());
        Assert.Equal(HttpStatusCode.OK, video.StatusCode);
        Assert.Equal("remixed-video", await video.Content.ReadAsStringAsync());

        // A retry after completion still answers with the same job instead of "output exists".
        using var late = await sandbox.ReadJsonAsync(await sandbox.PostAsync(route, body, "music-1"), HttpStatusCode.OK);
        Assert.Equal(jobId, late.RootElement.GetProperty("jobId").GetGuid());
        Assert.Equal(1, await sandbox.CountJobsAsync());
    }

    [Theory, AsksAgain(JobKinds.VerticalAdMusic)]
    public async Task A_track_that_was_given_up_can_be_asked_again(string kind)
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync();
        await JobTestSupport.AskAgainAsync(kind, sandbox.Factory, async () =>
            (await sandbox.Music.EnqueueAsync(Slug, new("faixa-boa", null, null, "002 - Demo.mp4"), Guid.NewGuid().ToString(), default)).JobId);
    }

    [Fact]
    public async Task Cancelling_a_music_job_stops_the_runner_and_removes_partial_files()
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync();
        var cancelled = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        sandbox.Runner.Behavior = async (invocation, output, ct) =>
        {
            var target = FakeMusicRunner.OutputOf(invocation);
            // music.py writes ".<stem>.partial.mp4" next to OUT; a hard kill leaves it behind.
            var partial = Path.Combine(Path.GetDirectoryName(target)!, "." + Path.GetFileNameWithoutExtension(target) + ".partial.mp4");
            await File.WriteAllBytesAsync(partial, new byte[2048], CancellationToken.None);
            output("PROGRESS 20");
            try { await Task.Delay(Timeout.Infinite, ct); }
            finally { cancelled.TrySetResult(); }
            return new(0, [], "");
        };
        using var created = await sandbox.ReadJsonAsync(await sandbox.PostAsync($"/api/vertical-ads/{Slug}/music-jobs",
            new { trackId = "faixa-boa", outputName = "002 - Cancelado.mp4" }, "cancel-1"), HttpStatusCode.OK);
        var jobId = created.RootElement.GetProperty("jobId").GetGuid();
        var folder = Path.Combine(sandbox.Root, "Clips", "Lote");
        await sandbox.WaitForAsync(() => Task.FromResult(Directory.EnumerateFiles(folder, "*.partial.mp4").Any()));
        await sandbox.WaitForAsync(async () => (await sandbox.GetJobAsync(jobId))?.Status == JobStatus.Running);

        await sandbox.Queue.CancelAsync(jobId, CancellationToken.None);
        await sandbox.WaitForJobAsync(jobId, JobStatus.Cancelled);
        await cancelled.Task.WaitAsync(TimeSpan.FromSeconds(10));
        Assert.Empty(Directory.EnumerateFiles(folder, ".*"));
        Assert.False(File.Exists(Path.Combine(folder, "002 - Cancelado.mp4")));
        using var jobs = await sandbox.GetJsonAsync($"/api/vertical-ads/{Slug}/music-jobs");
        Assert.Equal(JsonValueKind.Null, Assert.Single(jobs.RootElement.EnumerateArray()).GetProperty("output").ValueKind);
    }

    [Theory]
    [InlineData("wrong-path")]
    [InlineData("garbage")]
    [InlineData("exit-code")]
    [InlineData("loudness")]
    public async Task Music_job_fails_on_untrusted_or_invalid_process_output(string mode)
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync();
        sandbox.Runner.Behavior = async (invocation, output, ct) =>
        {
            var target = FakeMusicRunner.OutputOf(invocation);
            await File.WriteAllBytesAsync(target, new byte[256], ct);
            switch (mode)
            {
                case "wrong-path":
                    output(JsonSerializer.Serialize(new { output = Path.Combine(sandbox.Root, "Clips", "Lote", "002 - Outro.mp4"), lufs = -14.0, truePeak = -1.5 }));
                    break;
                case "garbage":
                    output("{\"output\": ");
                    break;
                case "exit-code":
                    return new(2, [], "error: already exists");
                case "loudness":
                    output(JsonSerializer.Serialize(new { output = target, lufs = 12.0, truePeak = -1.5 }));
                    break;
            }
            return new(0, [], "");
        };
        using var created = await sandbox.ReadJsonAsync(await sandbox.PostAsync($"/api/vertical-ads/{Slug}/music-jobs",
            new { trackId = "faixa-boa", outputName = "002 - Falha.mp4" }, "fail-" + mode), HttpStatusCode.OK);
        var job = await sandbox.WaitForJobAsync(created.RootElement.GetProperty("jobId").GetGuid(), JobStatus.Failed);

        Assert.False(string.IsNullOrWhiteSpace(job.ErrorMessage));
        var folder = Path.Combine(sandbox.Root, "Clips", "Lote");
        Assert.Empty(Directory.EnumerateFiles(folder, ".*"));
        Assert.False(File.Exists(Path.Combine(folder, "002 - Falha.mp4")));
        Assert.False(File.Exists(Path.Combine(folder, "002 - Outro.mp4")));
    }

    [Fact]
    public async Task A_relative_output_starts_at_the_edit_folder_and_an_old_delivery_is_still_found()
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync();
        async Task<(string? Path, long? Length)> DeliveredAsync(string output)
        {
            sandbox.WriteWorkspace(Slug, VerticalAdSandbox.EditJson(output));
            using var detail = await sandbox.GetJsonAsync($"/api/vertical-ads/{Slug}");
            var video = await sandbox.Client.GetAsync($"/api/vertical-ads/{Slug}/video");
            return (detail.RootElement.GetProperty("output").GetProperty("path").GetString(),
                video.IsSuccessStatusCode ? (await video.Content.ReadAsByteArrayAsync()).Length : null);
        }

        const string old = "Clips/Lote/001 - Demo.mp4";
        Assert.Equal((old, 4096), await DeliveredAsync("../../../" + old));
        Assert.Equal((old, 4096), await DeliveredAsync(old));                       // delivered before 24/12/2026, from the root
        Assert.Equal(("artifacts/vertical-ad/demo/novo.mp4", null), await DeliveredAsync("novo.mp4"));
        var here = Path.Combine(sandbox.WorkspaceFolder, "Clips", "Lote", "001 - Demo.mp4");
        Directory.CreateDirectory(Path.GetDirectoryName(here)!);
        await File.WriteAllBytesAsync(here, new byte[7]);
        Assert.Equal(("artifacts/vertical-ad/demo/" + old, 7), await DeliveredAsync(old));
    }

    [Fact]
    public async Task Music_job_takes_a_render_slot()
    {
        var gate = new HeavyWorkGate(2);
        using var render = await gate.AcquireAsync(JobKinds.Render, CancellationToken.None);
        using var music = await gate.AcquireAsync(JobKinds.VerticalAdMusic, CancellationToken.None);
        Assert.Equal((2, 0, 0), gate.Snapshot());
        var waiting = gate.AcquireAsync(JobKinds.Render, CancellationToken.None);
        Assert.False(waiting.IsCompleted);
        music.Dispose();
        (await waiting).Dispose();
    }

    private static ListeningDecisions ReadDecisions(string path) =>
        ListeningContracts.ParseDecisions(File.ReadAllText(path)).Require();
}

internal sealed class FakeMusicRunner : IVerticalAdMusicRunner
{
    public Func<VerticalAdMusicInvocation, Action<string>, CancellationToken, Task<VerticalAdMusicRunResult>> Behavior { get; set; } =
        (_, _, _) => Task.FromResult(new VerticalAdMusicRunResult(1, [], "not configured"));

    public List<VerticalAdMusicInvocation> Invocations { get; } = [];

    public async Task<VerticalAdMusicRunResult> RunAsync(VerticalAdMusicInvocation invocation, Action<string> onStandardOutput, CancellationToken ct)
    {
        lock (Invocations) Invocations.Add(invocation);
        var lines = new List<string>();
        var result = await Behavior(invocation, line =>
        {
            lines.Add(line);
            onStandardOutput(line);
        }, ct);
        return result with { StandardOutput = result.StandardOutput.Count > 0 ? result.StandardOutput : lines };
    }

    public static string OutputOf(VerticalAdMusicInvocation invocation) =>
        invocation.Arguments.Single(argument => argument.StartsWith("--output=", StringComparison.Ordinal))["--output=".Length..];
}

/// <summary>A throwaway repository (data/, Clips/, artifacts/vertical-ad/, skills/) served by an in-process API on a random port.</summary>
internal sealed class VerticalAdSandbox : IAsyncDisposable
{
    private readonly DirectoryInfo root = Directory.CreateTempSubdirectory("clipforge-vertical-ad-");
    private readonly DirectoryInfo outside = Directory.CreateTempSubdirectory("clipforge-vertical-ad-outside-");
    private WebApplication? app;
    private ClipForge.Api.Services.Scheduling.MachineScheduler? machine;

    public string Root => root.FullName;
    public string OutsideFolder => outside.FullName;
    public string WorkspaceRoot => Path.Combine(Root, "artifacts", "vertical-ad");
    public string WorkspaceFolder => Path.Combine(WorkspaceRoot, "demo");
    public string DeliveredVideo => Path.Combine(Root, "Clips", "Lote", "001 - Demo.mp4");
    public static readonly byte[] Png = Convert.FromBase64String("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aY1sAAAAASUVORK5CYII=");
    public HttpClient Client { get; private set; } = null!;
    public FakeMusicRunner Runner { get; } = new();
    public JobQueue Queue => app!.Services.GetRequiredService<JobQueue>();
    public VerticalAdMusicService Music => app!.Services.GetRequiredService<VerticalAdMusicService>();
    public IDbContextFactory<AppDbContext> Factory => app!.Services.GetRequiredService<IDbContextFactory<AppDbContext>>();

    /// <param name="machine">Without one, heavy jobs start as soon as the API's own queue lets them.</param>
    public static async Task<VerticalAdSandbox> StartAsync(bool withCatalog = true, ClipForge.Api.Services.Scheduling.MachineScheduler? machine = null)
    {
        var sandbox = new VerticalAdSandbox { machine = machine };
        sandbox.Seed(withCatalog);
        await sandbox.StartAppAsync();
        return sandbox;
    }

    public static string EditJson(string output = "Clips/Lote/001 - Demo.mp4") => JsonSerializer.Serialize(new Dictionary<string, object>
    {
        ["schema"] = "clipforge.vertical-ad-edit",
        ["version"] = 1,
        ["title"] = "001 - Demo",
        ["brand"] = "demo",
        ["source"] = "../_brutos/demo/IMG_0001.MOV",
        ["fps"] = 30,
        ["frame"] = new { scale = 1.2, cropX = 0, cropY = 220, face = new[] { 648, 690 } },
        ["intro"] = new { seconds = 2.0 },
        ["takes"] = new object[]
        {
            new { id = "R1", start = 1.0, end = 3.0, text = "Olá *mundo|tudo bem?" },
            new { id = "D", start = 5.0, end = 7.5, zoom = 1.06, text = "Chama no *WhatsApp" },
        },
        ["endCard"] = new { seconds = 3.0 },
        ["overlay"] = new { timeline = "timeline.js" },
        ["output"] = output,
    });

    public void WriteWorkspace(string slug, string edit)
    {
        var folder = Path.Combine(WorkspaceRoot, slug);
        Directory.CreateDirectory(folder);
        File.WriteAllText(Path.Combine(folder, "edit.json"), edit);
    }

    private void Seed(bool withCatalog)
    {
        WriteWorkspace("demo", EditJson());
        var build = Path.Combine(WorkspaceFolder, "build");
        Directory.CreateDirectory(Path.Combine(build, "review"));
        // Same shape as build.py's timing.js: output-time word starts that music.py uses to resolve anchors.
        File.WriteAllText(Path.Combine(build, "timing.js"), """
            window.TIMING = {"fps": 30, "frames": 285, "intro": 2.0, "endCard": 6.5, "total": 9.5,
             "takes": [{"id": "R1", "out": 2.0, "end": 4.0}, {"id": "D", "out": 4.0, "end": 6.5}],
             "words": {"R1": [["Olá", 2.1, 2.4], ["mundo", 2.45, 2.9], ["tudo", 3.0, 3.2], ["bem?", 3.2, 3.6]],
                       "D": [["Chama", 4.1, 4.4], ["no", 4.4, 4.5], ["WhatsApp", 4.5, 5.0]]}};
            """);
        File.WriteAllBytes(Path.Combine(build, "voice.wav"), new byte[64]);
        File.WriteAllBytes(Path.Combine(build, "sfx.wav"), new byte[64]);
        File.WriteAllText(Path.Combine(build, "review", "listen.json"), JsonSerializer.Serialize(new
        {
            schema = "clipforge.listening-queue",
            version = 1,
            edit = Path.Combine(WorkspaceFolder, "edit.json"),
            video = DeliveredVideo,
            createdAt = "2026-12-01T12:00:00Z",
            items = new object[]
            {
                new { id = "R1:caption:0", kind = "caption", take = "R1", start = 2.0, end = 4.0, expected = "Olá mundo tudo bem?", heard = "Olá mundo, tudo bom?", note = "retranscrição diverge", resolved = false },
                new { id = "R1:elision:0", kind = "elision", take = "R1", start = 2.0, end = 4.0, expected = "pra", heard = "para", note = (string?)null, resolved = true },
                new { id = "_:cover:0", kind = "cover", take = (string?)null, start = 1.0, end = 1.0, expected = "capa em 1.00 s", heard = "interface em animação", note = (string?)null, resolved = false },
            },
        }));
        // Legacy speaker map (no schema) at the slug folder: the batch layout keeps it beside edit.json.
        File.WriteAllText(Path.Combine(WorkspaceFolder, "speakers.json"), """
            {"source":"../_brutos/demo/IMG_0001.MOV","threshold":-27.4,
             "phrases":[{"speaker":"presenter","start":1.0,"end":1.6,"text":"Olá mundo","db":-21.0}],
             "regions":[{"start":0.9,"end":1.7,"p85":-19.0}],
             "words":[{"text":"Olá","start":1.0,"end":1.3,"p":0.98,"db":-21.2,"speaker":"presenter"},
                      {"text":"mundo","start":1.3,"end":1.6,"p":0.97,"db":-20.8,"speaker":"presenter"}]}
            """);
        File.SetLastWriteTimeUtc(Path.Combine(WorkspaceFolder, "speakers.json"), DateTime.UtcNow.AddDays(-1));
        var map = Path.Combine(WorkspaceFolder, "spk2", "IMG_0001");
        Directory.CreateDirectory(Path.Combine(map, "gaze"));
        File.WriteAllBytes(Path.Combine(map, "gaze", "p_0000.png"), Png);
        File.WriteAllText(Path.Combine(map, "speakers.json"), """
            {"schema":"clipforge.speaker-map","version":1,"source":"../_brutos/demo/IMG_0001.MOV","language":"pt",
             "threshold":-27.0,"floorDb":-30.0,"split":true,"face":{"x":640,"y":700,"method":"auto"},
             "words":[{"text":"Olá","start":1.0,"end":1.3,"p":0.98,"db":-21.2,"speaker":"presenter","gaze":"camera"}],
             "phrases":[{"speaker":"presenter","start":1.0,"end":1.3,"text":"Olá","db":-21.2,"gazeStrip":"gaze/p_0000.png"}],
             "regions":[{"start":0.9,"end":1.4,"p85":-19.0}]}
            """);
        WriteWorkspace("broken", """{"schema":"clipforge.vertical-ad-edit","version":7}""");
        WriteWorkspace("_ignored", EditJson());
        Directory.CreateDirectory(Path.Combine(WorkspaceRoot, "empty"));

        Directory.CreateDirectory(Path.GetDirectoryName(DeliveredVideo)!);
        File.WriteAllBytes(DeliveredVideo, Enumerable.Range(0, 4096).Select(index => (byte)(index % 251)).ToArray());

        var scripts = Path.Combine(Root, "verticalad", "scripts", "trilha");
        Directory.CreateDirectory(scripts);
        File.WriteAllText(Path.Combine(scripts, "music.py"), "# replaced by FakeMusicRunner in tests\n");

        var tracks = Path.Combine(Root, "Clips", "_trilhas");
        Directory.CreateDirectory(tracks);
        File.WriteAllBytes(Path.Combine(tracks, "faixa-boa.mp3"), new byte[128]);
        File.WriteAllText(Path.Combine(tracks, "faixa-boa - licença.txt"), "Licença de teste\n");
        File.WriteAllBytes(Path.Combine(tracks, "faixa-sem-licenca.mp3"), new byte[128]);
        if (withCatalog)
            File.WriteAllText(Path.Combine(tracks, "catalogo.json"), JsonSerializer.Serialize(new
            {
                schema = "clipforge.track-catalog",
                version = 1,
                tracks = new object[]
                {
                    new { id = "faixa-boa", file = "faixa-boa.mp3", title = "Faixa Boa", author = "teste", sourceUrl = "https://example.com/faixa",
                        licenseNote = "faixa-boa - licença.txt", contentIdFree = true, duration = 120.0, bpm = 120.0, dropAt = 30.0, measuredAt = "2026-12-01T10:00:00Z" },
                    new { id = "faixa-sem-licenca", file = "faixa-sem-licenca.mp3", title = (string?)null, author = (string?)null, sourceUrl = (string?)null,
                        licenseNote = (string?)null, contentIdFree = (bool?)null, duration = 60.0, bpm = 98.0, dropAt = 12.0, measuredAt = "2026-12-01T10:00:00Z" },
                },
            }));
    }

    private async Task StartAppAsync()
    {
        var builder = WebApplication.CreateBuilder(new WebApplicationOptions { ContentRootPath = Root, EnvironmentName = "Testing" });
        builder.WebHost.UseUrls("http://127.0.0.1:0");
        builder.Logging.ClearProviders();
        builder.Configuration.AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Worker:PythonExecutable"] = "python-fake",
            ["VerticalAds:WorkspaceRoot"] = "artifacts/vertical-ad",
        });
        var paths = new AppPaths(Path.Combine(Root, "data"));
        var services = builder.Services;
        services.AddSingleton(paths);
        services.AddSingleton<IDbContextFactory<AppDbContext>>(TestDatabase.New(Path.Combine(paths.Root, "database", "clipforge.db")));
        services.AddSingleton<IExternalProcessRunner, UnexpectedProcessRunner>();
        services.AddSingleton<MediaService>();
        services.AddSingleton<TranscriptService>();
        services.AddSingleton<TranscriptRevisionService>();
        services.AddSingleton<YoutubeDownloadService>();
        services.AddSingleton<DownloadedVideoStorage>();
        services.AddSingleton<TranscriptionAudioCache>();
        services.AddSingleton<RenderValidationService>();
        services.AddSingleton<DownloadProgressStore>();
        services.AddSingleton(TimeProvider.System);
        services.AddVerticalAds(builder.Configuration);
        services.AddSingleton<IVerticalAdMusicRunner>(Runner);
        if (machine is not null) services.AddSingleton(machine);
        services.AddSingleton<JobList>();
        services.AddSingleton<JobQueue>();
        services.AddHostedService(provider => provider.GetRequiredService<JobQueue>());

        var application = builder.Build();
        application.MapVerticalAdEndpoints();
        application.MapJobEndpoints();
        await application.StartAsync();
        app = application;
        Client = new HttpClient { BaseAddress = new Uri(application.Urls.First()) };
    }

    public Task<HttpResponseMessage> PostAsync(string route, object body, string? key = null)
    {
        var request = new HttpRequestMessage(HttpMethod.Post, route) { Content = JsonContent.Create(body) };
        if (key is not null) request.Headers.Add("Idempotency-Key", key);
        return Client.SendAsync(request);
    }

    public async Task<JsonDocument> GetJsonAsync(string route) => await ReadJsonAsync(await Client.GetAsync(route), HttpStatusCode.OK);

    public async Task<JsonDocument> ReadJsonAsync(HttpResponseMessage response, HttpStatusCode expected)
    {
        var text = await response.Content.ReadAsStringAsync();
        Assert.True(response.StatusCode == expected, $"{response.RequestMessage?.RequestUri}: {(int)response.StatusCode} {text}");
        return JsonDocument.Parse(text);
    }

    public async Task AssertErrorAsync(HttpResponseMessage response, HttpStatusCode status, string code)
    {
        using var body = await ReadJsonAsync(response, status);
        Assert.Equal(code, body.RootElement.GetProperty("code").GetString());
    }

    public async Task<Job?> GetJobAsync(Guid id)
    {
        await using var db = await Factory.CreateDbContextAsync();
        return await db.Jobs.AsNoTracking().SingleOrDefaultAsync(job => job.Id == id);
    }

    public async Task WithDbAsync(Func<AppDbContext, Task> action)
    {
        await using var db = await Factory.CreateDbContextAsync();
        await action(db);
    }

    public async Task<int> CountJobsAsync()
    {
        await using var db = await Factory.CreateDbContextAsync();
        return await db.Jobs.CountAsync();
    }

    public async Task<Job> WaitForJobAsync(Guid id, string status)
    {
        Job? job = null;
        await WaitForAsync(async () => (job = await GetJobAsync(id))?.Status is JobStatus.Completed or JobStatus.Failed or JobStatus.Cancelled);
        Assert.True(job!.Status == status, $"job {job.Status}: {job.ErrorMessage}");
        return job;
    }

    public async Task WaitForAsync(Func<Task<bool>> condition)
    {
        var timer = Stopwatch.StartNew();
        while (!await condition())
        {
            if (timer.Elapsed > TimeSpan.FromSeconds(20)) throw new TimeoutException("Condição não atingida em 20 s.");
            await Task.Delay(50);
        }
    }

    /// <summary>Junctions need no privilege on Windows; elsewhere a symbolic link is used.</summary>
    public bool TryCreateDirectoryLink(string link, string target)
    {
        try
        {
            if (!OperatingSystem.IsWindows())
            {
                Directory.CreateSymbolicLink(link, target);
                return true;
            }
            using var process = Process.Start(new ProcessStartInfo("cmd.exe")
            {
                ArgumentList = { "/c", "mklink", "/J", link, target },
                UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true,
            })!;
            process.WaitForExit(10_000);
            return process.ExitCode == 0 && Directory.Exists(link);
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or System.ComponentModel.Win32Exception)
        {
            return false;
        }
    }

    public async ValueTask DisposeAsync()
    {
        Client?.Dispose();
        if (app is not null)
        {
            await app.StopAsync();
            await app.DisposeAsync();
        }
        foreach (var folder in new[] { root, outside }) TempFolder.Delete(folder.FullName);
    }

    private sealed class UnexpectedProcessRunner : IExternalProcessRunner
    {
        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null) => throw new InvalidOperationException("Unexpected process call.");
        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput,
            Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null) =>
            throw new InvalidOperationException("Unexpected process call.");
    }
}

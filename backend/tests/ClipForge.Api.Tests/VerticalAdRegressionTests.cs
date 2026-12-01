using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.VerticalAds;
using ClipForge.Core.VerticalAds;

namespace ClipForge.Api.Tests;

/// <summary>Regressions found while exercising the vertical-ad API against the real workspaces (2026-12-01).</summary>
public sealed class VerticalAdRegressionTests
{
    private const string Slug = "demo";
    private const string MusicRoute = $"/api/vertical-ads/{Slug}/music-jobs";
    private static readonly TimeSpan Wait = TimeSpan.FromSeconds(15);

    [Fact]
    public async Task Cancel_that_wins_the_claim_race_keeps_the_job_cancelled_and_never_runs_it()
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync();
        sandbox.Runner.Behavior = SucceedingRemix;
        var reached = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var release = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var finished = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        sandbox.Queue.StageHook = async (stage, _) =>
        {
            if (stage == JobQueueStage.BeforeClaim)
            {
                reached.TrySetResult();
                await release.Task;
            }
            else if (stage == JobQueueStage.Finished) finished.TrySetResult();
        };
        var jobId = await CreateMusicJobAsync(sandbox, "002 - Corrida.mp4", "race-cancel-first");

        // The worker already holds the job (registered, slot taken) but has not claimed it yet: the cancel wins.
        await reached.Task.WaitAsync(Wait);
        var answer = await sandbox.Queue.CancelAsync(jobId, CancellationToken.None);
        Assert.Equal(JobStatus.Cancelled, answer!.Status);
        Assert.Equal("Operação cancelada antes de iniciar.", answer.ErrorMessage);
        release.SetResult();
        await finished.Task.WaitAsync(Wait);

        var job = (await sandbox.GetJobAsync(jobId))!;
        Assert.Equal(JobStatus.Cancelled, job.Status);
        Assert.Equal("Operação cancelada antes de iniciar.", job.ErrorMessage);
        Assert.Null(job.StartedAt);
        Assert.Empty(sandbox.Runner.Invocations);
        Assert.False(File.Exists(Path.Combine(sandbox.Root, "Clips", "Lote", "002 - Corrida.mp4")));
    }

    [Fact]
    public async Task Cancel_that_loses_the_claim_race_signals_the_running_job()
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync();
        sandbox.Runner.Behavior = SucceedingRemix;
        var reached = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var release = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var finished = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        sandbox.Queue.StageHook = async (stage, _) =>
        {
            if (stage == JobQueueStage.AfterClaim)
            {
                reached.TrySetResult();
                await release.Task;
            }
            else if (stage == JobQueueStage.Finished) finished.TrySetResult();
        };
        var jobId = await CreateMusicJobAsync(sandbox, "002 - Corrida.mp4", "race-claim-first");

        // The worker claimed the job first: the cancel must not pretend it stopped a queued job, it signals the run.
        await reached.Task.WaitAsync(Wait);
        var answer = await sandbox.Queue.CancelAsync(jobId, CancellationToken.None);
        Assert.Equal(JobStatus.Running, answer!.Status);
        Assert.Equal("Cancelamento solicitado.", answer.ErrorMessage);
        release.SetResult();
        await finished.Task.WaitAsync(Wait);

        var job = (await sandbox.GetJobAsync(jobId))!;
        Assert.Equal(JobStatus.Cancelled, job.Status);
        Assert.Equal("Operação cancelada pelo usuário.", job.ErrorMessage);
        Assert.NotNull(job.CompletedAt);
        Assert.False(File.Exists(Path.Combine(sandbox.Root, "Clips", "Lote", "002 - Corrida.mp4")));
        Assert.Empty(Directory.EnumerateFiles(Path.Combine(sandbox.Root, "Clips", "Lote"), ".*"));
    }

    [Fact]
    public async Task Music_job_resumed_after_a_crash_between_move_and_registration_only_registers_the_output()
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync();
        var final = Path.Combine(sandbox.Root, "Clips", "Lote", "002 - Retomado.mp4");
        var content = Encoding.ASCII.GetBytes("video-ja-promovido");
        await File.WriteAllBytesAsync(final, content);
        var jobId = await SeedInterruptedPromotionAsync(sandbox, "002 - Retomado.mp4", content);

        sandbox.Queue.Enqueue(jobId);
        var job = await sandbox.WaitForJobAsync(jobId, JobStatus.Completed);

        Assert.Null(job.ErrorMessage);
        Assert.Empty(sandbox.Runner.Invocations);
        Assert.Equal(content, await File.ReadAllBytesAsync(final));
        using var jobs = await sandbox.GetJsonAsync(MusicRoute);
        var output = Assert.Single(jobs.RootElement.EnumerateArray()).GetProperty("output");
        Assert.True(output.GetProperty("exists").GetBoolean());
        Assert.Equal(Convert.ToHexStringLower(SHA256.HashData(content)), output.GetProperty("sha256").GetString());
        Assert.Equal(-14.2, output.GetProperty("lufs").GetDouble());
    }

    [Fact]
    public async Task Music_job_resume_never_adopts_a_different_file_at_the_output_name()
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync();
        var final = Path.Combine(sandbox.Root, "Clips", "Lote", "002 - Retomado.mp4");
        var foreign = Encoding.ASCII.GetBytes("outro-arquivo");
        await File.WriteAllBytesAsync(final, foreign);
        var jobId = await SeedInterruptedPromotionAsync(sandbox, "002 - Retomado.mp4", Encoding.ASCII.GetBytes("video-ja-promovido"));

        sandbox.Queue.Enqueue(jobId);
        await sandbox.WaitForJobAsync(jobId, JobStatus.Failed);

        Assert.Equal(foreign, await File.ReadAllBytesAsync(final));
        using var jobs = await sandbox.GetJsonAsync(MusicRoute);
        Assert.Equal(JsonValueKind.Null, Assert.Single(jobs.RootElement.EnumerateArray()).GetProperty("output").ValueKind);
    }

    [Fact]
    public async Task List_and_speakers_survive_unreadable_documents()
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync();
        // 0xE1 alone is "á" in Latin-1 and an invalid sequence in UTF-8.
        var latin1 = Encoding.ASCII.GetBytes("{\"schema\":\"clipforge.vertical-ad-edit\",\"version\":1,\"title\":\"Ol").Concat(new byte[] { 0xE1 })
            .Concat(Encoding.ASCII.GetBytes("\"}")).ToArray();
        Directory.CreateDirectory(Path.Combine(sandbox.WorkspaceRoot, "latin1"));
        await File.WriteAllBytesAsync(Path.Combine(sandbox.WorkspaceRoot, "latin1", "edit.json"), latin1);
        await File.WriteAllBytesAsync(Path.Combine(sandbox.WorkspaceFolder, "build", "review", "listen-decisions.json"), latin1);
        var oldMap = Path.Combine(sandbox.WorkspaceFolder, "spk3");
        Directory.CreateDirectory(oldMap);
        await File.WriteAllBytesAsync(Path.Combine(oldMap, "speakers.json"), latin1);
        File.SetLastWriteTimeUtc(Path.Combine(oldMap, "speakers.json"), DateTime.UtcNow.AddDays(-3));

        using var list = await sandbox.GetJsonAsync("/api/vertical-ads");
        var items = list.RootElement.EnumerateArray().ToDictionary(item => item.GetProperty("slug").GetString()!);
        Assert.Equal(["broken", "demo", "latin1"], items.Keys.Order());
        Assert.Contains("UTF-8", items["latin1"].GetProperty("error").GetString());
        Assert.Equal(JsonValueKind.Null, items["demo"].GetProperty("error").ValueKind);
        Assert.Contains("UTF-8", items["demo"].GetProperty("listening").GetProperty("error").GetString());

        using var detail = await sandbox.GetJsonAsync($"/api/vertical-ads/{Slug}");
        Assert.Contains("UTF-8", detail.RootElement.GetProperty("listening").GetProperty("error").GetString());
        await sandbox.AssertErrorAsync(await sandbox.Client.GetAsync("/api/vertical-ads/latin1"), HttpStatusCode.UnprocessableEntity, "invalid_edit");

        using var speakers = await sandbox.GetJsonAsync($"/api/vertical-ads/{Slug}/speakers");
        Assert.Equal("spk2/IMG_0001", speakers.RootElement.GetProperty("mapId").GetString());
        var maps = speakers.RootElement.GetProperty("maps").EnumerateArray().ToDictionary(map => map.GetProperty("id").GetString()!);
        Assert.Contains("UTF-8", maps["spk3"].GetProperty("error").GetString());
        Assert.Equal(JsonValueKind.Null, maps["spk3"].GetProperty("sourceVersion").ValueKind);
        await sandbox.AssertErrorAsync(await sandbox.Client.GetAsync($"/api/vertical-ads/{Slug}/speakers?map=spk3"),
            HttpStatusCode.UnprocessableEntity, "invalid_speaker_map");
    }

    [Fact]
    public async Task Source_existence_is_never_probed_on_network_or_device_paths()
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync();
        var local = Path.Combine(sandbox.OutsideFolder, "IMG_0038.MOV");
        await File.WriteAllBytesAsync(local, new byte[16]);
        var edit = JsonSerializer.Serialize(new Dictionary<string, object>
        {
            ["schema"] = "clipforge.vertical-ad-edit",
            ["version"] = 2,
            ["title"] = "Fontes",
            ["brand"] = "demo",
            ["sources"] = new Dictionary<string, object>
            {
                // A local absolute path outside the repository is legitimate (raw takes in Downloads) and is checked.
                ["local"] = new { file = local.Replace('\\', '/') },
                ["relative"] = new { file = "../_brutos/ausente.MOV" },
                ["unc"] = new { file = "//nonexistent.invalid/share/IMG.MOV" },
                ["uncBack"] = new { file = @"\\nonexistent.invalid\share\IMG.MOV" },
                ["device"] = new { file = @"\\?\" + local },
            },
            ["frame"] = new { scale = 1.2 },
            ["intro"] = new { seconds = 1.0 },
            ["takes"] = new object[] { new { id = "R1", source = "local", start = 0.0, end = 2.0, text = "Olá" } },
            ["endCard"] = new { seconds = 1.0 },
            ["overlay"] = new { timeline = "timeline.js" },
            ["output"] = "Clips/Lote/009 - Fontes.mp4",
        });
        sandbox.WriteWorkspace("fontes", edit);

        using var detail = await sandbox.GetJsonAsync("/api/vertical-ads/fontes");
        var sources = detail.RootElement.GetProperty("sources").EnumerateArray().ToDictionary(source => source.GetProperty("id").GetString()!);
        AssertSource(sources["local"], exists: true, verified: true);
        AssertSource(sources["relative"], exists: false, verified: true);
        AssertSource(sources["unc"], exists: false, verified: false);
        AssertSource(sources["uncBack"], exists: false, verified: false);
        AssertSource(sources["device"], exists: false, verified: false);
        Assert.False(string.IsNullOrWhiteSpace(sources["unc"].GetProperty("unverifiedReason").GetString()));
        Assert.Equal(JsonValueKind.Null, sources["local"].GetProperty("unverifiedReason").ValueKind);

        static void AssertSource(JsonElement source, bool exists, bool verified)
        {
            Assert.Equal(exists, source.GetProperty("exists").GetBoolean());
            Assert.Equal(verified, source.GetProperty("verified").GetBoolean());
        }
    }

    [Fact]
    public async Task Locked_decision_file_is_retried_then_reported_as_busy()
    {
        // Windows refuses to replace a file another process holds open without delete sharing (Python's open() does that).
        if (!OperatingSystem.IsWindows()) return;
        await using var sandbox = await VerticalAdSandbox.StartAsync();
        var route = $"/api/vertical-ads/{Slug}/listening/R1:caption:0/decision";
        var decisionsFile = Path.Combine(sandbox.WorkspaceFolder, "build", "review", "listen-decisions.json");
        using (await sandbox.ReadJsonAsync(await sandbox.PostAsync(route, new { decision = "confirmed" }, "busy-1"), HttpStatusCode.OK)) { }
        var before = await File.ReadAllBytesAsync(decisionsFile);

        using (new FileStream(decisionsFile, FileMode.Open, FileAccess.Read, FileShare.Read))
        {
            var response = await sandbox.PostAsync(route, new { decision = "confirmed" }, "busy-2");
            using var body = await sandbox.ReadJsonAsync(response, HttpStatusCode.ServiceUnavailable);
            Assert.Equal("decisions_busy", body.RootElement.GetProperty("code").GetString());
            Assert.False(string.IsNullOrWhiteSpace(body.RootElement.GetProperty("error").GetString()));
            Assert.Equal(JsonValueKind.Array, body.RootElement.GetProperty("errors").ValueKind);
        }
        Assert.Equal(before, await File.ReadAllBytesAsync(decisionsFile));
        Assert.Empty(Directory.EnumerateFiles(Path.GetDirectoryName(decisionsFile)!, "*.tmp"));

        // A short lock (a reader that finishes) is absorbed by the retry.
        var holder = new FileStream(decisionsFile, FileMode.Open, FileAccess.Read, FileShare.Read);
        var unlock = Task.Run(async () =>
        {
            await Task.Delay(150);
            await holder.DisposeAsync();
        });
        using var retried = await sandbox.ReadJsonAsync(await sandbox.PostAsync(route, new { decision = "confirmed" }, "busy-3"), HttpStatusCode.OK);
        await unlock;
        Assert.Equal(2, ListeningContracts.ParseDecisions(await File.ReadAllTextAsync(decisionsFile)).Require().Decisions.Count);
    }

    private static async Task<VerticalAdMusicRunResult> SucceedingRemix(VerticalAdMusicInvocation invocation,
        Action<string> output, CancellationToken ct)
    {
        var target = FakeMusicRunner.OutputOf(invocation);
        await File.WriteAllBytesAsync(target, Encoding.ASCII.GetBytes("remixed-video"), CancellationToken.None);
        output(JsonSerializer.Serialize(new { output = target, lufs = -14.1, truePeak = -1.6, trackId = "faixa-boa" }));
        return new(0, [], "");
    }

    private static async Task<Guid> CreateMusicJobAsync(VerticalAdSandbox sandbox, string outputName, string key)
    {
        using var created = await sandbox.ReadJsonAsync(await sandbox.PostAsync(MusicRoute,
            new { trackId = "faixa-boa", outputName }, key), HttpStatusCode.OK);
        return created.RootElement.GetProperty("jobId").GetGuid();
    }

    /// <summary>
    /// The state a crash leaves after the validated file was renamed to its final name but before the row was registered:
    /// the job was recovered to Queued at startup and the pending promotion (hash and size) is on the row.
    /// </summary>
    private static async Task<Guid> SeedInterruptedPromotionAsync(VerticalAdSandbox sandbox, string outputName, byte[] promoted)
    {
        var job = Job.Create(JobKinds.VerticalAdMusic);
        job.ErrorMessage = "Recuperado após interrupção da aplicação.";
        await sandbox.WithDbAsync(async db =>
        {
            db.Jobs.Add(job);
            db.Set<VerticalAdMusicWork>().Add(new VerticalAdMusicWork
            {
                JobId = job.Id,
                Slug = Slug,
                EditRelativePath = "artifacts/vertical-ad/demo/edit.json",
                WorkRelativePath = "artifacts/vertical-ad/demo/build",
                TrackId = "faixa-boa",
                OutputName = outputName,
                OutputRelativePath = "Clips/Lote/" + outputName,
                IdempotencyKey = "resume-" + job.Id.ToString("N"),
                Fingerprint = new string('0', 64),
                CreatedAt = job.CreatedAt,
                Lufs = -14.2,
                TruePeak = -1.4,
                OutputSha256 = Convert.ToHexStringLower(SHA256.HashData(promoted)),
                OutputBytes = promoted.Length,
                Job = job,
            });
            await db.SaveChangesAsync();
        });
        return job.Id;
    }
}

using System.Net;
using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Api.Models;

namespace ClipForge.Api.Tests;

/// <summary>
/// The "test it as the user" script of the Anúncios verticais page, walked only through HTTP. Gaze strips, unverified
/// (UNC) sources and Idempotency-Key conflicts are walked in <see cref="VerticalAdApiTests"/> and
/// <see cref="VerticalAdRegressionTests"/>.
/// </summary>
public sealed class VerticalAdScenarioTests
{
    private const string MusicRoute = "/api/vertical-ads/demo/music-jobs";

    [Fact]
    public async Task Cancel_button_stops_the_running_job_and_the_one_still_in_the_queue()
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync();
        var stopped = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        sandbox.Runner.Behavior = async (_, output, ct) =>
        {
            output("PROGRESS 20");
            try { await Task.Delay(Timeout.Infinite, ct); }
            finally { stopped.TrySetResult(); }
            return new(0, [], "");
        };
        var running = await CreateAsync(sandbox, "002 - Rodando.mp4", "running");
        await sandbox.WaitForAsync(async () => await StatusAsync(sandbox, running) == JobStatus.Running);
        // This kind has one consumer, so the second request really waits behind the first.
        var queued = await CreateAsync(sandbox, "003 - Na fila.mp4", "queued");
        Assert.Equal(JobStatus.Queued, await StatusAsync(sandbox, queued));

        Assert.Equal(JobStatus.Cancelled, await CancelAsync(sandbox, queued));
        Assert.Equal(JobStatus.Running, await StatusAsync(sandbox, running));

        await CancelAsync(sandbox, running);
        await stopped.Task.WaitAsync(TimeSpan.FromSeconds(15));
        await sandbox.WaitForAsync(async () => await StatusAsync(sandbox, running) == JobStatus.Cancelled);
        // A second click changes nothing.
        Assert.Equal(JobStatus.Cancelled, await CancelAsync(sandbox, running));
        Assert.Equal(HttpStatusCode.NotFound, (await sandbox.Client.PostAsync($"/api/jobs/{Guid.NewGuid()}/cancel", null)).StatusCode);

        // The cancelled names are free again, and the next job proves the queue moves on without running the cancelled one.
        sandbox.Runner.Behavior = async (invocation, output, ct) =>
        {
            var target = FakeMusicRunner.OutputOf(invocation);
            await File.WriteAllBytesAsync(target, new byte[64], ct);
            output(JsonSerializer.Serialize(new { output = target, lufs = -14.0, truePeak = -1.5 }));
            return new(0, [], "");
        };
        var next = await CreateAsync(sandbox, "003 - Na fila.mp4", "queued-again");
        await sandbox.WaitForJobAsync(next, JobStatus.Completed);
        Assert.Equal(2, sandbox.Runner.Invocations.Count);
        Assert.Equal(["001 - Demo.mp4", "003 - Na fila.mp4"],
            Directory.EnumerateFiles(Path.Combine(sandbox.Root, "Clips", "Lote")).Select(Path.GetFileName).Order());
    }

    [Fact]
    public async Task Track_without_a_chosen_anchor_uses_the_one_of_the_edit_or_the_last_take()
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync();

        // No music in the edit: the drop goes to the last take, which starts at 4.0 s of the output.
        await sandbox.AssertErrorAsync(await DryRunAsync(sandbox, 3.9), HttpStatusCode.BadRequest, "drop_before_anchor");
        using (var plan = await sandbox.ReadJsonAsync(await DryRunAsync(sandbox, 4.0), HttpStatusCode.OK))
            Assert.Equal(JsonValueKind.Null, plan.RootElement.GetProperty("dropOn").ValueKind);

        // The edit names an anchor: the page shows it, and it replaces the last take ("mundo" starts at 2.45 s).
        var edit = JsonNode.Parse(VerticalAdSandbox.EditJson())!;
        edit["music"] = new JsonObject { ["file"] = "trilha.mp3", ["license"] = "teste", ["dropAt"] = 30.0, ["dropOn"] = "R1:mundo" };
        sandbox.WriteWorkspace("demo", edit.ToJsonString());
        using (var detail = await sandbox.GetJsonAsync("/api/vertical-ads/demo"))
            Assert.Equal("R1:mundo", detail.RootElement.GetProperty("music").GetProperty("dropOn").GetString());
        await sandbox.AssertErrorAsync(await DryRunAsync(sandbox, 2.4), HttpStatusCode.BadRequest, "drop_before_anchor");
        using (await sandbox.ReadJsonAsync(await DryRunAsync(sandbox, 2.5), HttpStatusCode.OK)) { }
    }

    [Fact]
    public async Task Replacing_a_caption_is_recorded_for_the_skill_and_never_edits_the_ad()
    {
        await using var sandbox = await VerticalAdSandbox.StartAsync();
        var editPath = Path.Combine(sandbox.WorkspaceFolder, "edit.json");
        var edit = await File.ReadAllBytesAsync(editPath);
        const string route = "/api/vertical-ads/demo/listening/R1:caption:0/decision";

        using (await sandbox.ReadJsonAsync(await sandbox.PostAsync(route,
            new { decision = "replace-caption", caption = "Olá mundo, tudo bom?" }, "caption-1"), HttpStatusCode.OK)) { }
        await AssertItemAsync("replace-caption", "Olá mundo, tudo bom?");
        // Changing one's mind keeps both decisions and shows the last one.
        using (await sandbox.ReadJsonAsync(await sandbox.PostAsync(route, new { decision = "confirmed" }, "caption-2"), HttpStatusCode.OK)) { }
        await AssertItemAsync("confirmed", null);

        using var stored = JsonDocument.Parse(await File.ReadAllBytesAsync(
            Path.Combine(sandbox.WorkspaceFolder, "build", "review", "listen-decisions.json")));
        Assert.Equal(["replace-caption", "confirmed"], stored.RootElement.GetProperty("decisions").EnumerateArray()
            .Select(decision => decision.GetProperty("decision").GetString()!));
        Assert.Equal(edit, await File.ReadAllBytesAsync(editPath));

        async Task AssertItemAsync(string decision, string? caption)
        {
            using var detail = await sandbox.GetJsonAsync("/api/vertical-ads/demo");
            var item = detail.RootElement.GetProperty("listening").GetProperty("items").EnumerateArray()
                .Single(entry => entry.GetProperty("id").GetString() == "R1:caption:0");
            Assert.False(item.GetProperty("pending").GetBoolean());
            Assert.Equal(decision, item.GetProperty("decision").GetProperty("decision").GetString());
            Assert.Equal(caption, item.GetProperty("decision").GetProperty("caption").GetString());
        }
    }

    private static Task<HttpResponseMessage> DryRunAsync(VerticalAdSandbox sandbox, double dropAt) =>
        sandbox.PostAsync(MusicRoute + "?dryRun=true", new { trackId = "faixa-boa", dropAt, outputName = "002 - Ensaio.mp4" });

    private static async Task<Guid> CreateAsync(VerticalAdSandbox sandbox, string outputName, string key)
    {
        using var created = await sandbox.ReadJsonAsync(await sandbox.PostAsync(MusicRoute, new { trackId = "faixa-boa", outputName }, key), HttpStatusCode.OK);
        return created.RootElement.GetProperty("jobId").GetGuid();
    }

    private static async Task<string> StatusAsync(VerticalAdSandbox sandbox, Guid id)
    {
        using var job = await sandbox.GetJsonAsync($"/api/jobs/{id}");
        return job.RootElement.GetProperty("status").GetString()!;
    }

    private static async Task<string> CancelAsync(VerticalAdSandbox sandbox, Guid id)
    {
        using var job = await sandbox.ReadJsonAsync(await sandbox.Client.PostAsync($"/api/jobs/{id}/cancel", null), HttpStatusCode.Accepted);
        return job.RootElement.GetProperty("status").GetString()!;
    }
}

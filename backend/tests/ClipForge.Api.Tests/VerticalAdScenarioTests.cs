using System.Net;
using System.Text.Json;
using System.Text.Json.Nodes;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Scheduling;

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
        var started = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var stopped = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        sandbox.Runner.Behavior = async (_, output, ct) =>
        {
            started.TrySetResult();
            output("PROGRESS 20");
            try { await Task.Delay(Timeout.Infinite, ct); }
            finally { stopped.TrySetResult(); }
            return new(0, [], "");
        };
        var running = await CreateAsync(sandbox, "002 - Rodando.mp4", "running");
        await sandbox.WaitForAsync(async () => await StatusAsync(sandbox, running) == JobStatus.Running);
        // The status is saved before the runner starts: a cancel in between ends the job without ever running it.
        await started.Task.WaitAsync(TimeSpan.FromSeconds(15));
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
        {
            Assert.Equal(JsonValueKind.Null, plan.RootElement.GetProperty("dropOn").ValueKind);
            AssertApplied(plan, "D", "last-take");
        }

        // The track was made for the word "mundo" (2.45 s): the note says so while the catalog is older than the field.
        var tracks = Path.Combine(sandbox.Root, "Clips", "_trilhas");
        File.AppendAllText(Path.Combine(tracks, "faixa-boa - licença.txt"), "Âncora da virada: R1:mundo\n");
        await sandbox.AssertErrorAsync(await DryRunAsync(sandbox, 2.4), HttpStatusCode.BadRequest, "drop_before_anchor");
        using (var plan = await sandbox.ReadJsonAsync(await DryRunAsync(sandbox, 2.5), HttpStatusCode.OK))
            AssertApplied(plan, "R1:mundo", "track");
        // An anchor of another ad stops music.py, so the app refuses it too instead of falling back to the last take.
        var catalogPath = Path.Combine(tracks, "catalogo.json");
        var catalog = JsonNode.Parse(await File.ReadAllTextAsync(catalogPath))!;
        catalog["tracks"]![0]!["dropOn"] = "R9:outro";
        await File.WriteAllTextAsync(catalogPath, catalog.ToJsonString());
        await sandbox.AssertErrorAsync(await DryRunAsync(sandbox, 30), HttpStatusCode.BadRequest, "track_anchor_unresolved");

        // The edit names an anchor: the page shows it, and it replaces the last take ("mundo" starts at 2.45 s).
        var edit = JsonNode.Parse(VerticalAdSandbox.EditJson())!;
        edit["music"] = new JsonObject { ["file"] = "trilha.mp3", ["license"] = "teste", ["dropAt"] = 30.0, ["dropOn"] = "R1:mundo" };
        sandbox.WriteWorkspace("demo", edit.ToJsonString());
        using (var detail = await sandbox.GetJsonAsync("/api/vertical-ads/demo"))
            Assert.Equal("R1:mundo", detail.RootElement.GetProperty("music").GetProperty("dropOn").GetString());
        await sandbox.AssertErrorAsync(await DryRunAsync(sandbox, 2.4), HttpStatusCode.BadRequest, "drop_before_anchor");
        using (var plan = await sandbox.ReadJsonAsync(await DryRunAsync(sandbox, 2.5), HttpStatusCode.OK))
            AssertApplied(plan, "R1:mundo", "edit");

        static void AssertApplied(JsonDocument plan, string anchor, string source) => Assert.Equal((anchor, source),
            (plan.RootElement.GetProperty("appliedDropOn").GetString(), plan.RootElement.GetProperty("appliedDropOnSource").GetString()));
    }

    [Fact]
    public async Task A_job_waiting_for_the_machine_says_so_without_the_scheduler_terms()
    {
        using var folders = new SchedulerSandbox();
        var machine = folders.Create(table: SchedulerSandbox.RealTable());
        await using var sandbox = await VerticalAdSandbox.StartAsync(machine: machine);
        sandbox.Runner.Behavior = async (invocation, output, ct) =>
        {
            var target = FakeMusicRunner.OutputOf(invocation);
            await File.WriteAllBytesAsync(target, new byte[64], ct);
            output(JsonSerializer.Serialize(new { output = target, lufs = -14.0, truePeak = -1.5 }));
            return new(0, [], "");
        };

        Guid id;
        using (await machine.AcquireAsync(new MachineRequest("api-ffmpeg-render", "script de outra frente"), default))
        {
            id = await CreateAsync(sandbox, "002 - Espera.mp4", "waiting");
            await sandbox.WaitForAsync(async () => await ReasonAsync(sandbox, id) == "Esperando outro trabalho terminar no computador.");
            Assert.Equal(JobStatus.Queued, await StatusAsync(sandbox, id));
            // Every other screen asks the job itself, whatever its kind.
            Assert.Equal("Esperando outro trabalho terminar no computador.", await JobReasonAsync(sandbox, id));
            // The remixes run one at a time: the second one waits inside the API, without a ticket in the machine's queue.
            var behind = await CreateAsync(sandbox, "003 - Atrás.mp4", "behind");
            Assert.Equal("Esperando outro trabalho do ClipForge terminar.", await JobReasonAsync(sandbox, behind));
        }
        await sandbox.WaitForJobAsync(id, JobStatus.Completed);
        Assert.Null(await ReasonAsync(sandbox, id));
        Assert.Null(await JobReasonAsync(sandbox, id));
    }

    [Theory]
    [InlineData("na fila atrás de 1 trabalho(s)", "Esperando a vez no computador: há 1 trabalho na frente.")]
    [InlineData("na fila atrás de 3 trabalho(s)", "Esperando a vez no computador: há 3 trabalhos na frente.")]
    [InlineData("medição pesada em curso (bench, desde 10:00): nenhum trabalho novo começa", "Esperando uma medição de desempenho terminar no computador.")]
    [InlineData("RAM: 20,0 GB de 32,0 GB em uso, faltam 1,0 GB (limite 80%, este trabalho declara 2,0 GB)",
        "Esperando memória: 20,0 de 32,0 GB em uso, este trabalho pede 2,0 GB, e o limite da fila é 25,6 GB.")]
    [InlineData("RAM: 13,3 GB de 15,1 GB em uso por outros programas, acima do limite de 85% (12,8 GB)",
        "Esperando memória: 13,3 de 15,1 GB em uso, e o limite da fila é 12,8 GB.")]
    [InlineData("CPU: 95% em uso por outros programas, acima do limite de 85%; VRAM: 7,0 GB de 8,0 GB reservados pelos trabalhos em curso (medidos: 2,0 GB), faltam 0,5 GB (limite 85%, este trabalho declara 0,3 GB)",
        "Esperando processador: 95% em uso, e o limite da fila é 85%; memória de vídeo: 7,0 de 8,0 GB reservados por outros trabalhos, este trabalho pede 0,3 GB, e o limite da fila é 6,8 GB.")]
    [InlineData("RAM: num formato novo", "Esperando o computador ficar menos ocupado.")]
    [InlineData("GPU ocupada por outro trabalho (uma vaga de GPU por máquina)", "Esperando outro trabalho terminar no computador.")]
    [InlineData("um motivo que ainda não existe", "Esperando a vez no computador.")]
    [InlineData(null, "Esperando a vez no computador.")]
    public void Scheduler_reasons_become_plain_sentences(string? reason, string expected) =>
        Assert.Equal(expected, JobWaitReasons.Friendly(reason));

    private static async Task<string?> JobReasonAsync(VerticalAdSandbox sandbox, Guid id)
    {
        using var job = await sandbox.GetJsonAsync($"/api/jobs/{id}");
        return job.RootElement.GetProperty("waitReason").GetString();
    }

    private static async Task<string?> ReasonAsync(VerticalAdSandbox sandbox, Guid id)
    {
        using var list = await sandbox.GetJsonAsync(MusicRoute);
        var rows = list.RootElement.ValueKind == JsonValueKind.Array ? list.RootElement : list.RootElement.GetProperty("jobs");
        return rows.EnumerateArray().Single(row => row.GetProperty("jobId").GetGuid() == id).GetProperty("waitReason").GetString();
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

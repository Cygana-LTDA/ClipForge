
using System.Text;
using System.Text.Json;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Radar;

namespace ClipForge.Api.Tests;

public sealed class RadarStoreTests : IDisposable
{
    private readonly string root = Path.Combine(Path.GetTempPath(), "clipforge-radar-" + Guid.NewGuid().ToString("N"));
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    private readonly DateTimeOffset date = new(2026, 12, 5, 15, 24, 0, TimeSpan.FromHours(-3));

    private RadarStore Store() => new(new AppPaths(Path.Combine(root, "data")), TimeProvider.System);

    [Fact]
    public async Task Preview_has_no_effect_and_replay_preserves_exact_original_bytes()
    {
        var run = Research("clipes");
        var bytes = Serialize(run);
        var store = Store();

        var preview = await store.ImportAsync(bytes, true, default);
        Assert.Equal("created", Assert.Single(preview.Ideas).Effect);
        Assert.Empty((await store.GetAsync(default)).Runs);

        await store.ImportAsync(bytes, false, default);
        var replay = await Store().ImportAsync(bytes, false, default);
        Assert.True(replay.AlreadyImported);
        Assert.Equal("duplicate", Assert.Single(replay.Ideas).Effect);
        Assert.Equal(preview.Sha256, replay.Sha256);
        Assert.Equal(bytes, await File.ReadAllBytesAsync(store.PackagePath(run.Id)));
        var capture = await store.CapturePathAsync(run.Id, "series.csv", default);
        Assert.Equal(Assert.Single(run.Captures).Content, await File.ReadAllBytesAsync(capture!));
        Assert.True(File.Exists(await store.ScriptPathAsync(run.Id, "ideia", default)));
        Assert.Contains("88/100", await File.ReadAllTextAsync(store.ReportPath(run.Id)));
        await Assert.ThrowsAsync<RadarConflictException>(() => store.ImportAsync(Serialize(run with { Summary = "Outro resumo" }), false, default));
        Assert.Single((await store.GetAsync(default)).Runs);
    }

    [Fact]
    public async Task Latest_research_wins_by_date_and_status_survives_history_in_the_same_mode()
    {
        var store = Store();
        var current = Research("clipes");
        await store.ImportAsync(Serialize(current), false, default);
        await store.SetStatusAsync("clipes", "ideia", new("suggested", "planned"), default);

        var oldRun = current with { Id = Guid.NewGuid(), ResearchedAt = date.AddHours(-1),
            Evidence = [Assert.Single(current.Evidence) with { CheckedAt = date.AddHours(-2) }] };
        Assert.Equal("updated", Assert.Single((await store.ImportAsync(Serialize(oldRun), false, default)).Ideas).Effect);
        await store.ImportAsync(Serialize(Research("lotus")), false, default);
        await store.ImportAsync(Serialize(Research("canal-dark")), false, default);

        var workspace = await Store().GetAsync(default);
        Assert.Equal(4, workspace.Runs.Count);
        Assert.Equal(3, workspace.Ideas.Count);
        var clips = Assert.Single(workspace.Ideas, entry => entry.Mode == "clipes");
        Assert.Equal("planned", clips.Status);
        Assert.Equal(current.Id, clips.RunId);
        Assert.Equal(oldRun.Id, clips.History[1].RunId);
        Assert.All(workspace.Ideas.Where(entry => entry.Mode != "clipes"), entry => Assert.Equal("suggested", entry.Status));
        await Assert.ThrowsAsync<RadarConflictException>(() => store.SetStatusAsync("clipes", "ideia", new("suggested", "done"), default));
        Assert.Equal("planned", Assert.Single((await Store().GetAsync(default)).Ideas, entry => entry.Mode == "clipes").Status);
    }

    [Fact]
    public async Task Invalid_evidence_and_scores_fail_before_any_files_are_persisted()
    {
        var store = Store();
        var run = Research("clipes");
        var evidence = Assert.Single(run.Evidence);
        var idea = Assert.Single(run.Ideas);
        await Assert.ThrowsAsync<InvalidDataException>(() => store.ImportAsync(Serialize(run with
        {
            Evidence = [evidence with { Url = "https://youtube.com.example.org/source" }],
        }), false, default));
        var blocked = evidence with { Status = "blocked", Observed = null, Limitation = "Verificação de segurança." };
        await Assert.ThrowsAsync<InvalidDataException>(() => store.ImportAsync(Serialize(run with
        {
            Evidence = [blocked],
        }), false, default));
        await Assert.ThrowsAsync<InvalidDataException>(() => store.ImportAsync(Serialize(run with
        {
            Ideas = [idea with { Score = idea.Score with { Demand = 31 } }],
        }), false, default));
        Assert.Empty((await store.GetAsync(default)).Runs);

        var limitsOnly = run with { Evidence = [blocked], Ideas = [], Captures = [] };
        await store.ImportAsync(Serialize(limitsOnly with { Evidence = [blocked with { Capture = null }] }), false, default);
        Assert.Empty((await store.GetAsync(default)).Ideas);
    }

    /// <summary>Each store has its own turns, as each ClipForge open on the same data does.</summary>
    [Fact]
    public async Task Two_programs_never_both_change_an_idea_and_the_screen_reads_it_meanwhile()
    {
        await Store().ImportAsync(Serialize(Research("clipes")), false, default);
        using var done = new CancellationTokenSource();
        var screen = Task.Run(async () => { while (!done.IsCancellationRequested) Assert.Single((await Store().GetAsync(default)).Ideas); });
        var (one, other, status) = (Store(), Store(), "suggested");
        try
        {
            for (var round = 0; round < 10; round++)
            {
                var wanted = new[] { "suggested", "planned", "done" }.Where(next => next != status).ToArray();
                var tries = await Task.WhenAll(Change(one, wanted[0]), Change(other, wanted[1]));
                status = Assert.Single(tries.OfType<string>());
                Assert.Equal(status, Assert.Single((await Store().GetAsync(default)).Ideas).Status);
            }
        }
        finally { await done.CancelAsync(); }
        await screen;

        Task<string?> Change(RadarStore store, string next) => Task.Run(async () =>
        {
            try { return await store.SetStatusAsync("clipes", "ideia", new(status, next), default); }
            catch (RadarConflictException) { return null; }
        });
    }

    private RadarResearch Research(string mode) => new("clipforge.radar-research", 1, Guid.NewGuid(), mode, date,
        "BR", "pt-BR", "Recorte", "Resumo para teste",
        [new RadarEvidence("busca", "youtube", "https://www.youtube.com/results?search_query=clipforge",
            "7d", date.AddMinutes(-1), "Busca de teste", "observed", "Trecho de teste", Capture: "series.csv")],
        [new RadarIdea("ideia", "Tema", ["busca"], "Público", "Ideia", "Título", "Gancho", "Formato", "low",
            "today", new(27, 24, 17, 13, 7), "Justificativa", "Rascunho")],
        [new RadarCapture("series.csv", "official-export", Encoding.UTF8.GetBytes("data,contagem\r\n2026-12-05,3\r\n"))]);

    private static byte[] Serialize(RadarResearch research) =>
        JsonSerializer.SerializeToUtf8Bytes(research, Json);

    public void Dispose()
    {
        if (Directory.Exists(root)) Directory.Delete(root, recursive: true);
    }
}

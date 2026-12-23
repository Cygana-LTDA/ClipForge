using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace ClipForge.Api.Tests;

public sealed class EditorActivityTests : IAsyncLifetime
{
    private const string PreviousMigration = "20261211110332_AddNarrationTranscripts";
    private readonly DirectoryInfo _root = Directory.CreateTempSubdirectory("clipforge-activity-");
    private readonly Guid _project = Guid.NewGuid(), _agent = Guid.NewGuid(), _person = Guid.NewGuid(), _old = Guid.NewGuid();
    private Factory _factory = null!;

    [Fact]
    public async Task RecordsBatchesOnceAndReportsBothReadingsAsJsonAndText()
    {
        await SeedAsync();
        await using var app = await StartAsync();
        using var client = new HttpClient { BaseAddress = new(app.Urls.Single()) };
        var session = Guid.NewGuid();
        var now = DateTimeOffset.UtcNow.AddMinutes(-10);
        object[] first = [Event(0, now), Event(1, now.AddSeconds(30), "command", "trim", _agent), Event(2, now.AddSeconds(31), "command", "zoom", _person)];
        Assert.Equal(new(session, 3, 0), await RecordAsync(first));
        // The browser got no answer and resends the batch with one more event.
        Assert.Equal(new(session, 1, 3), await RecordAsync([.. first, Event(3, now.AddSeconds(200), "command", "delete", _old)]));

        var report = await client.GetFromJsonAsync<EditorActivityReport>($"/api/editor-activity/report?surface=sequence&projectId={_project}");
        Assert.Equal((31d, 169d, 3, 1, 1), (report!.Totals.ActiveSeconds, report.Totals.IdleSeconds, report.Totals.Commands,
            report.Totals.Interventions, report.Totals.CommandsOnUnknownOrigin));
        Assert.Equal(200, (await client.GetFromJsonAsync<EditorActivityReport>(
            $"/api/editor-activity/report?surface=sequence&projectId={_project}&idleSeconds=300"))!.Totals.ActiveSeconds);
        var text = await client.GetStringAsync($"/api/editor-activity/report?surface=sequence&projectId={_project}&format=text");
        Assert.Contains("ativo 00:00:31 · ocioso 00:02:49", text);
        Assert.Contains("3 comandos · 1 intervenções", text);
        Assert.Contains("(origem: agente)", text);

        // Same number, different content: a client bug must not rewrite history.
        Assert.Equal(HttpStatusCode.Conflict, (await PostAsync(Batch([Event(0, now.AddSeconds(1))]))).StatusCode);
        Assert.Equal(HttpStatusCode.Conflict, (await PostAsync(Batch([Event(9, now)], surface: "timeline", project: await AddProductionAsync()))).StatusCode);

        async Task<EditorActivityReceipt?> RecordAsync(object[] events)
        {
            var response = await PostAsync(Batch(events));
            Assert.Equal(HttpStatusCode.OK, response.StatusCode);
            return await response.Content.ReadFromJsonAsync<EditorActivityReceipt>();
        }

        Task<HttpResponseMessage> PostAsync(object body) => client.PostAsJsonAsync("/api/editor-activity/events", body);
        object Batch(object[] events, string surface = "sequence", Guid? project = null) => new
        {
            contract = "clipforge.editor-activity-events", version = 1, sessionId = session, surface, projectId = project ?? _project, events,
        };
    }

    [Fact]
    public async Task RefusesContentUnknownCommandsAndForeignRevisionsWithoutPartialWrites()
    {
        await SeedAsync();
        await using var app = await StartAsync();
        using var client = new HttpClient { BaseAddress = new(app.Urls.Single()) };
        var now = DateTimeOffset.UtcNow;
        await RefuseAsync("invalid_json", new { sequence = 1, at = now, kind = "interaction", text = "o que a pessoa digitou" });
        await RefuseAsync("invalid_activity_event", Event(1, now, "command", "texto livre"));
        await RefuseAsync("invalid_activity_event", Event(1, now, "command", "scene-crop"));
        await RefuseAsync("invalid_activity_event", Event(1, now, "keystroke"));
        await RefuseAsync("activity_revision_not_found", Event(1, now, revision: Guid.NewGuid()));
        await RefuseAsync("invalid_activity_time", Event(1, now.AddHours(1)));
        await RefuseAsync("invalid_activity_events", Event(0, now));
        await using (var db = _factory.CreateDbContext()) Assert.Empty(await db.Set<EditorActivityEventRow>().ToListAsync());

        Assert.Equal(HttpStatusCode.NotFound, (await client.GetAsync($"/api/editor-activity/report?surface=sequence&projectId={Guid.NewGuid()}")).StatusCode);
        Assert.Equal(HttpStatusCode.BadRequest, (await client.GetAsync($"/api/editor-activity/report?surface=screen&projectId={_project}")).StatusCode);
        Assert.Equal(HttpStatusCode.BadRequest, (await client.GetAsync($"/api/editor-activity/report?surface=sequence&projectId={_project}&idleSeconds=1")).StatusCode);

        // Event 0 is valid in every batch, so a refusal also proves that nothing of the batch was kept.
        async Task RefuseAsync(string code, object invalid)
        {
            var response = await client.PostAsJsonAsync("/api/editor-activity/events", new
            {
                contract = "clipforge.editor-activity-events", version = 1, sessionId = Guid.NewGuid(), surface = "sequence", projectId = _project,
                events = new[] { Event(0, now), invalid },
            });
            Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
            Assert.Equal(code, (await response.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("code").GetString());
        }
    }

    [Fact]
    public async Task TimelineOriginComesFromTheAuditedActorAndActivityLeavesWithItsProject()
    {
        await SeedAsync();
        var production = await AddProductionAsync();
        Guid agent = Guid.NewGuid(), person = Guid.NewGuid();
        await using (var db = _factory.CreateDbContext())
        {
            // Only the revision and its audit matter here; the narration and script behind them are left out.
            await db.Database.OpenConnectionAsync();
            await db.Database.ExecuteSqlRawAsync("PRAGMA foreign_keys = OFF");
            foreach (var (id, number, run) in new[] { (agent, 1, "run-1"), (person, 2, null) })
            {
                db.Add(new TimelineRevision { Id = id, ProductionProjectId = production, Number = number, DocumentJson = "{}", DocumentSha256 = "" });
                db.Add(new TimelineOperation { ProductionProjectId = production, RevisionId = id, IdempotencyKey = $"{id}", Fingerprint = "",
                    Action = "create_timeline_revision", RequestId = $"{id}", AgentRunId = run });
            }
            await db.SaveChangesAsync();
        }
        var service = Service();
        var now = DateTimeOffset.UtcNow.AddMinutes(-1);
        await service.RecordAsync(new("clipforge.editor-activity-events", 1, Guid.NewGuid(), "timeline", production,
            [new(0, now, "command", "scene-crop", agent), new(1, now, "command", "scene-crop", person)]), default);
        var report = await service.ReportAsync("timeline", production, null, default);
        Assert.Equal((2, 1), (report.Totals.Commands, report.Totals.Interventions));

        await service.RecordAsync(new("clipforge.editor-activity-events", 1, Guid.NewGuid(), "sequence", _project,
            [new(0, now, "command", "trim", _agent)]), default);
        await using var check = _factory.CreateDbContext();
        await check.Projects.Where(row => row.Id == _project).ExecuteDeleteAsync();
        Assert.Equal("timeline", (await check.Set<EditorActivitySessionRow>().SingleAsync()).Surface);
        Assert.Equal(2, await check.Set<EditorActivityEventRow>().CountAsync());
    }

    [Fact]
    public async Task ClipOriginComesFromWhoSavedTheRevisionAcrossTheClipsOfTheProject()
    {
        await SeedAsync();
        Guid first = Guid.NewGuid(), second = Guid.NewGuid(), third = Guid.NewGuid(), foreign = Guid.NewGuid(), other = Guid.NewGuid();
        await using (var db = _factory.CreateDbContext())
        {
            db.Projects.Add(new() { Id = other, Name = "Outro", OriginalFileName = "b.mp4", SourcePath = "b.mp4", DurationSeconds = 10 });
            foreach (var (id, project, number) in new[] { (first, _project, 1), (second, _project, 2), (third, _project, 3), (foreign, other, 1) })
                db.Clips.Add(new() { Id = id, ProjectId = project, SequenceNumber = number, Title = "Corte", StartSeconds = 0, EndSeconds = 1,
                    ProductionKey = id == second ? "lote-de-agente" : null });
            await db.SaveChangesAsync();
        }
        var edits = new ClipForge.Api.Services.EditRevisionService(_factory);
        var document = (await edits.GetCurrentAsync(first, default)).Document;
        var agent = (await edits.CreateAsync(first, new(null, document), default)).Id!.Value;
        var person = (await edits.CreateAsync(second, new(null, document), default, EditorActivityService.EditorClient)).Id!.Value;
        var old = Guid.NewGuid();
        await using (var db = _factory.CreateDbContext())
        {
            db.EditRevisions.Add(new() { Id = old, ClipId = second, ParentRevisionId = person, RevisionNumber = 2, DocumentJson = "{}" });
            await db.SaveChangesAsync();
        }
        var outside = (await edits.CreateAsync(foreign, new(null, document), default)).Id!.Value;

        var service = Service();
        var now = DateTimeOffset.UtcNow.AddMinutes(-1);
        await service.RecordAsync(Batch(new(0, now, "command", "clip-captions", agent), new(1, now, "command", "undo", agent),
            new(2, now, "command", "save-version", agent), new(3, now, "command", "clip-cut", person), new(4, now, "command", "clip-audio", old),
            new(5, now, "command", "clip-layout"),
            // Before the first save the cut itself is what was edited: made by an agent's batch, and by nobody on record.
            new(6, now, "command", "clip-cut", second), new(7, now, "command", "clip-cut", third)), default);
        var report = await service.ReportAsync("clip", _project, null, default);
        // Rendering an agent's cut again unchanged is a command; editing it or leaving it for another version is an intervention.
        Assert.Equal((8, 3, 3, 1), (report.Totals.Commands, report.Totals.Interventions, report.Totals.CommandsOnUnknownOrigin, report.Totals.Undos));
        Assert.Equal(0, (await service.ReportAsync("sequence", _project, null, default)).Totals.Commands);
        // Both clips have a revision 1, so the text also carries the identifier.
        var text = EditorActivityService.ToText(report);
        Assert.Contains("editor de corte", text);
        Assert.Contains($"Revisão 1 [{agent.ToString()[..8]}] (origem: agente)", text);
        Assert.Contains($"Revisão 1 [{person.ToString()[..8]}] (origem: pessoa)", text);
        Assert.Contains($"Corte original [{second.ToString()[..8]}] (origem: agente)", text);
        Assert.Contains($"Corte original [{third.ToString()[..8]}] (origem: desconhecida)", text);

        foreach (var stranger in new[] { outside, foreign })
        {
            var refused = await Assert.ThrowsAsync<ClipForge.Api.Services.Production.ProductionRequestException>(() =>
                service.RecordAsync(Batch(new EditorActivityEventInput(0, now, "command", "clip-cut", stranger)), default));
            Assert.Equal("activity_revision_not_found", refused.Code);
        }

        EditorActivityEventsRequest Batch(params EditorActivityEventInput[] events) =>
            new("clipforge.editor-activity-events", 1, Guid.NewGuid(), "clip", _project, events);
    }

    [Fact]
    public async Task ExistingDatabaseIsBackedUpAndVerifiedBeforeTheMigration()
    {
        var now = new DateTimeOffset(2026, 12, 21, 10, 0, 0, TimeSpan.Zero);
        await using (var db = _factory.CreateDbContext())
        {
            await db.GetService<IMigrator>().MigrateAsync(PreviousMigration);
            await db.Database.ExecuteSqlRawAsync("PRAGMA journal_mode = WAL");
            // Plain SQL: the model of today has columns this old database does not have yet.
            await db.Database.ExecuteSqlAsync($"""
                INSERT INTO Projects (Id, Name, OriginalFileName, SourcePath, DurationSeconds, Width, Height, Fps, VideoCodec, HasAudio, FileSizeBytes,
                    OriginalCreator, SourceReference, AuthorizationType, AuthorizationNotes, CreatedAt)
                VALUES ({_project}, 'Projeto antigo', 'a.mp4', 'a.mp4', 1.0, 0, 0, 0.0, '', 0, 0, '', '', '', '', {now})
                """);
        }
        string? backup;
        await using (var db = _factory.CreateDbContext()) backup = await DatabaseUpgrade.ApplyAsync(db, now, default);
        Assert.StartsWith("clipforge-before-", Path.GetFileName(backup));
        Assert.EndsWith("_AddEditorActivity-20261221-100000.db", backup!);
        // One self-contained file: the copy doesn't depend on a WAL left next to it.
        Assert.Equal([Path.GetFileName(backup)], Directory.GetFiles(Path.GetDirectoryName(backup)!).Select(Path.GetFileName));
        await using (var copy = new SqliteConnection($"Data Source={backup};Mode=ReadOnly;Pooling=False"))
        {
            await copy.OpenAsync();
            await using var command = copy.CreateCommand();
            command.CommandText = "SELECT (SELECT Name FROM Projects) || ':' || (SELECT COUNT(*) FROM sqlite_master WHERE name = 'EditorActivityEvents')";
            Assert.Equal("Projeto antigo:0", await command.ExecuteScalarAsync());
        }

        await using (var db = _factory.CreateDbContext())
        {
            Assert.Null(await DatabaseUpgrade.ApplyAsync(db, now, default));
            Assert.Equal("Projeto antigo", (await db.Projects.SingleAsync()).Name);
        }

        await using var fresh = new Factory(Path.Combine(_root.FullName, "novo", "clipforge.db")).CreateDbContext();
        Assert.Null(await DatabaseUpgrade.ApplyAsync(fresh, now, default));
        Assert.False(Directory.Exists(Path.Combine(_root.FullName, "novo", "backups")));
    }

    [Fact]
    public async Task AFailedBackupStopsTheMigration()
    {
        var now = new DateTimeOffset(2026, 12, 21, 10, 0, 0, TimeSpan.Zero);
        await using var db = _factory.CreateDbContext();
        await db.GetService<IMigrator>().MigrateAsync(PreviousMigration);
        // A file where the backup folder should be: the copy can't be written.
        await File.WriteAllTextAsync(Path.Combine(_root.FullName, "backups"), "");
        await Assert.ThrowsAnyAsync<IOException>(() => DatabaseUpgrade.ApplyAsync(db, now, default));
        // Nothing ran: the database is still at the old migration and every later one is pending, whatever they are today.
        Assert.Equal(PreviousMigration, (await db.Database.GetAppliedMigrationsAsync()).Last());
        var later = db.Database.GetMigrations().SkipWhile(name => name != PreviousMigration).Skip(1).ToArray();
        Assert.NotEmpty(later);
        Assert.Equal(later, await db.Database.GetPendingMigrationsAsync());
    }

    public Task InitializeAsync()
    {
        _factory = new(Path.Combine(_root.FullName, "clipforge.db"));
        return Task.CompletedTask;
    }

    public Task DisposeAsync()
    {
        _root.Delete(recursive: true);
        return Task.CompletedTask;
    }

    private EditorActivityService Service() =>
        new(_factory, new Microsoft.Extensions.Configuration.ConfigurationBuilder().Build(), TimeProvider.System);

    private async Task SeedAsync()
    {
        await using (var db = _factory.CreateDbContext()) await db.Database.MigrateAsync();
        await SeedProjectAsync();
        await using var seed = _factory.CreateDbContext();
        var sequence = new EditingSequence { Id = Guid.NewGuid(), ProjectId = _project, CurrentRevisionId = _person };
        string?[] clients = [null, "api", "editor"];
        Guid[] ids = [_old, _agent, _person];
        for (var i = 0; i < ids.Length; i++)
            sequence.Revisions.Add(new() { Id = ids[i], RequestId = Guid.NewGuid(), Number = i + 1, Name = "v", DocumentJson = "{}", Client = clients[i] });
        seed.EditingSequences.Add(sequence);
        await seed.SaveChangesAsync();
    }

    private async Task SeedProjectAsync()
    {
        await using var db = _factory.CreateDbContext();
        db.Projects.Add(new() { Id = _project, Name = "Projeto antigo", OriginalFileName = "a.mp4", SourcePath = "a.mp4", DurationSeconds = 1 });
        await db.SaveChangesAsync();
    }

    private async Task<Guid> AddProductionAsync()
    {
        await using var db = _factory.CreateDbContext();
        var project = new ProductionProject { Id = Guid.NewGuid(), Status = "draft" };
        db.ProductionProjects.Add(project);
        await db.SaveChangesAsync();
        return project.Id;
    }

    private static object Event(int sequence, DateTimeOffset at, string kind = "interaction", string? command = null, Guid? revision = null) =>
        new { sequence, at, kind, command, revisionId = revision };

    private async Task<WebApplication> StartAsync()
    {
        var builder = WebApplication.CreateBuilder(new WebApplicationOptions { ContentRootPath = _root.FullName, EnvironmentName = "Testing" });
        builder.WebHost.UseUrls("http://127.0.0.1:0");
        builder.Logging.ClearProviders();
        builder.Services.AddSingleton<IDbContextFactory<AppDbContext>>(_factory);
        builder.Services.AddSingleton(TimeProvider.System);
        builder.Services.AddSingleton<EditorActivityService>();
        var app = builder.Build();
        app.MapEditorActivity();
        await app.StartAsync();
        return app;
    }

    private sealed class Factory(string path) : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext() => new(new DbContextOptionsBuilder<AppDbContext>()
            .UseSqlite(new SqliteConnectionStringBuilder { DataSource = path, Pooling = false }.ToString()).Options);
    }
}

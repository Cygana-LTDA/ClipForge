using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

public sealed class EditingSequenceTests : IAsyncLifetime
{
    private readonly string _root = Path.Combine(Path.GetTempPath(), $"clipforge-sequence-{Guid.NewGuid():N}");
    private readonly ProcessRunner _runner = new(NullLogger<ProcessRunner>.Instance);

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task MigratesExistingCutAndReopensBranchedSequenceWithRealMedia(bool variable)
    {
        var sourcePath = Path.Combine(_root, "source.mp4");
        var args = new List<string> { "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=160x96:rate=30:duration=1.2",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100:duration=1.2" };
        if (variable) args.AddRange(["-vf", "select='not(mod(n,3))+not(mod(n,5))'", "-fps_mode", "vfr"]);
        args.AddRange(["-c:v", "libx264", "-threads", "1", "-c:a", "aac", sourcePath]);
        await _runner.RunAsync("ffmpeg", args, default);
        var probe = await _runner.RunAsync("ffprobe", ["-v", "error", "-select_streams", "v:0", "-show_entries",
            "frame=best_effort_timestamp", "-of", "json", sourcePath], default);
        using var probeJson = JsonDocument.Parse(probe.StandardOutput);
        var pts = probeJson.RootElement.GetProperty("frames").EnumerateArray()
            .Select(f => f.GetProperty("best_effort_timestamp").GetInt64()).ToArray();
        Assert.Equal(variable, pts.Zip(pts.Skip(1), (a, b) => b - a).Distinct().Count() > 1);
        var sourceHash = Hash(sourcePath);
        var transcriptPath = Path.Combine(_root, "transcript.json");
        await File.WriteAllTextAsync(transcriptPath, "{\"words\":[{\"start\":0.11,\"end\":0.4,\"word\":\"original\"}]}");
        var transcriptHash = Hash(transcriptPath);
        var factory = new Factory(Path.Combine(_root, "legacy.db"));
        var projectId = Guid.NewGuid();
        var clipId = Guid.NewGuid();
        var transcriptId = Guid.NewGuid();
        var originalEditId = Guid.NewGuid();
        var candidateId = Guid.NewGuid();
        var edit = new EditDocument(1, .11, .81, new(), new(), new(true, [new("c1", .02, .31, "Legenda histórica")], "clean"));
        var editJson = JsonSerializer.Serialize(edit, new JsonSerializerOptions(JsonSerializerDefaults.Web));
        await using (var db = factory.CreateDbContext())
        {
            var migrations = db.Database.GetMigrations().ToArray();
            await db.GetService<IMigrator>().MigrateAsync(migrations[^2]);
            db.Projects.Add(new() { Id = projectId, Name = "Legado", OriginalFileName = "source.mp4", SourcePath = sourcePath, DurationSeconds = 1.2 });
            db.TranscriptRevisions.Add(new() { Id = transcriptId, ProjectId = projectId, IsCurrent = true, IsWordAnalysisCompatible = true,
                SourceFingerprint = sourceHash, ContentHash = transcriptHash, JsonPath = transcriptPath });
            db.Clips.Add(new() { Id = clipId, ProjectId = projectId, Title = "Histórico", StartSeconds = .11, EndSeconds = .81, SubtitlesEnabled = true });
            db.EditRevisions.Add(new() { Id = originalEditId, ClipId = clipId, RevisionNumber = 1, DocumentJson = editJson });
            var runId = Guid.NewGuid();
            db.AnalysisRuns.Add(new() { Id = runId, ProjectId = projectId, TranscriptRevisionId = transcriptId });
            db.ClipCandidates.Add(new() { Id = candidateId, AnalysisRunId = runId, TranscriptRevisionId = transcriptId,
                PromotedClipId = clipId, StartWordIndex = 0, EndWordIndex = 0 });
            await db.SaveChangesAsync();
            await db.Clips.ExecuteUpdateAsync(change => change.SetProperty(c => c.CurrentEditRevisionId, originalEditId));
            await db.Database.MigrateAsync();
        }

        var service = new SequenceService(factory, new(_runner), TimeProvider.System);
        Assert.Empty((await service.GetStateAsync(projectId, default)).History);
        var original = await service.SaveAsync(projectId, new(Guid.NewGuid(), null, "Original", [new(Guid.NewGuid(), null)]), default);
        Assert.Equal(sourceHash, original.Document.Source.Sha256);
        Assert.Equal(transcriptId, Assert.Single(original.Document.Segments).Transcript!.RevisionId);
        Assert.Contains(original.Document.Source.Streams, s => s.Kind == "audio" && s.SampleRate == 44_100);
        Assert.Equal(48_000, original.Document.AudioSampleRate);
        var segmentId = Guid.NewGuid();
        var request = new SaveSequenceRequest(Guid.NewGuid(), original.Revision.Id, "Montagem", [new(segmentId, originalEditId), new(Guid.NewGuid(), originalEditId)]);
        var assembled = await service.SaveAsync(projectId, request, default);
        Assert.Equal(42, assembled.Document.DurationFrames);
        var firstVideo = assembled.Document.Tracks[0].Items[0];
        var nativeClock = original.Document.Source.Streams.Single(s => s.Kind == "video").TimeBase;
        Assert.Equal((long)decimal.Ceiling(.11m * nativeClock.Denominator / nativeClock.Numerator), firstVideo.Source!.StartPts);
        Assert.Equal("Legenda histórica", assembled.Document.Tracks[2].Items[0].Text);
        Assert.Equal(candidateId, assembled.Document.Segments[0].Transcript!.CandidateId);

        var clipEdits = new EditRevisionService(factory);
        var next = await clipEdits.CreateAsync(clipId, new(originalEditId,
            edit with { Captions = edit.Captions with { Cues = [new("c1", .02, .31, "Legenda nova")] } }), default);
        var reopened = new SequenceService(new Factory(factory.Path), new(_runner), TimeProvider.System);
        Assert.Equal(assembled.Revision.Id, (await reopened.GetStateAsync(projectId, default)).CurrentRevisionId);
        Assert.Equal(assembled.Revision.Id, (await reopened.SaveAsync(projectId, request, default)).Revision.Id);
        await Assert.ThrowsAsync<SequenceConflictException>(() => reopened.SaveAsync(projectId, request with { Name = "Mudou" }, default));
        await Assert.ThrowsAsync<SequenceConflictException>(() => reopened.SaveAsync(projectId, request with { RequestId = Guid.NewGuid() }, default));
        Assert.Equal("Legenda histórica", (await reopened.GetRevisionAsync(projectId, assembled.Revision.Id, default)).Document.Tracks[2].Items[0].Text);
        await reopened.SelectAsync(projectId, new(original.Revision.Id, assembled.Revision.Id), default);
        var branch = await reopened.SaveAsync(projectId, new(Guid.NewGuid(), original.Revision.Id, "Ramo", [new(segmentId, next.Id)]), default);
        Assert.Equal(firstVideo.Id, branch.Document.Tracks[0].Items[0].Id);
        Assert.Equal("Legenda nova", branch.Document.Tracks[2].Items[0].Text);
        Assert.Equal(new[] { 3, 2, 1 }, (await reopened.GetStateAsync(projectId, default)).History.Select(r => r.Number));
        await reopened.SelectAsync(projectId, new(assembled.Revision.Id, branch.Revision.Id), default);

        await using var verification = factory.CreateDbContext();
        Assert.Equal(assembled.Revision.Id, (await reopened.GetStateAsync(projectId, default)).CurrentRevisionId);
        Assert.Equal(next.Id, (await verification.Clips.SingleAsync()).CurrentEditRevisionId);
        Assert.Equal(editJson, (await verification.EditRevisions.SingleAsync(r => r.Id == originalEditId)).DocumentJson);
        Assert.Equal(transcriptHash, (await verification.TranscriptRevisions.SingleAsync()).ContentHash);
        Assert.Equal(transcriptHash, Hash(transcriptPath));
        Assert.Equal(sourceHash, Hash(sourcePath));
    }

    private static string Hash(string path) => Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(path)));

    public Task InitializeAsync()
    {
        Directory.CreateDirectory(_root);
        return Task.CompletedTask;
    }

    public Task DisposeAsync()
    {
        Directory.Delete(_root, recursive: true);
        return Task.CompletedTask;
    }

    private sealed class Factory(string path) : IDbContextFactory<AppDbContext>
    {
        public string Path => path;
        public AppDbContext CreateDbContext() => new(new DbContextOptionsBuilder<AppDbContext>()
            .UseSqlite(new SqliteConnectionStringBuilder { DataSource = path, Pooling = false }.ToString()).Options);
    }
}

using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using ClipForge.Core.Transcripts;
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
        await File.WriteAllTextAsync(transcriptPath, """
            {"duration":1.2,"wordTimestamps":true,"segments":[{"start":0.11,"end":0.75,"text":"primeira segunda terceira",
            "words":[{"start":0.11,"end":0.2,"text":"primeira"},{"start":0.31,"end":0.46,"text":"segunda"},
            {"start":0.61,"end":0.75,"text":"terceira"}]}]}
            """);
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
            await db.GetService<IMigrator>().MigrateAsync("20261201124227_AddVerticalAdMusicJobs");
            // Projects, Clips and EditRevisions are written as SQL: today's model has columns (KeptSourceJson, AppearanceJson, Client)
            // that this old schema does not.
            await db.Database.ExecuteSqlAsync($"""
                INSERT INTO Projects (Id, Name, OriginalFileName, SourcePath, DurationSeconds, Width, Height, Fps, VideoCodec, HasAudio, FileSizeBytes,
                    OriginalCreator, SourceReference, AuthorizationType, AuthorizationNotes, CreatedAt)
                VALUES ({projectId}, 'Legado', 'source.mp4', {sourcePath}, 1.2, 0, 0, 0.0, '', 0, 0, '', '', '', '', {DateTimeOffset.UtcNow})
                """);
            db.TranscriptRevisions.Add(new() { Id = transcriptId, ProjectId = projectId, IsCurrent = true, IsWordAnalysisCompatible = true,
                SourceFingerprint = sourceHash, ContentHash = transcriptHash, JsonPath = transcriptPath, DurationSeconds = 1.2, WordCount = 3 });
            await db.SaveChangesAsync();
            await db.Database.ExecuteSqlAsync($"""
                INSERT INTO Clips (Id, ProjectId, SequenceNumber, Title, Description, CaptionStyle, CaptionStyleOptionsJson,
                    StartSeconds, EndSeconds, SubtitlesEnabled, Status, CreatedAt)
                VALUES ({clipId}, {projectId}, 0, 'Histórico', '', 'karaoke', {"{}"}, .11, .81, 1, 'draft', {DateTimeOffset.UtcNow})
                """);
            var runId = Guid.NewGuid();
            db.AnalysisRuns.Add(new() { Id = runId, ProjectId = projectId, TranscriptRevisionId = transcriptId });
            db.ClipCandidates.Add(new() { Id = candidateId, AnalysisRunId = runId, TranscriptRevisionId = transcriptId,
                PromotedClipId = clipId, StartWordIndex = 0, EndWordIndex = 0 });
            await db.SaveChangesAsync();
            await db.Database.ExecuteSqlAsync($"""
                INSERT INTO EditRevisions (Id, ClipId, RevisionNumber, DocumentSchemaVersion, DocumentJson, CreatedAt)
                VALUES ({originalEditId}, {clipId}, 1, 1, {editJson}, {DateTimeOffset.UtcNow})
                """);
            await db.Clips.ExecuteUpdateAsync(change => change.SetProperty(c => c.CurrentEditRevisionId, originalEditId));
            await db.GetService<IMigrator>().MigrateAsync("20261205200707_AddEditingSequences");
        }

        await using (var db = factory.CreateDbContext()) await db.Database.MigrateAsync();

        var service = OpenService(factory);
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
        var reopened = OpenService(new Factory(factory.Path));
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

        // The only removed columns are null in phase A history. Exercise reapplying the
        // phase B migration to a database containing those v1 rows and the current pointer.
        await using (var db = factory.CreateDbContext())
        {
            await db.GetService<IMigrator>().MigrateAsync("20261205200707_AddEditingSequences");
            await db.Database.MigrateAsync();
        }

        await using var verification = factory.CreateDbContext();
        Assert.Equal(assembled.Revision.Id, (await reopened.GetStateAsync(projectId, default)).CurrentRevisionId);
        Assert.Equal(next.Id, (await verification.Clips.SingleAsync()).CurrentEditRevisionId);
        Assert.Equal(editJson, (await verification.EditRevisions.SingleAsync(r => r.Id == originalEditId)).DocumentJson);
        Assert.Equal(transcriptHash, (await verification.TranscriptRevisions.SingleAsync()).ContentHash);
        Assert.Equal(transcriptHash, Hash(transcriptPath));
        Assert.Equal(sourceHash, Hash(sourcePath));

        var words = await reopened.GetAssemblyWordsAsync(projectId, assembled.Revision.Id, transcriptId, 1, 1, default);
        Assert.Equal("segunda", Assert.Single(words.Words).Text);
        var right = Guid.NewGuid();
        var second = assembled.Document.Segments[1].Id;
        var insert = Guid.NewGuid();
        var commands = new AssemblyOperation[]
        {
            new SplitSegment(segmentId, right, 9), new DeleteSegment(second, "keep"),
            new MoveSegment(right, 26), new TrimSegment(right, null, null, new(transcriptId, transcriptHash, 2, 2), "keep"),
            new InsertSegment(insert, null, 10, "gap", new(transcriptId, transcriptHash, 0, 0)),
            new AddTrack("audio-alt", "audio", "Áudio alternativo"), new RouteSegment(right, "audio", "audio-alt"),
            new SetFade(right, "audio", 1, 2), new PutCaption(insert, "added", 0, 2, "Primeira fala"),
            new SetCaptions(segmentId, false)
        };
        var batch = Batch(assembled.Revision.Id, commands);
        var stateBefore = await reopened.GetStateAsync(projectId, default);
        var preview = await reopened.AssembleAsync(projectId, batch, dryRun: true, default);
        Assert.Null(preview.Revision);
        Assert.Equal(stateBefore.CurrentRevisionId, (await reopened.GetStateAsync(projectId, default)).CurrentRevisionId);
        var invalid = batch with { Operations = [.. commands, new MoveSegment(insert, 0)] };
        var error = await Assert.ThrowsAsync<AssemblyOperationException>(() => reopened.AssembleAsync(projectId, invalid, false, default));
        Assert.Equal(commands.Length, error.Index);
        Assert.Equal(stateBefore.History.Count, (await reopened.GetStateAsync(projectId, default)).History.Count);
        Assert.Equal(transcriptHash, Hash(transcriptPath));
        Assert.Equal(sourceHash, Hash(sourcePath));

        var applied = await reopened.AssembleAsync(projectId, batch, dryRun: false, default);
        Assert.Equal(JsonSerializer.Serialize(preview.Document), JsonSerializer.Serialize(applied.Document));
        Assert.Equal(JsonSerializer.Serialize(preview.Diff), JsonSerializer.Serialize(applied.Diff));
        Assert.Equal(2, applied.Document.Version);
        Assert.Equal(42, applied.Document.DurationFrames);
        var trimmed = Assert.Single(applied.Document.Assembly!.Segments, s => s.Input.Id == right);
        Assert.Equal((.61m, .75m), (trimmed.Input.StartSeconds, trimmed.Input.EndSeconds));
        Assert.Equal(2, trimmed.WordSelection!.StartWordIndex);
        Assert.Equal(new AssemblyFade(1, 2), trimmed.Audio!.Fade);
        Assert.Equal("Primeira fala", Assert.Single(applied.Document.Tracks.Single(t => t.Kind == "captions").Items).Text);
        var mapped = Assert.Single(applied.Document.Tracks.Single(t => t.Id == "audio-alt").Items);
        Assert.Equal(trimmed.StartFrame * 1600, mapped.Start);
        Assert.Equal(6_720, mapped.End - mapped.Start);

        var newService = OpenService(new Factory(factory.Path));
        var reread = await newService.GetRevisionAsync(projectId, applied.Revision!.Id, default);
        Assert.Equal(JsonSerializer.Serialize(applied.Document), JsonSerializer.Serialize(reread.Document));
        Assert.Equal(applied.Revision.Id, (await newService.AssembleAsync(projectId, batch, false, default)).Revision!.Id);
        await Assert.ThrowsAsync<SequenceConflictException>(() => newService.AssembleAsync(projectId, batch with { Name = "Outra" }, false, default));
        await Assert.ThrowsAsync<SequenceConflictException>(() => newService.AssembleAsync(projectId, batch with { RequestId = Guid.NewGuid() }, false, default));
        await Assert.ThrowsAsync<SequenceConflictException>(() => reopened.SaveAsync(projectId,
            new(batch.RequestId, assembled.Revision.Id, batch.Name, [new(segmentId, originalEditId)]), default));
        await Assert.ThrowsAsync<AssemblyOperationException>(() => newService.AssembleAsync(projectId, Batch(applied.Revision.Id,
            new TrimSegment(right, null, null, new(transcriptId, "hash incorreto", 2, 2), "keep")), false, default));

        var undo = Batch(applied.Revision.Id, new UndoAssembly());
        var undone = await newService.AssembleAsync(projectId, undo, false, default);
        Assert.Equal(assembled.Revision.Id, undone.Revision!.RestoredFromRevisionId);
        Assert.Equal(assembled.Document.Tracks.SelectMany(t => t.Items), undone.Document.Tracks.SelectMany(t => t.Items));
        var undoneAgain = await newService.AssembleAsync(projectId, Batch(undone.Revision.Id, new UndoAssembly()), false, default);
        Assert.Equal(original.Revision.Id, undoneAgain.Revision!.RestoredFromRevisionId);
        Assert.Equal(undone.Revision.Id, (await newService.AssembleAsync(projectId, undo, false, default)).Revision!.Id);
        Assert.Equal(undoneAgain.Revision.Id, (await newService.GetStateAsync(projectId, default)).CurrentRevisionId);
        Assert.Equal(1, (await newService.GetRevisionAsync(projectId, assembled.Revision.Id, default)).Document.Version);

        var redo = Batch(undoneAgain.Revision.Id, new RedoAssembly());
        var redone = await newService.AssembleAsync(projectId, redo, false, default);
        Assert.Equal(assembled.Revision.Id, redone.Revision!.RestoredFromRevisionId);
        // Another program, opened again, still knows what there is to redo.
        var last = await OpenService(new Factory(factory.Path)).AssembleAsync(projectId, Batch(redone.Revision.Id, new RedoAssembly()), false, default);
        Assert.Equal(applied.Revision.Id, last.Revision!.RestoredFromRevisionId);
        Assert.Equal(JsonSerializer.Serialize(applied.Document), JsonSerializer.Serialize(last.Document));
        Assert.Equal(redone.Revision.Id, (await newService.AssembleAsync(projectId, redo, false, default)).Revision!.Id);
        var nothing = await Assert.ThrowsAsync<AssemblyOperationException>(() => newService.AssembleAsync(projectId, Batch(last.Revision.Id, new RedoAssembly()), false, default));
        Assert.Equal("Não há nada para refazer nesta versão.", nothing.Message);
        await newService.SelectAsync(projectId, new(undoneAgain.Revision.Id, last.Revision.Id), default);
        Assert.Equal(transcriptHash, Hash(transcriptPath));
        Assert.Equal(sourceHash, Hash(sourcePath));

        var concurrent = Batch(undoneAgain.Revision.Id,
            new MoveSegment(original.Document.Segments[0].Id, 1));
        var deliveries = await Task.WhenAll(newService.AssembleAsync(projectId, concurrent, false, default),
            reopened.AssembleAsync(projectId, concurrent, false, default));
        Assert.Equal(deliveries[0].Revision!.Id, deliveries[1].Revision!.Id);
        Assert.Equal(9, (await newService.GetStateAsync(projectId, default)).History.Count);

        // Force a persistence error during pointer update, after the plan has been validated.
        await verification.Database.ExecuteSqlRawAsync("""
            CREATE TRIGGER RejectSequencePointer BEFORE UPDATE OF CurrentRevisionId ON EditingSequences
            BEGIN
              SELECT RAISE(ABORT, 'test failure');
            END;
            """);
        var finalId = deliveries[0].Revision!.Id;
        var failing = Batch(finalId, new MoveSegment(original.Document.Segments[0].Id, 2));
        await Assert.ThrowsAsync<DbUpdateException>(() => newService.AssembleAsync(projectId, failing, false, default));
        var intact = await newService.GetStateAsync(projectId, default);
        Assert.Equal(finalId, intact.CurrentRevisionId);
        Assert.Equal(9, intact.History.Count);
        Assert.Equal(transcriptHash, Hash(transcriptPath));
        Assert.Equal(sourceHash, Hash(sourcePath));
    }

    [Theory]
    [InlineData("""{"op":"move","segmentId":"b674d36e-b910-4aaf-8c45-1efba749d252","atFrame":"0"}""")]
    [InlineData("""{"op":"move","segmentId":"b674d36e-b910-4aaf-8c45-1efba749d252","atFrame":0,"atFrame":20}""")]
    [InlineData("""{"op":"trim","words":{"transcriptRevisionId":"b674d36e-b910-4aaf-8c45-1efba749d252","contentHash":"hash","startWordIndex":0,"endWordIndex":1,"startSeconds":0}}""")]
    [InlineData("""{"op":"captions","segmentId":"b674d36e-b910-4aaf-8c45-1efba749d252"}""")]
    [InlineData("""{"op":"insert","newSegmentId":"b674d36e-b910-4aaf-8c45-1efba749d252","atFrame":0,"placement":"gap"}""")]
    [InlineData("""{"segmentId":"b674d36e-b910-4aaf-8c45-1efba749d252","atFrame":0}""")]
    [InlineData("{}")]
    public void ContractRejectsInvalidOperationsAtTheirIndex(string operation)
    {
        using var json = JsonDocument.Parse($$$"""
            {"contract":"clipforge.sequence-operations","version":1,"name":"Teste","requestId":"{{{Guid.NewGuid()}}}",
            "expectedCurrentRevisionId":"{{{Guid.NewGuid()}}}","operations":[{"atFrame":0,"op":"move","segmentId":"{{{Guid.NewGuid()}}}"},{{{operation}}}]}
            """);
        var error = Assert.Throws<AssemblyOperationException>(() => SequenceAssemblyContract.Parse(json.RootElement));
        Assert.Equal(1, error.Index);
    }

    [Theory]
    [InlineData("undo", "Desfazer")]
    [InlineData("redo", "Refazer")]
    public void UndoAndRedoAreAloneInTheirRequest(string op, string name)
    {
        AssemblyRequest Read(string operations)
        {
            using var json = JsonDocument.Parse($$$"""
                {"contract":"clipforge.sequence-operations","version":1,"name":"Teste","requestId":"{{{Guid.NewGuid()}}}",
                "expectedCurrentRevisionId":"{{{Guid.NewGuid()}}}","operations":[{{{operations}}}]}
                """);
            return SequenceAssemblyContract.Parse(json.RootElement);
        }
        Assert.Single(Read($$"""{"op":"{{op}}"}""").Operations);
        var error = Assert.Throws<AssemblyOperationException>(() => Read($$"""{"op":"{{op}}"},{"op":"{{op}}"}"""));
        Assert.Equal($"{name} precisa ser a única operação do pedido.", error.Message);
        Assert.Throws<AssemblyOperationException>(() => Read($$"""{"op":"{{op}}","steps":2}"""));
    }

    private static AssemblyRequest Batch(Guid basis, params AssemblyOperation[] operations) =>
        new(SequenceAssemblyContract.Name, SequenceAssemblyContract.Version, Guid.NewGuid(), basis, "Montagem B", operations);

    private static string Hash(string path) => Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(path)));

    private SequenceService OpenService(Factory factory)
    {
        var paths = new AppPaths(Path.Combine(_root, "data"));
        return new(factory, new(_runner), TimeProvider.System, new TranscriptSnapshotReader(),
            new(factory, paths, new(paths, _runner), TimeProvider.System));
    }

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

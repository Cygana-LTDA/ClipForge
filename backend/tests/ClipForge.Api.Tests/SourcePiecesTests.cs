using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Sources;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

// Part of the review tests for their setup: a release is right when the reviews still give the same frames.
public sealed partial class SequenceReviewTests
{
    [Theory]
    [InlineData(".mp4")]
    [InlineData(".mkv")]
    [Trait("Category", "Render")]
    public async Task AReleasedOriginalStillRendersTheSameFramesAndSound(string extension)
    {
        var (project, _, factory, paths, sequences) = await SetupAsync(false);
        var original = Path.Combine(paths.Project(project), "source" + extension);
        Directory.CreateDirectory(Path.GetDirectoryName(original)!);
        // 29.97 fps, B-frames and a keyframe every two seconds: what a platform delivers.
        await _runner.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", "testsrc2=s=192x108:r=30000/1001:d=80", "-f", "lavfi", "-i",
            "aevalsrc=0.4*sin(2*PI*(200+10*t)*t):s=48000:d=80", "-c:v", "libx264", "-g", "60", "-bf", "3", "-preset", "ultrafast", "-c:a", "aac", original], default);
        await using (var db = factory.CreateDbContext())
            await db.Projects.ExecuteUpdateAsync(set => set.SetProperty(row => row.SourcePath, original).SetProperty(row => row.DurationSeconds, 80)
                .SetProperty(row => row.Width, 192).SetProperty(row => row.Height, 108).SetProperty(row => row.HasAudio, true));
        var saved = await sequences.MontageAsync(project, Clip(null, (20.4, 21.4), (60, 60.7)), false, default);
        var reviews = Service(factory, paths);
        var results = Path.Combine(paths.Project(project), "sequence-review", "results");
        async Task<string[]> RenderAsync()
        {
            // Without the earlier results nothing can come from the cache.
            if (Directory.Exists(results)) Directory.Delete(results, true);
            var frame = await RunAsync(reviews, factory, project, saved.Revision!.Id, Request("frame", 40));
            var movie = await SaveAsync(reviews, project, saved.Revision.Id, await RunAsync(reviews, factory, project, saved.Revision.Id, Request("export")), "filme.mp4");
            return [frame.Result!.Artifact.Sha256, Hash(await PcmBytesAsync(movie)), Hash(await DecodeAsync(movie, "pixels.raw", ["-an", "-pix_fmt", "rgb24", "-f", "rawvideo"]))];
        }
        var before = await RenderAsync();
        var pieces = Pieces(factory, paths);

        var state = await KeepAsync(pieces, factory, paths, project);
        Assert.Equal((true, true), (state.Release!.Ready, state.Release.DeletesOriginal));
        Assert.Equal(3, state.Retention!.Ranges!.Count); // The first group, for the clock of the file, and one stretch for each cut.
        Assert.True(state.Retention.Bytes < state.Release.SourceBytes / 2);
        Assert.True(File.Exists(original));
        await Assert.ThrowsAsync<ArgumentException>(() => pieces.ReleaseAsync(project, state.Retention.Id, new(true, false, state.Release.SourceBytes), default));
        await Assert.ThrowsAsync<ArgumentException>(() => pieces.ReleaseAsync(project, state.Retention.Id, new(true, true, 1), default));
        Assert.True(File.Exists(original));

        var confirmed = new ReleaseSourceRequest(true, true, state.Release.SourceBytes);
        var released = await pieces.ReleaseAsync(project, state.Retention.Id, confirmed, default);
        Assert.Equal((true, state.Release.FreesBytes), (released.OriginalDeleted, released.FreedBytes));
        Assert.False(File.Exists(original));
        Assert.Equal(released, await pieces.ReleaseAsync(project, state.Retention.Id, confirmed, default));
        Assert.Equal("pieces", (await pieces.StateAsync(project, default)).Kind);
        Assert.Equal(before, await RenderAsync());

        // A new version may still be written; what it cannot do is read a second that is gone.
        var outside = await sequences.MontageAsync(project, Clip(saved.Revision!.Id, (10, 11)), false, default);
        Assert.Contains("0:00:10.0 a 0:00:11.0", (await Assert.ThrowsAsync<SequenceMediaException>(() =>
            RunAsync(reviews, factory, project, outside.Revision!.Id, Request("frame", 3)))).Message);
    }

    [Fact]
    public async Task AReleaseNeverDeletesAFileOfTheUserNorForgetsACut()
    {
        var (project, _, factory, paths, _) = await SetupAsync(false);
        var pieces = Pieces(factory, paths);
        var mine = Path.Combine(_root, "minha live.mkv");
        await File.WriteAllTextAsync(mine, "arquivo do usuário");
        var kept = Path.Combine(paths.Project(project), "source-pieces", "x", "source.mkv");
        Directory.CreateDirectory(Path.GetDirectoryName(kept)!);
        await File.WriteAllTextAsync(kept, "trechos");
        var source = new SequenceSource(project, "minha live.mkv", new string('a', 64), 0, 100_000_000, [new(0, "video", new(1, 1000), 0, null, null)]);
        var manifest = new KeptSource(KeptSource.ContractName, 1, source, new FileInfo(mine).Length, "source-pieces/x/source.mkv", new FileInfo(kept).Length,
            Hash(await File.ReadAllBytesAsync(kept)), [new(10, 30)], 3);
        var job = Job.Create(JobKinds.SourcePieces, project);
        var retention = new SourceRetention { Id = Guid.NewGuid(), ProjectId = project, JobId = job.Id, SourcePath = mine, ManifestJson = manifest.Write() };
        await using (var db = factory.CreateDbContext())
        {
            await db.Projects.ExecuteUpdateAsync(set => set.SetProperty(row => row.SourcePath, mine).SetProperty(row => row.SourceIsExternal, true).SetProperty(row => row.DurationSeconds, 100));
            db.AddRange(job, retention, new Clip { Id = Guid.NewGuid(), ProjectId = project, SequenceNumber = 1, Title = "Fora", StartSeconds = 40, EndSeconds = 45 });
            await db.SaveChangesAsync();
        }
        var confirmed = new ReleaseSourceRequest(true, false, manifest.SourceBytes);
        Task<SourceReleaseResult> ReleaseAsync() => pieces.ReleaseAsync(project, retention.Id, confirmed, default);
        Assert.Contains("corte 1", (await Assert.ThrowsAsync<SequenceConflictException>(ReleaseAsync)).Message);
        await using (var db = factory.CreateDbContext())
            await db.Clips.ExecuteUpdateAsync(set => set.SetProperty(row => row.StartSeconds, 12).SetProperty(row => row.EndSeconds, 20));
        Assert.Contains("na fila", (await Assert.ThrowsAsync<SequenceConflictException>(ReleaseAsync)).Message);
        await using (var db = factory.CreateDbContext())
        {
            await db.Jobs.ExecuteUpdateAsync(set => set.SetProperty(row => row.Status, JobStatus.Completed));
            Assert.Equal(mine, (await db.Projects.SingleAsync()).SourcePath);
        }
        await File.WriteAllTextAsync(kept, "outros!");
        await Assert.ThrowsAsync<SequenceMediaException>(ReleaseAsync);
        await File.WriteAllTextAsync(kept, "trechos");

        foreach (var _ in new[] { 1, 2 })
        {
            var released = await ReleaseAsync();
            Assert.Equal((false, 0L), (released.OriginalDeleted, released.FreedBytes));
            Assert.Equal("arquivo do usuário", await File.ReadAllTextAsync(mine));
        }
        await using (var db = factory.CreateDbContext())
        {
            var row = await db.Projects.SingleAsync();
            Assert.Equal((Path.GetFullPath(kept), false), (row.SourcePath, row.SourceIsExternal));
        }
        // A cut outside the pieces fails with the interval in the message, before FFmpeg starts.
        Assert.Contains("0:00:40.0 a 0:00:45.0", Assert.Throws<SequenceMediaException>(() => KeptSource.Read(manifest.Write()).Require(40, 45)).Message);
        await Assert.ThrowsAsync<SequenceConflictException>(() => pieces.KeepAsync(project, new(Guid.NewGuid(), null, null), default));
    }

    /// <summary>Nothing else of the project runs while its source is copied, not even the one that stops.</summary>
    [Theory, AsksAgain(JobKinds.SourcePieces)]
    public async Task ACopyOfTheSourceThatWasGivenUpCanBeAskedAgain(string kind)
    {
        var (project, _, factory, paths, _) = await SetupAsync(false);
        var pieces = Pieces(factory, paths);
        await JobTestSupport.AskAgainAsync(kind, factory, async () => (await pieces.KeepAsync(project, new(Guid.NewGuid(), null, [new(0, 1)]), default)).Retention!.JobId, stopping: "Espere terminar");
    }

    [Fact]
    public async Task AFileOfTheUserBecomesOneProjectWithoutBeingCopiedAndSurvivesItsDeletion()
    {
        var (_, source, factory, paths, _) = await SetupAsync(false);
        var importer = new LocalSourceImporter(factory, paths, new(_runner));
        var request = new LocalSourceRequest(Guid.NewGuid(), source, "Live", true, "próprio", null, null, null);
        var bytes = Hash(await File.ReadAllBytesAsync(source));
        Assert.True((await importer.ImportAsync(request, default)).Created);
        Assert.False((await importer.ImportAsync(request, default)).Created);
        await Assert.ThrowsAsync<SequenceConflictException>(() => importer.ImportAsync(request with { Path = source + ".mkv" }, default));
        foreach (var path in new[] { "live.mkv", @"\\servidor\live.mkv", @"\\?\C:\live.mkv", source + ":oculto.mkv", source[..^3] + "txt", Path.Combine(paths.Root, "live.mkv"), null })
            await Assert.ThrowsAsync<ArgumentException>(() => importer.ImportAsync(request with { RequestId = Guid.NewGuid(), Path = path }, default));
        await Assert.ThrowsAsync<ArgumentException>(() => importer.ImportAsync(request with { RequestId = Guid.NewGuid(), AuthorizationConfirmed = false }, default));
        await Assert.ThrowsAsync<KeyNotFoundException>(() => importer.ImportAsync(request with { RequestId = Guid.NewGuid(), Path = Path.Combine(_root, "falta.mkv") }, default));
        await using (var db = factory.CreateDbContext())
            Assert.Equal((source, true), await db.Projects.Where(row => row.Id == request.RequestId).Select(row => ValueTuple.Create(row.SourcePath, row.SourceIsExternal)).SingleAsync());

        // Even when the file is inside the folder where ClipForge puts what it downloads.
        var downloads = Downloads(paths);
        var found = Path.Combine(downloads.Root, "achado.mkv");
        File.Copy(source, found);
        var second = request with { RequestId = Guid.NewGuid(), Path = found };
        await importer.ImportAsync(second, default);
        var deletion = new ProjectDeletionService(factory, paths, downloads, NullLogger<ProjectDeletionService>.Instance);
        await deletion.DeleteAsync(second.RequestId, default);
        Assert.Equal(bytes, Hash(await File.ReadAllBytesAsync(found)));
    }

    [Fact]
    public async Task TheRetentionMigrationOnlyAdds()
    {
        var factory = new TestDatabase(Path.Combine(_root, "antigo.db"));
        await using var db = factory.CreateDbContext();
        var migrator = Microsoft.EntityFrameworkCore.Infrastructure.AccessorExtensions.GetService<Microsoft.EntityFrameworkCore.Migrations.IMigrator>(db);
        await migrator.MigrateAsync("20261223071352_AddNarrationTests");
        var id = Guid.NewGuid();
        await db.Database.ExecuteSqlAsync($"""
            INSERT INTO Projects (Id, Name, OriginalFileName, SourcePath, DurationSeconds, Width, Height, Fps, VideoCodec, HasAudio, FileSizeBytes,
                OriginalCreator, SourceReference, AuthorizationType, AuthorizationNotes, CreatedAt)
            VALUES ({id}, 'Antigo', 'live.mp4', 'D:\live.mp4', 10, 1, 1, 30, 'h264', 1, 5, '', '', '', '', '2026-01-01 00:00:00+00:00')
            """);
        await migrator.MigrateAsync();
        var project = await db.Projects.SingleAsync();
        Assert.Equal((id, "Antigo", @"D:\live.mp4", false, null), (project.Id, project.Name, project.SourcePath, project.SourceIsExternal, project.KeptSourceJson));
    }

    private static string Hash(byte[] bytes) => Convert.ToHexStringLower(SHA256.HashData(bytes));

    private DownloadedVideoStorage Downloads(AppPaths paths) => new(paths, new ConfigurationBuilder()
        .AddInMemoryCollection(new Dictionary<string, string?> { ["Youtube:DownloadDirectory"] = Path.Combine(_root, "originais") }).Build());

    private SourcePiecesService Pieces(TestDatabase factory, AppPaths paths)
    {
        var configuration = new ConfigurationBuilder().Build();
        var media = new MediaService(_runner);
        var queue = new JobQueue(factory, [], new DownloadProgressStore(), configuration, NullLogger<JobQueue>.Instance);
        return new(factory, paths, Downloads(paths), queue, TimeProvider.System, NullLogger<SourcePiecesService>.Instance);
    }

    private async Task<SourcePiecesState> KeepAsync(SourcePiecesService service, TestDatabase factory, AppPaths paths, Guid project)
    {
        var request = new KeepSourceRequest(Guid.NewGuid(), null, null);
        await service.KeepAsync(project, request, default);
        Assert.Equal(request.RequestId, (await service.KeepAsync(project, request, default)).Retention!.Id);
        await using var db = factory.CreateDbContext();
        var job = await db.Jobs.SingleAsync(row => row.Kind == JobKinds.SourcePieces);
        await new SourcePiecesWriter(paths, _runner, new(_runner), NullLogger<SourcePiecesWriter>.Instance).ProcessAsync(db, job, default);
        job.Status = JobStatus.Completed;
        await db.SaveChangesAsync();
        return await service.StateAsync(project, default);
    }

    private static ClipMontage Clip(Guid? expected, params (double Start, double End)[] cuts) => SequenceMontageContract.Parse(JsonSerializer.SerializeToElement(new
    {
        contract = SequenceMontage.Contract, version = 1, requestId = Guid.NewGuid(), expectedCurrentRevisionId = expected, name = "Clipe",
        segments = cuts.Select(cut => new { startSeconds = cut.Start, endSeconds = cut.End })
    }));
}

using System.Buffers.Binary;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using ClipForge.Core.Transcripts;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

public sealed class SequenceReviewTests : IAsyncLifetime
{
    private readonly string _root = Path.Combine(Path.GetTempPath(), $"clipforge-review-{Guid.NewGuid():N}");
    private readonly ProcessRunner _runner = new(NullLogger<ProcessRunner>.Instance);

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task CompositeAndExportShareVideoBoundariesAndAudioClock(bool variable)
    {
        var (projectId, source, factory, paths, sequences) = await SetupAsync(variable);
        var editId = Guid.NewGuid();
        await using (var db = factory.CreateDbContext())
        {
            var clipId = Guid.NewGuid();
            db.Clips.Add(new() { Id = clipId, ProjectId = projectId, Title = "Pulso", StartSeconds = .2, EndSeconds = .9 });
            db.EditRevisions.Add(new() { Id = editId, ClipId = clipId, RevisionNumber = 1, DocumentSchemaVersion = 1,
                DocumentJson = SequenceReviewJson.Write(new EditDocument(1, .2, .9, new(), new(),
                    new(true, [new("cue", .2, .3, "Uma legenda rápida para medir leitura")], "clean"))) });
            await db.SaveChangesAsync();
        }
        var segmentId = Guid.NewGuid();
        var initial = await sequences.SaveAsync(projectId, new(Guid.NewGuid(), null, "V1", [new(segmentId, editId)]), default);
        var insert = Guid.NewGuid();
        var assembled = await sequences.AssembleAsync(projectId,
            new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), initial.Revision.Id, "V2",
                [new MoveSegment(segmentId, 3), new AddTrack("mix", "audio", "Mix"),
                    new InsertSegment(insert, editId, 24, "gap"), new RouteSegment(insert, "audio", "mix"),
                    new SetFade(insert, "video", 2, 2)]), false, default);
        var review = Service(factory, paths);
        var revision = assembled.Revision!.Id;
        var duration = assembled.Document.DurationFrames;
        var export = await RunAsync(review, factory, projectId, revision, Request("export"));
        var output = await SaveAsync(review, projectId, revision, export, "export.mp4");
        var preview = await RunAsync(review, factory, projectId, revision, Request("segment", 23, 28));
        var previewPath = await SaveAsync(review, projectId, revision, preview, "preview.mp4");
        foreach (var frame in new[] { 0L, 2, 3, 8, 9, 23, 24, 25, duration - 1 })
        {
            var still = await RunAsync(review, factory, projectId, revision, Request("frame", frame));
            var png = await SaveAsync(review, projectId, revision, still, "still.png");
            var expected = await PixelBytesAsync(output, frame);
            var actual = await PixelBytesAsync(png, null);
            Assert.InRange(PixelDifference(expected, actual), 0, 4);
            if (frame is >= 23 and < 28)
                Assert.InRange(PixelDifference(expected, await PixelBytesAsync(previewPath, frame - 23)), 0, 4);
        }
        var blue = await PixelBytesAsync(output, 8);
        var red = await PixelBytesAsync(output, 9);
        Assert.True(blue[2] > blue[0] + 100);
        Assert.True(red[0] > red[2] + 100);
        var audio = await RunAsync(review, factory, projectId, revision, Request("audio"));
        var wave = await SaveAsync(review, projectId, revision, audio, "full.wav");
        var expectedPcm = await PcmBytesAsync(wave);
        var partial = await RunAsync(review, factory, projectId, revision, Request("audio", 8, 12));
        var window = await SaveAsync(review, projectId, revision, partial, "window.wav");
        Assert.Equal(expectedPcm[(8 * 1600 * 4)..(12 * 1600 * 4)], await PcmBytesAsync(window));
        var firstSample = FirstSignificantSample(expectedPcm);
        Assert.InRange(firstSample, 9 * 1600 - 48, 9 * 1600 + 48);
        Assert.InRange(FirstSignificantSample(await PcmBytesAsync(output)), 9 * 1600 - 1600, 9 * 1600 + 1600);

        var qc = await RunAsync(review, factory, projectId, revision, Request("qc"));
        var qcPath = await SaveAsync(review, projectId, revision, qc, "checks.json");
        var report = SequenceReviewJson.Read<SequenceQcReport>(await File.ReadAllTextAsync(qcPath));
        Assert.Contains(report.Findings, f => f is { Code: "video_gap", Start: 0, End: 3 });
        Assert.Contains(report.Findings, f => f is { Code: "black_frames", Start: 0, End: 3 });
        Assert.Contains(report.Findings, f => f.Code == "caption_readability");
        Assert.DoesNotContain(report.Findings, f => f.Code.StartsWith("sync_", StringComparison.Ordinal));
        Assert.Equal(duration, report.Streams[0].Frames);

        var layers = await sequences.AssembleAsync(projectId,
            new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), revision, "Duas camadas",
                [new AddTrack("upper", "video", "Imagem superior"), new RouteSegment(insert, "video", "upper"),
                    new MoveSegment(insert, 3)]), false, default);
        var layerRevision = layers.Revision!.Id;
        var mixQc = await RunAsync(review, factory, projectId, layerRevision, Request("qc"));
        var mixQcPath = await SaveAsync(review, projectId, layerRevision, mixQc, "mix-checks.json");
        var mix = SequenceReviewJson.Read<SequenceQcReport>(await File.ReadAllTextAsync(mixQcPath));
        Assert.Contains(mix.Findings, f => f.Code == "clipping");
        Assert.Contains(mix.Findings, f => f.Code == "caption_overlap");
        Assert.Contains(mix.Findings, f => f is { Code: "black_frames", Start: 24 } && f.End == duration);
        var isolated = await RunAsync(review, factory, projectId, layerRevision, Request("frame", 3) with
        {
            TrackId = "upper",
            ItemId = layers.Document.Tracks.Single(t => t.Id == "upper").Items[0].Id
        });
        var layer = await SaveAsync(review, projectId, layerRevision, isolated, "layer.png");
        Assert.All(await PixelBytesAsync(layer, null), value => Assert.Equal(0, value));
        Assert.Equal(initial.Document.Source.Sha256, (await sequences.GetRevisionAsync(projectId, revision, default)).Document.Source.Sha256);
        Assert.True(File.Exists(source));
    }

    [Fact]
    public async Task SealedOutputSurvivesRecoveryCacheInvalidationAndAChangedOriginal()
    {
        var (projectId, source, factory, paths, sequences) = await SetupAsync(false);
        var initial = await sequences.SaveAsync(projectId, new(Guid.NewGuid(), null, "V1", [new(Guid.NewGuid(), null)]), default);
        var revision = initial.Revision.Id;
        var review = Service(factory, paths);
        var request = Request("frame", 4);
        var scheduled = await review.ScheduleAsync(projectId, revision, request, default);
        Assert.Equal(scheduled.Id, (await review.ScheduleAsync(projectId, revision, request, default)).Id);
        await Assert.ThrowsAsync<SequenceConflictException>(() =>
            review.ScheduleAsync(projectId, revision, request with { StartFrame = 5 }, default));

        // Simulate interruption between the rename and the queue's terminal DB transaction.
        await using (var db = factory.CreateDbContext())
        {
            var job = await db.Jobs.SingleAsync(j => j.Id == scheduled.Id);
            await review.ProcessAsync(db, job, default);
        }
        review = Service(new Factory(factory.Path), paths);
        var recovered = await FinishAsync(review, factory, projectId, revision, scheduled.Id);
        Assert.Equal("recovered", recovered.CacheStatus);
        var reused = await RunAsync(review, factory, projectId, revision, request with { RequestId = Guid.NewGuid() });
        Assert.True(reused.Reused);
        Assert.Equal(SequenceReviewJson.Write(recovered.Result), SequenceReviewJson.Write(reused.Result));

        var scope = await RunAsync(review, factory, projectId, revision, Request("frame", 4) with { TrackId = "video" });
        Assert.NotEqual(recovered.Result!.Signature, scope.Result!.Signature);
        Assert.NotEqual(recovered.Id, scope.Result.OwnerJobId);
        var beforeCorruption = await review.OpenAsync(projectId, revision, recovered.Id, default);
        await using (var file = beforeCorruption.Stream) Assert.True(file.Length > 0);
        var filePath = Path.Combine(paths.Project(projectId), "sequence-review", "results", recovered.Id.ToString("N"), "quadro.png");
        var corrupt = await File.ReadAllBytesAsync(filePath);
        corrupt[^1] ^= 1;
        await File.WriteAllBytesAsync(filePath, corrupt);
        await Assert.ThrowsAsync<SequenceMediaException>(() => review.OpenAsync(projectId, revision, recovered.Id, default));
        var repaired = await RunAsync(review, factory, projectId, revision, Request("frame", 4));
        Assert.Equal("replaced_invalid_cache", repaired.CacheStatus);
        Assert.Equal(recovered.Result.Artifact.Sha256, repaired.Result!.Artifact.Sha256);
        Assert.Equal(corrupt, await File.ReadAllBytesAsync(filePath));

        await using (var altered = new FileStream(source, FileMode.Append))
            await altered.WriteAsync(new byte[] { 0 });
        var blocked = await review.ScheduleAsync(projectId, revision, Request("frame", 5), default);
        await Assert.ThrowsAsync<SequenceMediaException>(() => FinishAsync(review, factory, projectId, revision, blocked.Id));
        var confirmed = await review.OpenAsync(projectId, revision, repaired.Id, default);
        await confirmed.Stream.DisposeAsync();
        Assert.Equal(repaired.Result.Artifact.Sha256, confirmed.Receipt.Artifact.Sha256);
    }

    [Theory]
    [InlineData("""{"mode":"frame","startFrame":"10"}""")]
    [InlineData("""{"mode":"frame","mode":"audio"}""")]
    [InlineData("""{"mode":"frame","startSeconds":1}""")]
    public void RejectsAReviewWithAmbiguousOrUnknownFields(string body)
    {
        using var json = JsonDocument.Parse($$"""
            {"schema":"clipforge.sequence-review","version":1,"requestId":"{{Guid.NewGuid()}}",{{body[1..]}}
            """);
        Assert.Throws<ArgumentException>(() => SequenceReviewRequest.Parse(json.RootElement));
    }

    private async Task<(Guid ProjectId, string Source, Factory Factory, AppPaths Paths, SequenceService Sequences)> SetupAsync(bool variable)
    {
        var source = Path.Combine(_root, "pulse.mkv");
        var video = "color=c=blue:s=96x160:r=30:d=1.2,drawbox=c=red:t=fill:enable='gte(n,12)'";
        if (variable) video += ",select='not(mod(n,2))+not(mod(n,5))'";
        await _runner.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", video, "-f", "lavfi", "-i",
            "aevalsrc=if(gte(t\\,0.4)\\,0.9*sin(2*PI*440*t)\\,0):s=48000:d=1.2",
            "-fps_mode", variable ? "vfr" : "cfr", "-c:v", "libx264", "-threads:v", "1", "-c:a", "pcm_s16le", source], default);
        var paths = new AppPaths(Path.Combine(_root, "data"));
        var factory = new Factory(Path.Combine(paths.Root, "database", "legacy.db"));
        var projectId = Guid.NewGuid();
        await using var db = factory.CreateDbContext();
        await db.Database.MigrateAsync();
        db.Projects.Add(new() { Id = projectId, Name = "Pulso sintético", OriginalFileName = "pulse.mkv", SourcePath = source, DurationSeconds = 1.2 });
        await db.SaveChangesAsync();
        return (projectId, source, factory, paths, new(factory, new(_runner), TimeProvider.System, new TranscriptSnapshotReader()));
    }

    private SequenceReviewService Service(Factory factory, AppPaths paths) => new(factory, paths, new(_runner),
        NullLogger<SequenceReviewService>.Instance);

    private static SequenceReviewRequest Request(string mode, long? start = null, long? end = null) =>
        new(SequenceReviewRequest.Contract, 1, Guid.NewGuid(), mode, start, end, null, null, null, null);

    private static async Task<SequenceReviewJob> RunAsync(SequenceReviewService service, Factory factory, Guid projectId,
        Guid revisionId, SequenceReviewRequest request)
    {
        var job = await service.ScheduleAsync(projectId, revisionId, request, default);
        return await FinishAsync(service, factory, projectId, revisionId, job.Id);
    }

    private static async Task<SequenceReviewJob> FinishAsync(SequenceReviewService service, Factory factory, Guid projectId,
        Guid revisionId, Guid jobId)
    {
        await using var db = factory.CreateDbContext();
        var job = await db.Jobs.SingleAsync(j => j.Id == jobId);
        await service.ProcessAsync(db, job, default);
        job.Status = JobStatus.Completed;
        await db.SaveChangesAsync();
        return await service.ReadAsync(projectId, revisionId, jobId, default);
    }

    private async Task<string> SaveAsync(SequenceReviewService service, Guid projectId, Guid revisionId, SequenceReviewJob job, string name)
    {
        var artifact = await service.OpenAsync(projectId, revisionId, job.Id, default);
        await using var source = artifact.Stream;
        var path = Path.Combine(_root, name);
        await using var output = File.Create(path);
        await source.CopyToAsync(output);
        return path;
    }

    private Task<byte[]> PixelBytesAsync(string path, long? frame) => DecodeAsync(path, "pixels.raw",
        ["-vf", (frame is long n ? $"select=eq(n\\,{n})," : "") + "scale=32:56", "-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo"]);

    private Task<byte[]> PcmBytesAsync(string path) => DecodeAsync(path, "samples.raw", ["-vn", "-c:a", "pcm_s16le", "-f", "s16le"]);

    private async Task<byte[]> DecodeAsync(string path, string name, string[] flags)
    {
        var output = Path.Combine(_root, name);
        await _runner.RunAsync("ffmpeg", ["-v", "error", "-y", "-threads", "1", "-filter_threads", "1", "-i", path, .. flags,
            "-threads", "1", output], default);
        return await File.ReadAllBytesAsync(output);
    }

    private static double PixelDifference(byte[] a, byte[] b)
    {
        Assert.Equal(32 * 56 * 3, a.Length);
        Assert.Equal(a.Length, b.Length);
        return a.Zip(b, (x, y) => Math.Abs(x - y)).Average();
    }

    private static int FirstSignificantSample(byte[] pcm)
    {
        for (var index = 0; index < pcm.Length / 4; index++)
            if (Math.Abs((int)BinaryPrimitives.ReadInt16LittleEndian(pcm.AsSpan(index * 4, 2))) > 3000) return index;
        throw new InvalidDataException("Pulso não encontrado.");
    }

    public Task InitializeAsync() { Directory.CreateDirectory(_root); return Task.CompletedTask; }
    public Task DisposeAsync() { Directory.Delete(_root, recursive: true); return Task.CompletedTask; }

    private sealed class Factory(string path) : IDbContextFactory<AppDbContext>
    {
        public string Path => path;
        public AppDbContext CreateDbContext() => new(new DbContextOptionsBuilder<AppDbContext>()
            .UseSqlite(new SqliteConnectionStringBuilder { DataSource = path, Pooling = false }.ToString()).Options);
    }

}

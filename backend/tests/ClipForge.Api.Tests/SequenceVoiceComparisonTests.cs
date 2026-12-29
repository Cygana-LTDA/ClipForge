using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Audio;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using ClipForge.Core.Transcripts;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>The A/B listening of the treatment, through the service that keeps its results.</summary>
public sealed partial class SequenceVoiceRenderTests
{
    [Fact]
    public void TheComparisonIsRefusedWhereNothingIsTreated()
    {
        var mute = Document(Rate, [(.3m, 2.3m, 0, null)], sound: false, new SetTrackMix("audio", new(Voice: All)));
        var off = Plan([(.3m, 2.3m, 0, new VoiceFinish())], new SetTrackMix("audio", new(Voice: All))).Document;
        var request = new SequenceReviewRequest(SequenceReviewRequest.Contract, 1, Guid.NewGuid(), "voice-comparison", null, null, null, null, null, null);
        Assert.All(new[] { mute, off, Plan((.3m, 2.3m, 0, null)).Document }, document => Assert.Contains("tratamento de voz",
            Assert.Throws<ArgumentException>(() => request.Resolve(document, null)).Message));
        Assert.Equal("voice-comparison", request.Resolve(Plan((.3m, 2.3m, 0, All)).Document, null).Mode);
    }

    [Fact]
    public async Task TheComparisonPlaysTheSameSamplesAtTheSameVolumeAndTheCacheFollowsTheTreatment()
    {
        var source = await SourceAsync(48_000, 2);
        var paths = new AppPaths(Path.Combine(folder, "data"));
        var factory = new Contexts(Path.Combine(paths.Root, "database", "voice.db"));
        var project = Guid.NewGuid();
        await using (var db = factory.CreateDbContext())
        {
            await db.Database.MigrateAsync();
            db.Projects.Add(new() { Id = project, Name = "Voz sintética", OriginalFileName = "fonte.mov", SourcePath = source, DurationSeconds = Seconds });
            await db.SaveChangesAsync();
        }
        var broll = new SequenceBrollAssets(factory, paths, new(paths, runner), TimeProvider.System);
        var sequences = new SequenceService(factory, new(runner), TimeProvider.System, new TranscriptSnapshotReader(), broll);
        var service = new SequenceReviewService(factory, paths, renderer, NullLogger<SequenceReviewService>.Instance, sequences,
            new ConfigurationBuilder().Build(), broll);
        var segment = Guid.NewGuid();
        var saved = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Voz", [new(segment, null)]), default);
        var original = Hash(source);

        var untreated = await RunAsync(saved.Revision.Id, "audio");
        Assert.Equal(SequenceReviewRenderer.Recipe, untreated.Result!.Inputs.Recipe);
        await Assert.ThrowsAsync<ArgumentException>(() => RunAsync(saved.Revision.Id, "voice-comparison"));
        var treated = (await sequences.AssembleAsync(project, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), saved.Revision.Id, "Tratada",
            [new SetAudioFinish(segment, new(Voice: All with { LowCut = 100 }))]), false, default)).Revision!.Id;
        Assert.Equal(SequenceReviewRenderer.Recipe, (await RunAsync(treated, "frame")).Result!.Inputs.Recipe);
        var sound = await RunAsync(treated, "audio");
        Assert.Equal(SequenceReviewRenderer.Recipe + SequenceReviewRenderer.VoiceRecipe, sound.Result!.Inputs.Recipe);

        var job = await RunAsync(treated, "voice-comparison");
        var manifest = await service.OpenAsync(project, treated, job.Id, default);
        await using var stream = manifest.Stream;
        var report = SequenceReviewJson.Read<SequenceVoiceComparisonReport>(await new StreamReader(stream).ReadToEndAsync());
        Assert.Equal((9 * 1600L, 60 * 1600L), (report.StartSample, report.EndSample));
        Assert.True(report.BeforeGainDb == 0 != (report.AfterGainDb == 0) || report.BeforeLufs == report.AfterLufs);
        var before = await SideAsync("before");
        var after = await SideAsync("after");
        Assert.Equal((report.EndSample - report.StartSample, report.EndSample - report.StartSample), (before.LongLength, after.LongLength));
        Assert.InRange(Math.Abs(await LoudnessAsync("before") - await LoudnessAsync("after")), 0, .3);
        // Each side is the sound of the sequence, only lower or not at all.
        Assert.True(Difference(await SamplesAsync(untreated, saved.Revision.Id), before, report.BeforeGainDb) < 2e-4);
        Assert.True(Difference(await SamplesAsync(sound, treated), after, report.AfterGainDb) < 2e-4);
        await Assert.ThrowsAsync<KeyNotFoundException>(() => service.OpenVoiceComparisonAsync(project, treated, sound.Id, "after", default));
        Assert.Equal("reused", (await RunAsync(treated, "voice-comparison")).CacheStatus);
        Assert.Equal(original, Hash(source));

        async Task<SequenceReviewJob> RunAsync(Guid revision, string mode)
        {
            long? end = mode == "frame" ? null : 60;
            var scheduled = await service.ScheduleAsync(project, revision,
                new(SequenceReviewRequest.Contract, 1, Guid.NewGuid(), mode, 9, end, null, null, null, null), default);
            await using var db = factory.CreateDbContext();
            var row = await db.Jobs.SingleAsync(j => j.Id == scheduled.Id);
            await service.ProcessAsync(db, row, default);
            row.Status = JobStatus.Completed;
            await db.SaveChangesAsync();
            return await service.ReadAsync(project, revision, scheduled.Id, default);
        }

        async Task<string> SavedSideAsync(string side)
        {
            var opened = await service.OpenVoiceComparisonAsync(project, treated, job.Id, side, default);
            await using var input = opened.Stream;
            var path = Path.Combine(folder, opened.Artifact.Name);
            await using var output = File.Create(path);
            await input.CopyToAsync(output);
            return path;
        }

        async Task<double[]> SideAsync(string side) => await DecodeAsync(await SavedSideAsync(side));

        async Task<double> LoudnessAsync(string side) => (double)FfmpegLoudness.ReadLevel((await runner.RunAsync("ffmpeg", ["-hide_banner",
            "-nostats", "-i", await SavedSideAsync(side), "-af", "loudnorm=print_format=json", "-f", "null", "-"], default)).StandardError).IntegratedLufs!;

        async Task<double[]> SamplesAsync(SequenceReviewJob of, Guid revision)
        {
            var opened = await service.OpenAsync(project, revision, of.Id, default);
            await using (opened.Stream) return await DecodeAsync(opened.Stream.Name);
        }
    }

    private sealed class Contexts(string path) : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext()
        {
            Directory.CreateDirectory(Path.GetDirectoryName(path)!);
            return new(new DbContextOptionsBuilder<AppDbContext>().UseSqlite($"Data Source={path};Pooling=False").Options);
        }
    }
}

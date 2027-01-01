using System.Buffers.Binary;
using System.Text.Json;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services;

namespace ClipForge.Api.Tests;

public sealed partial class SequenceReviewTests
{
    [Fact]
    public async Task AudioRecoveryKeepsTheMixAndSampleClockAndRepairsOnlyInvalidCache()
    {
        const string noise = "0.036*(random(0)-0.5)";
        const string tone = "if(between(n\\,24000\\,52999)\\,0.13*sin(2*PI*430*t)+0.04*sin(2*PI*1160*t)\\,0)";
        const string pulse = "0.65*(eq(n\\,4800)+eq(n\\,71999))";
        var (project, source, factory, paths, sequences) = await SetupAsync(false, "color=s=96x160:r=30:d=1.5",
            $"aevalsrc={noise}+{tone}+{pulse}:s=48000:d=1.5", 1.5);
        var saved = await sequences.SaveAsync(project,
            new(Guid.NewGuid(), null, "Ruído estacionário e dois pulsos rotulados", [new(Guid.NewGuid(), null)]), default);
        var revision = saved.Revision.Id;
        var service = Service(factory, paths);
        var request = Request("audio-recovery", 2, 45) with { TrackId = "audio" };
        await Assert.ThrowsAsync<ArgumentException>(() => service.ScheduleAsync(project, revision, request with { TrackId = "video" }, default));

        var baseline = await RunAsync(service, factory, project, revision, Request("audio", 2, 45) with { TrackId = "audio" });
        var first = await RunAsync(service, factory, project, revision, request);
        var manifest = await service.OpenAsync(project, revision, first.Id, default);
        await using var manifestStream = manifest.Stream;
        var report = (await JsonSerializer.DeserializeAsync<SequenceAudioRecoveryReport>(manifestStream, SequenceReviewJson.Options))!;
        Assert.Equal(("clipforge.sequence-audio-recovery", 1, revision, first.Result!.Signature),
            (report.Schema, report.Version, report.RevisionId, report.Signature));
        Assert.Equal((3200L, 72000L, 48000), (report.StartSample, report.EndSample, report.SampleRate));
        Assert.Equal(("afftdn", 12, -42), (report.Method, report.ReductionDb, report.NoiseFloorDb));
        Assert.Equal(SequenceReviewRenderer.AudioRecoveryRecipe, first.Result.Inputs.Recipe);
        var before = await CopyPcmAsync("before");
        var after = await CopyPcmAsync("after");
        Assert.Equal(await PcmBytesAsync(await SaveAsync(service, project, revision, baseline, "baseline.wav")), before);
        Assert.Equal((report.EndSample - report.StartSample) * 4, after.LongLength);
        Assert.InRange(PeakPosition(after, 1500, 1700), 1599, 1601);
        // The pulse in the final source samples must survive the denoiser's flush.
        Assert.InRange(PeakPosition(after, 68_750, 68_800), 68_798, 68_799);
        Assert.InRange(Rms(after, 4000, 15000) / Rms(before, 4000, 15000), .15, .60);
        Assert.InRange(Rms(after, 25000, 45000) / Rms(before, 25000, 45000), .94, 1.04);

        service = Service(new TestDatabase(factory.Path), paths);
        Assert.Equal(first.Id, (await service.ScheduleAsync(project, revision, request, default)).Id);
        await Assert.ThrowsAsync<SequenceConflictException>(() =>
            service.ScheduleAsync(project, revision, request with { StartFrame = 3 }, default));
        var cached = await RunAsync(service, factory, project, revision, request with { RequestId = Guid.NewGuid() });
        Assert.Equal("reused", cached.CacheStatus);
        Assert.Equal(first.Id, cached.Result!.OwnerJobId);
        var afterPath = Path.Combine(paths.Project(project), "sequence-review", "results", first.Id.ToString("N"), report.After.Name);
        await File.AppendAllTextAsync(afterPath, "cache alterado");
        await Assert.ThrowsAsync<SequenceMediaException>(() =>
            service.OpenAudioRecoveryAsync(project, revision, cached.Id, "after", default));
        var repaired = await RunAsync(service, factory, project, revision, request with { RequestId = Guid.NewGuid() });
        Assert.Equal("replaced_invalid_cache", repaired.CacheStatus);
        Assert.Equal(repaired.Id, repaired.Result!.OwnerJobId);
        Assert.Equal(first.Result.Artifact.Sha256, repaired.Result.Artifact.Sha256);
        var unchanged = await service.OpenAudioRecoveryAsync(project, revision, first.Id, "before", default);
        await using var unchangedStream = unchanged.Stream;
        Assert.Equal(report.Before.Sha256, unchanged.Artifact.Sha256);
        Assert.Equal(saved.Document.Source.Sha256,
            Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(await File.ReadAllBytesAsync(source))));

        async Task<byte[]> CopyPcmAsync(string side)
        {
            var result = await service.OpenAudioRecoveryAsync(project, revision, first.Id, side, default);
            await using var stream = result.Stream;
            var path = Path.Combine(_root, result.Artifact.Name);
            await using (var output = File.Create(path)) await stream.CopyToAsync(output);
            return await PcmBytesAsync(path);
        }
    }

    private static int PeakPosition(byte[] pcm, int start, int end) =>
        Enumerable.Range(start, end - start).MaxBy(index => Math.Abs((int)ReadLeft(pcm, index)));

    private static double Rms(byte[] pcm, int start, int end) =>
        Math.Sqrt(Enumerable.Range(start, end - start).Average(index => Math.Pow(ReadLeft(pcm, index), 2)));

    private static short ReadLeft(byte[] pcm, int index) => BinaryPrimitives.ReadInt16LittleEndian(pcm.AsSpan(index * 4, 2));
}

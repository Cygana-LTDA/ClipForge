using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Audio;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

public sealed partial class SequenceReviewTests
{
    [Fact]
    [Trait("Category", "Render")]
    public async Task AudioLevelMeasuresEncodedMp4AndKeepsZeroGainSamplesAndVideoPacketBytes()
    {
        const string tone = "0.16*sin(2*PI*430*t)+0.03*sin(2*PI*1160*t)";
        var (project, original, factory, paths, sequences) = await SetupAsync(false, $"color=s={CoveringSize}:r=30:d=2",
            $"aevalsrc={tone}:s=48000:d=2", 2);
        var saved = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Voz de referência", [new(Guid.NewGuid(), null)]), default);
        var revision = saved.Revision.Id;
        var service = Service(factory, paths);
        var export = await RunAsync(service, factory, project, revision, Request("export"));
        var measure = Request("audio-level") with { AudioLevel = new(export.Id, "measure") };

        // Measurement follows the immutable export, even if the source becomes unavailable.
        File.Move(original, Path.Combine(_root, "original-offline.mkv"));
        var measurement = await RunAsync(service, factory, project, revision, measure);
        var reading = await ReadReportAsync<SequenceAudioLevelReport>(service, project, revision, measurement.Id);
        Assert.Equal(export.Result!.Artifact.Sha256, reading.ExportSha256);
        Assert.Equal(export.Result.Artifact.Sha256, measurement.Result!.Inputs.ReferenceArtifactSha256);
        Assert.InRange(reading.Before.IntegratedLufs!.Value, -20m, -18.5m);
        Assert.InRange(reading.Before.TruePeakDbtp!.Value, -18m, -12m);
        Assert.Null(reading.MeasuredAfter);
        await Assert.ThrowsAsync<KeyNotFoundException>(() =>
            service.OpenAudioFinishingAsync(project, revision, measurement.Id, "audio-level", "mp4", default));
        await Assert.ThrowsAsync<SequenceConflictException>(() => service.ScheduleAsync(project, revision,
            measure with { RequestId = Guid.NewGuid(), AudioLevel = new(measurement.Id, "measure") }, default));

        var zero = await RunAsync(service, factory, project, revision, Request("audio-level", 10, 40) with
            { AudioLevel = new(export.Id, "gain", 0) });
        var identical = await ReadReportAsync<SequenceAudioLevelReport>(service, project, revision, zero.Id);
        Assert.Equal(reading.Before, identical.MeasuredAfter);
        Assert.Equal(reading.ExportSha256, identical.AdjustedMovie!.Sha256);
        Assert.Equal(identical.BeforeWave!.Sha256, identical.AfterWave!.Sha256);
        Assert.Equal((16_000L, 64_000L), (identical.StartSample, identical.EndSample));

        var profile = new SequenceAudioDeliveryProfile(-20, .7m, -2);
        var normalize = Request("audio-level") with { AudioLevel = new(export.Id, "normalize", Profile: profile) };
        var normalized = await RunAsync(service, factory, project, revision, normalize);
        var comparison = await ReadReportAsync<SequenceAudioLevelReport>(service, project, revision, normalized.Id);
        Assert.Equal(new(true, true), comparison.AfterCheck);
        Assert.InRange(comparison.MeasuredAfter!.IntegratedLufs!.Value, -20.7m, -19.3m);
        Assert.True(comparison.MeasuredAfter.TruePeakDbtp <= -2);
        Assert.Equal((long)2 * 48000 * 4, (await PcmBytesAsync(await CopyAsync("after"))).LongLength);
        Assert.Equal((long)2 * 48000 * 4, (await PcmBytesAsync(await CopyAsync("before"))).LongLength);
        Assert.Equal(await HashVideoAsync(await SaveAsync(service, project, revision, export, "exported.mp4")),
            await HashVideoAsync(await CopyAsync("mp4")));

        var cached = await RunAsync(service, factory, project, revision, normalize with { RequestId = Guid.NewGuid() });
        Assert.True(cached.Reused);
        var corrupt = Path.Combine(paths.Project(project), "sequence-review", "results", normalized.Id.ToString("N"), comparison.AfterWave!.Name);
        await File.AppendAllTextAsync(corrupt, "fixture inválida");
        await Assert.ThrowsAsync<SequenceMediaException>(() =>
            service.OpenAudioFinishingAsync(project, revision, cached.Id, "audio-level", "after", default));
        var rerun = await RunAsync(service, factory, project, revision, normalize with { RequestId = Guid.NewGuid() });
        Assert.Equal("replaced_invalid_cache", rerun.CacheStatus);
        var otherProfile = await RunAsync(service, factory, project, revision, measure with
            { RequestId = Guid.NewGuid(), AudioLevel = new(export.Id, "measure", Profile: profile) });
        Assert.NotEqual(measurement.Result.Signature, otherProfile.Result!.Signature);

        async Task<string> CopyAsync(string side) =>
            await CopyFinishingAsync(service, project, revision, normalized.Id, "audio-level", side);
        async Task<string> HashVideoAsync(string path) =>
            (await _runner.RunAsync("ffmpeg", ["-v", "error", "-i", path, "-map", "0:v:0", "-c:v", "copy",
                "-f", "hash", "-hash", "sha256", "-"], default)).StandardOutput;
    }

    [Fact]
    [Trait("Category", "Render")]
    public async Task PauseCutUsesPinnedWordsAndSharedAssemblyWhileKeepingAnExpressivePause()
    {
        const string voiced = @"between(n\,0\,23999)+between(n\,72000\,100799)+between(n\,129600\,158399)+gte(n\,163200)";
        const string pulse = @"0.65*(eq(n\,23995)+eq(n\,72005)+eq(n\,130000))";
        var (project, source, factory, paths, sequences) = await SetupAsync(false, $"color=s={CoveringSize}:r=30:d=4",
            $"aevalsrc=({voiced})*0.2*sin(2*PI*430*t+0.7)+{pulse}:s=48000:d=4", 4);
        var transcriptId = Guid.NewGuid();
        var transcriptPath = Path.Combine(_root, "words.json");
        await File.WriteAllTextAsync(transcriptPath, """
            {"language":"pt","duration":4,"wordTimestamps":true,"segments":[{"start":0,"end":3.99,"text":"fim volta ênfase final",
            "words":[{"start":0.02,"end":0.5,"text":"fim","probability":1},{"start":1.5,"end":2.1,"text":"volta","probability":1},
            {"start":2.7,"end":3.3,"text":"ênfase","probability":1},{"start":3.4,"end":3.99,"text":"final","probability":1}]}]}
            """);
        var transcriptHash = HashFile(transcriptPath);
        await using (var db = factory.CreateDbContext())
        {
            db.TranscriptRevisions.Add(new() { Id = transcriptId, ProjectId = project, IsCurrent = true, IsWordAnalysisCompatible = true,
                SourceFingerprint = HashFile(source), ContentHash = transcriptHash, JsonPath = transcriptPath, DurationSeconds = 4, WordCount = 4 });
            await db.SaveChangesAsync();
        }
        var segmentId = Guid.NewGuid();
        var initial = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Pausas rotuladas", [new(segmentId, null)]), default);
        var captioned = await sequences.AssembleAsync(project, new("clipforge.sequence-operations", 1, Guid.NewGuid(), initial.Revision.Id,
            "Legenda e título contínuos", [new PutCaption(segmentId, "fala", 0, 85, "fim volta ênfase"),
                new LayoutCaption(segmentId, "fala", null, new(.5, .8)),
                new SetTextFinish(segmentId, new(Title: "Título preservado"))]), false, default);
        var revision = captioned.Revision!.Id;
        var service = Service(factory, paths);
        var perception = await RunAsync(service, factory, project, revision, Request("perception"));
        var perceptionReport = (await service.ListAlertsAsync(project, revision, perception.Id, default)).Report;
        var alerts = perceptionReport.Alerts.Where(alert => alert.Kind == "silence").ToArray();
        Assert.Equal(2, alerts.Length); // The 100 ms pause falls below the perception threshold.
        var ordinary = alerts[0];
        Assert.InRange(ordinary.Start, 23998, 24002);
        Assert.InRange(ordinary.End, 71998, 72002);
        Assert.Throws<SequenceMediaException>(() => SequencePause.SelectSegment(captioned.Document,
            perceptionReport with { StartFrame = 15 }, ordinary));
        var expressive = alerts[1];
        Assert.InRange(expressive.End - expressive.Start, 28795, 28805);

        var pause = Request("pause-cut") with { Pause = new(perception.Id, ordinary.Id, 3) };
        // A segment that goes on from the one before starts on the frame grid, after the word that is there: the pause behind that word is still one.
        var joined = captioned.Document.Assembly!.Segments[0];
        joined = joined with { Input = joined.Input with { StartSeconds = .03m }, Seams = [new(.03m, .01m)] };
        AssemblyWord[] spoken = [new(0, .02m, .5m, "fim"), new(1, 1.5m, 2.1m, "volta"), new(2, 2.7m, 3.3m, "ênfase"), new(3, 3.4m, 3.99m, "final")];
        Assert.Equal(1, SequencePause.Plan(captioned.Document, captioned.Document.Assembly with { Segments = [joined] }, perceptionReport, ordinary, pause.Pause,
            new(transcriptId, transcriptHash, spoken), revision).Right.Index);
        var preview = await RunAsync(service, factory, project, revision, pause);
        var report = await ReadReportAsync<SequencePauseReport>(service, project, revision, preview.Id);
        Assert.Equal((transcriptId, transcriptHash, 0, 1), (report.TranscriptRevisionId, report.TranscriptSha256,
            report.LeftWord.Index, report.RightWord.Index));
        Assert.Equal((18L, 42L), (report.CutStartFrame, report.CutEndFrame));
        var from = (int)(report.CutStartFrame - report.ListenStartFrame) * 1600;
        var removed = (int)(report.CutEndFrame - report.CutStartFrame) * 1600;
        var before = await PcmAsync(preview.Id, "before");
        var after = await PcmAsync(preview.Id, "after");
        Assert.Equal(before.Length - removed * 4, after.Length);
        Assert.Equal(before[..(from * 4)], after[..(from * 4)]);
        Assert.Equal(before[((from + removed) * 4)..], after[(from * 4)..]);
        Assert.Equal(23995, PeakPosition(after, 23988, 24000));
        Assert.Equal(72005 - removed, PeakPosition(after, 72000 - removed, 72012 - removed));

        var adjustedMargin = await RunAsync(service, factory, project, revision, pause with
            { RequestId = Guid.NewGuid(), Pause = pause.Pause! with { MarginFrames = 4 } });
        var adjusted = await ReadReportAsync<SequencePauseReport>(service, project, revision, adjustedMargin.Id);
        Assert.Equal((19L, 41L), (adjusted.CutStartFrame, adjusted.CutEndFrame));
        Assert.NotEqual(preview.Result!.Signature, adjustedMargin.Result!.Signature);
        var nonIntegral = await PcmAsync(adjustedMargin.Id, "after");
        Assert.Equal(23995, PeakPosition(nonIntegral, 23988, 24000));
        var rightEstimate = 72005 - (41 - 19) * 1600;
        Assert.InRange(PeakPosition(nonIntegral, rightEstimate - 48, rightEstimate + 48), rightEstimate - 48, rightEstimate + 48);
        Assert.True(Math.Abs(ReadLeft(nonIntegral, PeakPosition(nonIntegral, rightEstimate - 48, rightEstimate + 48))) > 15_000);

        var protectedPause = await service.ScheduleAsync(project, revision, Request("pause-cut") with
            { Pause = new(perception.Id, expressive.Id, 9) }, default);
        await Assert.ThrowsAsync<SequenceMediaException>(() => FinishAsync(service, factory, project, revision, protectedPause.Id));
        Assert.Equal(revision, (await sequences.GetStateAsync(project, default)).CurrentRevisionId);
        var batch = new AssemblyRequest("clipforge.sequence-operations", 1, Guid.NewGuid(), revision, "Encurtar a pausa", report.Operations);
        var simulation = await sequences.AssembleAsync(project, batch, true, default);
        var confirmed = await sequences.AssembleAsync(project, batch, false, default);
        Assert.Equal(96, simulation.Document.DurationFrames);
        Assert.Equal(SequenceReviewJson.Write(simulation.Document), SequenceReviewJson.Write(confirmed.Document));
        var cues = confirmed.Document.Tracks.Single(track => track.Kind == "captions").Items;
        Assert.Equal(2, cues.Count);
        Assert.Equal(cues[0].End, cues[1].Start);
        Assert.All(cues, cue =>
        {
            Assert.Equal("fim volta ênfase", cue.Text);
            Assert.Equal(new CaptionPosition(.5, .8), cue.Position);
        });
        Assert.All(confirmed.Document.Tracks.Single(track => track.Kind == "titles").Items,
            item => Assert.Equal("Título preservado", item.Text));
        Assert.Equal(confirmed.Revision!.Id, (await sequences.AssembleAsync(project, batch, false, default)).Revision!.Id);
        await Assert.ThrowsAsync<SequenceConflictException>(() => sequences.AssembleAsync(project, batch with
            { RequestId = Guid.NewGuid() }, false, default));
        await Assert.ThrowsAsync<KeyNotFoundException>(() => service.ScheduleAsync(project, confirmed.Revision.Id, pause, default));
        var actual = await RunAsync(service, factory, project, confirmed.Revision.Id,
            Request("audio", 0, 96));
        var fullPcm = await PcmBytesAsync(await SaveAsync(service, project, confirmed.Revision.Id, actual, "confirmed.wav"));
        Assert.Equal(after, fullPcm[..after.Length]);
        Assert.InRange(Rms(fullPcm, 100900 - removed, 129500 - removed), 0, .01);
        Assert.Equal(130000 - removed, PeakPosition(fullPcm, 129995 - removed, 130005 - removed));
        Assert.Equal(transcriptHash, HashFile(transcriptPath));

        // The shared ripple logic must reject an overlapping video-only layer even when the
        // underlying audio alert and both word boundaries are unambiguous.
        var baseAssembly = captioned.Document.Assembly!;
        var overlappingSegment = baseAssembly.Segments.Single() with
        {
            Input = baseAssembly.Segments.Single().Input with { Id = Guid.NewGuid() },
            Audio = null, Video = new("overlay"), CaptionsEnabled = false, TextFinish = null
        };
        var overlapping = baseAssembly with
        {
            Tracks = [.. baseAssembly.Tracks, new("overlay", "video", "Sobreposição")],
            Segments = [.. baseAssembly.Segments, overlappingSegment]
        };
        Assert.Contains("sobrepostos", Assert.Throws<AssemblyOperationException>(() => SequenceAssembler.Apply(overlapping,
            report.Operations, true, new Dictionary<int, AssemblySegment>(), new Dictionary<int, AssemblyTranscript>())).Message);

        async Task<byte[]> PcmAsync(Guid jobId, string side) =>
            await PcmBytesAsync(await CopyFinishingAsync(service, project, revision, jobId, "pause-cut", side));
    }

    [Fact]
    public void AudioLevelParserAndPowerLimitedGainDistinguishSilenceAndHeadroom()
    {
        Assert.Equal(new(null, null), FfmpegLoudness.ReadLevel("""{"input_i":"-inf","input_tp":"-inf"}"""));
        Assert.Throws<SequenceMediaException>(() => FfmpegLoudness.ReadLevel("""{"input_i":"bad","input_tp":"0"}"""));
        Assert.Throws<SequenceMediaException>(() =>
            SequenceAudioNormalization.Gain(new(null, null), SequenceAudioDeliveryProfile.Default));
        Assert.Equal(-.8m, SequenceAudioNormalization.Gain(new(-20, -1), SequenceAudioDeliveryProfile.Default));
        Assert.Throws<ArgumentException>(() => new SequenceAudioLevelRequest(Guid.NewGuid(), "normalize", 4)
            .Resolve(SequenceAudioDeliveryProfile.Default));
    }

    [Fact]
    public void AShortNormalizationSaysWhatStoppedItAndTheLimiterIsOnlyWrittenWhenChosen()
    {
        var clips = Assert.Single(SequenceAudioDeliveryProfile.Presets, preset => preset.Id == "clips").Profile;
        Assert.Equal(new(-14, 1, -1.5m), clips);
        Assert.Equal(-16, SequenceAudioDeliveryProfile.Default.TargetLufs);

        Assert.Equal(new("true-peak", 6, 6.8m), Limit(new(-20, -1), clips));
        Assert.Equal(new("gain-range", 36, 12), Limit(new(-50, -40), clips));
        Assert.Null(Limit(new(-20.005m, -12), clips));

        var plain = new SequenceAudioLevelRequest(Guid.NewGuid(), "normalize").Resolve(clips);
        Assert.DoesNotContain("limiter", SequenceReviewJson.Write(plain));
        Assert.Contains("\"limiter\":true", SequenceReviewJson.Write(plain with { Limiter = true }));
        foreach (var adjustment in new[] { "measure", "gain" })
            Assert.Throws<ArgumentException>(() => new SequenceAudioLevelRequest(Guid.NewGuid(), adjustment,
                adjustment == "gain" ? 1 : null, Limiter: true).Resolve(clips));

        static SequenceAudioLevelLimit? Limit(SequenceAudioLevelReading before, SequenceAudioDeliveryProfile profile) =>
            SequenceAudioNormalization.Limit(before, profile, SequenceAudioNormalization.Gain(before, profile));
    }

    [Fact]
    [Trait("Category", "Render")]
    public async Task ThePeakCeilingIsReportedAndTheOptionalLimiterReachesTheClipsTarget()
    {
        // A steady tone with one loud 10 ms burst per second: the bursts set the peak, the tone sets the loudness.
        var (project, _, factory, paths, sequences) = await SetupAsync(false, $"color=s={CoveringSize}:r=30:d=4",
            "aevalsrc=0.15*sin(2*PI*997*t)+0.7*sin(2*PI*997*t)*lt(mod(t\\,1)\\,0.01):s=48000:d=4", 4);
        var revision = (await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Picos", [new(Guid.NewGuid(), null)]), default)).Revision.Id;
        var service = Service(factory, paths);
        var export = await RunAsync(service, factory, project, revision, Request("export"));
        var clips = SequenceAudioDeliveryProfile.Presets[0].Profile;

        var linear = await NormalizeAsync(false);
        Assert.Equal("true-peak", linear.Limit!.Reason);
        Assert.False(linear.AfterCheck!.WithinLoudness);
        Assert.True(linear.AfterCheck.WithinPeak);
        Assert.InRange(linear.MeasuredAfter!.IntegratedLufs!.Value, clips.TargetLufs - linear.Limit.ShortfallLu - .5m,
            clips.TargetLufs - linear.Limit.ShortfallLu + .5m);

        var limited = await NormalizeAsync(true);
        Assert.True(limited.LimiterApplied);
        Assert.Null(limited.Limit);
        Assert.Equal(new(true, true), limited.AfterCheck);

        async Task<SequenceAudioLevelReport> NormalizeAsync(bool limiter) => await ReadReportAsync<SequenceAudioLevelReport>(service, project, revision,
            (await RunAsync(service, factory, project, revision, Request("audio-level") with
                { RequestId = Guid.NewGuid(), AudioLevel = new(export.Id, "normalize", Profile: clips, Limiter: limiter) })).Id);
    }

    private static string HashFile(string path) => Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(path)));

    private static async Task<T> ReadReportAsync<T>(SequenceReviewService service, Guid project, Guid revision, Guid jobId)
    {
        var artifact = await service.OpenAsync(project, revision, jobId, default);
        await using var stream = artifact.Stream;
        return (await JsonSerializer.DeserializeAsync<T>(stream, SequenceReviewJson.Options))!;
    }

    private async Task<string> CopyFinishingAsync(SequenceReviewService service, Guid project, Guid revision, Guid jobId,
        string mode, string side)
    {
        var artifact = await service.OpenAudioFinishingAsync(project, revision, jobId, mode, side, default);
        await using var input = artifact.Stream;
        var path = Path.Combine(_root, artifact.Artifact.Name);
        await using var output = File.Create(path);
        await input.CopyToAsync(output);
        return path;
    }
}

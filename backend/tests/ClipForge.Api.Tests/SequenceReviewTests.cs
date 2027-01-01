using System.Buffers.Binary;
using System.Collections.Concurrent;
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
using Xunit.Abstractions;

namespace ClipForge.Api.Tests;

// The tests here start the real FFmpeg on tiny sources. Category=Render, which leaves a test out of the quick level
// (run_tests.py --changed), goes on each one that takes 5 s or more, never on the class: the short ones stay in it.
public sealed partial class SequenceReviewTests(MigratedDatabase migrated, ITestOutputHelper output) : IClassFixture<MigratedDatabase>, IAsyncLifetime
{
    private readonly string _root = Path.Combine(Path.GetTempPath(), $"clipforge-review-{Guid.NewGuid():N}");
    private readonly ProcessRunner _runner = new(NullLogger<ProcessRunner>.Instance);

    // Exactly 9:16: the picture covers the screen, and the program spares the blurred background nobody sees, most of the cost
    // of a render here (docs/index.html#fundo-coberto). Only for tests that do not check the background: the default source of
    // SetupAsync stays at 96x160, so the real blur still goes through the review service.
    private const string CoveringSize = "90x160";

    [Fact]
    public void PerceptionReportsOmittedAlertsAndRejectsIncompleteMeasurements()
    {
        var project = Guid.NewGuid();
        var source = new SequenceSource(project, "sintetico", new string('0', 64), 0, 2_000_000,
            [new(0, "video", new(1, 30), 0, 60, null), new(1, "audio", new(1, 48000), 0, 96000, 48000)]);
        var document = SequenceProjection.Build(Guid.NewGuid(), "Janela densa", source,
            [new(Guid.NewGuid(), null, null, "Fonte simulada", 0, 2, null, [])]);
        var window = Request("perception").Resolve(document, null);
        var scores = Enumerable.Range(0, 60).SelectMany(frame => new[]
            { $"frame:{frame} pts:{frame} pts_time:0", "lavfi.scene_score=0.9" }).ToArray();
        var pcm = new byte[96_000 * 8];
        for (var offset = 0; offset < pcm.Length; offset += sizeof(float))
            BinaryPrimitives.WriteSingleLittleEndian(pcm.AsSpan(offset, sizeof(float)), .2f);

        var report = SequencePerception.Inspect(document, window, Guid.NewGuid(), "signature", scores, pcm, default);

        Assert.Equal(new SequencePerceptionCount("scene_cut", 59, 24), report.Counts[0]);
        Assert.Equal(Enumerable.Range(1, 24).Select(frame => (long)frame), report.Alerts.Select(alert => alert.Start));
        Assert.Throws<InvalidDataException>(() => SequencePerception.Inspect(document, window, Guid.NewGuid(), "signature",
            scores[..^2], pcm, default));
        Assert.Throws<InvalidDataException>(() => SequencePerception.Inspect(document, window, Guid.NewGuid(), "signature",
            scores, pcm[..^8], default));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    [Trait("Category", "Render")]
    public async Task PerceptionLabelsScenesSilenceAndGapsAndKeepsReviewHistory(bool variable)
    {
        var video = $"color=c=0x202020:s={CoveringSize}:r=30:d=3," +
            "drawbox=c=0xe0e0e0:t=fill:enable='gte(n,30)',drawbox=c=0xd8d8d8:t=fill:enable='gte(n,60)'," +
            "drawbox=c=black:t=fill:enable='eq(n,72)'";
        var (project, source, factory, paths, sequences) = await SetupAsync(variable, video,
            "aevalsrc=if(between(n\\,24000\\,47999)+between(n\\,86400\\,91199)\\,0\\,0.2):s=48000:d=3", 3);
        var segment = Guid.NewGuid();
        var historical = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Fonte rotulada", [new(segment, null)]), default);
        var revision = historical.Revision.Id;
        var review = Service(factory, paths);
        var originalExport = await RunAsync(review, factory, project, revision, Request("export"));
        var v2 = await sequences.AssembleAsync(project, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), revision,
            "Lacuna inicial", [new MoveSegment(segment, 15)]), false, default);
        var v3 = await sequences.AssembleAsync(project, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), v2.Revision!.Id,
            "Acabamento", [new SetTrackMix("audio", new(-3))]), false, default);
        Assert.Equal(3, v3.Document.Version);

        var input = Request("perception");
        var job = await RunAsync(review, factory, project, revision, input);
        var report = (await review.ListAlertsAsync(project, revision, job.Id, default)).Report;
        Assert.Equal(revision, report.RevisionId);
        Assert.Equal(historical.Document.Source.Sha256, report.SourceSha256);
        Assert.Equal((30, 48000), (report.FramesPerSecond, report.SamplesPerSecond));
        var cuts = report.Alerts.Where(alert => alert.Kind == "scene_cut").ToArray();
        var trueCut = Assert.Single(cuts, cut => cut.Start is >= 29 and <= 31);
        Assert.DoesNotContain(cuts, cut => cut.Start is >= 59 and <= 61); // Low-contrast hard cut is a known miss.
        var falseCuts = cuts.Where(cut => cut.Id != trueCut.Id).ToArray();
        Assert.Equal(variable ? 2 : 1, falseCuts.Length); // The single source flash is not an editorial cut.
        Assert.All(falseCuts, cut => Assert.InRange(cut.Start, 72, 75));
        var silence = Assert.Single(report.Alerts, alert => alert.Kind == "silence");
        Assert.Equal("sample", silence.Clock);
        Assert.InRange(silence.Start, 23952, 24048);
        Assert.InRange(silence.End, 47952, 48048);
        Assert.False(silence.CoveredByGap);
        var origin = Assert.Single(trueCut.Annotation.Origins);
        Assert.Equal(historical.Document.Source.Streams.Single(s => s.Kind == "video").TimeBase, origin.TimeBase);
        Assert.Equal(historical.Document.Tracks.Single(t => t.Kind == "video").Items.Single().Source!.EndPts, origin.ItemEndPts);
        Assert.Equal(new[] { trueCut.Start - 1, trueCut.Start }, trueCut.Frames);
        foreach (var alert in report.Alerts)
        {
            foreach (var frame in alert.Frames)
            {
                var evidence = await review.OpenAlertFrameAsync(project, revision, job.Id, alert.Id, frame, default);
                await using var stream = evidence.Stream;
                Assert.Equal(stream.Length, evidence.Frame.Bytes);
            }
            var expected = alert.Kind == "scene_cut" && alert.Id != trueCut.Id ? "dismissed" : "confirmed";
            var decision = new SequenceAlertDecisionRequest("clipforge.sequence-alert-decision", 1, Guid.NewGuid(), 0, expected, "Rótulo sintético");
            Assert.Equal(1, (await review.DecideAsync(project, revision, job.Id, alert.Id, decision, default)).Version);
            Assert.Equal(expected, (await review.DecideAsync(project, revision, job.Id, alert.Id, decision, default)).Decision);
            await Assert.ThrowsAsync<SequenceConflictException>(() => review.DecideAsync(project, revision, job.Id, alert.Id,
                decision with { RequestId = Guid.NewGuid() }, default));
        }
        var gapJob = await RunAsync(review, factory, project, v3.Revision!.Id, Request("perception"));
        var gapReport = (await review.ListAlertsAsync(project, v3.Revision.Id, gapJob.Id, default)).Report;
        Assert.Contains(gapReport.Alerts, alert => alert is { Kind: "video_gap", Start: 0, End: 15, Priority: "high" });
        Assert.Contains(gapReport.Alerts, alert => alert is { Kind: "audio_gap", Start: 0, End: 24000, Priority: "high" });
        Assert.Contains(gapReport.Alerts, alert => alert is { Kind: "silence", Start: 0, End: 24000, CoveredByGap: true, Priority: "low" });
        Assert.DoesNotContain(gapReport.Alerts, alert => alert is { Kind: "scene_cut", Start: 15 });
        foreach (var alert in gapReport.Alerts)
            await review.DecideAsync(project, v3.Revision.Id, gapJob.Id, alert.Id,
                new("clipforge.sequence-alert-decision", 1, Guid.NewGuid(), 0, "confirmed", null), default);

        review = Service(new Factory(factory.Path), paths);
        Assert.Equal(job.Id, (await review.ScheduleAsync(project, revision, input, default)).Id);
        var cache = await RunAsync(review, factory, project, revision, input with { RequestId = Guid.NewGuid() });
        Assert.True(cache.Reused);
        Assert.Equal(SequenceReviewJson.Write(job.Result), SequenceReviewJson.Write(cache.Result));
        var history = await review.ReadAlertAsync(project, revision, cache.Id, trueCut.Id, default);
        Assert.Equal("confirmed", Assert.Single(history.Decisions).Decision);
        var decisionUpdate = new SequenceAlertDecisionRequest("clipforge.sequence-alert-decision", 1, Guid.NewGuid(), 1, "pending", null);
        var competing = await Task.WhenAll(RecordAsync(decisionUpdate), RecordAsync(decisionUpdate with { RequestId = Guid.NewGuid() }));
        Assert.Single(competing, decision => decision is { Version: 2, Decision: "pending" });
        Assert.Single(competing, decision => decision is null);
        Assert.Equal(new[] { "pending", "confirmed" },
            (await review.ReadAlertAsync(project, revision, cache.Id, trueCut.Id, default)).Decisions.Select(decision => decision.Decision));
        var alternateWindow = await RunAsync(review, factory, project, revision, Request("perception", 2, 5));
        Assert.NotEqual(job.Result!.Signature, alternateWindow.Result!.Signature);
        Assert.Empty((await review.ListAlertsAsync(project, revision, alternateWindow.Id, default)).Report.Alerts);
        var evidencePath = Path.Combine(paths.Project(project), "sequence-review", "results", job.Id.ToString("N"),
            report.Frames.Single(frame => frame.Frame == trueCut.Start).Name);
        await File.AppendAllTextAsync(evidencePath, "corruption");
        await Assert.ThrowsAsync<SequenceMediaException>(() =>
            review.OpenAlertFrameAsync(project, revision, cache.Id, trueCut.Id, trueCut.Start, default));
        var repaired = await RunAsync(review, factory, project, revision, input with { RequestId = Guid.NewGuid() });
        Assert.Equal("replaced_invalid_cache", repaired.CacheStatus);
        Assert.Equal(job.Result.Artifact.Sha256, repaired.Result!.Artifact.Sha256);
        Assert.Equal("pending", (await review.ReadAlertAsync(project, revision, repaired.Id, trueCut.Id, default)).Decisions[0].Decision);
        var export = await review.OpenAsync(project, revision, originalExport.Id, default);
        await using var exportStream = export.Stream;
        Assert.Equal(originalExport.Result!.Artifact.Sha256,
            Convert.ToHexStringLower(await System.Security.Cryptography.SHA256.HashDataAsync(exportStream)));
        Assert.Equal(report.SourceSha256, Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(await File.ReadAllBytesAsync(source))));

        async Task<SequenceAlertDecisionEntry?> RecordAsync(SequenceAlertDecisionRequest decision)
        {
            try { return await review.DecideAsync(project, revision, cache.Id, trueCut.Id, decision, default); }
            catch (SequenceConflictException) { return null; }
        }
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    [Trait("Category", "Render")]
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

    [Theory]
    [InlineData(false, "dissolve")]
    [InlineData(true, "slide-left")]
    [InlineData(false, "dip-white")]
    [Trait("Category", "Render")]
    public async Task FinishingSharesFrameAndSampleRecipesAcrossTrimPreviewQcAndExport(bool variable, string transition)
    {
        var (projectId, _, factory, paths, sequences) = await SetupAsync(variable);
        var first = Guid.NewGuid();
        var second = Guid.NewGuid();
        var v1 = await sequences.SaveAsync(projectId, new(Guid.NewGuid(), null, "V1", [new(first, null)]), default);
        var v2 = await sequences.AssembleAsync(projectId, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), v1.Revision.Id, "V2",
            [new TrimSegment(first, 0, 12, null, "close"), new InsertSegment(second, null, 12, "gap"),
                new TrimSegment(second, 12, 30, null, "close")]), false, default);
        var styles = new FinishType(Font: "Fonte de teste inexistente", Color: "#FFFFFF", X: 540, Y: 350);
        var operations = new AssemblyOperation[]
        {
            new SetVideoFinish(second, new(Background: "black", Blur: 1,
                Transition: new(transition, 5, "linear"),
                Keys: new Dictionary<string, FinishKey[]>
                {
                    ["x"] = [new(0, -100, "ease-in-out"), new(8, 180)],
                    ["scaleX"] = [new(0, .9), new(8, .75)],
                    ["rotation"] = [new(0, 1), new(8, -6)],
                    ["brightness"] = [new(0, 0), new(8, .05)],
                    ["opacity"] = [new(0, 1), new(8, .85)]
                })),
            new SetTextFinish(second, new("TÍTULO", styles, Keys: new Dictionary<string, FinishKey[]>
                { ["x"] = [new(0, 400), new(8, 650)], ["opacity"] = [new(0, 1), new(8, .75)] })),
            new SetAudioFinish(second, new(new Dictionary<string, FinishKey[]>
                { ["gain"] = [new(0, -6, "ease-in"), new(8, 0)], ["pan"] = [new(0, 1)] })),
            new SetTrackMix("audio", new(-6)),
            new SetFade(second, "audio", 2, 2)
        };
        var finish = new AssemblyRequest(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), v2.Revision!.Id, "V3", operations);
        var simulate = await sequences.AssembleAsync(projectId, finish, true, default);
        var saved = await sequences.AssembleAsync(projectId, finish, false, default);
        var revision = saved.Revision!.Id;
        Assert.Equal(SequenceAssembler.FinishVersion, saved.Document.Version);
        Assert.Equal(SequenceReviewJson.Write(simulate.Document), SequenceReviewJson.Write(saved.Document));
        Assert.Equal(new[] { "audio" }, saved.Diff.Tracks.Changed);
        Assert.Equal(revision, (await sequences.AssembleAsync(projectId, finish, false, default)).Revision!.Id);
        Assert.Equal(2, (await sequences.GetRevisionAsync(projectId, v2.Revision.Id, default)).Document.Version);

        var review = Service(factory, paths);
        async Task<(SequenceReviewJob Job, string Path)> Render(SequenceReviewRequest request, string name, Guid? target = null)
        {
            var job = await RunAsync(review, factory, projectId, target ?? revision, request);
            return (job, await SaveAsync(review, projectId, target ?? revision, job, name));
        }
        var export = await Render(Request("export"), "finish.mp4");
        var qc = await Render(Request("qc"), "finish-qc.json");
        var report = SequenceReviewJson.Read<SequenceQcReport>(await File.ReadAllTextAsync(qc.Path));
        Assert.DoesNotContain(report.Findings, finding => finding.Code.StartsWith("sync_", StringComparison.Ordinal));
        Assert.Equal(export.Job.Result!.Inputs.Recipe, qc.Job.Result!.Inputs.Recipe);
        Assert.Equal(export.Job.Result.Inputs.RevisionSha256, qc.Job.Result.Inputs.RevisionSha256);
        Assert.NotNull(export.Job.Result.Inputs.FontsSha256);
        var clip = await Render(Request("segment", 12, 21), "finish-preview.mp4");
        foreach (var frame in new[] { 12L, 14L, 16L, 20L })
        {
            var still = await Render(Request("frame", frame), $"finish-{frame}.png");
            var expected = await PixelBytesAsync(export.Path, frame);
            Assert.InRange(PixelDifference(expected, await PixelBytesAsync(still.Path, null)), 0, 4);
            Assert.InRange(PixelDifference(expected, await PixelBytesAsync(clip.Path, frame - 12)), 0, 4);
        }
        var entry = await PixelBytesAsync(export.Path, 12);
        var middle = await PixelBytesAsync(export.Path, 14);
        var settled = await PixelBytesAsync(export.Path, 20);
        var center = (28 * 32 + 16) * 3;
        Assert.True(entry[center + 2] > entry[center] + 100);
        Assert.True(settled[center] > settled[center + 2] + 100);
        if (transition == "dip-white") Assert.All(middle.AsSpan(center, 3).ToArray(), channel => Assert.InRange(channel, 235, 255));
        var title = await Render(Request("frame", 20) with { TrackId = SequenceAssembler.TitleTrackId }, "title.png");
        var titlePixels = await PixelBytesAsync(title.Path, null, "108:192");
        Assert.InRange(titlePixels.Take(60 * 108 * 3).Max(), 150, 195);
        Assert.All(titlePixels.Skip(60 * 108 * 3), channel => Assert.Equal(0, channel));
        var cached = await Render(Request("frame", 20) with { TrackId = SequenceAssembler.TitleTrackId }, "cached.png");
        Assert.True(cached.Job.Reused);
        Assert.Equal(title.Job.Result!.Artifact.Sha256, cached.Job.Result!.Artifact.Sha256);

        var fallback = await sequences.AssembleAsync(projectId, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), revision,
            "Fonte padrão", [((SetTextFinish)operations[1]) with { Settings = ((SetTextFinish)operations[1]).Settings! with
                { TitleStyle = styles with { Font = "sans" } } }]), false, default);
        var explicitSans = await Render(Request("frame", 20) with { TrackId = SequenceAssembler.TitleTrackId }, "sans.png", fallback.Revision!.Id);
        Assert.Equal(title.Job.Result.Artifact.Sha256, explicitSans.Job.Result!.Artifact.Sha256);
        Assert.NotEqual(title.Job.Result.Signature, explicitSans.Job.Result.Signature);

        var full = await Render(Request("audio"), "finish.wav");
        var window = await Render(Request("audio", 13, 19), "finish-window.wav");
        var pcm = await PcmBytesAsync(full.Path);
        Assert.Equal(pcm[(13 * 1600 * 4)..(19 * 1600 * 4)], await PcmBytesAsync(window.Path));
        Assert.All(Enumerable.Range(13 * 1600, 6 * 1600), sample =>
            Assert.Equal(0, BinaryPrimitives.ReadInt16LittleEndian(pcm.AsSpan(sample * 4, 2))));
        var attack = Enumerable.Range(12 * 1600, 3 * 1600).First(sample =>
            Math.Abs((int)BinaryPrimitives.ReadInt16LittleEndian(pcm.AsSpan(sample * 4 + 2, 2))) > 100);
        Assert.InRange(attack, 12 * 1600, 13 * 1600);
        var trimmed = await sequences.AssembleAsync(projectId, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), fallback.Revision.Id,
            "Trim pós-acabamento", [new TrimSegment(second, 3, 16, null, "keep"), new SetFade(second, "audio", 1, 1)]), false, default);
        var afterTrim = trimmed.Document.Assembly!.Segments.Single(s => s.Input.Id == second);
        Assert.Equal(3, afterTrim.VideoFinish!.Offset);
        Assert.Null(afterTrim.VideoFinish.Settings.Transition);
        var trimWav = await Render(Request("audio", 17, 24), "finish-trim.wav", trimmed.Revision!.Id);
        Assert.Equal(pcm[(17 * 1600 * 4)..(24 * 1600 * 4)], await PcmBytesAsync(trimWav.Path));
    }

    [Fact]
    public async Task PictureInPictureKeepsLowerLayerAndInterpolatesItsPositionAtEachRequestedFrame()
    {
        var (projectId, _, factory, paths, sequences) = await SetupAsync(false);
        var lower = Guid.NewGuid();
        var upper = Guid.NewGuid();
        var v1 = await sequences.SaveAsync(projectId, new(Guid.NewGuid(), null, "V1", [new(lower, null)]), default);
        var preset = SequenceFinishing.VideoPresets["picture-in-picture"];
        var keys = new Dictionary<string, FinishKey[]>(preset.Keys!)
        {
            ["x"] = [new(0, 0), new(8, 240)]
        };
        var result = await sequences.AssembleAsync(projectId, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), v1.Revision.Id, "PIP",
            [new TrimSegment(lower, 0, 12, null, "close"), new InsertSegment(upper, null, 12, "gap"),
                new TrimSegment(upper, 12, 30, null, "close"), new AddTrack("pip", "video", "Janela"),
                new RouteSegment(upper, "video", "pip"), new RouteSegment(upper, "audio", null), new MoveSegment(upper, 0),
                new SetVideoFinish(upper, preset with { Keys = keys })]), false, default);
        var revision = result.Revision!.Id;
        var review = Service(factory, paths);
        for (var frame = 0; frame <= 8; frame += 4)
        {
            var still = await RunAsync(review, factory, projectId, revision, Request("frame", frame));
            var path = await SaveAsync(review, projectId, revision, still, $"pip-{frame}.png");
            var rgb = await PixelBytesAsync(path, null, "108:192");
            Assert.True(rgb[^1] > rgb[^3] + 75);
            var red = Enumerable.Range(0, 108 * 192).Where(i => rgb[i * 3] > rgb[i * 3 + 2] + 75);
            Assert.InRange(red.Average(i => i % 108), 52 + 3 * frame, 55 + 3 * frame);
            Assert.InRange(red.Average(i => i / 108), 51, 57);
        }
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
        var meter = JobMemoryTests.Listen();
        var reused = await RunAsync(review, factory, projectId, revision, request with { RequestId = Guid.NewGuid() });
        Assert.True(reused.Reused && meter.Reused);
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

    private async Task<(Guid ProjectId, string Source, Factory Factory, AppPaths Paths, SequenceService Sequences)> SetupAsync(bool variable,
        string? video = null, string? audio = null, double duration = 1.2)
    {
        var source = Path.Combine(_root, "pulse.mkv");
        video ??= "color=c=blue:s=96x160:r=30:d=1.2,drawbox=c=red:t=fill:enable='gte(n,12)'";
        if (variable) video += ",select='not(mod(n,2))+not(mod(n,5))'";
        await RecordAsync(["-v", "error", "-f", "lavfi", "-i", video, "-f", "lavfi", "-i",
            audio ?? "aevalsrc=if(gte(t\\,0.4)\\,0.9*sin(2*PI*440*t)\\,0):s=48000:d=1.2",
            "-fps_mode", variable ? "vfr" : "cfr", "-c:v", "libx264", "-threads:v", "1", "-c:a", "pcm_s16le"], source);
        var paths = new AppPaths(Path.Combine(_root, "data"));
        var factory = new Factory(Path.Combine(paths.Root, "database", "legacy.db"));
        var projectId = Guid.NewGuid();
        migrated.CopyTo(factory.Path);
        await using var db = factory.CreateDbContext();
        db.Projects.Add(new() { Id = projectId, Name = "Pulso sintético", OriginalFileName = "pulse.mkv", SourcePath = source, DurationSeconds = duration });
        await db.SaveChangesAsync();
        return (projectId, source, factory, paths, OpenSequences(factory, paths));
    }

    private static readonly ConcurrentDictionary<string, byte[]> Recordings = new();

    /// <summary>The recording of a test, made by FFmpeg once for all the tests that ask for the same one: many change only what is done with it. A second
    /// recording inside a test is not taken from here, so that no two of them are the same file.</summary>
    private async Task RecordAsync(string[] arguments, string path)
    {
        var asked = string.Join('\n', arguments);
        if (Recordings.TryGetValue(asked, out var made)) { await File.WriteAllBytesAsync(path, made); return; }
        await _runner.RunAsync("ffmpeg", [.. arguments, path], default);
        Recordings[asked] = await File.ReadAllBytesAsync(path);
    }

    private SequenceReviewService Service(Factory factory, AppPaths paths, IExternalProcessRunner? runner = null, FaceFinder? faces = null) => new(factory, paths, new(runner ?? _runner, faces: faces),
        NullLogger<SequenceReviewService>.Instance, OpenSequences(factory, paths),
        new Microsoft.Extensions.Configuration.ConfigurationBuilder().Build(), OpenBroll(factory, paths), luts: new(paths, TimeProvider.System));

    private SequenceService OpenSequences(Factory factory, AppPaths paths) =>
        new(factory, new(_runner), TimeProvider.System, new TranscriptSnapshotReader(), OpenBroll(factory, paths), luts: new(paths, TimeProvider.System));

    private SequenceBrollAssets OpenBroll(Factory factory, AppPaths paths) =>
        new(factory, paths, new(paths, _runner), TimeProvider.System);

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

    /// <summary>The bar is written many times, and a database that is busy for a moment does not cost the video. Who cancels meanwhile is still heard.</summary>
    [Fact]
    public async Task AnExportGoesOnWhenItsProgressCannotBeWritten()
    {
        var (project, _, factory, paths, sequences) = await SetupAsync(false, $"color=c=blue:s={CoveringSize}:r=30:d=0.4", "anullsrc=r=48000:d=0.4", .4);
        var revision = (await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Andamento", [new(Guid.NewGuid(), null)]), default)).Revision.Id;
        // The programs are asked for their version once: the two exports are of the same machine.
        var versions = new Dictionary<string, ProcessResult>();
        foreach (var cancels in new[] { true, false })
        {
            using var cancel = new CancellationTokenSource();
            var busy = new BusyInTheMiddle(cancels ? cancel : null);
            var warnings = new List<string>();
            var reviews = new SequenceReviewService(factory, paths, new(new Announcing(_runner, () => busy.Refused > 0, versions)), new Warnings(warnings), sequences,
                new Microsoft.Extensions.Configuration.ConfigurationBuilder().Build(), OpenBroll(factory, paths), luts: new(paths, TimeProvider.System));
            var asked = await reviews.ScheduleAsync(project, revision, Request("export"), default);
            await using var db = new AppDbContext(new DbContextOptionsBuilder<AppDbContext>()
                .UseSqlite(new SqliteConnectionStringBuilder { DataSource = factory.Path, Pooling = false }.ToString()).AddInterceptors(busy).Options);
            var job = await db.Jobs.SingleAsync(one => one.Id == asked.Id);
            if (cancels)
            {
                await Assert.ThrowsAnyAsync<OperationCanceledException>(() => reviews.ProcessAsync(db, job, cancel.Token));
                continue;
            }
            await reviews.ProcessAsync(db, job, default);
            Assert.True(busy.Refused > 0);
            Assert.Contains("não foi gravado", Assert.Single(warnings));
            // What could not be written then was written with the next step, before the end of the job.
            Assert.InRange((await reviews.ReadAsync(project, revision, job.Id, default)).Progress, ProgressSpan.Drawn, 99);
            job.Status = JobStatus.Completed;
            await db.SaveChangesAsync();
            await using var video = (await reviews.OpenAsync(project, revision, job.Id, default)).Stream;
            Assert.True(video.Length > 0);
        }
    }

    private sealed class BusyInTheMiddle(CancellationTokenSource? cancel) : Microsoft.EntityFrameworkCore.Diagnostics.SaveChangesInterceptor
    {
        public int Refused { get; private set; }

        public override ValueTask<Microsoft.EntityFrameworkCore.Diagnostics.InterceptionResult<int>> SavingChangesAsync(Microsoft.EntityFrameworkCore.Diagnostics.DbContextEventData data,
            Microsoft.EntityFrameworkCore.Diagnostics.InterceptionResult<int> result, CancellationToken ct = default)
        {
            if (data.Context!.ChangeTracker.Entries<Job>().All(entry => entry.Entity.Progress is <= ProgressSpan.Prepared or >= ProgressSpan.Drawn)) return new(result);
            Refused++;
            cancel?.Cancel();
            throw new DbUpdateException("O banco está ocupado.");
        }
    }

    /// <summary>The real FFmpeg, after a first line that is only over when it was reported: a video this short may say nothing between its two ends.</summary>
    private sealed class Announcing(IExternalProcessRunner real, Func<bool> reported, Dictionary<string, ProcessResult> versions) : IExternalProcessRunner
    {
        public async Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            var asked = arguments.ToArray();
            if (asked is ["-version"] && versions.TryGetValue(executable, out var said)) return said;
            var result = await real.RunAsync(executable, asked, ct, workingDirectory, timeout);
            return asked is ["-version"] ? versions[executable] = result : result;
        }

        public async Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput, Action<string>? onStandardError,
            CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
        {
            onStandardOutput?.Invoke("frame=6");
            while (!reported()) await Task.Delay(1, ct);
            return await real.RunStreamingAsync(executable, arguments, onStandardOutput, onStandardError, ct, workingDirectory, timeout);
        }
    }

    private sealed class Warnings(List<string> said) : Microsoft.Extensions.Logging.ILogger<SequenceReviewService>
    {
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(Microsoft.Extensions.Logging.LogLevel level) => true;
        public void Log<TState>(Microsoft.Extensions.Logging.LogLevel level, Microsoft.Extensions.Logging.EventId id, TState state, Exception? error, Func<TState, Exception?, string> text)
        {
            if (level >= Microsoft.Extensions.Logging.LogLevel.Warning) said.Add(text(state, error));
        }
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

    private Task<byte[]> PixelBytesAsync(string path, long? frame, string size = "32:56") => DecodeAsync(path, "pixels.raw",
        ["-vf", (frame is long n ? $"select=eq(n\\,{n})," : "") + $"scale={size}", "-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo"]);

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

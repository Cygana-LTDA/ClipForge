using System.Security.Cryptography;
using System.Text.Json;
using System.Text.RegularExpressions;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

public sealed partial class SequenceReviewTests
{
    [Fact]
    [Trait("Category", "Render")]
    public async Task ReadsActualDarkTextAndMovingTitleAndImprovesLabeledCuesWithoutMovingWordsOrAudio()
    {
        var (project, source, factory, paths, sequences) = await SetupAsync(false,
            "color=c=white:s=108x192:r=30:d=4", "sine=f=440:sample_rate=48000:d=4", 4);
        var transcriptId = Guid.NewGuid();
        var transcriptPath = Path.Combine(_root, "caption-words.json");
        await File.WriteAllTextAsync(transcriptPath, """
            {"duration":4,"wordTimestamps":true,"segments":[{"start":0,"end":4,"text":"Mostre result",
            "words":[{"start":0,"end":0.5,"text":"Mostre"},{"start":3.64,"end":4,"text":"result"}]}]}
            """);
        var hash = Convert.ToHexStringLower(SHA256.HashData(await File.ReadAllBytesAsync(transcriptPath)));
        await using (var db = factory.CreateDbContext())
        {
            db.TranscriptRevisions.Add(new() { Id = transcriptId, ProjectId = project, IsCurrent = true, IsWordAnalysisCompatible = true,
                SourceFingerprint = Convert.ToHexStringLower(SHA256.HashData(await File.ReadAllBytesAsync(source))),
                ContentHash = hash, JsonPath = transcriptPath, DurationSeconds = 4, WordCount = 2 });
            await db.SaveChangesAsync();
        }

        var segment = Guid.NewGuid();
        var initialSegment = Guid.NewGuid();
        var initial = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Original", [new(initialSegment, null)]), default);
        var basisRequest = Batch(initial.Revision.Id, "Casos rotulados",
            new DeleteSegment(initialSegment, "close"),
            new InsertSegment(segment, null, 0, "ripple", new(transcriptId, hash, 0, 1)),
            new SetTextFinish(segment, new("TÍTULO SOBREPOSTO",
                new(Font: "serif", Size: 72, Color: "#011313", Box: true, X: 510, Y: 980),
                new(Size: 78, Color: "#050505", Outline: 7, Shadow: 4, X: 540, Y: 1310),
                new Dictionary<string, FinishKey[]> { ["y"] = [new(0, 960), new(50, 1270), new(90, 1270), new(119, 1150)] })),
            new PutCaption(segment, "pt-long", 3, 36, "Mostre cada detalhe da bancada, porque a montagem precisa funcionar na prática."),
            new PutCaption(segment, "en-long", 40, 90, "We checked every connection carefully, because the smallest cable can change the result."),
            new PutCaption(segment, "right-edge", 91, 100, "Perto da borda"),
            new PutCaption(segment, "stacked", 102, 119, "Four\nshort\nstacked\nlines"),
            new LayoutCaption(segment, "right-edge", null, new(1060, 1830)));
        var basis = await sequences.AssembleAsync(project, basisRequest, false, default);
        var basisId = basis.Revision!.Id;
        Assert.Equal(basisId, (await sequences.AssembleAsync(project, basisRequest, false, default)).Revision!.Id);
        Assert.Equal(transcriptId, Assert.Single(basis.Document.Segments).Transcript!.RevisionId);

        var reviews = Service(factory, paths);
        var request = Request("text-legibility");
        var (job, before) = await Report(basisId, request);
        Assert.Equal(SequenceReelsProfile.Default, job.Spec.TextProfile);
        Assert.Equal((1080, 1920), (before.Width, before.Height));
        Assert.Equal(120, Assert.Single(before.Titles).MeasuredSamples);
        Assert.True(Assert.Single(before.Titles).Bounds!.Height > 300);

        var byId = before.Captions.ToDictionary(cue => cue.CueId);
        AssertHas(byId["pt-long"], "title_overlap", "fast");
        AssertHas(byId["en-long"], "width", "height", "controls", "title_overlap", "fast");
        AssertHas(byId["right-edge"], "edge", "controls", "short");
        Assert.Equal(1080, byId["right-edge"].Bounds!.Right);
        AssertHas(byId["stacked"], "height");
        Assert.Contains('\n', Assert.IsType<LayoutCaption>(byId["stacked"].Proposal!.Operation).Text!);

        Assert.Equal(job.Id, (await reviews.ScheduleAsync(project, basisId, request with { TextProfile = before.Profile }, default)).Id);
        var reused = await RunAsync(reviews, factory, project, basisId, request with { RequestId = Guid.NewGuid() });
        Assert.Equal("reused", reused.CacheStatus);
        Assert.Equal(job.Result!.Signature, reused.Result!.Signature);
        var relaxed = request with { RequestId = Guid.NewGuid(), TextProfile = before.Profile with { Right = 1080, MaxHeight = 430 } };
        var (different, relaxedReport) = await Report(basisId, relaxed);
        Assert.NotEqual(job.Result.Signature, different.Result!.Signature);
        Assert.Equal(relaxed.TextProfile, relaxedReport.Profile);
        var englishProposal = relaxedReport.Captions.Single(cue => cue.CueId == "en-long").Proposal!;
        var englishText = Assert.IsType<LayoutCaption>(englishProposal.Operation).Text!;
        Assert.Contains('\n', englishText);
        Assert.DoesNotContain("because\n", englishText);
        Assert.True(englishProposal.Bounds!.Width < byId["en-long"].MaxWidth);
        Assert.Equal(basisId, (await sequences.GetStateAsync(project, default)).CurrentRevisionId);

        var proposals = before.Captions.Select(cue => cue.Proposal!.Operation).ToArray();
        var batch = Batch(basisId, "Geometria corrigida", proposals);
        var simulation = await sequences.AssembleAsync(project, batch, true, default);
        Assert.Equal(4, simulation.CaptionPreviews!.Count);
        var preview = Path.Combine(_root, "caption-comparison.png");
        await File.WriteAllBytesAsync(preview, await reviews.RenderCaptionPreviewAsync(
            basis.Document, simulation.Document, byId["right-edge"].Proposal!.PreviewFrame, default));
        Assert.Equal(basisId, (await sequences.GetStateAsync(project, default)).CurrentRevisionId);
        var shifted = await sequences.AssembleAsync(project,
            Batch(basisId, "Fora da interseção", new MoveSegment(segment, 120), proposals[0]), true, default);
        Assert.Empty(shifted.CaptionPreviews!);

        var saved = await sequences.AssembleAsync(project, batch, false, default);
        var savedId = saved.Revision!.Id;
        Assert.Equal(savedId, (await sequences.AssembleAsync(project, batch, false, default)).Revision!.Id);
        Assert.Equal(SequenceReviewJson.Write(simulation.Document), SequenceReviewJson.Write(saved.Document));
        Assert.Equal(basis.Document.DurationFrames, saved.Document.DurationFrames);
        Assert.Equal(basis.Document.Segments, saved.Document.Segments);
        var originalCues = basis.Document.Assembly!.Segments[0].Input.Captions;
        var editedCues = saved.Document.Assembly!.Segments[0].Input.Captions;
        Assert.Equal(originalCues.Select(TimedText), editedCues.Select(TimedText));
        Assert.Equal(SequenceReviewJson.Write(basis.Document.Assembly.Segments[0].TextFinish),
            SequenceReviewJson.Write(simulation.Document.Assembly!.Segments[0].TextFinish));
        Assert.Equal(SequenceReviewJson.Write(basis.Document),
            SequenceReviewJson.Write((await sequences.GetRevisionAsync(project, basisId, default)).Document));

        var (_, after) = await Report(savedId, Request("text-legibility"));
        foreach (var cue in after.Captions)
        {
            var previous = byId[cue.CueId];
            Assert.Equal((previous.StartFrame, previous.EndFrame, previous.CharactersPerSecond),
                (cue.StartFrame, cue.EndFrame, cue.CharactersPerSecond));
            Assert.Equal(previous.Proposal!.Bounds, cue.Bounds);
            Assert.True(cue.Findings.Count < previous.Findings.Count, cue.CueId);
            Assert.DoesNotContain(cue.Findings, finding => finding.Code is "title_overlap" or "edge");
        }
        Assert.True(after.Captions.Single(cue => cue.CueId == "stacked").MaxHeight < byId["stacked"].MaxHeight);

        var beforeWav = await Artifact(basisId, Request("audio"), "caption-before.wav");
        var afterWav = await Artifact(savedId, Request("audio"), "caption-after.wav");
        Assert.Equal(await PcmBytesAsync(beforeWav), await PcmBytesAsync(afterWav));

        var export = await Artifact(savedId, Request("export"), "captions.mp4");
        const int frame = 95;
        for (var index = 0; index < 2; index++)
        {
            var pixels = await DecodeAsync(preview, "caption-tile.raw",
                ["-vf", $"crop=540:960:{index * 540}:0,scale=32:56", "-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo"]);
            var video = index == 1
                ? await PixelBytesAsync(export, frame)
                : await PixelBytesAsync(await Artifact(basisId, Request("frame", frame), "caption-original.png"), null);
            Assert.InRange(PixelDifference(pixels, video), 0, 5);
        }

        static void AssertHas(CaptionLegibility cue, params string[] codes)
        {
            foreach (var code in codes) Assert.Contains(cue.Findings, finding => finding.Code == code);
        }

        static (decimal, decimal, string) TimedText(SequenceCaption cue) =>
            (cue.StartSeconds, cue.EndSeconds, Regex.Replace(cue.Text.Trim(), @"\s+", " "));

        async Task<(SequenceReviewJob Job, SequenceTextLegibilityReport Report)> Report(Guid revision, SequenceReviewRequest input)
        {
            var finished = await RunAsync(reviews, factory, project, revision, input);
            var file = await reviews.OpenAsync(project, revision, finished.Id, default);
            await using var stream = file.Stream;
            var report = await JsonSerializer.DeserializeAsync<SequenceTextLegibilityReport>(stream, SequenceReviewJson.Options);
            Assert.Equal("clipforge.sequence-text-legibility", report!.Schema);
            Assert.Equal(revision, report.RevisionId);
            Assert.Equal(finished.Result!.Signature, report.Signature);
            return (finished, report);
        }

        async Task<string> Artifact(Guid revision, SequenceReviewRequest input, string name) =>
            await SaveAsync(reviews, project, revision, await RunAsync(reviews, factory, project, revision, input), name);
    }
}

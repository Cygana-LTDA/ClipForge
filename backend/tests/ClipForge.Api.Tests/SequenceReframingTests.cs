using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

public sealed partial class SequenceReviewTests
{
    [Fact]
    [Trait("Category", "Render")]
    public async Task ReframingKeepsTextAndClocksAndReusesOnlyVerifiedEvidence()
    {
        var (project, _, factory, paths, sequences) = await SetupAsync(variable: true,
            video: "color=c=0x305983:s=192x108:r=30:d=1.2,drawbox=x=145:y=39:w=25:h=34:c=orange:t=fill");
        var segment = Guid.NewGuid();
        var initial = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Original", [new(segment, null)]), default);
        var staged = await sequences.AssembleAsync(project, new("clipforge.sequence-operations", 1, Guid.NewGuid(),
            initial.Revision.Id, "Composição",
            [new SetVideoFinish(segment, new(Fit: "fill")),
                new PutCaption(segment, "cue", 3, 31, "Região em movimento"),
                new SetTextFinish(segment, new("Título", new(X: 540, Y: 200)))]), false, default);
        var revision = staged.Revision!.Id;
        var track = staged.Document.Tracks.Single(t => t.Kind == "video");
        var item = Assert.Single(track.Items);
        var reviews = Service(factory, paths);
        var input = Request("reframing") with { TrackId = track.Id, ItemId = item.Id, ReframeRegion = new(.74, .34, .16, .38) };
        var job = await RunAsync(reviews, factory, project, revision, input);
        var report = await ReadReport(job);
        Assert.True(report.ExternalTextGeometryPreserved);
        Assert.Equal("explicit-source-region-v1", report.Method);
        var finding = Assert.Single(report.Findings);
        Assert.Equal("proposal", finding.Status);
        var operation = Assert.IsType<SetVideoFinish>(finding.Operation);
        Assert.Equal(segment, operation.SegmentId);
        foreach (var frame in finding.EvidenceFrames)
        {
            var current = await reviews.OpenReframeEvidenceAsync(project, revision, job.Id, frame, "current", default);
            await using (current.Stream) Assert.True(current.Artifact.Bytes > 0);
            var evidence = await reviews.OpenReframeEvidenceAsync(project, revision, job.Id, frame, "proposed", default);
            await using (evidence.Stream) Assert.NotEqual(current.Artifact.Sha256, evidence.Artifact.Sha256);
        }

        var batch = new AssemblyRequest("clipforge.sequence-operations", 1, Guid.NewGuid(), revision, "Reenquadrada", [operation]);
        var preview = await sequences.AssembleAsync(project, batch, true, default);
        Assert.Empty(preview.Diff.Tracks.Changed);
        Assert.Equal(preview.Diff.BeforeFrames, preview.Diff.AfterFrames);
        var spec = new SequenceReviewSpec("frame", 0, staged.Document.DurationFrames, [], null, null, null);
        var edits = new Dictionary<Guid, EditDocument>();
        Assert.Equal(new SequenceRenderPlan(staged.Document, edits).Captions(spec),
            new SequenceRenderPlan(preview.Document, edits).Captions(spec));
        Assert.Equal(revision, (await sequences.GetStateAsync(project, default)).CurrentRevisionId);
        var saved = await sequences.AssembleAsync(project, batch, false, default);
        Assert.Equal(SequenceReviewJson.Write(preview.Document), SequenceReviewJson.Write(saved.Document));

        var reuse = await RunAsync(reviews, factory, project, revision, input with { RequestId = Guid.NewGuid() });
        Assert.True(reuse.Reused);
        var first = report.Evidence[0];
        var broken = Path.Combine(paths.Project(project), "sequence-review", "results", job.Id.ToString("N"), first.Current.Name);
        await File.AppendAllTextAsync(broken, "altered");
        await Assert.ThrowsAsync<SequenceMediaException>(() =>
            reviews.OpenReframeEvidenceAsync(project, revision, reuse.Id, first.Frame, "current", default));
        var repaired = await RunAsync(reviews, factory, project, revision, input with { RequestId = Guid.NewGuid() });
        Assert.Equal("replaced_invalid_cache", repaired.CacheStatus);
        Assert.Equal(report.Signature, (await ReadReport(repaired)).Signature);

        async Task<SequenceReframeReport> ReadReport(SequenceReviewJob target)
        {
            var result = await reviews.OpenAsync(project, revision, target.Id, default);
            await using var file = result.Stream;
            using var reader = new StreamReader(file);
            return SequenceReviewJson.Read<SequenceReframeReport>(await reader.ReadToEndAsync());
        }
    }

    [Fact]
    public async Task ReframingExposesCutEvidenceAndPreservesManualFraming()
    {
        var (project, _, factory, paths, sequences) = await SetupAsync(variable: false,
            video: $"color=c=blue:s={CoveringSize}:r=30:d=1.2,drawbox=c=red:t=fill:enable='gte(n,12)'");
        var segment = Guid.NewGuid();
        var basis = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Original", [new(segment, null)]), default);
        var item = basis.Document.Tracks.Single(track => track.Kind == "video").Items[0];
        var input = Request("reframing") with { TrackId = "video", ItemId = item.Id, ReframeRegion = new(.78, .34, .17, .38) };
        var reviews = Service(factory, paths);
        var id = basis.Revision.Id;
        var job = await RunAsync(reviews, factory, project, id, input);
        var result = await reviews.OpenAsync(project, id, job.Id, default);
        await using var file = result.Stream;
        using var reader = new StreamReader(file);
        var report = SequenceReviewJson.Read<SequenceReframeReport>(await reader.ReadToEndAsync());
        var finding = Assert.Single(report.Findings);
        Assert.Equal("internal-cut", finding.Reason);
        Assert.Null(finding.Operation);
        Assert.Contains(12, finding.Cuts);
        Assert.Contains(11, finding.EvidenceFrames);
        Assert.Contains(12, finding.EvidenceFrames);
        Assert.All(report.Evidence, evidence => Assert.Null(evidence.Proposed));
        Assert.Equal(id, (await sequences.GetStateAsync(project, default)).CurrentRevisionId);
        Assert.Throws<ArgumentException>(() => (input with { ReframeRegion = new(.85, .34, .17, .38) }).Resolve(basis.Document, null));
        Assert.Throws<ArgumentException>(() => (input with { TrackId = null, ItemId = null }).Resolve(basis.Document, null));
        Assert.Throws<ArgumentException>(() => (input with { Mode = "frame", ReframeRegion = null, FollowPerson = true }).Resolve(basis.Document, null));
        Assert.DoesNotContain("followPerson", SequenceReviewJson.Write(input));
    }

    [Fact]
    [Trait("Category", "Render")]
    public async Task ReframingSamplesTheFullThirtySecondWindow()
    {
        var (project, _, factory, paths, sequences) = await SetupAsync(variable: false,
            video: $"color=c=blue:s={CoveringSize}:r=30:d=30",
            audio: "anullsrc=r=48000:cl=mono:d=30", duration: 30);
        var basis = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Original", [new(Guid.NewGuid(), null)]), default);
        var item = basis.Document.Tracks.Single(track => track.Kind == "video").Items[0];
        var input = Request("reframing", 0, 900) with { TrackId = "video", ItemId = item.Id, ReframeRegion = new(.3, .3, .4, .4) };
        var reviews = Service(factory, paths);
        var id = basis.Revision.Id;
        var job = await RunAsync(reviews, factory, project, id, input);
        var result = await reviews.OpenAsync(project, id, job.Id, default);
        await using var file = result.Stream;
        using var reader = new StreamReader(file);
        var report = SequenceReviewJson.Read<SequenceReframeReport>(await reader.ReadToEndAsync());
        var finding = Assert.Single(report.Findings);
        Assert.Equal("safe", finding.Status);
        Assert.Equal(61, finding.Samples.Length);
        Assert.Equal(3, finding.Samples[0].Frame);
        Assert.Equal(896, finding.Samples[^1].Frame);
        Assert.Contains(899, finding.EvidenceFrames);
    }

    [Fact]
    public async Task ReframingPreservesHistoricalFadesOutsideTheAnalyzedItem()
    {
        var (project, _, factory, paths, sequences) = await SetupAsync(variable: false,
            // The 60% that the first cut keeps is exactly 9:16, for a whole second: the background nobody sees is spared (CoveringSize).
            video: "color=c=blue:s=150x160:r=30:d=1.6", audio: "anullsrc=r=48000:cl=mono:d=1.6", duration: 1.6);
        var first = await SeedEdit(1, 0, 1, new(CropWidth: .60), new());
        var second = await SeedEdit(2, 1, 1.6, new(), new(FadeInSeconds: .2));
        var basis = await sequences.SaveAsync(project,
            new(Guid.NewGuid(), null, "Dois cortes", [new(Guid.NewGuid(), first), new(Guid.NewGuid(), second)]), default);
        var item = basis.Document.Tracks.Single(track => track.Kind == "video").Items[0];
        var input = Request("reframing", item.Start, item.End) with
            { TrackId = "video", ItemId = item.Id, ReframeRegion = new(.74, .34, .16, .38) };
        var reviews = Service(factory, paths);
        var id = basis.Revision.Id;
        var job = await RunAsync(reviews, factory, project, id, input);
        var result = await reviews.OpenAsync(project, id, job.Id, default);
        await using var file = result.Stream;
        using var reader = new StreamReader(file);
        var report = SequenceReviewJson.Read<SequenceReframeReport>(await reader.ReadToEndAsync());
        var finding = Assert.Single(report.Findings);
        Assert.Equal("historical-projection", finding.Reason);
        Assert.Null(finding.Operation);

        async Task<Guid> SeedEdit(int sequenceNumber, double start, double end, EditLayout layout, EditAudio audio)
        {
            var clip = Guid.NewGuid();
            var revision = Guid.NewGuid();
            await using var db = factory.CreateDbContext();
            db.Clips.Add(new() { Id = clip, ProjectId = project, SequenceNumber = sequenceNumber, Title = "Corte",
                StartSeconds = start, EndSeconds = end });
            var edit = new EditDocument(1, start, end, layout, audio, new(false, []));
            db.EditRevisions.Add(new() { Id = revision, ClipId = clip, RevisionNumber = 1, DocumentJson = SequenceReviewJson.Write(edit) });
            await db.SaveChangesAsync();
            return revision;
        }
    }

    [Fact]
    public void ReframingPreservesAnInterruptedObservationAndAnExistingAnimation()
    {
        var subject = new SequenceReframeRegion(.72, .30, .17, .25);
        ReframeSample[] samples = [new(3, subject, .95, null), new(18, null, .4, "no-face"), new(33, subject, .99, null)];
        var gap = SequenceReframing.Suggest(Guid.NewGuid(), new(Fit: "fill"), new(), samples, 240, 160, false);
        Assert.Equal("confidence-loss", gap.Reason);
        Assert.Null(gap.Operation);
        var animated = new VideoFinish(Fit: "fill", Keys: new Dictionary<string, FinishKey[]>
            { ["x"] = [new(0, 2), new(30, 8)] });
        var manual = SequenceReframing.Suggest(Guid.NewGuid(), animated, new(), [samples[0], samples[2]], 240, 160, false);
        Assert.Equal("manual-geometry", manual.Reason);
        Assert.Null(manual.Operation);
        // A static proposal would replace the path someone drew over the source.
        var framed = SequenceReframing.Suggest(Guid.NewGuid(), new(Fit: "fill", Framing: new([new(0, .3, .5)])), new(),
            [samples[0], samples[2]], 240, 160, false);
        Assert.Equal("manual-geometry", framed.Reason);
        Assert.Null(framed.Operation);
    }

    [Fact]
    public void FollowingThePersonIsAChoiceThatKeepsTheClockAndMarksWhatWasNotSeen()
    {
        ReframeSample[] samples = [.. Enumerable.Range(0, 30).Select(index => new ReframeSample(100 + index * 8,
            index is > 10 and < 16 ? null : new(.2 + index * .015, .3, .08, .2), index is > 10 and < 16 ? .2 : .9, index is > 10 and < 16 ? "no-face" : null))];
        var finish = new TimedFinish<VideoFinish>(new(Fit: "fit", Keys: new Dictionary<string, FinishKey[]>
            { ["scaleX"] = [new(0, 1.2)], ["brightness"] = [new(0, .1)] }), 40);
        var (operation, review) = SequenceReframing.Follow(Guid.NewGuid(), finish, new(), samples, 100, 240, 240, 134)!.Value;
        var settings = operation.Settings!;
        Assert.Equal(("fill", "black"), (settings.Fit, settings.Background));
        Assert.Equal(["brightness"], settings.Keys!.Keys);
        Assert.True(operation.PreserveClock);
        // The points live on the clock of the finish that is already there, and the marks on the frames of the sequence.
        Assert.Equal((40, 279), (settings.Framing!.Points[0].Frame, settings.Framing.Points[^1].Frame));
        SequenceFinishing.Validate(settings, 240, 40);
        Assert.Equal(new FollowReview(181, 228, SequenceFollow.PersonLost), Assert.Single(review));

        // Someone's own path, or a person seen in less than half of the shot, never becomes a proposal.
        Assert.Null(SequenceReframing.Follow(Guid.NewGuid(), new(settings), new(), samples, 100, 240, 240, 134));
        Assert.Null(SequenceReframing.Follow(Guid.NewGuid(), null, new(), samples[9..17], 100, 240, 240, 134));
    }

    [Fact]
    public void ReframingPreservesFullPortraitCoverageWhenTheRegionFits()
    {
        var subject = new SequenceReframeRegion(.63, .25, .24, .30);
        var cropped = new VideoFinish(Crop: new(Right: .40));
        var result = SequenceReframing.Suggest(Guid.NewGuid(), cropped, new(), [new(15, subject, null, null)], 134, 240, true);
        Assert.Equal("proposal", result.Status);
        var keys = result.Operation!.Settings!.Keys!;
        Assert.Equal(0, Assert.Single(keys["x"]).Value);
        Assert.Equal(0, Assert.Single(keys["y"]).Value);
        Assert.Equal(1, Assert.Single(keys["scaleX"]).Value);
    }
}

using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

public sealed partial class SequenceReviewTests
{
    [Fact]
    public async Task ZoomBoardMatchesExportAndPreservesTimedTracksWithoutSavingTheProposal()
    {
        var (project, source, factory, paths, sequences) = await SetupAsync(false,
            "color=c=0x164b8a:s=108x192:r=30:d=1.2,drawbox=x=59:y=62:w=20:h=36:c=red:t=fill");
        var transcriptId = Guid.NewGuid();
        var transcriptPath = Path.Combine(_root, "zoom-words.json");
        await File.WriteAllTextAsync(transcriptPath, """
            {"duration":1.2,"wordTimestamps":true,"segments":[{"start":0.34,"end":0.9,"text":"A fala",
            "words":[{"start":0.34,"end":0.5,"text":"A"},{"start":0.64,"end":0.9,"text":"fala"}]}]}
            """);
        var hash = Convert.ToHexStringLower(SHA256.HashData(await File.ReadAllBytesAsync(transcriptPath)));
        await using (var db = factory.CreateDbContext())
        {
            db.TranscriptRevisions.Add(new() { Id = transcriptId, ProjectId = project, IsCurrent = true, IsWordAnalysisCompatible = true,
                SourceFingerprint = Convert.ToHexStringLower(SHA256.HashData(await File.ReadAllBytesAsync(source))),
                ContentHash = hash, JsonPath = transcriptPath, DurationSeconds = 1.2, WordCount = 2 });
            await db.SaveChangesAsync();
        }
        var segment = Guid.NewGuid();
        var initial = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Base", [new(segment, null)]), default);
        var baseSettings = new VideoFinish(Fit: "fill", Background: "black",
            Keys: new Dictionary<string, FinishKey[]> { ["saturation"] = [new(0, .9)] });
        var basis = await sequences.AssembleAsync(project, Batch(initial.Revision.Id, "Com legenda",
            new SetVideoFinish(segment, baseSettings), new PutCaption(segment, "fala", 8, 25, "A fala")), false, default);
        var basisId = basis.Revision!.Id;
        var zoom = new ZoomSegment(segment, "punch-in", null, new(transcriptId, hash, 0), new(.65, .42, .3, .3), 1.45, 0, 26);
        var input = Batch(basisId, "Zoom", zoom);
        var invalid = Batch(basisId, "Inválido", new SetCaptions(segment, false), zoom with { Word = new(transcriptId, "stale", 0) });
        var error = await Assert.ThrowsAsync<AssemblyOperationException>(() => sequences.AssembleAsync(project, invalid, false, default));
        Assert.Equal(1, error.Index);
        var preview = await sequences.AssembleAsync(project, input, true, default);
        Assert.Null(preview.Revision);
        Assert.Equal(new ZoomFrames(9, 10, 26), Assert.Single(preview.ZoomPreviews!).Frames);
        Assert.Equal(new[] { segment }, preview.Diff.Segments.Changed);
        Assert.Empty(preview.Diff.Tracks.Changed);
        Assert.Equal(basis.Document.DurationFrames, preview.Document.DurationFrames);
        Assert.Equal(basis.Document.Segments[0].Transcript, preview.Document.Segments[0].Transcript);
        var spec = new SequenceReviewSpec("export", 0, basis.Document.DurationFrames, [], null, null, null);
        Assert.Equal(new SequenceRenderPlan(basis.Document, new Dictionary<Guid, EditDocument>()).Captions(spec),
            new SequenceRenderPlan(preview.Document, new Dictionary<Guid, EditDocument>()).Captions(spec));

        var reviews = Service(factory, paths);
        var board = Path.Combine(_root, "zoom-simulation.png");
        await File.WriteAllBytesAsync(board,
            await reviews.RenderZoomPreviewAsync(preview.Document, preview.ZoomPreviews![0].Frames, default));
        var stillCurrent = await sequences.GetStateAsync(project, default);
        Assert.Equal(basisId, stillCurrent.CurrentRevisionId);
        Assert.Equal(2, stillCurrent.History.Count);
        await using (var db = factory.CreateDbContext()) Assert.Empty(await db.SequenceReviewWorks.ToListAsync());
        var saved = await sequences.AssembleAsync(project, input, false, default);
        var savedId = saved.Revision!.Id;
        Assert.Equal(SequenceReviewJson.Write(preview.Document), SequenceReviewJson.Write(saved.Document));
        Assert.Equal(savedId, (await sequences.AssembleAsync(project, input, false, default)).Revision!.Id);
        await Assert.ThrowsAsync<SequenceConflictException>(() => sequences.AssembleAsync(project, input with { Name = "Alterado" }, false, default));
        var export = await Artifact(savedId, Request("export"), "zoom.mp4");
        var before = await Artifact(basisId, Request("audio"), "voz-antes.wav");
        var after = await Artifact(savedId, Request("audio"), "voz-depois.wav");
        Assert.Equal(await PcmBytesAsync(before), await PcmBytesAsync(after));

        long[] frames = [9, 10, 26];
        var redAreas = new List<int>();
        for (var index = 0; index < frames.Length; index++)
        {
            var pixels = await DecodeAsync(board, "zoom-board-tile.raw",
                ["-vf", $"crop=270:480:{4 + index * 274}:4,scale=32:56", "-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo"]);
            var exported = await PixelBytesAsync(export, frames[index]);
            Assert.InRange(PixelDifference(pixels, exported), 0, 4);
            redAreas.Add(Enumerable.Range(0, 32 * 56).Count(pos => pixels[pos * 3] > pixels[pos * 3 + 2] + 80));
        }
        Assert.InRange(redAreas[0], 60, 85);
        Assert.True(redAreas[1] >= redAreas[0] * 1.8, string.Join(", ", redAreas));
        Assert.Equal(redAreas[0], redAreas[2]);

        async Task<string> Artifact(Guid revision, SequenceReviewRequest request, string name) =>
            await SaveAsync(reviews, project, revision, await RunAsync(reviews, factory, project, revision, request), name);
    }

    [Fact]
    public async Task ZoomKeepsHistoricalCutLayoutOutsideTheEventAndTracksLaterOperations()
    {
        var (project, _, factory, paths, sequences) = await SetupAsync(false,
            "testsrc2=s=160x96:r=30:d=1.2");
        var clip = Guid.NewGuid();
        var editId = Guid.NewGuid();
        var layout = new EditLayout(1.15, .23, -.13, .12, .08, .76, .8);
        var edit = new EditDocument(1, 0, 1.1, layout, new(), new(false, []));
        await using (var db = factory.CreateDbContext())
        {
            db.Clips.Add(new() { Id = clip, ProjectId = project, Title = "Corte", StartSeconds = 0, EndSeconds = 1.1 });
            db.EditRevisions.Add(new() { Id = editId, ClipId = clip, RevisionNumber = 1, DocumentJson = SequenceReviewJson.Write(edit) });
            await db.SaveChangesAsync();
        }
        var segment = Guid.NewGuid();
        var initial = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Corte", [new(segment, editId)]), default);
        var id = initial.Revision.Id;
        var zoom = new ZoomSegment(segment, "punch-in", 9, null, new(.65, .42, .3, .3), 1.2, 0, 20);
        var proposed = await sequences.AssembleAsync(project, Batch(id, "Zoom no corte", zoom), true, default);
        var settings = proposed.Document.Assembly!.Segments[0].VideoFinish!.Settings;
        Assert.Equal(new FinishCrop(.12, .08, .12, .12), settings.Crop! with
            { Right = Math.Round(settings.Crop.Right, 2), Bottom = Math.Round(settings.Crop.Bottom, 2) });
        Assert.Equal(.23 * 540, SequenceFinishing.Sample(settings.Keys!["x"], 8, 0));
        Assert.Equal(-.13 * 960, SequenceFinishing.Sample(settings.Keys["y"], 20, 0));
        Assert.Equal(1.15, SequenceFinishing.Sample(settings.Keys["scaleX"], 20, 1));
        var reviews = Service(factory, paths);
        var board = Path.Combine(_root, "legacy-zoom.png");
        await File.WriteAllBytesAsync(board,
            await reviews.RenderZoomPreviewAsync(proposed.Document, Assert.Single(proposed.ZoomPreviews!).Frames, default));
        foreach (var (index, frame) in new[] { (0, 8), (2, 20) })
        {
            var still = await RunAsync(reviews, factory, project, id, Request("frame", frame));
            var old = await SaveAsync(reviews, project, id, still, $"legacy-{frame}.png");
            var pixels = await DecodeAsync(board, "zoom-legacy-tile.raw",
                ["-vf", $"crop=270:480:{4 + index * 274}:4,scale=32:56", "-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo"]);
            Assert.InRange(PixelDifference(pixels, await PixelBytesAsync(old, null)), 0, 5);
        }

        var right = Guid.NewGuid();
        var moved = await sequences.AssembleAsync(project, Batch(id, "Divisão", zoom, new SplitSegment(segment, right, 9),
            new MoveSegment(right, 40)), true, default);
        Assert.Equal(new ZoomFrames(8, 40, 51), Assert.Single(moved.ZoomPreviews!).Frames);
        var overridden = await sequences.AssembleAsync(project, Batch(id, "Substituído", zoom, new SetVideoFinish(segment, new())), true, default);
        Assert.Empty(overridden.ZoomPreviews!);
    }

    [Fact]
    public void ParseZoomRequiresRegionAndRejectsUnknownNestedPropertiesAtTheOperationIndex()
    {
        var projectSegment = Guid.NewGuid();
        var batch = Batch(Guid.NewGuid(), "Zoom", new ZoomSegment(projectSegment, "in", 1, null, new(.5, .5, .3, .3), 1.2, 5, null));
        var json = JsonSerializer.Serialize(batch, SequenceAssemblyContract.Json);
        using var valid = JsonDocument.Parse(json);
        Assert.Equal(batch.Operations[0], Assert.Single(SequenceAssemblyContract.Parse(valid.RootElement).Operations));
        using var invalid = JsonDocument.Parse(json.Replace("\"width\":0.3", "\"unexpectedWidth\":0.3", StringComparison.Ordinal));
        Assert.Equal(0, Assert.Throws<AssemblyOperationException>(() => SequenceAssemblyContract.Parse(invalid.RootElement)).Index);
        var original = new SetVideoFinish(projectSegment, new());
        Assert.DoesNotContain("preserveClock", JsonSerializer.Serialize<AssemblyOperation>(original, SequenceAssemblyContract.Json));
    }

    private static AssemblyRequest Batch(Guid revision, string name, params AssemblyOperation[] operations) =>
        new(SequenceAssemblyContract.Name, SequenceAssemblyContract.Version, Guid.NewGuid(), revision, name, operations);
}

using System.Text.Json;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

public sealed partial class SequenceReviewTests
{
    /// <summary>Four colours, one in each corner, and a border: a stretched, cropped or barred picture shows at once.</summary>
    private const string LyingPicture = "color=c=red:s=320x180:r=30:d=1.2,drawbox=x=160:y=0:w=160:h=90:c=green:t=fill," +
        "drawbox=x=0:y=90:w=160:h=90:c=blue:t=fill,drawbox=x=160:y=90:w=160:h=90:c=yellow:t=fill,drawbox=c=white:t=6";

    [Fact]
    public async Task TheFirstRevisionChoosesTheFormatAndNoOtherChangesIt()
    {
        var (project, _, factory, _, sequences) = await SetupAsync(false, LyingPicture);
        var request = new SaveSequenceRequest(Guid.NewGuid(), null, "Deitada", [new(Guid.NewGuid(), null)], "horizontal");
        var first = await sequences.SaveAsync(project, request, default);
        Assert.Equal((6, "horizontal"), (first.Document.Version, first.Document.Format));
        Assert.Equal(first.Revision.Id, (await sequences.SaveAsync(project, request, default)).Revision.Id);
        await Assert.ThrowsAsync<SequenceConflictException>(() => sequences.SaveAsync(project, request with { Format = null }, default));

        var next = new SaveSequenceRequest(Guid.NewGuid(), first.Revision.Id, "Outra", [new(Guid.NewGuid(), null)]);
        var refused = await Assert.ThrowsAsync<ArgumentException>(() => sequences.SaveAsync(project, next with { Format = "vertical" }, default));
        Assert.Contains("o formato não muda depois da primeira versão", refused.Message);
        var second = await sequences.SaveAsync(project, next, default);
        Assert.Equal("horizontal", second.Document.Format);
        Assert.Equal(second.Revision.Id, (await sequences.SaveAsync(project, next, default)).Revision.Id);

        var cut = await sequences.AssembleAsync(project, Batch(second.Revision.Id, "Corte", new TrimSegment(second.Document.Segments[0].Id, 6, 24, null, "close")), false, default);
        Assert.Equal((6, 18L), (cut.Document.Version, cut.Document.DurationFrames));
        var back = await sequences.AssembleAsync(project, Batch(cut.Revision!.Id, "Volta", new UndoAssembly()), false, default);
        Assert.Equal((6, "horizontal"), (back.Document.Version, back.Document.Format));
        var wrong = await Assert.ThrowsAsync<MontageException>(() => sequences.MontageAsync(project, Lying(back.Revision!.Id) with { Format = "vertical" }, true, default));
        Assert.Equal("format", Assert.Single(wrong.Problems).Field);
        Assert.Equal("horizontal", (await sequences.MontageAsync(project, Lying(back.Revision!.Id) with { Format = null }, false, default)).Document.Format);

        // What was written is opened as it is, and a document that contradicts itself is not.
        await using var db = factory.CreateDbContext();
        var row = await db.EditingSequenceRevisions.AsNoTracking().SingleAsync(item => item.Id == cut.Revision.Id);
        Assert.Equal(row.DocumentJson, JsonSerializer.Serialize(SequenceService.ToRevision(row).Document, new JsonSerializerOptions(JsonSerializerDefaults.Web)));
        row.DocumentJson = row.DocumentJson.Replace("\"version\":6", "\"version\":3", StringComparison.Ordinal);
        Assert.Throws<InvalidDataException>(() => SequenceService.ToRevision(row));
    }

    /// <summary>Not without a choice. The phone writes a standing video as a lying one with a rotation: its size alone would let it in.</summary>
    [Theory]
    [InlineData("s=180x320", false)]
    [InlineData("s=320x180", true)]
    public async Task AStandingOriginalDoesNotStartAHorizontalSequence(string size, bool turned)
    {
        var (project, source, factory, _, sequences) = await SetupAsync(false, $"color=c=red:{size}:r=30:d=0.2", "anullsrc=r=48000:d=0.2", .2);
        if (turned)
        {
            var phone = Path.Combine(_root, "celular.mp4");
            await _runner.RunAsync("ffmpeg", ["-v", "error", "-display_rotation", "90", "-i", source, "-map", "0:v", "-c", "copy", phone], default);
            await using var db = factory.CreateDbContext();
            await db.Projects.ExecuteUpdateAsync(change => change.SetProperty(row => row.SourcePath, phone));
        }
        var refused = await Assert.ThrowsAsync<SequenceChoiceException>(() =>
            sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Deitada", [new(Guid.NewGuid(), null)], "horizontal"), default));
        Assert.Contains("Esta gravação tem 180 × 320", refused.Message);
        Assert.Equal(("original", "picture-fit-missing"), (refused.Field, refused.Reason));
        var problem = Assert.Single((await Assert.ThrowsAsync<MontageException>(() => sequences.MontageAsync(project, Lying(null), true, default))).Problems);
        Assert.Equal(("original", "picture-fit-missing", refused.Message, refused.Message), (problem.Field, problem.Reason, problem.Message, problem.Sentence));
    }

    private const string StandingPicture = "color=c=red:s=180x320:r=30:d=0.2";
    private static SaveSequenceRequest Chosen() => new(Guid.NewGuid(), null, "Deitada", [new(Guid.NewGuid(), null)], "horizontal", new("fit", "blur"));

    [Fact]
    public async Task TheChoiceForTheOriginalIsPartOfTheRequestAndOnlyOfTheHorizontal()
    {
        var (project, _, _, _, sequences) = await SetupAsync(false, StandingPicture, "anullsrc=r=48000:d=0.2", .2);
        Assert.Contains("só vale no vídeo deitado", (await Assert.ThrowsAsync<ArgumentException>(() =>
            sequences.SaveAsync(project, Chosen() with { Format = null }, default))).Message);
        var request = Chosen();
        var first = await sequences.SaveAsync(project, request, default);
        Assert.Equal(new SequenceOriginal(180, 320, null, "fit", "blur"), first.Document.Original);
        Assert.Equal(first.Revision.Id, (await sequences.SaveAsync(project, request, default)).Revision.Id);
        await Assert.ThrowsAsync<SequenceConflictException>(() => sequences.SaveAsync(project, request with { Original = new("fill") }, default));
    }

    [Fact]
    public async Task TheNextVersionsKeepTheChoiceUntilAnotherOneIsGiven()
    {
        var (project, _, _, _, sequences) = await SetupAsync(false, StandingPicture, "anullsrc=r=48000:d=0.2", .2);
        var first = await sequences.SaveAsync(project, Chosen(), default);
        var cut = await sequences.AssembleAsync(project, Batch(first.Revision.Id, "Corte", new TrimSegment(first.Document.Segments[0].Id, 0, 3, null, "close")), false, default);
        var montage = await sequences.MontageAsync(project, Lying(cut.Revision!.Id) with { Segments = [new(null, 0, .1m, null, null, null, null)] }, false, default);
        Assert.All([cut.Document, montage.Document], document => Assert.Equal(first.Document.Original, document.Original));
        var again = await sequences.MontageAsync(project, Lying(montage.Revision!.Id) with { Original = new("fill"), Segments = [new(null, 0, .1m, null, null, null, null)] }, true, default);
        Assert.Equal(new SequenceOriginal(180, 320, null, "fill"), again.Document.Original);
    }

    [Fact]
    public async Task ACutThatLeavesPartOfTheScreenEmptyDoesNotEnterTheHorizontalAndACaptionedOneDoes()
    {
        var (project, _, factory, _, sequences) = await SetupAsync(false, LyingPicture);
        var plain = await CutAsync(new(), new(false, [new("c", 0, .2, "Oi")]));
        var framed = await CutAsync(new(Scale: .8), new(false, []));
        var closer = await CutAsync(new(Scale: 1.2), new(false, []));
        var captioned = await CutAsync(new(), new(true, [new("c", 0, .2, "Oi")]));
        var saved = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Cortes", [new(Guid.NewGuid(), plain)], "horizontal"), default);
        var alone = await Assert.ThrowsAsync<SequenceChoiceException>(() => SaveCutAsync(framed));
        Assert.Contains("O enquadramento deste corte salvo deixa parte", alone.Message);
        Assert.Equal(("original", "picture-fit-missing"), (alone.Field, alone.Reason));
        var refused = await Assert.ThrowsAsync<AssemblyOperationException>(() => sequences.AssembleAsync(project,
            Batch(saved.Revision.Id, "Insere", new InsertSegment(Guid.NewGuid(), framed, 18, "gap")), true, default));
        Assert.Contains("O enquadramento deste corte salvo deixa parte", refused.Message);
        Assert.Equal("original", Assert.IsType<SequenceChoiceException>(refused.InnerException).Field);
        // The zoom starts from the framing of the cut, and nothing of it is left behind.
        var near = Guid.NewGuid();
        var zoomed = await sequences.AssembleAsync(project, Batch(saved.Revision.Id, "Insere", new InsertSegment(near, closer, 18, "gap"),
            new ZoomSegment(near, "in", 20, null, new(.5, .5, .2, .2), 1.5, 3, null)), true, default);
        var look = zoomed.Document.Assembly!.Segments.Single(item => item.Input.Id == near).VideoFinish!.Settings;
        Assert.Equal(("fill", "black", 1.2, 1.8), (look.Fit, look.Background, look.Keys!["scaleX"][0].Value, Math.Round(look.Keys["scaleX"][^1].Value, 6)));
        Assert.Equal("Oi", Assert.Single((await SaveCutAsync(captioned)).Document.Tracks.Single(track => track.Kind == "captions").Items).Text);

        Task<SequenceRevision> SaveCutAsync(Guid edit) =>
            sequences.SaveAsync(project, new(Guid.NewGuid(), saved.Revision.Id, "Cortes", [new(Guid.NewGuid(), edit)]), default);

        async Task<Guid> CutAsync(EditLayout layout, EditCaptions captions)
        {
            var (clip, edit) = (Guid.NewGuid(), Guid.NewGuid());
            await using var db = factory.CreateDbContext();
            db.Clips.Add(new() { Id = clip, ProjectId = project, SequenceNumber = await db.Clips.CountAsync(), Title = "Corte", StartSeconds = 0, EndSeconds = .6 });
            db.EditRevisions.Add(new() { Id = edit, ClipId = clip, RevisionNumber = 1, DocumentJson = SequenceReviewJson.Write(new EditDocument(1, 0, .6, layout, new(), captions)) });
            await db.SaveChangesAsync();
            return edit;
        }
    }

    [Fact]
    public void TheReviewsThatMeasureTheVerticalScreenAreRefusedAndSoIsAnExportOverTwentyMinutes()
    {
        var brief = Document(60);
        Assert.All(SequenceHorizontal.Gaps.SelectMany(gaps => gaps.Reviews.Keys), mode =>
        {
            Assert.Contains(mode, SequenceReviewRequest.Modes);
            Assert.EndsWith("no vídeo deitado (1920 × 1080).", Assert.Throws<ArgumentException>(() => Request(mode).Resolve(brief, null)).Message);
        });
        Assert.Equal(1800, Request("export").Resolve(brief, null).EndFrame);
        Assert.Contains("no máximo 20 minutos", Assert.Throws<ArgumentException>(() => Request("export").Resolve(Document(1201), null)).Message);
        // A long original is where the work starts: only the finished video has a limit.
        Assert.Equal(30, Request("segment", 0, 30).Resolve(Document(3600), null).EndFrame);
        Assert.Equal("sequence-1920x1080-30fps-48khz-v2/perception-v1", SequenceReviewRenderer.RecipeFor(brief, SequenceReviewRenderer.PerceptionRecipe));

        static SequenceDocument Document(int seconds) => SequenceProjection.Build(Guid.NewGuid(), "Aula", new(Guid.NewGuid(), "aula.mp4", new string('a', 64), 0,
            seconds * 1_000_000L, [new(0, "video", new(1, 30), 0, seconds * 30, null)]), [new(Guid.NewGuid(), null, null, "Aula", 0, seconds, null, [])], "horizontal");
    }

    /// <summary>The smallest whole path: cut, preview and export, with sound, on the lying screen.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task AHorizontalCutIsExportedWithItsSoundAndFillsTheWholeScreen()
    {
        var (project, _, factory, paths, sequences) = await SetupAsync(false, LyingPicture);
        var saved = await sequences.MontageAsync(project, Lying(null), false, default);
        var reviews = Service(factory, paths);
        var job = await RunAsync(reviews, factory, project, saved.Revision!.Id, Request("export"));
        Assert.StartsWith("sequence-1920x1080-", job.Result!.Inputs.Recipe);
        var movie = await SaveAsync(reviews, project, saved.Revision.Id, job, "deitado.mp4");
        var probe = await _runner.RunAsync("ffprobe", ["-v", "error", "-show_entries", "stream=codec_type,width,height,nb_frames", "-of", "csv=p=0", movie], default);
        Assert.Equal(["video,1920,1080,27", "audio"], probe.StandardOutput.Split('\n', StringSplitOptions.RemoveEmptyEntries).Select(line => line.Trim()).Select(line => line.StartsWith("audio") ? "audio" : line));

        var pixels = await PixelBytesAsync(movie, 10, "1920:1080");
        (int R, int G, int B) At(int x, int y) => (pixels[(y * 1920 + x) * 3], pixels[(y * 1920 + x) * 3 + 1], pixels[(y * 1920 + x) * 3 + 2]);
        // The white border of the original touches the four edges: no bar, no crop.
        Assert.All([At(960, 4), At(960, 1075), At(4, 540), At(1915, 540)], edge => Assert.True(edge is { R: > 200, G: > 200, B: > 200 }, $"{edge}"));
        Assert.True(At(480, 270) is { R: > 200, G: < 60, B: < 60 } && At(1440, 270) is { R: < 60, G: > 90, B: < 60 });
        Assert.True(At(480, 810) is { R: < 60, G: < 60, B: > 200 } && At(1440, 810) is { R: > 200, G: > 200, B: < 60 });
        // The tone of the original starts at 0.4 s, and the cut starts at 0.1 s.
        Assert.InRange(FirstSignificantSample(await PcmBytesAsync(movie)), 14_300, 14_600);

        var board = await SaveAsync(reviews, project, saved.Revision.Id, await RunAsync(reviews, factory, project, saved.Revision.Id, Request("board") with { BoardCount = 2 }), "prancha.png");
        var size = await _runner.RunAsync("ffprobe", ["-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", board], default);
        Assert.Equal("972,278", size.StandardOutput.Trim());
    }

    private static ClipMontage Lying(Guid? expected) => new(SequenceMontage.Contract, 1, Guid.NewGuid(), expected, "Deitado", null, null,
        [new(null, .1m, 1, null, null, null, null)], null, null, null, Format: "horizontal");
}

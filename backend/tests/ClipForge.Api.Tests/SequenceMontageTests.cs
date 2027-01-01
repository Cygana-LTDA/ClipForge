using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

public sealed partial class SequenceReviewTests
{
    [Fact]
    public async Task OneMontageWritesOneRevisionOnceAndNothingWhenItIsWrong()
    {
        var (project, _, factory, _, sequences) = await SetupAsync(false);
        var montage = Parse(Guid.NewGuid(), null);
        var preview = await sequences.MontageAsync(project, montage, true, default);
        Assert.Null(preview.Revision);
        Assert.Empty((await sequences.GetStateAsync(project, default)).History);

        var wrong = Parse(Guid.NewGuid(), null, end: 9);
        Assert.Equal("segments[1].endSeconds", (await Assert.ThrowsAsync<MontageException>(() => sequences.MontageAsync(project, wrong, false, default))).Problems[0].Field);
        await using (var db = factory.CreateDbContext()) Assert.Equal(0, await db.EditingSequences.CountAsync());

        var saved = await sequences.MontageAsync(project, montage, false, default);
        Assert.Equal(JsonSerializer.Serialize(preview.Document), JsonSerializer.Serialize(saved.Document));
        var replay = await sequences.MontageAsync(project, montage, false, default);
        Assert.Equal(saved.Revision!.Id, replay.Revision!.Id);
        Assert.Equal(JsonSerializer.Serialize(saved.Segments), JsonSerializer.Serialize(replay.Segments));
        await Assert.ThrowsAsync<SequenceConflictException>(() => sequences.MontageAsync(project, montage with { Name = "Outro" }, false, default));
        await Assert.ThrowsAsync<SequenceConflictException>(() => sequences.MontageAsync(project, Parse(Guid.NewGuid(), null), false, default));

        // A second montage replaces the content and leaves the first in the history.
        var next = await sequences.MontageAsync(project, Parse(Guid.NewGuid(), saved.Revision.Id), false, default);
        Assert.Equal(new[] { 2, 1 }, (await sequences.GetStateAsync(project, default)).History.Select(revision => revision.Number));
        // Another clip saved meanwhile: a simulation of the old document still answers, and says what saving would meet.
        var late = await sequences.MontageAsync(project, Parse(Guid.NewGuid(), null), true, default);
        Assert.Equal((null, (Guid?)next.Revision!.Id), (late.Revision, late.Stale!.CurrentRevisionId));
        Assert.Null(preview.Stale);
        // Pictures of a document already saved are of that version, even after the sequence moved on.
        Assert.Equal(JsonSerializer.Serialize(saved.Document), JsonSerializer.Serialize(await sequences.SavedMontageAsync(project, montage, default)));
        // It is an ordinary revision: every operation still works on it.
        var edited = await sequences.AssembleAsync(project, Batch(next.Revision!.Id, "Depois",
            new SetFade(next.Segments[0].SegmentIds[0], "audio", 1, 1)), false, default);
        Assert.Equal(3, edited.Revision!.Number);

        // Saved by a program that cut the same request somewhere else: what is said of the version is what is in it.
        await using (var db = factory.CreateDbContext())
        {
            var row = await db.EditingSequenceRevisions.SingleAsync(row => row.Id == saved.Revision.Id);
            row.DocumentJson = row.DocumentJson.Replace("\"startSeconds\":0.5,\"endSeconds\":1", "\"startSeconds\":0.51,\"endSeconds\":0.9", StringComparison.Ordinal);
            await db.SaveChangesAsync();
        }
        var old = (await sequences.MontageAsync(project, montage, false, default)).Segments;
        Assert.Equal((0m, .5m, 15L, .51m, .9m, 27L), (old[0].StartSeconds, old[0].EndSeconds, old[0].EndFrame, old[1].StartSeconds, old[1].EndSeconds, old[1].EndFrame));
    }

    [Fact]
    public async Task ManyFramesInOnePassAreTheFramesOneAtATime()
    {
        // A picture that is another one in every frame.
        var (project, _, factory, paths, sequences) = await SetupAsync(false, "testsrc2=s=192x160:r=30:d=1.2");
        var document = (await sequences.MontageAsync(project, Parse(Guid.NewGuid(), null), true, default)).Document;
        var reviews = Service(factory, paths);
        // Five frames cross the size of a batch, so FFmpeg runs twice; both layouts and the title are among them.
        long[] frames = [0, 4, 8, 16, 20];
        var together = await reviews.FinishedFramesAsync(document, frames, default);
        Assert.Equal(frames.Length, together.Length);
        // The last one is the only one of the second batch: a wrong order or a wrong batch would show here.
        Assert.Equal(await reviews.FinishedFrameAsync(document, frames[^1], default), together[^1]);
        Assert.Equal(frames.Length, together.Select(Convert.ToBase64String).Distinct().Count());
        Assert.Equal([0L, 45], SequenceStills.Read("0,45"));
        Assert.Throws<ArgumentException>(() => SequenceStills.Read(string.Join(',', Enumerable.Range(0, SequenceStills.MaxFrames + 1))));
    }

    [Theory]
    [InlineData("""{"name":"x"}""", "expectedCurrentRevisionId")]
    [InlineData("""{"expectedCurrentRevisionId":null,"titulo":"x"}""", "titulo")]
    [InlineData("""{"expectedCurrentRevisionId":null,"segments":[{"layout":{"kind":"split","divider":3}}]}""", "segments[0].layout.divider")]
    [InlineData("""{"expectedCurrentRevisionId":null,"segments":[{"startSeconds":"1"}]}""", "segments[0].startSeconds")]
    public void TheMontageContractNamesTheFieldItCannotRead(string json, string field)
    {
        using var document = JsonDocument.Parse(json);
        Assert.Equal(field, Assert.Throws<MontageException>(() => SequenceMontageContract.Parse(document.RootElement)).Problems[0].Field);
    }

    [Fact]
    [Trait("Category", "Render")]
    public async Task TheSplitShowsTwoPlacesOfTheSameMomentWithTheGapBetweenThem()
    {
        // Red on the left half of the original, blue on the right one.
        var (project, _, factory, paths, sequences) = await SetupAsync(false,
            "color=red:s=320x180:r=30:d=1.2,drawbox=x=160:y=0:w=160:h=180:c=blue:t=fill");
        await using (var db = factory.CreateDbContext())
            await db.Projects.ExecuteUpdateAsync(change => change.SetProperty(row => row.Width, 320).SetProperty(row => row.Height, 180));
        var saved = await sequences.MontageAsync(project, Parse(Guid.NewGuid(), null), false, default);
        var reviews = Service(factory, paths);
        var still = await SaveAsync(reviews, project, saved.Revision!.Id,
            await RunAsync(reviews, factory, project, saved.Revision.Id, Request("frame", 20)), "split.png");
        var pixels = await PixelBytesAsync(still, null, "1080:1920");
        (int R, int B) At(int y) => (pixels[(y * 1080 + 540) * 3], pixels[(y * 1080 + 540) * 3 + 2]);
        Assert.True(At(20) is { R: > 200, B: < 60 } && At(930) is { R: > 200, B: < 60 });
        Assert.True(At(960) is { R: < 30, B: < 30 });
        Assert.True(At(990) is { R: < 60, B: > 200 } && At(1900) is { R: < 60, B: > 200 });
    }

    /// <summary>The camera cuts at frames 16 and 33 of a recording at 23.976, and what is white goes to the other half of it. The window follows at the first
    /// cut and the montage at the second, so one frame of either at another moment is black. The sound never stops: the seam goes to
    /// 1.376667 s, between two milliseconds, which is all that the clock of an MKV has.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task TheWindowAndTheSeamChangeWithThePictureAndTheSoundGoesOn()
    {
        var (project, _, factory, paths, sequences) = await SetupAsync(false, "color=black:s=192x160:r=24000/1001:d=2," +
            "drawbox=x=0:y=0:w=96:h=160:c=white:t=fill:enable='lt(n,16)+gte(n,33)',drawbox=x=96:y=0:w=96:h=160:c=white:t=fill:enable='between(n,16,32)'",
            "aevalsrc=0.25*sin(2*PI*440*t):s=48000:d=2", 2);
        await using (var db = factory.CreateDbContext())
            await db.Projects.ExecuteUpdateAsync(change => change.SetProperty(row => row.Width, 192).SetProperty(row => row.Height, 160));
        using var json = JsonDocument.Parse($$$"""
            {"contract":"clipforge.clip-montage","version":1,"requestId":"{{{Guid.NewGuid()}}}","expectedCurrentRevisionId":null,"name":"Emenda",
             "segments":[
               {"startSeconds":0.11,"endSeconds":1.376375,"layout":{"kind":"full-screen","view":{"size":0.5,"points":[
                 {"seconds":0.11,"x":0.25,"y":0.5,"curve":"hold"},{"seconds":0.667333,"x":0.75,"y":0.5} ] } } },
               {"startSeconds":1.376375,"endSeconds":1.9,"layout":{"kind":"full-screen","view":{"size":0.5,"points":[{"x":0.25,"y":0.5} ] } } } ] }
            """);
        var saved = await sequences.MontageAsync(project, SequenceMontageContract.Parse(json.RootElement), false, default);
        var reviews = Service(factory, paths);
        var movie = await SaveAsync(reviews, project, saved.Revision!.Id, await RunAsync(reviews, factory, project, saved.Revision.Id, Request("export")), "emenda.mp4");

        var frames = await DecodeAsync(movie, "brightness.raw", ["-an", "-vf", "scale=1:1:flags=area", "-pix_fmt", "gray", "-f", "rawvideo"]);
        Assert.Equal(saved.Document.DurationFrames, frames.Length);
        Assert.Equal([], frames.Index().Where(frame => frame.Item < 200).Select(frame => frame.Index));

        var pcm = await PcmBytesAsync(movie);
        var seam = (int)saved.Segments[0].EndFrame * SequenceRenderPlan.SamplesPerFrame;
        double Heard(int sample) => BitConverter.ToInt16(pcm, sample * 4) / 32768d;
        double Recorded(int sample) => Math.Sin(2 * Math.PI * 440 * (.11 + sample / 48_000d));
        double Likeness(int from, int to)
        {
            double both = 0, heard = 0, recorded = 0;
            for (var i = from; i < to; i++) (both, heard, recorded) = (both + Heard(i) * Recorded(i), heard + Heard(i) * Heard(i), recorded + Recorded(i) * Recorded(i));
            return both / Math.Sqrt(heard * recorded);
        }
        // Across the seam: a silence, a repetition or a jump of a few milliseconds would all take the wave away from the one that was recorded.
        Assert.InRange(Likeness(seam - 2400, seam + 2400), .995, 1);
    }

    private static ClipMontage Parse(Guid requestId, Guid? expected, double end = 1)
    {
        using var json = JsonDocument.Parse($$$$"""
            {"contract":"clipforge.clip-montage","version":1,"requestId":"{{{{requestId}}}}",
             "expectedCurrentRevisionId":{{{{(expected is null ? "null" : $"\"{expected}\"")}}}},"name":"Clipe",
             "segments":[
               {"startSeconds":0,"endSeconds":0.5},
               {"startSeconds":0.5,"endSeconds":{{{{end.ToString(System.Globalization.CultureInfo.InvariantCulture)}}}},
                "layout":{"kind":"split","dividerY":960,"gap":16,"top":{"points":[{"x":0.2,"y":0.5}],"size":0.3},
                "bottom":{"points":[{"x":0.8,"y":0.5}],"size":0.3}}}],
             "titles":[{"text":"OI","startSeconds":0,"endSeconds":0.4,"style":{"size":90}}]}
            """);
        return SequenceMontageContract.Parse(json.RootElement);
    }
}

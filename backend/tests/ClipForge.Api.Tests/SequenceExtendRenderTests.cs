using System.Security.Cryptography;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

public sealed partial class SequenceReviewTests
{
    [Fact]
    [Trait("Category", "Render")]
    public async Task AStretchedSegmentExportsTheFramesAndTheSoundOfOneBornWithThatSize()
    {
        var (project, source, factory, paths, sequences) = await SetupAsync(false, "testsrc2=s=160x90:r=30:d=1.6", "aevalsrc=0.5*sin(2*PI*(200+300*t)*t):s=48000:d=1.6", 1.6);
        var transcriptId = Guid.NewGuid();
        var transcriptPath = Path.Combine(_root, "words.json");
        await File.WriteAllTextAsync(transcriptPath, $$"""
            {"duration":1.6,"wordTimestamps":true,"segments":[{"start":0,"end":1.6,"text":"fala",
            "words":[{{string.Join(',', Enumerable.Range(0, 10).Select(n => FormattableString.Invariant($"{{\"start\":{n * .15:0.00},\"end\":{n * .15 + .14:0.00},\"text\":\"palavra{n}\"}}")))}}]}]}
            """);
        var hash = Convert.ToHexStringLower(SHA256.HashData(await File.ReadAllBytesAsync(transcriptPath)));
        await using (var db = factory.CreateDbContext())
        {
            db.TranscriptRevisions.Add(new() { Id = transcriptId, ProjectId = project, IsCurrent = true, IsWordAnalysisCompatible = true,
                SourceFingerprint = Convert.ToHexStringLower(SHA256.HashData(await File.ReadAllBytesAsync(source))),
                ContentHash = hash, JsonPath = transcriptPath, DurationSeconds = 1.6, WordCount = 10 });
            await db.SaveChangesAsync();
        }
        // As short as it can be with every look still changing on both sides of the cut: each frame of an export is a tenth of a second.
        const int left = 6, right = 5, from = 12, length = 22;
        var id = Guid.NewGuid();
        var basis = (await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Base", [new(id, null)]), default)).Revision.Id;
        // The one born with the size has the same movement at the same instants of the recording.
        var born = await MakeAsync(basis, from, from + length, left);
        var pulled = await MakeAsync(born, from + left, from + length - right, 0, new ExtendSegment(id, left, right, "ripple"));
        var entry = Assert.Single((await sequences.GetRevisionAsync(project, pulled, default)).Document.Assembly!.Segments);
        Assert.Equal((-left, length), (entry.VideoFinish!.Offset, entry.Length));
        // Words come in on both sides, and one of them completes a caption.
        Assert.Equal([3, 1], entry.Input.Captions.Select(cue => cue.Words!.Count));

        var reviews = Service(factory, paths);
        var one = await DecodedAsync(born, "born");
        Assert.True(one.Length > length);
        Assert.Equal(one, await DecodedAsync(pulled, "pulled"));

        async Task<Guid> MakeAsync(Guid current, int start, int end, int late, params AssemblyOperation[] after)
        {
            var piece = new InsertSegment(id = Guid.NewGuid(), null, 0, "ripple");
            var old = (await sequences.GetRevisionAsync(project, current, default)).Document.Segments[0].Id;
            FinishKey[] Keys(double first, double last) => [new(late, first), new(late + 9, last, "ease-in-out")];
            var look = new VideoFinish(Fit: "fill", Keys: new Dictionary<string, FinishKey[]> { ["scaleX"] = Keys(1, 1.4), ["scaleY"] = Keys(1, 1.4), ["x"] = Keys(0, 90) },
                Framing: new([new(late, .3, .5), new(late + 10, .7, .5)]),
                Grade: new(Grading.Version, Grading.MathVersion, [new("a", "adjust", Keys: new Dictionary<string, FinishKey[]> { ["exposure"] = [new(late, 0), new(late + 5, .8)] })]));
            AssemblyOperation[] operations = [new DeleteSegment(old, "close"), piece, new TrimSegment(id, start, end, null, "close"),
                new WordCaptions(id, transcriptId, hash, 3), new SetVideoFinish(id, look),
                new SetAudioFinish(id, new(new Dictionary<string, FinishKey[]> { ["gain"] = Keys(0, -9) })),
                new SetFade(id, "video", 4, 6), new SetFade(id, "audio", 3, 5), .. after.Select(operation => operation is ExtendSegment extend ? extend with { SegmentId = id } : operation)];
            return (await sequences.AssembleAsync(project, Batch(current, "Trecho", operations), false, default)).Revision!.Id;
        }

        // One line for each picture and each block of sound, as they come out of the finished file.
        async Task<string[]> DecodedAsync(Guid revision, string name)
        {
            var movie = await SaveAsync(reviews, project, revision, await RunAsync(reviews, factory, project, revision, Request("export")), name + ".mp4");
            var lines = Path.Combine(_root, name + ".framemd5");
            await RecordAsync(["-v", "error", "-i", movie, "-f", "framemd5"], lines);
            return [.. (await File.ReadAllLinesAsync(lines)).Where(line => !line.StartsWith('#'))];
        }
    }
}

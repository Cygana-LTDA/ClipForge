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
        var (project, source, factory, paths, sequences) = await SetupAsync(false, "testsrc2=s=160x90:r=30:d=2.4", "aevalsrc=0.5*sin(2*PI*(200+300*t)*t):s=48000:d=2.4", 2.4);
        var transcriptId = Guid.NewGuid();
        var transcriptPath = Path.Combine(_root, "words.json");
        await File.WriteAllTextAsync(transcriptPath, $$"""
            {"duration":2.4,"wordTimestamps":true,"segments":[{"start":0,"end":2.4,"text":"fala",
            "words":[{{string.Join(',', Enumerable.Range(0, 8).Select(n => FormattableString.Invariant($"{{\"start\":{n * .3:0.0},\"end\":{n * .3 + .28:0.00},\"text\":\"palavra{n}\"}}")))}}]}]}
            """);
        var hash = Convert.ToHexStringLower(SHA256.HashData(await File.ReadAllBytesAsync(transcriptPath)));
        await using (var db = factory.CreateDbContext())
        {
            db.TranscriptRevisions.Add(new() { Id = transcriptId, ProjectId = project, IsCurrent = true, IsWordAnalysisCompatible = true,
                SourceFingerprint = Convert.ToHexStringLower(SHA256.HashData(await File.ReadAllBytesAsync(source))),
                ContentHash = hash, JsonPath = transcriptPath, DurationSeconds = 2.4, WordCount = 8 });
            await db.SaveChangesAsync();
        }
        const int left = 12, right = 9;
        var id = Guid.NewGuid();
        var basis = (await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Base", [new(id, null)]), default)).Revision.Id;
        // The one born with the size has the same movement at the same instants of the recording.
        var born = await MakeAsync(basis, 12, 60, left);
        var pulled = await MakeAsync(born, 12 + left, 60 - right, 0, new ExtendSegment(id, left, right, "ripple"));
        var entry = Assert.Single((await sequences.GetRevisionAsync(project, pulled, default)).Document.Assembly!.Segments);
        Assert.Equal((-left, 48), (entry.VideoFinish!.Offset, entry.Length));

        var reviews = Service(factory, paths);
        var one = await DecodedAsync(born, "born");
        Assert.True(one.Length > 48);
        Assert.Equal(one, await DecodedAsync(pulled, "pulled"));

        async Task<Guid> MakeAsync(Guid current, int from, int to, int late, params AssemblyOperation[] after)
        {
            var piece = new InsertSegment(id = Guid.NewGuid(), null, 0, "ripple");
            var old = (await sequences.GetRevisionAsync(project, current, default)).Document.Segments[0].Id;
            FinishKey[] Keys(double first, double last) => [new(late, first), new(late + 20, last, "ease-in-out")];
            var look = new VideoFinish(Fit: "fill", Keys: new Dictionary<string, FinishKey[]> { ["scaleX"] = Keys(1, 1.4), ["scaleY"] = Keys(1, 1.4), ["x"] = Keys(0, 90) },
                Framing: new([new(late, .3, .5), new(late + 24, .7, .5)]),
                Grade: new(Grading.Version, Grading.MathVersion, [new("a", "adjust", Keys: new Dictionary<string, FinishKey[]> { ["exposure"] = [new(late, 0), new(late + 5, .8)] })]));
            AssemblyOperation[] operations = [new DeleteSegment(old, "close"), piece, new TrimSegment(id, from, to, null, "close"),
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

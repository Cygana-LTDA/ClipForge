using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

public sealed partial class SequenceReviewTests
{
    [Fact]
    [Trait("Category", "Render")]
    public async Task TheLitWordFollowsTheTranscriptAndTheOthersStayWhereTheyWere()
    {
        var (project, source, factory, paths, sequences) = await SetupAsync(false, "color=0x404040:s=108x192:r=30:d=2", duration: 2);
        var transcriptId = Guid.NewGuid();
        var transcriptPath = Path.Combine(_root, "words.json");
        await File.WriteAllTextAsync(transcriptPath, """
            {"duration":2,"wordTimestamps":true,"segments":[{"start":0,"end":2,"text":"AVISTOU final Terra",
            "words":[{"start":0,"end":0.5,"text":"AVISTOU"},{"start":0.5,"end":1.0,"text":"final"},{"start":1.0,"end":2,"text":"Terra"}]}]}
            """);
        var hash = Convert.ToHexStringLower(SHA256.HashData(await File.ReadAllBytesAsync(transcriptPath)));
        await using (var db = factory.CreateDbContext())
        {
            db.TranscriptRevisions.Add(new() { Id = transcriptId, ProjectId = project, IsCurrent = true, IsWordAnalysisCompatible = true,
                SourceFingerprint = Convert.ToHexStringLower(SHA256.HashData(await File.ReadAllBytesAsync(source))),
                ContentHash = hash, JsonPath = transcriptPath, DurationSeconds = 2, WordCount = 3 });
            await db.SaveChangesAsync();
        }
        var id = Guid.NewGuid();
        var initial = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Base", [new(id, null)]), default);
        var style = new FinishType(Size: 96, X: 540, Y: 1000);
        var words = new WordCaptions(id, transcriptId, hash, 3);
        var plain = await sequences.AssembleAsync(project, Batch(initial.Revision.Id, "Sem destaque", words, new SetTextFinish(id, new(CaptionStyle: style))), false, default);
        var same = await sequences.AssembleAsync(project, Batch(plain.Revision!.Id, "Mesma cor",
            new SetTextFinish(id, new(CaptionStyle: style, Highlight: new(style.Color, 1)))), false, default);
        var lit = await sequences.AssembleAsync(project, Batch(same.Revision!.Id, "Destaque",
            new SetTextFinish(id, new(CaptionStyle: style, Highlight: new("#FFD400", 1.25)))), false, default);

        var reviews = Service(factory, paths);
        // A word drawn apart, in the same colour and size, has to land on the pixels the whole line would have.
        // One output pixel off would change an edge by about 48 levels at this scale; 24 is half a pixel, what rounding costs.
        var reference = await Still(plain.Revision.Id, 20);
        Assert.InRange(Largest(reference, await Still(same.Revision.Id, 20)), 0, 24);
        var columns = new List<double>();
        foreach (var frame in new[] { 5, 20, 45 })
        {
            var pixels = await Still(lit.Revision!.Id, frame);
            double weight = 0, column = 0;
            for (var index = 0; index < pixels.Length; index += 3)
            {
                var yellow = Math.Max(0, pixels[index] - pixels[index + 2] - 40);
                weight += yellow;
                column += yellow * (index / 3 % 270);
            }
            Assert.True(weight > 1000);
            columns.Add(column / weight);
        }
        Assert.True(columns[0] < columns[1] && columns[1] < columns[2]);

        // The measured area covers the enlarged word, so growing it can never leave the frame unnoticed.
        var before = await Width(plain.Revision.Id);
        Assert.InRange(await Width(lit.Revision!.Id), before + 20, before + 120);

        async Task<byte[]> Still(Guid revision, long frame) => await PixelBytesAsync(await SaveAsync(reviews, project, revision,
            await RunAsync(reviews, factory, project, revision, Request("frame", frame)), "still.png"), null, "270:480");

        async Task<int> Width(Guid revision)
        {
            var path = await SaveAsync(reviews, project, revision, await RunAsync(reviews, factory, project, revision, Request("text-legibility")), "text.json");
            using var report = JsonDocument.Parse(await File.ReadAllBytesAsync(path));
            return report.RootElement.GetProperty("captions")[0].GetProperty("maxWidth").GetInt32();
        }
        static int Largest(byte[] a, byte[] b) => a.Zip(b, (x, y) => Math.Abs(x - y)).Max();
    }
}

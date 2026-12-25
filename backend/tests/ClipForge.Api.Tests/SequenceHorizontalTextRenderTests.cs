using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

public sealed partial class SequenceReviewTests
{
    /// <summary>From the request to the pixels: the lit word, its box and the title in the areas of the lying screen, the same in
    /// the preview and in the export, and the contrast measured behind them.</summary>
    [Fact]
    [Trait("Category", "Render")]
    public async Task TheTextOfAHorizontalClipIsDrawnInItsAreasAndThePreviewIsTheExport()
    {
        var (project, source, factory, paths, sequences) = await SetupAsync(false, "color=0x202020:s=320x180:r=30:d=2,setparams=colorspace=bt709:range=tv", duration: 2);
        var (transcriptId, transcriptPath) = (Guid.NewGuid(), Path.Combine(_root, "deitada.json"));
        await File.WriteAllTextAsync(transcriptPath, """
            {"duration":2,"wordTimestamps":true,"segments":[{"start":0,"end":2,"text":"Esta tela é deitada",
            "words":[{"start":0,"end":0.5,"text":"Esta"},{"start":0.5,"end":1,"text":"tela"},{"start":1,"end":1.2,"text":"é"},{"start":1.2,"end":2,"text":"deitada"}]}]}
            """);
        var hash = Convert.ToHexStringLower(SHA256.HashData(await File.ReadAllBytesAsync(transcriptPath)));
        await using (var db = factory.CreateDbContext())
        {
            db.TranscriptRevisions.Add(new() { Id = transcriptId, ProjectId = project, IsCurrent = true, IsWordAnalysisCompatible = true,
                SourceFingerprint = Convert.ToHexStringLower(SHA256.HashData(await File.ReadAllBytesAsync(source))),
                ContentHash = hash, JsonPath = transcriptPath, DurationSeconds = 2, WordCount = 4 });
            await db.SaveChangesAsync();
        }
        var montage = SequenceMontageContract.Parse(JsonSerializer.SerializeToElement(new
        {
            contract = SequenceMontage.Contract, version = 1, requestId = Guid.NewGuid(), expectedCurrentRevisionId = (Guid?)null, name = "Deitado", format = "horizontal",
            transcript = new { revisionId = transcriptId, contentHash = hash }, segments = new[] { new { startSeconds = 0, endSeconds = 2 } },
            // Dark letters on the dark picture: what the contrast has to find behind the caption.
            captions = new { maxWords = 4, style = new { size = 80, x = 960, y = 928, outline = 0, shadow = 0, color = "#282828" },
                highlight = new { color = "#101010", scale = 1.1, box = new { color = "#FFD400", radius = 10, paddingX = 12, paddingY = 4, moveFrames = 4, overshoot = .1 } } },
            titles = new[] { new { text = "Título", startSeconds = 0, endSeconds = 2, style = new { size = 100, x = 1500, y = 200, color = "#00FF00", outline = 0, shadow = 0 } } }
        }));
        var saved = await sequences.MontageAsync(project, montage, false, default);
        var reviews = Service(factory, paths);
        var movie = await Artifact(Request("export"), "deitado-texto.mp4");
        var preview = await Artifact(Request("frame", 20), "deitado-texto.png");
        var still = await PixelBytesAsync(preview, null, "1920:1080");
        var (exported, previewed) = (await PixelBytesAsync(movie, 20, "480:270"), await PixelBytesAsync(preview, null, "480:270"));
        Assert.Equal((480 * 270 * 3, 480 * 270 * 3), (exported.Length, previewed.Length));
        Assert.InRange(exported.Zip(previewed, (x, y) => Math.Abs(x - y)).Average(), 0, 3);

        // «tela» is the second of four words: its box is left of the middle, inside the caption area and resting on its edge.
        var box = Ink((r, g, b) => r > 200 && g is > 180 and < 235 && b < 60);
        Assert.True(box.Left >= 336 && box.Right < 960 && box.Top > 728 && box.Bottom is > 900 and < 945, $"{box}");
        var title = Ink((r, g, b) => g > 200 && r < 60 && b < 60);
        Assert.InRange((title.Left + title.Right) / 2d, 1485, 1515);
        Assert.InRange((title.Top + title.Bottom) / 2d, 175, 225);

        var report = SequenceReviewJson.Read<SequenceQcReport>(await File.ReadAllTextAsync(await Artifact(Request("qc"), "deitado-qc.json")));
        Assert.Contains(report.Findings, finding => finding.Code == "caption_contrast" && finding.Evidence.StartsWith("O texto da legenda (#282828)", StringComparison.Ordinal));
        Assert.DoesNotContain(report.Findings, finding => finding.Code == "contrast_not_measured");

        var reading = JsonSerializer.Deserialize<SequenceTextLegibilityReport>(await File.ReadAllTextAsync(await Artifact(Request("text-legibility"), "deitado-leitura.json")), SequenceReviewJson.Options);
        Assert.Equal((1920, 1080, SequenceReelsProfile.For(SequenceGeometry.Horizontal)), (reading!.Width, reading.Height, reading.Profile));
        Assert.DoesNotContain(Assert.Single(reading.Captions).Findings, finding => finding.Code is "edge" or "controls" or "width" or "height");
        Assert.InRange(Assert.Single(reading.Titles).Bounds!.X, 1200, 1500);

        (int Left, int Top, int Right, int Bottom) Ink(Func<int, int, int, bool> match)
        {
            var found = Enumerable.Range(0, still.Length / 3).Where(index => match(still[index * 3], still[index * 3 + 1], still[index * 3 + 2])).ToArray();
            Assert.NotEmpty(found);
            return (found.Min(index => index % 1920), found[0] / 1920, found.Max(index => index % 1920), found[^1] / 1920);
        }

        async Task<string> Artifact(SequenceReviewRequest request, string name) =>
            await SaveAsync(reviews, project, saved.Revision!.Id, await RunAsync(reviews, factory, project, saved.Revision.Id, request), name);
    }
}

using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Sources;
using ClipForge.Core.Editing;
using Microsoft.Extensions.Configuration;

namespace ClipForge.Api.Tests;

public sealed partial class SequenceReviewTests
{
    [Fact]
    [Trait("Category", "Render")]
    public async Task TheMontageAndTheReviewSayWhichColourVanishesOverTheVideo()
    {
        // A white wall for one second and then a dark one: the same white box vanishes only over the first.
        var (project, source, factory, paths, sequences) = await SetupAsync(false,
            "color=white:s=108x192:r=30:d=2,drawbox=c=0x202020:t=fill:enable='gte(n,30)'", duration: 2);
        var transcriptId = Guid.NewGuid();
        var transcriptPath = Path.Combine(_root, "words.json");
        await File.WriteAllTextAsync(transcriptPath, """
            {"duration":2,"wordTimestamps":true,"segments":[{"start":0,"end":2,"text":"um dois tres quatro",
            "words":[{"start":0.1,"end":0.4,"text":"um"},{"start":0.4,"end":0.8,"text":"dois"},{"start":1.1,"end":1.5,"text":"tres"},{"start":1.5,"end":1.9,"text":"quatro"}]}]}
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
            contract = SequenceMontage.Contract, version = 1, requestId = Guid.NewGuid(), expectedCurrentRevisionId = (Guid?)null, name = "Clipe",
            transcript = new { revisionId = transcriptId, contentHash = hash },
            segments = new[] { new { startSeconds = 0, endSeconds = 1 }, new { startSeconds = 1, endSeconds = 2 } },
            captions = new
            {
                maxWords = 2, style = new { size = 80, y = 1200, outline = 6 },
                highlight = new { color = "#202020", scale = 1.1, box = new { color = "#FFFFFF", radius = 10, paddingX = 12, paddingY = 4, moveFrames = 4, overshoot = .1 } }
            }
        }));
        var reviews = Service(factory, paths);
        var proposal = await sequences.MontageAsync(project, montage, true, default);
        var plain = await sequences.MontageAsync(project, montage, false, default);
        var result = await reviews.WithPictureWarningsAsync(plain, default);
        Assert.Null(plain.Warnings);
        Assert.Same(plain.Document, result.Document);
        var warning = Assert.Single(result.Warnings!);
        Assert.Equal((SequenceCaptionContrast.Code, (Guid?)result.Document.Segments[0].Id), (warning.Code, warning.SegmentId));
        Assert.StartsWith("A caixa (#FFFFFF) quase some no fundo do vídeo", warning.Message);

        // The cuts and the faces come from another program: what it writes is what is read here. Without the model, it says so and the rest of the answer is whole.
        Environment.SetEnvironmentVariable("CLIPFORGE_YUNET_MODEL", Path.Combine(_root, "sem-modelo.onnx"));
        try
        {
            var finder = new FaceFinder(_runner, new ConfigurationBuilder().AddInMemoryCollection([new("Worker:PythonExecutable", SchedulerRepository.Python)]).Build());
            var looked = await Service(factory, paths, faces: finder).WithPictureWarningsAsync(plain, default);
            Assert.Equal([warning.Code, SequenceTextOverFace.NotChecked], looked.Warnings!.Select(one => one.Code));
            Assert.Contains("--download", looked.Warnings![1].Message);
            var map = await new SourceShots(factory, _runner, finder).ReadAsync(project, 0, 2, null, default);
            Assert.Equal([(0, 1), (1, 2)], map.Shots.Select(shot => (Math.Round(shot.StartSeconds, 2), Math.Round(shot.EndSeconds, 2))));
            Assert.All(map.Shots, shot => Assert.StartsWith("Rosto não conferido", shot.Message));
            Assert.Contains("--download", map.FacesProblem);
            Assert.Equal([0xFF, 0xD8], Convert.FromBase64String(map.Sheet)[..2]);

            // A recording that kept only two pieces: the average rate of the file says 1.25 frames a second, and the cut near the start of the piece is still a cut.
            var kept = Path.Combine(_root, "pedacos.mkv");
            await _runner.RunAsync("ffmpeg", ["-v", "error", "-nostdin", "-f", "lavfi", "-i", "color=white:s=108x192:r=30:d=60,drawbox=c=0x202020:t=fill:enable='gte(t,58.3)',select='lt(t,.5)+gte(t,58)'",
                "-fps_mode", "passthrough", "-c:v", "libx264", "-preset", "ultrafast", kept], default);
            var pieces = await finder.ShotsAsync(kept, 30, 58, 60, Path.Combine(_root, "pedacos.rgb"), _root, default);
            Assert.Equal([58, 58.3], pieces.Shots.Select(shot => Math.Round(shot.Start, 2)));
        }
        finally { Environment.SetEnvironmentVariable("CLIPFORGE_YUNET_MODEL", null); }

        var qc = await RunAsync(reviews, factory, project, plain.Revision!.Id, Request("qc"));
        var report = SequenceReviewJson.Read<SequenceQcReport>(await File.ReadAllTextAsync(await SaveAsync(reviews, project, plain.Revision.Id, qc, "qc.json")));
        var finding = Assert.Single(report.Findings, item => item.Code == "caption_contrast");
        Assert.Equal(("warning", warning.Message), (finding.Severity, finding.Evidence));
        Assert.True(finding.End <= 30);

        // What the screen draws its example on: the picture without the words.
        var still = Path.Combine(_root, "fundo.jpg");
        await File.WriteAllBytesAsync(still, await reviews.CaptionBackgroundAsync(plain.Document, plain.Document.Segments[0].Id, default));
        Assert.All(await PixelBytesAsync(still, null, "27:48"), value => Assert.True(value > 240));

        // A frame of the simulation is the frame the saved version gives.
        var simulated = Path.Combine(_root, "simulado.png");
        await File.WriteAllBytesAsync(simulated, await reviews.FinishedFrameAsync(proposal.Document, 40, default));
        var saved = await RunAsync(reviews, factory, project, plain.Revision.Id, Request("frame", 40));
        Assert.Equal(await PixelBytesAsync(await SaveAsync(reviews, project, plain.Revision.Id, saved, "gravado.png"), null, "270:480"),
            await PixelBytesAsync(simulated, null, "270:480"));
        await Assert.ThrowsAsync<ArgumentException>(() => reviews.FinishedFrameAsync(plain.Document, plain.Document.DurationFrames, default));

        // Frames that open the source at the same instant read it once.
        var plan = new SequenceRenderPlan(plain.Document, new Dictionary<Guid, EditDocument>());
        Assert.Single(plan.CompileStills(source, [5, 20], "null", []).Arguments, "-i");

        // A measure that cannot be made is said, and the clip that was saved is still the answer.
        File.Delete(source);
        var blind = await reviews.WithPictureWarningsAsync(plain, default);
        Assert.Equal((plain.Revision, SequenceCaptionContrast.NotMeasured), (blind.Revision, Assert.Single(blind.Warnings!).Code));
    }

    [Fact]
    public void OnlyChosenColoursAreMeasuredAndAClearedOneIsNot()
    {
        var delivered = new ClipForge.Api.Models.CaptionVisualStyle[] { ClipForge.Api.Models.CaptionStyles.Resolve(null, null) }[0];
        var box = new CaptionWordBox("#FFFFFF", 0, 0, 0, 0, 0);
        Assert.Null(SequenceCaptionContrast.Colors(new(), delivered, true));
        Assert.Null(SequenceCaptionContrast.Colors(new(CaptionStyle: new(Box: true), Highlight: new("#FFFFFF", 1)), delivered, true));
        Assert.Equal(new("#FFFFFF", null, null, false, 5), SequenceCaptionContrast.Colors(new(CaptionStyle: new(), Highlight: new("#000000", 1, box)), delivered, false));
        Assert.Equal(new("#FFFFFF", "#000000", "#FFFFFF", false, 5), SequenceCaptionContrast.Colors(new(CaptionStyle: new(), Highlight: new("#000000", 1, box)), delivered, true));
    }
}

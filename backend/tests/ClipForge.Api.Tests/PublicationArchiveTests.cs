using System.Buffers.Binary;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Publication;
using ClipForge.Api.Services.Scriptwriting;
using ClipForge.Api.Services.Timeline;
using ClipForge.Core.Timeline;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

public sealed class PublicationArchiveTests
{
    [Fact]
    public async Task Archive_is_deterministic_pins_source_bytes_and_refuses_tampered_storage()
    {
        var root = Path.Combine(Path.GetTempPath(), "clipforge-publication-tests", Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(root);
        try
        {
            var paths = new AppPaths(Path.Combine(root, "data"));
            var process = new ProcessRunner(NullLogger<ProcessRunner>.Instance);
            var archive = new PublicationArchive(paths, process);
            var video = Path.Combine(paths.Root, "rendered.mp4");
            await process.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", "color=royalblue:s=320x180:r=30:d=1",
                "-c:v", "libx264", "-threads", "1", "-pix_fmt", "yuv420p", video], default);
            var bytes = await File.ReadAllBytesAsync(video);
            var project = Guid.NewGuid();
            var script = Guid.NewGuid();
            var narration = Guid.NewGuid();
            var paragraph = Guid.NewGuid();
            var document = new TimelineDocument(TimelineDocument.ContractName, 1, narration, []);
            var now = new DateTimeOffset(2026, 11, 29, 12, 0, 0, TimeSpan.Zero);
            var output = new TimelineApprovedOutput(Guid.NewGuid(), project, Guid.NewGuid(), narration, script, new string('a', 64),
                Hash(bytes), video, 30, 30, 320, 180, now, document, null, [new(paragraph, 0, 30, "Harbor", "Scene", "image", 24)]);
            var metadata = new PublicationEditorialDocument("en", ["A harbor at work"], ["A day at the harbor."], ["harbor"],
                [new(paragraph, "A working harbor", "Use the frame at the center of the scene.")], 0, 0, 0,
                Chapters: [new(paragraph, "The quay")]);
            var revision = new PublicationRevisionDetail(Guid.NewGuid(), script, 1, metadata, new string('b', 64), now,
                new PublicationReviewDetail(output.Id, "approved", new(true, true, true, true), null, now));
            var provenance = new PublicationProvenance(Guid.NewGuid(), Guid.NewGuid(), script, narration, output.TimelineRevisionId,
                output.Id, new([], [], []), [], null, null);

            using var first = await archive.CreateAsync(output, project, revision, provenance, 15, default);
            using var repeat = await archive.CreateAsync(output, project, revision, provenance, 15, default);
            Assert.Equal(first.Sha256, repeat.Sha256);
            await archive.PublishAsync(first, default);
            await archive.PublishAsync(repeat, default);
            var opened = await archive.OpenPackageAsync(first.Sha256, first.Length, default);
            using (var zip = new ZipArchive(opened, ZipArchiveMode.Read))
            {
                Assert.Equal(PublicationArchive.EntryNames, zip.Entries.Select(entry => entry.FullName));
                using var manifestEntry = zip.GetEntry("manifest.json")!.Open();
                using var doc = await JsonDocument.ParseAsync(manifestEntry);
                Assert.Equal("clipforge.publication-package", doc.RootElement.GetProperty("contract").GetString());
                Assert.Equal("manual_upload", doc.RootElement.GetProperty("destination").GetString());
                using var metadataEntry = zip.GetEntry("metadata.json")!.Open();
                using var upload = await JsonDocument.ParseAsync(metadataEntry);
                Assert.Equal("0:00 The quay", upload.RootElement.GetProperty("chapterText").GetString());
                using var source = zip.GetEntry("video.mp4")!.Open();
                Assert.Equal(output.VideoSha256, Convert.ToHexStringLower(await SHA256.HashDataAsync(source)));
                Assert.Equal(output.Id, doc.RootElement.GetProperty("outputId").GetGuid());
                Assert.Equal(4, doc.RootElement.GetProperty("files").GetArrayLength());
            }

            var portraitPath = Path.Combine(paths.Root, "portrait.mp4");
            await process.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", "color=royalblue:s=180x320:r=30:d=1",
                "-c:v", "libx264", "-threads", "1", "-pix_fmt", "yuv420p", portraitPath], default);
            var portrait = await archive.GetThumbnailAsync(output with
            {
                AbsolutePath = portraitPath, Width = 180, Height = 320, VideoSha256 = Hash(await File.ReadAllBytesAsync(portraitPath)),
            }, 15, default);
            Assert.Equal((720, 1280), (BinaryPrimitives.ReadInt32BigEndian(portrait.AsSpan(16, 4)), BinaryPrimitives.ReadInt32BigEndian(portrait.AsSpan(20, 4))));

            var tamperedVideo = await Assert.ThrowsAsync<ProductionRequestException>(() => archive.CreateAsync(output with
            {
                VideoSha256 = new string('0', 64),
            }, project, revision, provenance, 15, default));
            Assert.Equal("publication_video_hash_mismatch", tamperedVideo.Code);
            var stored = Path.Combine(paths.Root, "production", "publication", "packages", first.Sha256 + ".zip");
            await using (var tamper = File.OpenWrite(stored)) tamper.WriteByte(2);
            var corruption = await Assert.ThrowsAsync<ProductionRequestException>(() => archive.OpenPackageAsync(first.Sha256, first.Length, default));
            Assert.Equal("publication_archive_invalid", corruption.Code);
        }
        finally { Directory.Delete(root, true); }
    }

    [Fact]
    public void Proposal_uses_only_approved_text_and_rejects_duplicate_or_unrelated_choices()
    {
        var hook = Guid.NewGuid();
        var script = new EnglishScriptDocument("A harbor at work", "en",
        [
            new(Guid.NewGuid(), "Harbor work", "hook", [new(hook, "The harbor workers navigate seasonal storms.", "editorial", [], 100)]),
            new(Guid.NewGuid(), "Working in winter", "development", [new(Guid.NewGuid(), "The harbor closes for several months.", "editorial", [], 100)]),
        ], []);
        var proposal = PublicationEditorial.Propose(script);
        PublicationEditorial.Validate(proposal, script);
        Assert.Equal("A harbor at work", proposal.Titles[0]);
        Assert.Equal("harbor", proposal.Keywords[0]);
        Assert.Equal(hook, proposal.Thumbnails[0].ParagraphId);
        var duplicate = Assert.Throws<ProductionRequestException>(() => PublicationEditorial.Validate(proposal with { Keywords = ["harbor", "HARBOR"] }, script));
        Assert.Equal("duplicate_publication_metadata", duplicate.Code);
        var direction = Assert.Throws<ProductionRequestException>(() => PublicationEditorial.Validate(proposal with
        {
            Thumbnails = [proposal.Thumbnails[0] with { ParagraphId = Guid.NewGuid() }],
        }, script));
        Assert.Equal("invalid_publication_thumbnail", direction.Code);
    }

    [Fact]
    public void Portuguese_production_gets_metadata_in_its_own_language()
    {
        var script = PortugueseScript();
        var proposal = PublicationEditorial.Propose(script);
        Assert.Equal("pt-BR", proposal.Language);
        Assert.Contains("lâmpada", proposal.Keywords);
        Assert.DoesNotContain("quando", proposal.Keywords);

        // Many variants, a repeated word inside a phrase, a long phrase and a cover without text are all valid choices.
        PublicationEditorial.Validate(proposal with
        {
            Titles = Enumerable.Range(1, 12).Select(number => $"O farol sem faroleiro, versão {number}").ToArray(),
            Keywords = ["passo a passo", "como acender a lâmpada de um farol antigo"],
            Thumbnails = [proposal.Thumbnails[0] with { Overlay = null }],
        }, script);
        // English metadata on a pt-BR video stays possible, as it was before pt-BR was accepted.
        PublicationEditorial.Validate(proposal with { Language = "en" }, script);
        Assert.Equal("invalid_publication_language", Assert.Throws<ProductionRequestException>(() =>
            PublicationEditorial.Validate(proposal with { Language = "es" }, script)).Code);
    }

    [Fact]
    public void Metadata_that_the_platform_refuses_is_refused_with_the_reason()
    {
        var script = PortugueseScript();
        var proposal = PublicationEditorial.Propose(script);
        var tags = Assert.Throws<ProductionRequestException>(() => PublicationEditorial.Validate(proposal with
        {
            Keywords = Enumerable.Range(1, 12).Select(number => $"{number} " + new string('a', 40)).ToArray(),
        }, script));
        Assert.Equal("invalid_publication_keywords", tags.Code);
        Assert.Contains("YouTube", tags.Message);
        Assert.Contains("YouTube", Assert.Throws<ProductionRequestException>(() =>
            PublicationEditorial.Validate(proposal with { Titles = ["Luz > vela"], SelectedTitle = 0 }, script)).Message);
    }

    [Fact]
    public void Chapters_follow_the_script_and_take_their_times_from_the_approved_video()
    {
        var script = PortugueseScript();
        var paragraphs = script.Sections.SelectMany(section => section.Paragraphs).Select(item => item.Id).ToArray();
        var document = PublicationEditorial.Propose(script) with
        {
            Chapters = [new(paragraphs[0], "A rotina"), new(paragraphs[1], "A luz automática"), new(paragraphs[2], "A vila")],
        };
        PublicationEditorial.Validate(document, script);
        Assert.Equal("invalid_publication_chapters", Assert.Throws<ProductionRequestException>(() =>
            PublicationEditorial.Validate(document with { Chapters = document.Chapters!.Reverse().ToArray() }, script)).Code);

        var output = Output(script, [new(paragraphs[0], 0, 390, "", "", "image", 24), new(paragraphs[1], 390, 111_000, "", "", "image", 24),
            new(paragraphs[2], 111_390, 150, "", "", "image", 24)], 111_540);
        var chapters = PublicationChapters.Resolve(output, document);
        Assert.Equal("0:00 A rotina\n0:13 A luz automática\n1:01:53 A vila", PublicationChapters.Text(chapters));
        var warning = Assert.Single(PublicationChapters.Warnings(output, document, chapters));
        Assert.Contains("A vila", warning);
        Assert.Equal("publication_chapter_scene_missing", Assert.Throws<ProductionRequestException>(() =>
            PublicationChapters.Resolve(output with { SceneSpans = [] }, document)).Code);
    }

    [Theory]
    [InlineData(1920, 1080, 1280, 720)]
    [InlineData(1080, 1920, 720, 1280)]
    [InlineData(1080, 1350, 1024, 1280)]
    [InlineData(1080, 1080, 1280, 1280)]
    public void Thumbnail_keeps_the_shape_of_the_video(int width, int height, int expectedWidth, int expectedHeight) =>
        Assert.Equal((expectedWidth, expectedHeight), PublicationArchive.ThumbnailSize(width, height));

    [Fact]
    public void Synthetic_narration_without_disclosure_is_a_warning_and_not_a_refusal()
    {
        var script = PortugueseScript();
        var document = PublicationEditorial.Propose(script);
        PublicationEditorial.Validate(document, script);
        Assert.Contains("disclosure", Assert.Single(PublicationEditorial.DisclosureWarnings(document)));
        Assert.Empty(PublicationEditorial.DisclosureWarnings(document with { Disclosure = "A narração é sintética." }));
    }

    [Fact]
    public void Chapter_places_follow_the_script()
    {
        var script = PortugueseScript();
        var places = PublicationEditorial.ScriptParagraphs(script);
        Assert.Equal(script.Sections.SelectMany(section => section.Paragraphs).Select(item => item.Id), places.Select(item => item.ParagraphId));
        Assert.Equal("A rotina antiga", places[0].SectionTitle);
    }

    [Fact]
    public void Document_saved_before_chapters_keeps_its_bytes()
    {
        const string saved = """{"language":"en","titles":["A"],"descriptions":["B"],"keywords":[],"thumbnails":[{"paragraphId":"eb1d6795-9614-4762-884d-66f49a83055e","overlay":"C","direction":"D"}],"selectedTitle":0,"selectedDescription":0,"selectedThumbnail":0,"disclosure":null}""";
        var document = JsonSerializer.Deserialize<PublicationEditorialDocument>(saved, ProductionJson.Options);
        Assert.Equal(saved, JsonSerializer.Serialize(document, ProductionJson.Options));
    }

    [Theory]
    [InlineData("publication-revision.example.json", "en")]
    [InlineData("publication-revision.pt-BR.example.json", "pt-BR")]
    public void Skill_fixtures_are_accepted(string name, string language)
    {
        var directory = new DirectoryInfo(AppContext.BaseDirectory);
        while (!File.Exists(Path.Combine(directory!.FullName, "AGENTS.md"))) directory = directory.Parent;
        var input = JsonSerializer.Deserialize<CreatePublicationRevisionRequest>(File.ReadAllText(Path.Combine(directory.FullName,
            "skills", "clipforge-publication-packager", "fixtures", name)), ProductionJson.Options)!;
        var paragraphs = input.Document.Thumbnails.Select(item => item.ParagraphId)
            .Concat(input.Document.Chapters?.Select(item => item.ParagraphId) ?? []).Distinct()
            .Select(id => new EnglishScriptParagraph(id, "Text.", "editorial", [], 0)).ToArray();
        PublicationEditorial.Validate(input.Document, new EnglishScriptDocument("Harbor", language,
            [new(Guid.NewGuid(), "Harbor", "hook", paragraphs)], []));
        Assert.Equal(language, input.Document.Language);
    }

    private static EnglishScriptDocument PortugueseScript() => new("O farol sem faroleiro", "pt-BR",
    [
        new(Guid.NewGuid(), "A rotina antiga", "hook", [new(Guid.NewGuid(), "O faroleiro acendia a lâmpada quando a noite caía.", "editorial", [], 100)]),
        new(Guid.NewGuid(), "A luz automática", "development", [new(Guid.NewGuid(), "A lâmpada passou a acender sozinha.", "editorial", [], 100)]),
        new(Guid.NewGuid(), "A vila", "conclusion", [new(Guid.NewGuid(), "A vila perdeu um vizinho.", "editorial", [], 100)]),
    ], []);

    private static TimelineApprovedOutput Output(EnglishScriptDocument script, IReadOnlyList<TimelineSceneSpan> spans, int frames) =>
        new(Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(), Guid.NewGuid(), new string('a', 64), new string('b', 64),
            script.Title, frames, 30, 1920, 1080, DateTimeOffset.UnixEpoch, new TimelineDocument(TimelineDocument.ContractName, 1, Guid.NewGuid(), []),
            null, spans);

    private static string Hash(byte[] content) => Convert.ToHexStringLower(SHA256.HashData(content));
}

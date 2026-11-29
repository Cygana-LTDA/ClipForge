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
                [new(paragraph, "A working harbor", "Use the frame at the center of the scene.")], 0, 0, 0);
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
                using var source = zip.GetEntry("video.mp4")!.Open();
                Assert.Equal(output.VideoSha256, Convert.ToHexStringLower(await SHA256.HashDataAsync(source)));
                Assert.Equal(output.Id, doc.RootElement.GetProperty("outputId").GetGuid());
                Assert.Equal(4, doc.RootElement.GetProperty("files").GetArrayLength());
            }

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

    private static string Hash(byte[] content) => Convert.ToHexStringLower(SHA256.HashData(content));
}

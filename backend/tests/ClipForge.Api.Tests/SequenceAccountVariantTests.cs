using System.Text.Json;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

public sealed partial class SequenceReviewTests
{
    [Fact]
    [Trait("Category", "Render")]
    public async Task AccountVariantsPreserveApprovedStreamsAndReopenTwoEditorialDeliveries()
    {
        var (project, original, factory, paths, sequences) = await SetupAsync(false,
            $"testsrc2=s={CoveringSize}:r=30:d=1.2", "sine=frequency=430:sample_rate=48000:duration=1.2");
        var segment = Guid.NewGuid();
        var basis = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Demonstração sintética", [new(segment, null)]), default);
        var first = await EditAsync(basis.Revision.Id, "Abertura para iniciantes", "Veja o primeiro passo");
        var second = await EditAsync(first.Id, "Abertura para equipes", "Compare os dois fluxos");
        var reviews = Service(factory, paths);
        var initialMovie = await RunAsync(reviews, factory, project, first.Id, Request("export"));
        var finalMovie = await RunAsync(reviews, factory, project, second.Id, Request("export"));
        var adjusted = await RunAsync(reviews, factory, project, second.Id, Request("audio-level") with
            { AudioLevel = new(finalMovie.Id, "gain", -2) });
        var measured = await RunAsync(reviews, factory, project, second.Id, Request("audio-level") with
            { AudioLevel = new(finalMovie.Id, "measure") });
        var initialPath = await SaveAsync(reviews, project, first.Id, initialMovie, "approved-first.mp4");
        var adjustedPath = await CopyFinishingAsync(reviews, project, second.Id, adjusted.Id, "audio-level", "mp4");
        Assert.True(PixelDifference(await PixelBytesAsync(initialPath, 8), await PixelBytesAsync(adjustedPath, 8)) > .3);
        var sourceHash = HashFile(original);
        var variants = NewService();
        var firstRequest = VariantRequest(initialMovie.Id, "export", "instagram:@iniciante", "Veja o primeiro passo", 17,
            ["title", "language", "author", "credits"]);
        var secondRequest = VariantRequest(adjusted.Id, "adjusted-audio", "instagram:@equipes", "Compare os dois fluxos", 35, []);
        var blankHistory = await variants.ListAsync(project, first.Id, 0, 30, default);
        Assert.Empty(blankHistory.Items);

        var firstPreview = await variants.PreviewAsync(project, first.Id, firstRequest, default);
        var secondPreview = await variants.PreviewAsync(project, second.Id, secondRequest, default);
        Assert.Equal("pt-BR", firstPreview.Plan.Mp4Tags["language"]);
        Assert.Equal("Primeira fonte\nSegunda fonte", firstPreview.Plan.Mp4Tags["credits"]);
        Assert.DoesNotContain("description", firstPreview.Plan.Mp4Tags.Keys);
        Assert.Empty(secondPreview.Plan.Mp4Tags);
        Assert.Equal(finalMovie.Id, secondPreview.Plan.Movie.BaseExportJobId);
        Assert.Equal(finalMovie.Result!.Artifact.Sha256, secondPreview.Plan.Movie.BaseExportSha256);
        Assert.Equal(HashFile(adjustedPath), secondPreview.Plan.Movie.Artifact.Sha256);
        Assert.Empty((await variants.ListAsync(project, first.Id, 0, 30, default)).Items);

        var firstApproval = firstRequest with { Approved = true, PreviewSha256 = firstPreview.PreviewSha256 };
        var secondApproval = secondRequest with { Approved = true, PreviewSha256 = secondPreview.PreviewSha256 };
        await Assert.ThrowsAsync<SequenceConflictException>(() => variants.CreateAsync(project, first.Id,
            firstApproval with { Editorial = firstRequest.Editorial with { Title = "Mudou depois da prévia" } }, default));
        await Assert.ThrowsAsync<KeyNotFoundException>(() => variants.PreviewAsync(project, second.Id, firstRequest, default));
        await Assert.ThrowsAsync<KeyNotFoundException>(() => variants.PreviewAsync(Guid.NewGuid(), first.Id, firstRequest, default));
        await Assert.ThrowsAsync<SequenceConflictException>(() => variants.PreviewAsync(project, second.Id,
            secondRequest with { Source = new(measured.Id, "adjusted-audio") }, default));
        await Assert.ThrowsAsync<ArgumentException>(() => variants.PreviewAsync(project, second.Id,
            secondRequest with { Editorial = secondRequest.Editorial with { CoverFrame = 36 } }, default));

        var concurrent = await Task.WhenAll(variants.CreateAsync(project, first.Id, firstApproval, default),
            NewService().CreateAsync(project, first.Id, firstApproval, default));
        Assert.Equal(concurrent[0].ManifestSha256, concurrent[1].ManifestSha256);
        var tagged = Assert.Single(concurrent, result => !result.Replayed);
        var copied = await variants.CreateAsync(project, second.Id, secondApproval, default);
        Assert.NotEqual(tagged.Manifest.Id, copied.Manifest.Id);
        Assert.Equal("stream-copy", tagged.Manifest.VideoMode);
        Assert.Equal("byte-copy", copied.Manifest.VideoMode);
        Assert.Equal(HashFile(adjustedPath), copied.Manifest.Files[0].Sha256);
        Assert.Equal(2, tagged.Manifest.Streams.Count);
        var taggedPath = await CopyVariantAsync(first.Id, tagged.Manifest.Id, "video.mp4", "tagged.mp4");
        Assert.Equal(await PacketHashesAsync(initialPath), await PacketHashesAsync(taggedPath));
        Assert.NotEqual(HashFile(initialPath), HashFile(taggedPath));
        Assert.Equal(sourceHash, HashFile(original));
        Assert.Equal(initialMovie.Result!.Artifact.Sha256, HashFile(initialPath));

        var raw = await _runner.RunAsync("ffprobe", ["-v", "error", "-show_entries", "format_tags", "-of", "json", taggedPath], default);
        using var probeJson = JsonDocument.Parse(raw.StandardOutput);
        var tags = probeJson.RootElement.GetProperty("format").GetProperty("tags");
        Assert.Equal("Veja o primeiro passo", tags.GetProperty("title").GetString());
        Assert.Equal("Autoria da edição", tags.GetProperty("author").GetString());
        Assert.Equal("pt-BR", tags.GetProperty("language").GetString());
        Assert.Equal("Primeira fonte\nSegunda fonte", tags.GetProperty("credits").GetString());
        Assert.False(tags.TryGetProperty("description", out _));
        Assert.False(tags.TryGetProperty("account", out _));
        Assert.False(tags.TryGetProperty("audience", out _));
        await AssertCoverAsync(first.Id, tagged.Manifest.Id, initialPath, 17);
        await AssertCoverAsync(second.Id, copied.Manifest.Id, adjustedPath, 35);

        // Simulate a process interruption after the file set was sealed and before SQLite publication.
        await using (var db = factory.CreateDbContext())
            await db.SequenceAccountVariants.Where(variant => variant.Id == copied.Manifest.Id).ExecuteDeleteAsync();
        Assert.Empty((await NewService().ListAsync(project, second.Id, 0, 30, default)).Items);
        var recovered = await NewService().CreateAsync(project, second.Id, secondApproval, default);
        Assert.Equal(copied.ManifestSha256, recovered.ManifestSha256);
        Assert.Equal(copied.Manifest.Approval, recovered.Manifest.Approval);
        Assert.Equal(tagged.ManifestSha256, Assert.Single((await NewService().ListAsync(project, first.Id, 0, 1, default)).Items).ManifestSha256);
        Assert.Equal(copied.ManifestSha256, Assert.Single((await NewService().ListAsync(project, second.Id, 0, 1, default)).Items).ManifestSha256);
        Assert.Equal(second.Id, (await sequences.GetStateAsync(project, default)).CurrentRevisionId);
        await Assert.ThrowsAsync<SequenceConflictException>(() => variants.CreateAsync(project, second.Id,
            secondApproval with { RequestId = firstRequest.RequestId }, default));
        await Assert.ThrowsAsync<KeyNotFoundException>(() => variants.ReadAsync(project, second.Id, tagged.Manifest.Id, default));
        await Assert.ThrowsAsync<KeyNotFoundException>(() => variants.OpenAsync(project, first.Id, tagged.Manifest.Id, "../video.mp4", default));

        var manifestPath = await CopyVariantAsync(first.Id, tagged.Manifest.Id, "manifest.json", "approved-manifest.json");
        Assert.Equal(tagged.ManifestSha256, HashFile(manifestPath));
        var storedMovie = Path.Combine(paths.Project(project), "sequence-variants", "results", tagged.Manifest.Id.ToString("N"), "video.mp4");
        await File.AppendAllTextAsync(storedMovie, "alterado");
        await Assert.ThrowsAsync<SequenceMediaException>(() => variants.CreateAsync(project, first.Id, firstApproval, default));
        await Assert.ThrowsAsync<SequenceMediaException>(() => variants.OpenAsync(project, first.Id, tagged.Manifest.Id, "video.mp4", default));
        var referenceMovie = Path.Combine(paths.Project(project), "sequence-review", "results", initialMovie.Result.OwnerJobId.ToString("N"),
            initialMovie.Result.Artifact.Name);
        await File.AppendAllTextAsync(referenceMovie, "alterado");
        await Assert.ThrowsAsync<SequenceMediaException>(() => variants.PreviewAsync(project, first.Id, firstRequest, default));

        SequenceAccountVariantService NewService() => new(factory, paths, reviews, new(_runner), TimeProvider.System,
            NullLogger<SequenceAccountVariantService>.Instance);

        async Task<SequenceRevisionInfo> EditAsync(Guid current, string name, string title) =>
            (await sequences.AssembleAsync(project, new("clipforge.sequence-operations", 1, Guid.NewGuid(), current, name,
                [new SetTextFinish(segment, new(Title: title))]), false, default)).Revision!;

        async Task<string> CopyVariantAsync(Guid revision, Guid id, string name, string target)
        {
            var (input, _) = await variants.OpenAsync(project, revision, id, name, default);
            await using var verified = input;
            var path = Path.Combine(_root, target);
            await using var destination = File.Create(path);
            await verified.CopyToAsync(destination);
            return path;
        }

        async Task AssertCoverAsync(Guid revision, Guid id, string source, long frame)
        {
            var cover = await CopyVariantAsync(revision, id, "thumbnail.png", $"cover-{frame}.png");
            var exact = await DecodeAsync(source, $"frame-{frame}.raw", ["-vf", $"select=eq(n\\,{frame}),scale=540:960:flags=lanczos",
                "-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo"]);
            var fromCover = await DecodeAsync(cover, $"cover-{frame}.raw", ["-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo"]);
            Assert.True(exact.SequenceEqual(fromCover), $"A capa diverge do quadro {frame}.");
        }

        async Task<string> PacketHashesAsync(string path) =>
            (await _runner.RunAsync("ffmpeg", ["-v", "error", "-i", path, "-map", "0:v", "-map", "0:a", "-c", "copy",
                "-f", "streamhash", "-hash", "sha256", "-"], default)).StandardOutput;
    }

    [Fact]
    public void StreamHashParserAcceptsLegacyAndVersionTwoFfmpegOutput()
    {
        var video = new string('a', 64);
        var audio = new string('b', 64);
        // FFmpeg <= 8.x.
        Assert.Equal(new[] { video, audio },
            SequenceAccountVariantMedia.ParseStreamHashes($"0,v,SHA256={video}\n1,a,SHA256={audio}\n"));
        // FFmpeg 9.x: "#format: stream checksums" / "#version: 2" header, then "index, bytes, hash".
        Assert.Equal(new[] { video, audio }, SequenceAccountVariantMedia.ParseStreamHashes(
            "#format: stream checksums\n#version: 2\n#hash: SHA256\n#extradata 0,    46, " + new string('c', 64) +
            $"\n#tb 0: 1/15360\n#stream#, size, hash\n0,        7472, {video}\r\n1,        8688, {audio}\r\n"));

        Assert.Throws<SequenceMediaException>(() => SequenceAccountVariantMedia.ParseStreamHashes($"0,v,SHA256={video}\n"));
        Assert.Throws<SequenceMediaException>(() => SequenceAccountVariantMedia.ParseStreamHashes($"1, 10, {video}\n0, 10, {audio}\n"));
        Assert.Throws<SequenceMediaException>(() => SequenceAccountVariantMedia.ParseStreamHashes($"0, -1, {video}\n1, 10, {audio}\n"));
        Assert.Throws<SequenceMediaException>(() => SequenceAccountVariantMedia.ParseStreamHashes($"0, 10, {video.ToUpperInvariant()}\n1, 10, {audio}\n"));
        Assert.Throws<SequenceMediaException>(() => SequenceAccountVariantMedia.ParseStreamHashes($"0, 10, {video[..63]}\n1, 10, {audio}\n"));
    }

    [Fact]
    public void AccountVariantContractRejectsInvalidTextShapeAndApproval()
    {
        var valid = VariantRequest(Guid.NewGuid(), "export", "instagram:@destino", "Abertura", 0, ["language", "title"]);
        var parsed = Parse(valid);
        Assert.Equal(new[] { "language", "title" }, parsed.Embed);
        Assert.Throws<ArgumentException>(() => Parse(valid, confirm: true));
        Assert.Throws<ArgumentException>(() => Parse(valid with { Approved = true, PreviewSha256 = new string('a', 64) }));
        Assert.Throws<ArgumentException>(() => Parse(valid with { Embed = ["author", "author"] }));
        Assert.Throws<ArgumentException>(() => Parse(valid with { Embed = ["postText"] }));
        Assert.Throws<ArgumentException>(() => Parse(valid with { Embed = ["description"],
            Editorial = valid.Editorial with { Description = null, PostText = "Somente postagem" } }));
        Assert.Throws<ArgumentException>(() => Parse(valid with { Editorial = valid.Editorial with { CoverFrame = -1 } }));
        Assert.Throws<ArgumentException>(() => Parse(valid with { Editorial = valid.Editorial with { Title = "Título\0inválido" } }));
        Assert.Throws<ArgumentException>(() => Parse(valid with { Editorial = valid.Editorial with { Account = "aa\u202ebb" } }));
        Assert.Throws<ArgumentException>(() => Parse(valid with { Editorial = valid.Editorial with { Title = new string('a', 161) } }));
        Assert.Throws<ArgumentException>(() => Parse(valid with { Editorial = valid.Editorial with { Credits = new string[13] } }));
        Assert.Throws<ArgumentException>(() => Parse(valid with { Editorial = valid.Editorial with { Language = "pt_BR" } }));
        Assert.Throws<ArgumentException>(() => Parse(valid with { Editorial = valid.Editorial with { Description = null } }));
        var duplicate = SequenceReviewJson.Write(valid).Insert(1, "\"version\":1,");
        using var duplicateJson = JsonDocument.Parse(duplicate);
        Assert.Throws<ArgumentException>(() => SequenceVariantRequest.Parse(duplicateJson.RootElement, false));
        var numericString = SequenceReviewJson.Write(valid).Replace("\"coverFrame\":0", "\"coverFrame\":\"0\"");
        using var numericStringJson = JsonDocument.Parse(numericString);
        Assert.Throws<ArgumentException>(() => SequenceVariantRequest.Parse(numericStringJson.RootElement, false));
        var unknown = SequenceReviewJson.Write(valid).Insert(1, "\"outputPath\":\"C:\\\\local.mp4\",");
        using var unknownJson = JsonDocument.Parse(unknown);
        Assert.Throws<ArgumentException>(() => SequenceVariantRequest.Parse(unknownJson.RootElement, false));

        static SequenceVariantRequest Parse(SequenceVariantRequest request, bool confirm = false)
        {
            using var document = JsonDocument.Parse(SequenceReviewJson.Write(request));
            return SequenceVariantRequest.Parse(document.RootElement, confirm);
        }
    }

    private static SequenceVariantRequest VariantRequest(Guid job, string kind, string account, string title, long frame, string[] tags) =>
        new(SequenceVariantRequest.Contract, 1, Guid.NewGuid(), new(job, kind),
            new(account, "Público da conta", title, "Faça o teste", title, "Descrição privada", null,
                "pt-BR", "Autoria da edição", ["Primeira fonte", "Segunda fonte"], frame), tags);
}

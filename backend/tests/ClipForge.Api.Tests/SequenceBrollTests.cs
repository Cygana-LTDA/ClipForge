using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using ClipForge.Api.Models;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Tests;

public sealed partial class SequenceReviewTests
{
    [Fact]
    [Trait("Category", "Render")]
    public async Task BrollOverlaysExactFramesPreservesPcmAndRestoresThePriorVerifiedRender()
    {
        var (project, _, factory, paths, sequences) = await SetupAsync(false, $"color=c=blue:s={CoveringSize}:r=30:d=1.2");
        var segmentId = Guid.NewGuid();
        var basis = await sequences.SaveAsync(project, new(Guid.NewGuid(), null, "Tomada azul", [new(segmentId, null)]), default);
        var redPng = Path.Combine(_root, "red.png");
        var greenMp4 = Path.Combine(_root, "green.mp4");
        await _runner.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", "color=red:s=96x160",
            "-frames:v", "1", "-threads:v", "1", redPng], default);
        await _runner.RunAsync("ffmpeg", ["-v", "error", "-f", "lavfi", "-i", "color=lime:s=96x160:r=30:d=0.3",
            "-f", "lavfi", "-i", "sine=frequency=880:sample_rate=48000:duration=0.6",
            "-c:v", "libx264", "-threads:v", "1", "-c:a", "aac", greenMp4], default);

        await using var app = await StartContextApiAsync(factory, paths, sequences);
        using var client = new HttpClient { BaseAddress = new(app.Urls.Single()) };
        var sequence = $"/api/projects/{project}/sequence";
        var catalog = sequence + "/broll-assets";
        var insertionId = Guid.NewGuid();
        var red = await UploadAsync(redPng, "Ilustração vermelha");
        var replay = await UploadAsync(redPng, "Ilustração vermelha");
        Assert.Equal(red.Id, replay.Id);
        var green = await UploadAsync(greenMp4, "Plano verde com áudio de ensaio");
        Assert.InRange(green.Media.DurationSeconds!.Value, 0.299, 0.301);
        Assert.Equal(2, (await client.GetFromJsonAsync<SequenceBrollAsset[]>(catalog))!.Length);
        Assert.Equal(await File.ReadAllBytesAsync(redPng), await client.GetByteArrayAsync($"{catalog}/{red.Id}/content"));
        using var denied = await PostAssetAsync(redPng, "Sem permissão", false);
        Assert.Equal(HttpStatusCode.BadRequest, denied.StatusCode);

        var original = basis.Revision.Id;
        var firstRequest = Batch(original, new PutBroll(insertionId, red.Id, 12, 20, true));
        using var unauthorized = await client.PostAsJsonAsync(sequence + "/operations/apply",
            firstRequest with { Operations = [new PutBroll(insertionId, red.Id, 12, 20, false)] });
        Assert.Equal(HttpStatusCode.BadRequest, unauthorized.StatusCode);
        var preview = await ApplyAsync(firstRequest, "preview");
        Assert.Null(preview.Revision);
        Assert.Equal(SequenceBroll.DocumentVersion, preview.Document.Version);
        Assert.Equal(SequenceProjection.Version, preview.Document.BaseVersion);
        Assert.Equal(basis.Document.Tracks.Single(track => track.Kind == "audio").Items,
            preview.Document.Tracks.Single(track => track.Kind == "audio").Items);
        using var board = await client.PostAsJsonAsync($"{sequence}/operations/preview/broll/{insertionId}", firstRequest);
        Assert.Equal(HttpStatusCode.OK, board.StatusCode);
        Assert.Equal("image/png", board.Content.Headers.ContentType?.MediaType);
        var first = (await ApplyAsync(firstRequest)).Revision!.Id;
        Assert.Equal(first, (await ApplyAsync(firstRequest)).Revision!.Id);
        using var rejected = await client.PostAsJsonAsync(sequence + "/operations/apply",
            Batch(first, new TrimSegment(segmentId, 0, 15, null, "close")));
        Assert.Equal(HttpStatusCode.BadRequest, rejected.StatusCode);
        using var rejection = JsonDocument.Parse(await rejected.Content.ReadAsStringAsync());
        Assert.Equal(0, rejection.RootElement.GetProperty("operationIndex").GetInt32());
        using var tooLong = await client.PostAsJsonAsync(sequence + "/operations/apply",
            Batch(first, new PutBroll(insertionId, green.Id, 12, 22, true)));
        Assert.Equal(HttpStatusCode.BadRequest, tooLong.StatusCode);

        var second = (await ApplyAsync(Batch(first, new PutBroll(insertionId, green.Id, 12, 20, true)))).Revision!.Id;
        var firstExport = await CompleteAsync(first, "export");
        var secondExport = await CompleteAsync(second, "export");
        var retry = await CompleteAsync(second, "export");
        Assert.True(retry.Reused);
        Assert.Equal(secondExport.Id, retry.Result!.OwnerJobId);
        Assert.Equal(red.Media.Sha256, Assert.Single(firstExport.Result!.Inputs.VisualAssets!).Sha256);
        Assert.Equal(green.Media.Sha256, Assert.Single(secondExport.Result!.Inputs.VisualAssets!).Sha256);
        Assert.NotEqual(firstExport.Result.Signature, secondExport.Result.Signature);
        var firstMovie = await ArtifactAsync(first, firstExport);
        var secondMovie = await ArtifactAsync(second, secondExport);
        await AssertPixelsAsync(firstMovie, "red", 0);
        await AssertPixelsAsync(secondMovie, "green", 1);

        byte[] pcm = await ArtifactAsync(original, await CompleteAsync(original, "audio", 11, 21));
        Assert.Equal(pcm, await ArtifactAsync(first, await CompleteAsync(first, "audio", 11, 21)));
        Assert.Equal(pcm, await ArtifactAsync(second, await CompleteAsync(second, "audio", 11, 21)));
        var context = await client.GetFromJsonAsync<SequenceReviewContext>(
            $"{RevisionPath(first)}/review-context?startFrame=11&endFrame=21&jobId={firstExport.Id}");
        Assert.NotNull(context);
        Assert.Equal((insertionId, red.Id, red.Media.Sha256, "Fixture local"),
            Assert.Single(context.Broll!.Select(item => (item.Id, item.AssetId, item.Sha256, item.Creator))));
        Assert.Equal(firstExport.Result.Signature, context.Jobs.Single(job => job.Id == firstExport.Id).Signature);

        var removed = await ApplyAsync(Batch(second, new DeleteBroll(insertionId)));
        Assert.Equal(SequenceProjection.Version, removed.Document.Version);
        Assert.Null(removed.Document.Broll);
        using var restore = await client.PutAsJsonAsync(sequence + "/current", new SelectSequenceRequest(first, removed.Revision!.Id));
        Assert.Equal(HttpStatusCode.OK, restore.StatusCode);
        var restored = await client.GetFromJsonAsync<SequenceRevision>(RevisionPath(first));
        Assert.Equal(red.Id, Assert.Single(restored!.Document.Broll!.Items).Asset.Id);
        Assert.Equal(firstMovie, await ArtifactAsync(first, firstExport));
        Assert.True((await CompleteAsync(first, "export")).Reused);

        // Corrupt only the isolated test's blob, keeping the immutable revision and confirmed artifact.
        var blob = Path.Combine(paths.Root, "production", "visual-assets", "media", red.Media.Sha256[..2], $"{red.Media.Sha256}.png");
        await File.WriteAllBytesAsync(blob, [1, 2, 3]);
        Assert.Equal(JobStatus.Failed, (await ExecuteAsync(first, "export")).Status);
        Assert.Equal(firstMovie, await ArtifactAsync(first, firstExport));

        string RevisionPath(Guid revision) => $"{sequence}/revisions/{revision}";
        AssemblyRequest Batch(Guid parent, params AssemblyOperation[] operations) =>
            new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), parent, "Montagem com B-roll", operations);

        async Task<HttpResponseMessage> PostAssetAsync(string file, string title, bool authorized)
        {
            using var form = new MultipartFormDataContent();
            form.Add(new ByteArrayContent(await File.ReadAllBytesAsync(file)), "file", Path.GetFileName(file));
            form.Add(JsonContent.Create(new
            {
                title, creator = "Fixture local", license = "Uso de teste", authorized,
                authorization = "Material sintético criado no teste.",
                accessedAt = DateOnly.FromDateTime(DateTime.UtcNow)
            }), "metadata");
            return await client.PostAsync(catalog, form);
        }

        async Task<SequenceBrollAsset> UploadAsync(string file, string title)
        {
            using var response = await PostAssetAsync(file, title, true);
            Assert.True(response.IsSuccessStatusCode, await response.Content.ReadAsStringAsync());
            return (await response.Content.ReadFromJsonAsync<SequenceBrollAsset>())!;
        }

        async Task<AssemblyResult> ApplyAsync(AssemblyRequest request, string action = "apply")
        {
            using var response = await client.PostAsJsonAsync($"{sequence}/operations/{action}", request);
            Assert.True(response.IsSuccessStatusCode, await response.Content.ReadAsStringAsync());
            return (await response.Content.ReadFromJsonAsync<AssemblyResult>())!;
        }

        async Task<SequenceReviewJob> ExecuteAsync(Guid revision, string mode, long? start = null, long? end = null)
        {
            using var deadline = new CancellationTokenSource(TimeSpan.FromMinutes(3));
            var reviews = $"{RevisionPath(revision)}/reviews";
            using var response = await client.PostAsJsonAsync(reviews, Request(mode, start, end), deadline.Token);
            Assert.True(response.IsSuccessStatusCode, await response.Content.ReadAsStringAsync(deadline.Token));
            var job = (await response.Content.ReadFromJsonAsync<SequenceReviewJob>(deadline.Token))!;
            while (job.Status is JobStatus.Queued or JobStatus.Running)
                job = (await client.GetFromJsonAsync<SequenceReviewJob>($"{reviews}/{job.Id}/wait", deadline.Token))!;
            return job;
        }

        async Task<SequenceReviewJob> CompleteAsync(Guid revision, string mode, long? start = null, long? end = null)
        {
            var job = await ExecuteAsync(revision, mode, start, end);
            Assert.True(job.Status == JobStatus.Completed, job.Error);
            return job;
        }

        Task<byte[]> ArtifactAsync(Guid revision, SequenceReviewJob job) =>
            client.GetByteArrayAsync($"{RevisionPath(revision)}/reviews/{job.Id}/artifact");

        async Task AssertPixelsAsync(byte[] movie, string name, int channel)
        {
            var mp4 = Path.Combine(_root, $"export-{name}.mp4");
            var rgb = Path.Combine(_root, $"pixels-{name}.rgb");
            await File.WriteAllBytesAsync(mp4, movie);
            await _runner.RunAsync("ffmpeg", ["-v", "error", "-i", mp4, "-vf", "crop=2:2,format=rgb24", "-an",
                "-threads:v", "1", "-f", "rawvideo", rgb], default);
            var bytes = await File.ReadAllBytesAsync(rgb);
            Assert.Equal(basis.Document.DurationFrames * 12, bytes.LongLength);
            for (var frame = 0; frame < basis.Document.DurationFrames; frame++)
            {
                var pixel = bytes.AsSpan(frame * 12, 3).ToArray();
                var dominant = frame is >= 12 and < 20 ? channel : 2;
                Assert.True(pixel[dominant] > 200 && pixel.Where((_, index) => index != dominant).All(value => value < 40),
                    $"{name} quadro {frame}: RGB {string.Join(',', pixel)}");
            }
        }
    }
}

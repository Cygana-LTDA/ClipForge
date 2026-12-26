using System.Net;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text.Json;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Scheduling;
using ClipForge.Core.Editing;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Xunit.Abstractions;

namespace ClipForge.Api.Tests;

public sealed partial class SequenceReviewTests(ITestOutputHelper output)
{
    [Fact]
    [Trait("Category", "Render")]
    public async Task CompactContextKeepsEvidenceAndRecoversConfirmedJobsThroughTheApi()
    {
        var (project, source, factory, paths, sequences) = await SetupAsync(false,
            $"color=c=0x202020:s={CoveringSize}:r=30:d=3,drawbox=c=0xe0e0e0:t=fill:enable='gte(n,30)'",
            "aevalsrc=if(between(n\\,24000\\,47999)\\,0\\,0.8):s=48000:d=3", 3);
        var transcriptId = await SeedContextTranscriptAsync(factory, project, source);
        var segment = Guid.NewGuid();
        var original = await sequences.SaveAsync(project,
            new(Guid.NewGuid(), null, "Corte e silêncio sintéticos", [new(segment, null)]), default);
        var edited = await sequences.AssembleAsync(project, new(SequenceAssemblyContract.Name, 1, Guid.NewGuid(), original.Revision.Id,
            "Corte e silêncio com deslocamento", [new MoveSegment(segment, 3), new SetTrackMix("audio", new(6))]), false, default);
        var revision = edited.Revision!.Id;
        await using (var db = factory.CreateDbContext())
            await db.TranscriptRevisions.ExecuteUpdateAsync(change => change.SetProperty(t => t.IsCurrent, false));
        var path = $"/api/projects/{project}/sequence/revisions/{revision}";
        var window = $"{path}/review-context?startFrame=15&endFrame=48";
        string pinned;
        SequenceReviewJob reused;
        await using (var app = await StartContextApiAsync(factory, paths, sequences))
        {
            using var client = new HttpClient { BaseAddress = new(app.Urls.Single()) };
            var before = await client.GetFromJsonAsync<SequenceReviewContext>(window);
            Assert.NotNull(before);
            Assert.Equal(new[] { "perception_report", "qc_report" }, before.Omitted.Where(o => o.Kind.EndsWith("_report")).Select(o => o.Kind));
            Assert.Empty(before.Jobs);
            Assert.Equal(HttpStatusCode.BadRequest, (await client.GetAsync($"{path}/review-context?startFrame=48&endFrame=18")).StatusCode);
            Assert.Equal(HttpStatusCode.NotFound, (await client.GetAsync($"{window}&jobId={Guid.NewGuid()}")).StatusCode);

            var perceptionRequest = Request("perception", 15, 48);
            var perception = await CompleteAsync(perceptionRequest);
            var qc = await CompleteAsync(Request("qc", 15, 48));
            var board = await CompleteAsync(Request("board", 15, 48) with { BoardCount = 2 });
            var audio = await CompleteAsync(Request("audio", 15, 48));
            reused = await CompleteAsync(perceptionRequest with { RequestId = Guid.NewGuid() });
            Assert.True(reused.Reused);
            Assert.Equal(perception.Result!.Signature, reused.Result!.Signature);

            var full = new List<int>();
            var compact = new List<int>();
            var fullMedia = new List<int>();
            var compactMedia = new List<int>();
            var fullRevision = await JsonAsync<SequenceRevision>(path, full);
            var fullBase = await JsonAsync<SequenceRevision>(path.Replace(revision.ToString(), original.Revision.Id.ToString()), full);
            var fullWords = await JsonAsync<AssemblyWords>($"{path}/transcripts/{transcriptId}/words?startIndex=0&count=100", full);
            var fullJobs = await JsonAsync<SequenceReviewJob[]>($"{path}/reviews", full);
            var fullPerceptionPath = $"{path}/reviews/{reused.Id}/alerts";
            var fullReport = await JsonAsync<SequencePerceptionView>(fullPerceptionPath, full);
            var fullQcPath = $"{path}/reviews/{qc.Id}/artifact";
            var fullQc = await JsonAsync<SequenceQcReport>(fullQcPath, full);

            var context = await JsonAsync<SequenceReviewContext>($"{window}&jobId={reused.Id}", compact);
            pinned = context.Links.Self;
            Assert.Equal(("clipforge.sequence-review-context", 1, revision),
                (context.Schema, context.Version, context.Revision.Id));
            Assert.Equal(original.Revision.Id, context.Changes!.BaseRevisionId);
            Assert.Equal(fullBase.Document.DurationFrames, context.Changes.Diff.BeforeFrames);
            Assert.Contains(segment, context.Changes.Diff.Segments.Changed);
            Assert.Equal(fullRevision.Document.Source.Sha256, context.Source.Sha256);
            Assert.Equal(reused.Result.Inputs.RevisionSha256, context.Revision.Sha256);
            var speech = Assert.Single(context.Speech);
            Assert.Equal((transcriptId, 8, 29), (speech.TranscriptRevisionId, speech.FirstWordIndex, speech.LastWordIndex));
            Assert.Equal(fullWords.Transcript.ContentHash, speech.TranscriptSha256);
            Assert.Equal(fullWords.Words.Where(w => w.Index is >= 8 and <= 29).Select(w => new ReviewContextWord(w.Index, w.Text)), speech.Words);
            Assert.Equal(" Palavra08", speech.Words[0].Text);
            Assert.Equal(speech.Words.Select(w => w.Index), (await client.GetFromJsonAsync<AssemblyWords>(speech.WordsHref!))!.Words.Select(w => w.Index));

            Assert.Equal(fullReport.Report.Alerts.Select(a => a.Id), context.Perception!.Alerts.Select(a => a.Id));
            Assert.Contains(context.Perception.Alerts, alert => alert.Kind == "silence");
            var scene = Assert.Single(context.Perception.Alerts, alert => alert.Kind == "scene_cut");
            Assert.InRange(scene.Start, 32, 34);
            foreach (var alert in context.Perception.Alerts)
            {
                var old = await JsonAsync<SequenceAlertView>($"{fullPerceptionPath}/{alert.Id}", full);
                Assert.Equal(old.Alert.Frames, alert.Frames.Select(frame => frame.Frame));
                Assert.Equal(old.Alert.Annotation.Origins.Select(origin => origin.SegmentId).Distinct(), new[] { segment });
                Assert.Equal($"{fullPerceptionPath}/{alert.Id}", alert.Href);
            }

            Assert.Equal(fullQc.Status, context.Qc!.Status);
            Assert.Contains(context.Qc.Findings, finding => finding.Code == "clipping");
            Assert.Equal(fullQc.Findings.Select(f => f.Code).Order(), context.Qc.Findings.Select(f => f.Code).Order());
            Assert.Equal(fullQcPath, context.Qc.Href);
            var reusedContext = Assert.Single(context.Jobs, job => job.Id == reused.Id);
            Assert.Equal("reused", reusedContext.CacheStatus);
            Assert.Equal(fullJobs.Single(j => j.Id == reused.Id).Result!.OwnerJobId, reusedContext.OwnerJobId);

            Assert.Equal(15, context.Frames[0].Frame);
            Assert.Equal(47, context.Frames[2].Frame);
            Assert.Equal(scene.Start, context.Frames[1].Frame);
            Assert.Equal("scene_cut", context.Frames[1].Basis);
            Assert.Equal(0, context.Frames[0].Evidence!.BoardIndex);
            Assert.Equal(1, context.Frames[2].Evidence!.BoardIndex);
            await CompareMediaAsync($"{path}/reviews/{board.Id}/artifact", context.Frames[0].Evidence!);
            await CompareMediaAsync($"{fullPerceptionPath}/{scene.Id}/frames/{scene.Start}", context.Frames[1].Evidence!);
            await CompareMediaAsync($"{path}/reviews/{audio.Id}/artifact", context.Jobs.Single(j => j.Id == audio.Id).Artifact!);
            Assert.True(compact.Sum() < full.Sum(), $"compact JSON {compact.Sum()}, complete JSON {full.Sum()}");
            Assert.Equal(fullMedia, compactMedia);
            output.WriteLine($"[15,48) | JSON: completo {full.Count} consultas / {full.Sum()} bytes; compacto {compact.Count} consulta / {compact.Sum()} bytes. " +
                $"Mídia idêntica em cada fluxo: {fullMedia.Count} consultas / {fullMedia.Sum()} bytes (prancha, quadro de mudança, WAV).");

            var expanded = await client.GetFromJsonAsync<SequenceReviewContext>($"{path}/review-context?startFrame=0&endFrame=60");
            Assert.NotNull(expanded);
            Assert.True(Assert.Single(expanded.Speech).Words.Count > speech.Words.Count);
            Assert.Contains(expanded.Omitted, item => item is { Kind: "perception_coverage", Count: 27 });
            Assert.Contains(expanded.Omitted, item => item is { Kind: "qc_coverage", Count: 27 });

            var frame = await CompleteAsync(Request("frame", 15));
            var refreshed = await client.GetFromJsonAsync<SequenceReviewContext>(window);
            Assert.Equal($"{path}/reviews/{frame.Id}/artifact", refreshed!.Frames[0].Evidence!.Href);
            await CompareMediaAsync($"{path}/reviews/{frame.Id}/artifact", refreshed.Frames[0].Evidence!);
            await app.StopAsync();

            async Task<T> JsonAsync<T>(string url, List<int> counts)
            {
                var bytes = await client.GetByteArrayAsync(url);
                counts.Add(bytes.Length);
                return JsonSerializer.Deserialize<T>(bytes, SequenceReviewJson.Options)!;
            }

            async Task CompareMediaAsync(string fullHref, ReviewContextArtifact evidence)
            {
                var fromFull = await client.GetByteArrayAsync(fullHref);
                var fromCompact = await client.GetByteArrayAsync(evidence.Href);
                Assert.Equal(evidence.Bytes, fromCompact.Length);
                Assert.Equal(evidence.Sha256, Convert.ToHexStringLower(SHA256.HashData(fromCompact)));
                Assert.Equal(fromFull, fromCompact);
                fullMedia.Add(fromFull.Length);
                compactMedia.Add(fromCompact.Length);
            }

            async Task<SequenceReviewJob> CompleteAsync(SequenceReviewRequest request)
            {
                using var response = await client.PostAsJsonAsync($"{path}/reviews", request);
                Assert.Equal(HttpStatusCode.Accepted, response.StatusCode);
                var location = response.Headers.Location!.OriginalString;
                using var deadline = new CancellationTokenSource(TimeSpan.FromMinutes(2));
                SequenceReviewJob job;
                do
                {
                    job = (await client.GetFromJsonAsync<SequenceReviewJob>($"{location}/wait?timeoutSeconds=30", deadline.Token))!;
                } while (job.Status is JobStatus.Queued or JobStatus.Running);
                Assert.True(job.Status == JobStatus.Completed, job.Error);
                return job;
            }
        }

        await using var reopened = await StartContextApiAsync(factory, paths, sequences);
        using var resume = new HttpClient { BaseAddress = new(reopened.Urls.Single()) };
        var resumed = await resume.GetFromJsonAsync<SequenceReviewContext>(pinned);
        Assert.Equal(reused.Result!.Signature, resumed!.Perception!.Signature);
        Assert.Equal(reused.Result.OwnerJobId, resumed.Jobs.Single(j => j.Id == reused.Id).OwnerJobId);
        Assert.Equal(JobStatus.Completed, (await resume.GetFromJsonAsync<SequenceReviewJob>(resumed.Jobs[0].WaitHref))!.Status);

        var paused = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var claimed = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var queue = reopened.Services.GetRequiredService<JobQueue>();
        queue.StageHook = async (stage, _) =>
        {
            if (stage != JobQueueStage.AfterClaim) return;
            claimed.TrySetResult();
            await paused.Task;
        };
        try
        {
            using var response = await resume.PostAsJsonAsync($"{path}/reviews", Request("audio", 23, 42));
            var pending = (await response.Content.ReadFromJsonAsync<SequenceReviewJob>())!;
            await claimed.Task.WaitAsync(TimeSpan.FromSeconds(15));
            var wait = $"{path}/reviews/{pending.Id}/wait";
            Assert.Equal(HttpStatusCode.BadRequest, (await resume.GetAsync(wait + "?afterStatus=running")).StatusCode);
            var progress = await resume.GetFromJsonAsync<SequenceReviewJob>(wait + "?afterStatus=queued&afterProgress=0");
            Assert.Equal(JobStatus.Running, progress!.Status);
            using var quitWaiting = new CancellationTokenSource();
            var localWait = resume.GetAsync(wait, quitWaiting.Token);
            quitWaiting.Cancel();
            await Assert.ThrowsAnyAsync<OperationCanceledException>(() => localWait);
            Assert.Equal(JobStatus.Running, (await queue.CancelAsync(pending.Id, default))!.Status);
            paused.TrySetResult();
            var cancelled = await resume.GetFromJsonAsync<SequenceReviewJob>(wait);
            Assert.Equal(JobStatus.Cancelled, cancelled!.Status);
            Assert.Equal(HttpStatusCode.NotFound, (await resume.GetAsync($"{path}/reviews/{pending.Id}/artifact")).StatusCode);
        }
        finally { paused.TrySetResult(); }
    }

    private async Task<Guid> SeedContextTranscriptAsync(Factory factory, Guid project, string source)
    {
        var path = Path.Combine(_root, "transcript-sintetica.json");
        var words = Enumerable.Range(0, 48).Select(index => new
        {
            start = index / 20m, end = index / 20m + .04m, text = $" Palavra{index:00}"
        }).ToArray();
        await File.WriteAllTextAsync(path, SequenceReviewJson.Write(new
        {
            duration = 3, wordTimestamps = true, segments = new[] { new { start = 0, end = 2.4m, words } }
        }));
        var id = Guid.NewGuid();
        await using var db = factory.CreateDbContext();
        db.TranscriptRevisions.Add(new()
        {
            Id = id, ProjectId = project, IsCurrent = true, IsWordAnalysisCompatible = true,
            SourceFingerprint = Convert.ToHexStringLower(SHA256.HashData(await File.ReadAllBytesAsync(source))),
            ContentHash = Convert.ToHexStringLower(SHA256.HashData(await File.ReadAllBytesAsync(path))),
            JsonPath = path, DurationSeconds = 3, WordCount = words.Length
        });
        await db.SaveChangesAsync();
        return id;
    }

    private async Task<WebApplication> StartContextApiAsync(Factory factory, AppPaths paths, SequenceService sequences)
    {
        var builder = WebApplication.CreateBuilder(new WebApplicationOptions { ContentRootPath = _root, EnvironmentName = "Testing" });
        builder.WebHost.UseUrls("http://127.0.0.1:0");
        builder.Logging.ClearProviders();
        // The API's own list, so a service a route starts to need is already here; below, only what this test replaces.
        var services = builder.Services;
        var own = services.Count;
        services.AddClipForgeServices(builder.Configuration, _root);
        // No background work of the real API (the web server, already registered, stays) and no seat in the machine
        // scheduler: the queue of this test runs alone.
        foreach (var background in services.Skip(own).Where(added => added.ServiceType == typeof(IHostedService)).ToArray())
            services.Remove(background);
        services.RemoveAll<MachineScheduler>();
        services.AddSingleton(paths);
        services.AddSingleton<IDbContextFactory<AppDbContext>>(factory);
        services.AddSingleton<IExternalProcessRunner>(_runner);
        services.AddSingleton(sequences);
        services.AddSingleton(OpenBroll(factory, paths));
        services.AddSingleton(Service(factory, paths));
        services.AddHostedService(provider => provider.GetRequiredService<JobQueue>());

        var app = builder.Build();
        // The only background work is the queue above: nothing here asks YouTube (YtDlpHealthMonitor).
        Assert.DoesNotContain(app.Services.GetServices<IHostedService>(), background => background is YtDlpHealthMonitor);
        app.MapEditingSequences();
        await app.StartAsync();
        return app;
    }
}

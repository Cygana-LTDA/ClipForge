using System.Security.Cryptography;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Narration;
using ClipForge.Api.Services.Planning;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Research;
using ClipForge.Api.Services.Scriptwriting;
using ClipForge.Api.Services.Timeline;
using ClipForge.Api.Services.VisualAssets;
using ClipForge.Api.Services.NarrationVoices;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

public sealed class TimelineServiceTests
{
    private static readonly CancellationToken Ct = CancellationToken.None;

    [Fact]
    public async Task Jobs_pin_revisions_and_failed_or_cancelled_attempts_keep_previous_reviewed_video()
    {
        using var fixture = new TimelineSandbox();
        var id = await fixture.SeedAsync();
        var timeline = fixture.Timeline;
        var template = await timeline.GetTemplateAsync(id, Ct);
        Assert.Equal(4, template.SceneSpans.Count);
        Assert.Equal([0, 9, 18, 27], template.SceneSpans.Select(scene => scene.StartFrame));
        Assert.All(template.SceneSpans, scene => Assert.Equal(6, scene.SpeechFrameCount));
        var firstInput = new CreateTimelineRevisionRequest(null, template.Document);
        var first = await timeline.CreateRevisionAsync(id, firstInput, "create", Ct);
        Assert.Equal(first.Id, (await timeline.CreateRevisionAsync(id, firstInput, "create", Ct)).Id);
        Assert.Equal("stale_timeline_revision", (await Assert.ThrowsAsync<ProductionRequestException>(() =>
            timeline.CreateRevisionAsync(id, firstInput, "create-again", Ct))).Code);
        var final = new EnqueueTimelineJobRequest(first.Id, "final");
        Assert.Equal(36, (await timeline.PreviewJobAsync(id, final, Ct)).DurationFrames);
        Assert.Empty((await timeline.GetAsync(id, Ct)).Jobs);
        var preview = await timeline.EnqueueAsync(id, final with { Mode = "preview" }, "preview", Ct);
        var job = await timeline.EnqueueAsync(id, final, "final", Ct);
        Assert.Equal(job.Id, (await timeline.EnqueueAsync(id, final, "other-request", Ct)).Id);

        var meter = JobMemoryTests.Listen();
        await fixture.CompleteAsync(preview.Id);
        Assert.False(meter.Reused);
        fixture.Renderer.ReusedScenes = 1;
        await fixture.CompleteAsync(job.Id);
        Assert.True(meter.Reused);
        fixture.Renderer.ReusedScenes = 0;
        var jobs = (await timeline.GetAsync(id, Ct)).Jobs;
        var previewId = jobs.Single(row => row.Id == preview.Id).OutputId!.Value;
        var outputId = jobs.Single(row => row.Id == job.Id).OutputId!.Value;
        var decision = new ReviewTimelineOutputRequest("approved", true);
        Assert.Equal("timeline_output_not_reviewable", (await Assert.ThrowsAsync<ProductionRequestException>(() =>
            timeline.ReviewOutputAsync(id, previewId, decision, "review-preview", Ct))).Code);
        Assert.Equal("human_review_required", (await Assert.ThrowsAsync<ProductionRequestException>(() =>
            timeline.ReviewOutputAsync(id, outputId, decision with { Actor = new("trace", "sandbox", "timeline-test", "1.0.0") }, "agent", Ct))).Code);
        Assert.Null((await timeline.GetAsync(id, Ct)).EffectiveApprovedOutputId);
        await timeline.ReviewOutputAsync(id, outputId, decision, "approve-final", Ct);
        Assert.Equal(outputId, (await timeline.GetAsync(id, Ct)).EffectiveApprovedOutputId);
        var historical = await timeline.GetApprovedOutputAsync(id, Ct);
        Assert.Equal(first.Id, historical.TimelineRevisionId);
        Assert.Equal(first.DocumentSha256, historical.DocumentSha256);
        Assert.All(fixture.Renderer.Requests, request => Assert.Equal(first.Id, request.RevisionId));

        var revisedScenes = template.Document.Scenes.ToArray();
        revisedScenes[1] = revisedScenes[1] with { ImageMotion = "zoom-in" };
        var second = await timeline.CreateRevisionAsync(id, new(first.Id, template.Document with { Scenes = revisedScenes }), "revise", Ct);
        var attempt = await timeline.EnqueueAsync(id, new(second.Id, "final"), "interrupted", Ct);
        await fixture.UpdateStatusAsync(attempt.Id, JobStatus.Running);
        using var cancellation = new CancellationTokenSource();
        fixture.Renderer.BeforePublish = cancellation.Cancel;
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => fixture.Timeline.ProcessJobAsync(attempt.Id, cancellation.Token));
        await fixture.UpdateStatusAsync(attempt.Id, JobStatus.Cancelled);
        fixture.Renderer.BeforePublish = null;

        var retry = await timeline.EnqueueAsync(id, new(second.Id, "final"), "retry", Ct);
        Assert.NotEqual(attempt.Id, retry.Id);
        await fixture.UpdateStatusAsync(retry.Id, JobStatus.Running);
        fixture.Renderer.ReportWrongFrames = true;
        await Assert.ThrowsAsync<InvalidOperationException>(() => fixture.Timeline.ProcessJobAsync(retry.Id, Ct));
        await fixture.UpdateStatusAsync(retry.Id, JobStatus.Failed);
        var state = await fixture.Timeline.GetAsync(id, Ct);
        Assert.Null(state.EffectiveApprovedOutputId);
        Assert.Equal(2, state.Outputs.Count);
        Assert.Equal(historical.VideoSha256, (await fixture.Timeline.ReadApprovedOutputAsync(id, outputId, Ct)).VideoSha256);
        Assert.Equal(historical.AbsolutePath, (await fixture.Timeline.ReadVideoAsync(id, outputId, Ct)).AbsolutePath);
    }

    [Theory, AsksAgain(JobKinds.NarrativeRender)]
    public async Task A_video_that_was_given_up_can_be_asked_again(string kind)
    {
        using var fixture = new TimelineSandbox();
        var id = await fixture.SeedAsync();
        var revision = await fixture.Timeline.CreateRevisionAsync(id, new(null, (await fixture.Timeline.GetTemplateAsync(id, Ct)).Document), "create", Ct);
        await JobTestSupport.AskAgainAsync(kind, fixture.Factory, async () => (await fixture.Timeline.EnqueueAsync(id, new(revision.Id, "final"), Guid.NewGuid().ToString(), Ct)).Id);
    }

    [Fact]
    public async Task Existing_music_is_readable_but_cannot_be_selected_in_new_revisions()
    {
        using var fixture = new TimelineSandbox();
        var id = await fixture.SeedAsync();
        var timeline = fixture.Timeline;
        var template = await timeline.GetTemplateAsync(id, Ct);
        var first = await timeline.CreateRevisionAsync(id, new(null, template.Document), "first", Ct);
        var legacy = await fixture.AddHistoricalMusicRevisionAsync(id, first);
        var saved = await timeline.GetRevisionAsync(id, legacy, Ct);
        Assert.NotNull(saved.Document.Music);
        Assert.Equal("Historical soundtrack", Assert.Single((await timeline.GetAsync(id, Ct)).MusicAssets).Title);
        var scenes = saved.Document.Scenes.ToArray();
        scenes[0] = scenes[0] with { ImageMotion = "zoom-in" };
        var revised = saved.Document with { Scenes = scenes };
        var error = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            timeline.CreateRevisionAsync(id, new(legacy, revised), "revise-with-music", Ct));
        Assert.Equal("timeline_music_retired", error.Code);
        var silent = await timeline.CreateRevisionAsync(id, new(legacy, revised with { Music = null }), "revise-without-music", Ct);
        Assert.Null(silent.Document.Music);
        Assert.Equal(saved.Document.Music, (await timeline.GetRevisionAsync(id, legacy, Ct)).Document.Music);
    }

    [Fact]
    public async Task A_voice_test_is_refused_by_the_timeline_the_render_and_the_publication()
    {
        using var fixture = new TimelineSandbox();
        var id = await fixture.SeedAsync();
        var timeline = fixture.Timeline;
        var test = await fixture.AddVoiceTestAsync();
        async Task Refused(Func<Task> use) =>
            Assert.Equal("narration_test_not_allowed", (await Assert.ThrowsAsync<ProductionRequestException>(use)).Code);

        var template = await timeline.GetTemplateAsync(id, Ct);
        await Refused(() => timeline.CreateRevisionAsync(id, new(null, template.Document with { NarrationRevisionId = test }), "with-test", Ct));
        var revision = await timeline.CreateRevisionAsync(id, new(null, template.Document), "create", Ct);
        await Refused(() => timeline.PreviewJobAsync(id, new(test, "final"), Ct));
        await Refused(() => timeline.EnqueueAsync(id, new(test, "final"), "render-test", Ct));

        var job = await timeline.EnqueueAsync(id, new(revision.Id, "final"), "final", Ct);
        await fixture.CompleteAsync(job.Id);
        var output = Assert.Single((await timeline.GetAsync(id, Ct)).Outputs).Id;
        await timeline.ReviewOutputAsync(id, output, new("approved", true), "approve", Ct);
        Assert.Equal(output, (await fixture.PublishableOutputAsync(id, output)).Id);
        await Refused(() => fixture.PublishableOutputAsync(id, test));
        // Even a stored timeline edited by hand to point at the test neither renders again nor reaches the publication.
        await fixture.PointTimelineAtAsync(revision.Id, template.Document with { NarrationRevisionId = test });
        await Refused(() => timeline.EnqueueAsync(id, new(revision.Id, "preview"), "render-edited", Ct));
        await Refused(() => fixture.PublishableOutputAsync(id, output));
    }

    private sealed class TimelineSandbox : IDisposable
    {
        private readonly DirectoryInfo root = Directory.CreateTempSubdirectory("clipforge-timeline-test-");
        private readonly AppPaths paths;
        private readonly TestDatabase factory;
        public IDbContextFactory<ClipForge.Api.Data.AppDbContext> Factory => factory;
        private readonly Probe probe = new();

        public TimelineSandbox()
        {
            paths = new AppPaths(Path.Combine(root.FullName, "data"));
            factory = TestDatabase.New(Path.Combine(paths.Root, "database", "clipforge.db"));
            Renderer = new FakeRenderer(paths);
        }

        public FakeRenderer Renderer { get; }
        public TimelineService Timeline => new(factory, paths, TimeProvider.System, Renderer, new VisualAssetStorage(paths, probe));

        public async Task<Guid> AddHistoricalMusicRevisionAsync(Guid projectId, TimelineRevisionDetail first)
        {
            await using var db = factory.CreateDbContext();
            var asset = new TimelineMusicAsset
            {
                Id = Guid.NewGuid(), ProductionProjectId = projectId, Title = "Historical soundtrack",
                Creator = "Test creator", License = "Test media", Authorization = "Fixture",
                Sha256 = new string('a', 64), CreatedAt = DateTimeOffset.UtcNow,
            };
            var document = first.Document with { Music = new(asset.Id, .15m) };
            var json = System.Text.Json.JsonSerializer.Serialize(document, ProductionJson.Options);
            var revision = new TimelineRevision
            {
                Id = Guid.NewGuid(), ProductionProjectId = projectId, NarrationRevisionId = first.NarrationRevisionId,
                ScriptRevisionId = first.ScriptRevisionId, Number = first.Number + 1, CreatedAt = DateTimeOffset.UtcNow,
                DocumentJson = json, DocumentSha256 = ContentDigest.GetHash(System.Text.Encoding.UTF8.GetBytes(json)),
            };
            db.Add(asset);
            db.Add(revision);
            await db.SaveChangesAsync(Ct);
            return revision.Id;
        }

        public async Task<Guid> AddVoiceTestAsync()
        {
            var narration = new NarrationService(factory, new FakeNarration(), paths, TimeProvider.System);
            var test = await narration.CreateTestAsync(new("kokoro", "am_michael", "en-us", ["The town is quiet."]), "voice-test", Ct);
            await UpdateStatusAsync(test.Job.Id, JobStatus.Running);
            await narration.ProcessTestJobAsync(test.Job.Id, Ct);
            await UpdateStatusAsync(test.Job.Id, JobStatus.Completed);
            return test.Id;
        }

        /// <summary>The gate every publication operation asks for its video.</summary>
        public async Task<TimelineApprovedOutput> PublishableOutputAsync(Guid projectId, Guid outputId)
        {
            await using var db = factory.CreateDbContext();
            return await Timeline.RequireCurrentApprovedOutputAsync(db, projectId, outputId, Ct);
        }

        public async Task PointTimelineAtAsync(Guid revisionId, ClipForge.Core.Timeline.TimelineDocument document)
        {
            await using var db = factory.CreateDbContext();
            var json = System.Text.Json.JsonSerializer.Serialize(document, ProductionJson.Options);
            await db.Set<TimelineRevision>().Where(row => row.Id == revisionId)
                .ExecuteUpdateAsync(setter => setter.SetProperty(row => row.DocumentJson, json), Ct);
        }

        public async Task<Guid> SeedAsync()
        {
            var clock = TimeProvider.System;
            var production = new ProductionProjectService(factory, new ProductionArtifactStore(paths), clock);
            var brief = (await production.CreateAsync(new(new("Timeline Test", "en", "Viewers", "16:9", 30), null), "project", Ct)).Detail;
            await production.ReviewAsync(brief.Id, brief.CurrentRevisionId, new("approved", true, null, null), "brief", Ct);
            var planning = new VideoPlanService(factory, production, clock);
            var research = new ResearchDossierService(factory, planning, clock);
            var dossier = await research.ImportAsync(brief.Id, new(new("clipforge.research-import", 1, brief.Id, brief.CurrentRevisionId,
                null, new([], [new(Guid.NewGuid(), "An imagined town.", "creative", [])], []))), "research", Ct);
            await research.ReviewAsync(brief.Id, dossier.CurrentRevisionId!.Value, new("approved", true), "approve-research", Ct);
            var scriptService = new EnglishScriptService(factory, planning, clock);
            var sections = new[] { "hook", "development", "payoff", "conclusion" }.Select(kind => new EnglishScriptSection(Guid.NewGuid(), kind, kind,
                [new(Guid.NewGuid(), "The town is quiet.", "editorial", [], 100)])).ToArray();
            var script = await scriptService.ImportAsync(brief.Id, new("clipforge.script-import", 1, brief.Id, brief.CurrentRevisionId,
                dossier.CurrentRevisionId.Value, null, new("Town", "en", sections, [])), "script", Ct);
            await scriptService.ReviewAsync(brief.Id, script.Revision.Id, new("approved", true), "approve-script", Ct);
            var narration = new NarrationService(factory, new FakeNarration(), paths, clock);
            var profile = await narration.CreateProfileAsync(brief.Id, new(script.Revision.Id, "kokoro", "am_michael", 1), "profile", Ct);
            var job = await narration.EnqueueAsync(brief.Id, new(script.Revision.Id, profile.Id, null), "speak", Ct);
            await UpdateStatusAsync(job.Id, JobStatus.Running);
            await narration.ProcessJobAsync(job.Id, Ct);
            await UpdateStatusAsync(job.Id, JobStatus.Completed);
            var voice = (await narration.GetAsync(brief.Id, Ct)).CurrentRevision!;
            foreach (var segment in voice.Segments)
                await narration.ReviewAsync(brief.Id, voice.Id, segment.Id, new("approved", true), $"approve-{segment.Id:N}", Ct);
            Assert.Equal("approved_narration_required", (await Assert.ThrowsAsync<ProductionRequestException>(
                () => Timeline.GetTemplateAsync(brief.Id, Ct))).Code);
            await narration.ReviewAsync(brief.Id, voice.Id, null, new("approved", true), "approve-voice", Ct);

            var visual = new VisualAssetService(factory, new VisualAssetStorage(paths, probe), clock);
            var png = Convert.FromBase64String("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aY1sAAAAASUVORK5CYII=");
            await using var image = new MemoryStream(png);
            var result = await visual.ImportLocalAsync(brief.Id, new("Local", "Fixture", null, "Own", null,
                DateOnly.FromDateTime(clock.GetUtcNow().DateTime), "Synthetic test asset", true), image, "asset", Ct);
            foreach (var scene in sections.SelectMany(section => section.Paragraphs))
                await visual.SelectAsync(brief.Id, scene.Id, new(script.Revision.Id, null, result.Asset.Id, true), $"select-{scene.Id:N}", Ct);
            return brief.Id;
        }

        public async Task CompleteAsync(Guid id)
        {
            await UpdateStatusAsync(id, JobStatus.Running);
            await Timeline.ProcessJobAsync(id, Ct);
            await Timeline.ProcessJobAsync(id, Ct);
            await UpdateStatusAsync(id, JobStatus.Completed);
        }

        public async Task UpdateStatusAsync(Guid id, string status)
        {
            await using var db = factory.CreateDbContext();
            await db.Jobs.Where(row => row.Id == id).ExecuteUpdateAsync(setter => setter.SetProperty(row => row.Status, status), Ct);
        }

        public void Dispose() => root.Delete(recursive: true);
    }

    private sealed class FakeRenderer(AppPaths paths) : INarrativeRenderer
    {
        public List<NarrativeRenderRequest> Requests { get; } = [];
        public Action? BeforePublish { get; set; }
        public bool ReportWrongFrames { get; set; }
        public int ReusedScenes { get; set; }

        public async Task<NarrativeRenderResult> RenderAsync(NarrativeRenderRequest request, Func<int, CancellationToken, Task> progress, CancellationToken ct)
        {
            Requests.Add(request);
            await progress(65, ct);
            BeforePublish?.Invoke();
            ct.ThrowIfCancellationRequested();
            var directory = Directory.CreateDirectory(Path.Combine(paths.Root, "production", "timeline", "outputs"));
            var path = Path.Combine(directory.FullName, $"{request.RevisionId:N}-{request.Mode}.mp4");
            var media = System.Text.Encoding.UTF8.GetBytes($"{request.RevisionId}-{request.Mode}");
            await File.WriteAllBytesAsync(path, media, ct);
            var preview = request.Mode == "preview";
            return new(path, Convert.ToHexStringLower(SHA256.HashData(media)), request.Scenes.Sum(row => row.FrameCount) + (ReportWrongFrames ? 1 : 0),
                ReusedScenes, preview ? 960 : 1920, preview ? 540 : 1080);
        }
    }

    private sealed class FakeNarration : INarrationWorker
    {
        private const int Frames = 4800;
        private const int Rate = 24000;

        public Task<IReadOnlyList<NarrationModel>> GetCatalogAsync(CancellationToken ct) =>
            Task.FromResult<IReadOnlyList<NarrationModel>>([new("kokoro", "1", "kokoro-onnx", new('a', 64), new('b', 64), ["am_michael"])]);

        public Task<NarrationAudioMeasurement> RenderAsync(NarrationVoiceProfileDocument profile, string text, string outputPath, CancellationToken ct)
        {
            WriteWav(outputPath, Frames);
            return Task.FromResult(new NarrationAudioMeasurement(Frames, Rate, null, null));
        }

        public Task<NarrationAudioMeasurement> AssembleAsync(IReadOnlyList<NarrationAssemblyPart> segments, NarrationFinishing? finishing,
            string outputPath, CancellationToken ct)
        {
            var frames = segments.Sum(segment => Frames + segment.PauseAfterMilliseconds * 24);
            WriteWav(outputPath, frames);
            return Task.FromResult(new NarrationAudioMeasurement(frames, Rate, -16, -2));
        }

        private static void WriteWav(string path, int frames)
        {
            using var writer = new BinaryWriter(File.Create(path));
            writer.Write("RIFF"u8);
            writer.Write(36 + frames * 2);
            writer.Write("WAVEfmt "u8);
            writer.Write(16);
            writer.Write((ushort)1);
            writer.Write((ushort)1);
            writer.Write(Rate);
            writer.Write(Rate * 2);
            writer.Write((ushort)2);
            writer.Write((ushort)16);
            writer.Write("data"u8);
            writer.Write(frames * 2);
            for (var i = 0; i < frames; i++)
                writer.Write((short)100);
        }
    }

    private sealed class Probe : IExternalProcessRunner
    {
        public Task<ProcessResult> RunAsync(string executable, IEnumerable<string> arguments, CancellationToken ct,
            string? workingDirectory = null, TimeSpan? timeout = null) => Task.FromResult(new ProcessResult(0,
                """{"streams":[{"codec_name":"png","width":1,"height":1}],"format":{}}""", ""));

        public Task<ProcessResult> RunStreamingAsync(string executable, IEnumerable<string> arguments, Action<string>? onStandardOutput,
            Action<string>? onStandardError, CancellationToken ct, string? workingDirectory = null, TimeSpan? timeout = null)
            => throw new NotSupportedException();
    }
}

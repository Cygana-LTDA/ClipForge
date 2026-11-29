using System.IO;
using ClipForge.Api.Data;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Narration;
using ClipForge.Api.Services.Planning;
using ClipForge.Api.Services.Production;
using ClipForge.Api.Services.Research;
using ClipForge.Api.Services.Scriptwriting;
using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

public sealed class NarrationServiceTests
{
    private static readonly CancellationToken Ct = CancellationToken.None;
    private static readonly ProductionActor Agent = new("request-1", "run-1", "clipforge-narration-producer", "1.0.0");
    private static readonly ReviewNarrationRequest Approval = new("approved", true);

    [Fact]
    public async Task Generates_and_reuses_exact_segments_with_human_review_preserved_after_selective_regeneration()
    {
        using var store = new Sandbox();
        var script = await store.SeedAsync(approve: true);
        var service = store.OpenNarration();
        var profile = await service.CreateProfileAsync(script.ProjectId, new(script.Id, "kokoro", "am_michael", 1m, Actor: Agent), "profile", Ct);
        Assert.Equal(profile, await store.OpenNarration().CreateProfileAsync(script.ProjectId,
            new(script.Id, "kokoro", "am_michael", 1m), "profile", Ct));
        var firstInput = new EnqueueNarrationRequest(script.Id, profile.Id, null, Actor: Agent);
        var preview = await service.PreviewJobAsync(script.ProjectId, firstInput, Ct);
        Assert.Equal(4, preview.EstimatedRenderCount);
        Assert.Empty((await service.GetAsync(script.ProjectId, Ct)).Jobs);
        var first = await service.EnqueueAsync(script.ProjectId, firstInput, "generate", Ct);
        var active = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.EnqueueAsync(script.ProjectId, firstInput, "another-job", Ct));
        Assert.Equal("narration_generation_in_progress", active.Code);
        Assert.Equal(first.Id, (await store.OpenNarration().EnqueueAsync(script.ProjectId, firstInput, "generate", Ct)).Id);
        await store.ProcessAsync(first.Id);
        var original = Assert.IsType<NarrationRevisionDetail>((await service.GetAsync(script.ProjectId, Ct)).CurrentRevision);
        Assert.Equal(4, store.Worker.RenderCount);
        Assert.Contains("Ay Bee Cee", store.Worker.SpokenTexts[0]);
        Assert.Equal(-16m, original.LoudnessLufs);
        Assert.Equal(-2m, original.TruePeakDb);
        Assert.Null(original.Review);
        var needSegments = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ReviewAsync(script.ProjectId, original.Id, null, Approval, "review-too-early", Ct));
        Assert.Equal("narration_segments_pending", needSegments.Code);
        var target = original.Segments[0];
        await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ReviewAsync(script.ProjectId, original.Id, target.Id, Approval with { Actor = Agent }, "agent-approve", Ct));
        var missingConfirmation = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.ReviewAsync(script.ProjectId, original.Id, target.Id, Approval with { Confirmed = false }, "no-confirm", Ct));
        Assert.Equal("confirmation_required", missingConfirmation.Code);

        foreach (var segment in original.Segments)
            await service.ReviewAsync(script.ProjectId, original.Id, segment.Id, Approval, $"review-{segment.Id:N}", Ct);
        var approved = await service.ReviewAsync(script.ProjectId, original.Id, null, Approval, "approve-original", Ct);
        Assert.Equal(original.Id, approved.EffectiveApprovedRevisionId);

        var regenerate = new EnqueueNarrationRequest(script.Id, profile.Id, original.Id, [target.ParagraphId]);
        var estimate = await service.PreviewJobAsync(script.ProjectId, regenerate, Ct);
        Assert.Equal(3, estimate.EstimatedReusedCount);
        Assert.Equal(1, estimate.EstimatedRenderCount);
        var next = await service.EnqueueAsync(script.ProjectId, regenerate, "regenerate", Ct);
        await store.ProcessAsync(next.Id);
        var state = await store.OpenNarration().GetAsync(script.ProjectId, Ct);
        var latest = Assert.IsType<NarrationRevisionDetail>(state.CurrentRevision);
        Assert.Equal(5, store.Worker.RenderCount);
        Assert.Equal(original.Id, state.ApprovedRevisionId);
        Assert.Null(state.EffectiveApprovedRevisionId);
        Assert.Null(latest.Segments[0].Review);
        Assert.NotEqual(target.AudioSha256, latest.Segments[0].AudioSha256);
        Assert.Equal(target.InputSha256, latest.Segments[0].InputSha256);
        foreach (var (prior, current) in original.Segments.Skip(1).Zip(latest.Segments.Skip(1)))
        {
            Assert.True(current.Reused);
            Assert.Equal(prior.AudioSha256, current.AudioSha256);
            Assert.Equal(prior.Id, current.Review?.InheritedFromSegmentId);
            Assert.Equal("approved", current.Review?.Decision);
        }
        var master = await service.GetAudioAsync(script.ProjectId, original.Id, null, Ct);
        Assert.True(File.Exists(master.Path));
        Assert.Equal(original.AudioSha256, master.Sha256);
        Assert.Equal(latest.Id, state.Jobs.Single(job => job.Id == next.Id).ResultRevisionId);
        Assert.Equal("enqueue_narration", state.Audit.Last().Action);
        Assert.Equal("approved", (await service.GetRevisionAsync(script.ProjectId, original.Id, Ct)).Review?.Decision);
    }

    [Fact]
    public async Task Invalid_output_cancelled_and_stale_jobs_never_publish_partial_audio_or_revision()
    {
        using var store = new Sandbox();
        var script = await store.SeedAsync(approve: false);
        var service = store.OpenNarration();
        var profileInput = new CreateNarrationProfileRequest(script.Id, "kokoro", "am_michael", 1m);
        var scriptGate = await Assert.ThrowsAsync<ProductionRequestException>(() =>
            service.CreateProfileAsync(script.ProjectId, profileInput, "before-approval", Ct));
        Assert.Equal("approved_script_required", scriptGate.Code);
        await store.OpenScripts().ReviewAsync(script.ProjectId, script.Id, new("approved", true), "approve-script", Ct);
        var profile = await service.CreateProfileAsync(script.ProjectId, profileInput, "profile", Ct);
        var input = new EnqueueNarrationRequest(script.Id, profile.Id, null);

        store.Worker.InvalidMaster = true;
        var broken = await service.EnqueueAsync(script.ProjectId, input, "broken", Ct);
        await store.SetStatusAsync(broken.Id, JobStatus.Running);
        await Assert.ThrowsAsync<InvalidDataException>(() => store.OpenNarration().ProcessJobAsync(broken.Id, Ct));
        await store.SetStatusAsync(broken.Id, JobStatus.Failed);
        Assert.Empty((await service.GetAsync(script.ProjectId, Ct)).Revisions);
        Assert.Empty(store.AudioFiles());
        Assert.Empty(store.WorkDirectories());

        store.Worker.InvalidMaster = false;
        using var cancellation = new CancellationTokenSource();
        store.Worker.BeforeAssemble = cancellation.Cancel;
        var cancelled = await service.EnqueueAsync(script.ProjectId, input, "cancelled", Ct);
        await store.SetStatusAsync(cancelled.Id, JobStatus.Running);
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => store.OpenNarration().ProcessJobAsync(cancelled.Id, cancellation.Token));
        await store.SetStatusAsync(cancelled.Id, JobStatus.Cancelled);
        Assert.Empty((await service.GetAsync(script.ProjectId, Ct)).Revisions);
        Assert.Empty(store.AudioFiles());
        Assert.Empty(store.WorkDirectories());

        store.Worker.BeforeAssemble = null;
        var stale = await service.EnqueueAsync(script.ProjectId, input, "stale", Ct);
        await store.OpenScripts().ImportAsync(script.ProjectId, script.Input with
        {
            ExpectedRevisionId = script.Id, Document = script.Input.Document with { Title = "A newer script" },
        }, "new-script", Ct);
        await store.SetStatusAsync(stale.Id, JobStatus.Running);
        var staleGate = await Assert.ThrowsAsync<ProductionRequestException>(() => store.OpenNarration().ProcessJobAsync(stale.Id, Ct));
        Assert.Equal("approved_script_required", staleGate.Code);
        Assert.Empty((await service.GetAsync(script.ProjectId, Ct)).Revisions);
    }

    private sealed record SeededScript(Guid ProjectId, Guid Id, EnglishScriptImport Input);

    private sealed class Sandbox : IDisposable
    {
        private readonly DirectoryInfo root = Directory.CreateTempSubdirectory("clipforge-narration-test-");
        private readonly AppPaths paths;
        private readonly Factory factory;

        public Sandbox()
        {
            paths = new AppPaths(Path.Combine(root.FullName, "data"));
            var connection = new SqliteConnectionStringBuilder
            {
                DataSource = Path.Combine(paths.Root, "database", "clipforge.db"), Pooling = false, ForeignKeys = true,
            };
            factory = new Factory(new DbContextOptionsBuilder<AppDbContext>().UseSqlite(connection.ToString()).Options);
        }

        public FakeWorker Worker { get; } = new();
        public NarrationService OpenNarration() => new(factory, Worker, paths, TimeProvider.System);
        public EnglishScriptService OpenScripts() => new(factory, OpenPlanning(), TimeProvider.System);
        private ProductionProjectService OpenProduction() => new(factory, new ProductionArtifactStore(paths), TimeProvider.System);
        private VideoPlanService OpenPlanning() => new(factory, OpenProduction(), TimeProvider.System);
        public string[] AudioFiles() => ListUnder("audio", Directory.GetFiles);
        public string[] WorkDirectories() => ListUnder("work", Directory.GetDirectories);

        private string[] ListUnder(string child, Func<string, string[]> list)
        {
            var directory = Path.Combine(paths.Root, "production", "narration", child);
            return Directory.Exists(directory) ? list(directory) : [];
        }

        public async Task<SeededScript> SeedAsync(bool approve)
        {
            await using (var db = factory.CreateDbContext())
                await db.Database.MigrateAsync(Ct);
            var production = OpenProduction();
            var project = (await production.CreateAsync(new(new("Narration Test", "en", "Curious viewers", "16:9", 30), null),
                "project", Ct)).Detail;
            await production.ReviewAsync(project.Id, project.CurrentRevisionId, new("approved", true, null, null), "brief", Ct);
            var research = new ResearchDossierService(factory, OpenPlanning(), TimeProvider.System);
            var researchDetail = await research.ImportAsync(project.Id, new(new("clipforge.research-import", 1,
                project.Id, project.CurrentRevisionId, null, new([], [new(Guid.NewGuid(), "An imagined town.", "creative", [])], []))),
                "research", Ct);
            var researchId = researchDetail.CurrentRevisionId!.Value;
            await research.ReviewAsync(project.Id, researchId, new("approved", true), "approve-research", Ct);
            var sections = new[] { "hook", "development", "payoff", "conclusion" }.Select((kind, index) =>
                new EnglishScriptSection(Guid.NewGuid(), kind, kind,
                    [new(Guid.NewGuid(), $"This is ABC section number {index + 1}.", "editorial", [], 100)])).ToArray();
            var input = new EnglishScriptImport("clipforge.script-import", 1, project.Id, project.CurrentRevisionId, researchId,
                null, new("Narration test", "en", sections, [new("ABC", "Ay Bee Cee")]));
            var scripts = OpenScripts();
            var script = await scripts.ImportAsync(project.Id, input, "script", Ct);
            if (approve)
                await scripts.ReviewAsync(project.Id, script.Revision.Id, new("approved", true), "approve-script", Ct);
            return new SeededScript(project.Id, script.Revision.Id, input);
        }

        public async Task ProcessAsync(Guid id)
        {
            await SetStatusAsync(id, JobStatus.Running);
            await OpenNarration().ProcessJobAsync(id, Ct);
            // Repeat before the queue commits its terminal status to model an interrupted response.
            await OpenNarration().ProcessJobAsync(id, Ct);
            await SetStatusAsync(id, JobStatus.Completed);
        }

        public async Task SetStatusAsync(Guid id, string status)
        {
            await using var db = factory.CreateDbContext();
            await db.Jobs.Where(job => job.Id == id).ExecuteUpdateAsync(setters => setters.SetProperty(job => job.Status, status), Ct);
        }

        public void Dispose() => root.Delete(recursive: true);
    }

    private sealed class Factory(DbContextOptions<AppDbContext> options) : IDbContextFactory<AppDbContext>
    {
        public AppDbContext CreateDbContext() => new(options);
    }

    private sealed class FakeWorker : INarrationWorker
    {
        private const int Frames = 240;
        private const int SampleRate = 24000;
        public int RenderCount { get; private set; }
        public List<string> SpokenTexts { get; } = [];
        public bool InvalidMaster { get; set; }
        public Action? BeforeAssemble { get; set; }

        public Task<IReadOnlyList<NarrationModel>> GetCatalogAsync(CancellationToken ct) =>
            Task.FromResult<IReadOnlyList<NarrationModel>>([new("kokoro", "1", "kokoro-onnx", new string('a', 64), new string('b', 64),
                ["am_michael"])]);

        public Task<NarrationAudioMeasurement> RenderAsync(NarrationVoiceProfileDocument profile, string text, string outputPath, CancellationToken ct)
        {
            SpokenTexts.Add(text);
            WriteWav(outputPath, Frames, (short)(++RenderCount));
            return Task.FromResult(new NarrationAudioMeasurement(Frames, SampleRate, null, null));
        }

        public Task<NarrationAudioMeasurement> AssembleAsync(IReadOnlyList<NarrationAssemblyPart> segments, string outputPath, CancellationToken ct)
        {
            BeforeAssemble?.Invoke();
            ct.ThrowIfCancellationRequested();
            var frames = segments.Sum(segment => Frames + segment.PauseAfterMilliseconds * (SampleRate / 1000));
            WriteWav(outputPath, frames, InvalidMaster ? (short)100 : (short)RenderCount);
            return Task.FromResult(new NarrationAudioMeasurement(frames, SampleRate, InvalidMaster ? -3m : -16m, -2m));
        }

        private static void WriteWav(string path, int frames, short sample)
        {
            using var writer = new BinaryWriter(File.Create(path));
            writer.Write("RIFF"u8);
            writer.Write(36 + frames * 2);
            writer.Write("WAVEfmt "u8);
            writer.Write(16);
            writer.Write((ushort)1);
            writer.Write((ushort)1);
            writer.Write(SampleRate);
            writer.Write(SampleRate * 2);
            writer.Write((ushort)2);
            writer.Write((ushort)16);
            writer.Write("data"u8);
            writer.Write(frames * 2);
            for (var i = 0; i < frames; i++)
                writer.Write(sample);
        }
    }
}

using System.Reflection;
using System.Text.RegularExpressions;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>Each module describes its kinds of job, and the queue only follows the description (docs/index.html#fila-tipos).</summary>
public sealed partial class JobDefinitionTests : IClassFixture<AnimationLintQueueTests.Started>
{
    [Fact]
    public void Every_kind_that_somebody_schedules_is_described()
    {
        var described = JobTestSupport.All.Select(job => job.Kind).Order(StringComparer.Ordinal).ToArray();
        var constants = typeof(JobKinds).GetFields(BindingFlags.Public | BindingFlags.Static).ToDictionary(field => "JobKinds." + field.Name, field => (string)field.GetRawConstantValue()!);
        Assert.Equal(constants.Values.Order(StringComparer.Ordinal), described);

        // A row created with a name of its own would stay in the queue forever, with one warning in the log.
        var root = RepositoryRoot.PathOf("backend", "src", "ClipForge.Api");
        var scheduled = Directory.EnumerateFiles(root, "*.cs", SearchOption.AllDirectories)
            .Where(path => !Path.GetRelativePath(root, path).StartsWith("bin") && !Path.GetRelativePath(root, path).StartsWith("obj"))
            .SelectMany(path => Scheduled().Matches(File.ReadAllText(path))).Select(match => match.Groups["kind"].Value.Trim()).ToHashSet();
        Assert.True(scheduled.Count > 10, "o jeito de criar um trabalho mudou: atualize este teste");
        Assert.Empty(scheduled.Where(kind => !constants.TryGetValue(kind, out var name) || !described.Contains(name)));
    }

    // Job.Create(JobKinds.X, …) and new Job { …, Kind = JobKinds.X }. The declaration of Create itself has «string kind».
    [GeneratedRegex(@"\bJob\.Create\((?<kind>[^,)]+)|\bnew Job\s*\{[^}]*\bKind = (?<kind>[^,}]+)")]
    private static partial Regex Scheduled();

    /// <summary>The order of the jobs, what they take of the machine and which ones clean, as on 27/12/2026. A line that changes changes what the user
    /// sees. What is cleaned is in <see cref="JobEndingTests"/>.</summary>
    [Fact]
    public void Each_kind_keeps_its_lane_its_turn_and_its_cleaning()
    {
        var options = JobQueueOptions.From(new ConfigurationBuilder().Build());
        Assert.Equal(
        [
            "analyze: retired, cleans",
            "animation_lint: animation-lints x1, Slot animation-lint, first animation_lint in animation-lints",
            "animation_render: animation-renders x1, Whole animation-render, turn, first animation_lint in animation-lints and comes back",
            "download: downloads x1, cleans, keeps outcome",
            "download_audio: downloads x1, cleans, keeps outcome",
            "download_reference: downloads x1, keeps outcome",
            "motion_render: narrative-renders x1, Slot api-ffmpeg-render/motion",
            "narrate: narrations x1, Speech narration-gpu, turn, follow-ups",
            "narration_test: narrations x1, Speech narration-gpu, turn, follow-ups",
            "narration_test_transcribe: narrations x1, Speech whisper-api, turn",
            "narration_transcribe: narrations x1, Speech whisper-api, turn",
            "narrative_render: narrative-renders x1, Slot api-ffmpeg-render/narrative",
            "render: renders x2, Slot api-ffmpeg-render/clip, cleans",
            "sequence_review: sequence-reviews x1, Slot api-ffmpeg-render/sequence, turn, cleans",
            "source_pieces: renders x2, Slot api-ffmpeg-render/source-pieces",
            "transcribe: transcriptions x1, Speech whisper-api, turn",
            "vertical_ad_music: vertical-ad-music x1, Slot api-ffmpeg-render/ad-music",
        ], JobTestSupport.All.OrderBy(job => job.Kind, StringComparer.Ordinal).Select(job => $"{job.Kind}: " + string.Join(", ", new[]
        {
            job.Retired is null ? null : "retired",
            job.Lane is { } lane ? $"{lane.Name} x{lane.Workers?.Invoke(options) ?? 1}" : null,
            job.Demand is { } demand ? $"{demand.Weight} {demand.MachineRow}{(demand.MemoryLabel is null ? "" : "/" + demand.MemoryLabel)}" : null,
            job.TurnAsync is null ? null : "turn",
            job.FirstStep is { } step ? $"first {step.Kind} in {step.Lane.Name}{(step.WorkFollows ? " and comes back" : "")}" : null,
            job.FollowUpsAsync is null ? null : "follow-ups",
            job.CleanupAsync is null ? null : "cleans",
            job.KeepsOutcome ? "keeps outcome" : null,
        }.OfType<string>())));
        // Who waits for whom is also said to the person by this list (JobWaitReasons), and the downloads are the ones without a demand.
        Assert.All(JobTestSupport.All.Where(job => job.Lane is not null), job => Assert.Equal(JobKinds.IsDownload(job.Kind), job.Demand is null));
        Assert.All(JobTestSupport.All, job => Assert.Equal(job.Lane is null, job.RunAsync is null));
    }

    /// <summary>Who lists the jobs says the project of each. A kind that says nothing would show a job that seems to be of none.</summary>
    [Fact]
    public void Every_kind_says_how_to_find_the_project_of_its_jobs_or_that_it_has_none()
    {
        Assert.Equal([], JobTestSupport.All.Where(job => job.ProjectsAsync is null).Select(job => job.Kind));
        Assert.Equal(["download_audio", "download_reference", "narration_test", "narration_test_transcribe"],
            JobTestSupport.All.Where(job => job.ProjectsAsync == JobProjects.None).Select(job => job.Kind).Order(StringComparer.Ordinal));
    }

    [Fact]
    public void Every_kind_that_runs_has_its_test_of_being_given_up_and_asked_again()
    {
        var proved = typeof(JobDefinitionTests).Assembly.GetTypes().SelectMany(type => type.GetMethods()).SelectMany(test => test.GetCustomAttribute<AsksAgainAttribute>()?.Kinds ?? []);
        // The transcription of a voice test is asked by the test itself when it ends: who wants another asks for the test again.
        Assert.Equal(JobTestSupport.All.Where(job => job.Retired is null).Select(job => job.Kind).Order(StringComparer.Ordinal), proved.Append(JobKinds.NarrationTestTranscribe).Order(StringComparer.Ordinal));
    }

    /// <summary>A kind that the queue never heard of, with everything a description can say; and one that nobody described.</summary>
    [Fact]
    public async Task A_new_kind_only_needs_its_description()
    {
        using var sandbox = new AnimationSandbox();
        var calls = new List<string>();
        void Note(string call) { lock (calls) calls.Add(call); }
        var fails = Job.Create("novo");
        var follow = Job.Create("seguinte");
        var definitions = new JobDefinition[]
        {
            new("novo", new JobLane("novos"), (_, job, _) => { Note("novo"); return job.Id == fails.Id ? throw new InvalidOperationException("não deu") : Task.CompletedTask; })
            {
                CleanupAsync = (_, _, status, error, _) => { Note($"limpa {status}: {error}"); return Task.CompletedTask; },
                FollowUpsAsync = (_, _) => Task.FromResult<IReadOnlyList<Guid>>([follow.Id]),
            },
            new("seguinte", new JobLane("seguintes"), (_, _, _) => { Note("seguinte"); return Task.CompletedTask; }),
        };
        var works = Job.Create("novo");
        works.CreatedAt = fails.CreatedAt.AddSeconds(1);
        var unknown = Job.Create("de outra versão");
        unknown.Status = JobStatus.Running;
        await using var db = sandbox.Factory.CreateDbContext();
        db.AddRange(works, fails, unknown);
        await db.SaveChangesAsync();
        var queue = new JobQueue(sandbox.Factory, definitions, sandbox.Progress, new ConfigurationBuilder().Build(), NullLogger<JobQueue>.Instance);
        queue.StageHook = async (stage, id) =>
        {
            if (stage != JobQueueStage.BeforeClaim || id != works.Id) return;
            // Saved before it is dispatched, by the work of the job.
            await using var later = sandbox.Factory.CreateDbContext();
            later.Add(follow);
            await later.SaveChangesAsync();
        };
        await queue.StartAsync(default);
        try
        {
            Assert.Equal(JobStatus.Completed, await AnimationRenderingTests.WaitForStatusAsync(sandbox, works.Id));
            Assert.Equal(JobStatus.Completed, await AnimationRenderingTests.WaitForStatusAsync(sandbox, follow.Id));
        }
        finally { await queue.StopAsync(default); }
        Assert.Equal(["novo", "limpa failed: não deu", "novo", "seguinte"], calls);
        var kept = await db.Jobs.AsNoTracking().SingleAsync(job => job.Id == unknown.Id);
        Assert.Equal((JobStatus.Queued, "Recuperado após interrupção da aplicação."), (kept.Status, kept.ErrorMessage));
    }
}

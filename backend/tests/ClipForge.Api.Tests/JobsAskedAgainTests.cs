using ClipForge.Api.Models;
using ClipForge.Api.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;

namespace ClipForge.Api.Tests;

/// <summary>Giving up and asking again, for the kinds whose area has no folder of its own in the tests (<see cref="JobTestSupport.AskAgainAsync"/>).</summary>
public sealed class JobsAskedAgainTests : IClassFixture<AnimationLintQueueTests.Started>, IDisposable
{
    private readonly AnimationSandbox sandbox = new();

    public void Dispose() => sandbox.Dispose();

    [Theory, AsksAgain(JobKinds.AnimationRender, JobKinds.AnimationLint)]
    public async Task An_animation_that_was_given_up_can_be_asked_again(string kind)
    {
        var (project, revision) = await sandbox.SavedAsync(30);
        await JobTestSupport.AskAgainAsync(kind, sandbox.Factory, async () => kind == JobKinds.AnimationLint
            ? (await sandbox.Renderer.RequestLintAsync(project.Id, revision.Id, default)).Job!.Id
            : (await sandbox.Renderer.CreateAsync(project.Id, revision.Id, "draft", default)).Id);
    }

    [Theory, AsksAgain(JobKinds.Transcribe)]
    public async Task A_transcription_that_was_given_up_can_be_asked_again(string kind)
    {
        var project = new Project { Id = Guid.NewGuid(), Name = "Aula", HasAudio = true, DurationSeconds = 60 };
        await SaveAsync(project);
        var requests = new TranscriptionRequests(sandbox.Factory);
        await JobTestSupport.AskAgainAsync(kind, sandbox.Factory, async () => (await requests.RequestAsync(project.Id, null, default)).Job.Id);
    }

    /// <summary>The cut says what the render that waits says, and not what the one that stopped would.</summary>
    [Theory, AsksAgain(JobKinds.Render)]
    public async Task The_video_of_a_cut_that_was_given_up_can_be_asked_again(string kind)
    {
        var clip = new Clip { Id = Guid.NewGuid(), ProjectId = Guid.NewGuid(), Title = "Corte", Status = "draft" };
        await SaveAsync(clip);
        var cuts = new ClipProductionService(sandbox.Factory, new(sandbox.Factory, [], sandbox.Progress, new ConfigurationBuilder().Build(), NullLogger<JobQueue>.Instance));
        await JobTestSupport.AskAgainAsync(kind, sandbox.Factory, async () => (await cuts.ScheduleRenderAsync(clip.Id, default)).Id, waiting: async () =>
        {
            await using var db = sandbox.Factory.CreateDbContext();
            Assert.Equal("queued", (await db.Clips.AsNoTracking().SingleAsync()).Status);
        });
    }

    private async Task SaveAsync(object row)
    {
        await using var db = sandbox.Factory.CreateDbContext();
        db.Add(row);
        await db.SaveChangesAsync();
    }
}

using ClipForge.Api.Models;
using ClipForge.Api.Services;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

public sealed class TranscriptionRequestTests
{
    [Fact]
    public async Task The_names_stay_with_the_project_and_another_request_is_not_taken_for_the_one_that_runs()
    {
        using var sandbox = new AnimationSandbox();
        var requests = new TranscriptionRequests(sandbox.Factory);
        var runner = JobTestSupport.Service<TranscriptionJobRunner>();
        var project = new Project { Id = Guid.NewGuid(), Name = "Nomes", HasAudio = true, DurationSeconds = 60 };
        await using (var db = sandbox.Factory.CreateDbContext()) { db.Add(project); await db.SaveChangesAsync(); }

        var plain = await AskAsync(null);
        Assert.Null(plain.RequestJson);
        // Without names the worker is asked what it always was, plus what a recording needs.
        Assert.Equal((null, true), await HeardAsync(plain));

        var named = await AskAsync(new(Names: [" Zorba ", "zorba", "Beco Azul"]), finishFirst: true);
        Assert.Equal(("Zorba, Beco Azul", true), await HeardAsync(named));
        Assert.Equal(named.Id, (await AskAsync(new(Names: ["Zorba", "Beco Azul"]))).Id);
        Assert.Equal(named.Id, (await AskAsync(null)).Id);
        await Assert.ThrowsAsync<TranscriptionBusyException>(() => AskAsync(new(Names: ["Outro"])));
        Assert.Equal(named.RequestJson, (await AskAsync(null, finishFirst: true)).RequestJson);      // a new transcription uses them again

        foreach (var refused in new TranscribeRequest[]
        {
            new(Names: ["um, dois"]), new(Names: [" "]), new(Names: [new('a', 41)]), new(Names: [.. Enumerable.Range(0, 21).Select(at => $"n{at}")]),
            new(Names: [.. Enumerable.Range(0, 6).Select(at => at + new string('a', 38))]), new(Model: "medium"),
            new(Pieces: [new(0, 5)]),                                                                       // no transcript to put the piece in
            new(Pieces: [new(0, 5), new(4, 9)]), new(Pieces: [new(50, 61)]), new(Pieces: [new(0, 5)], Model: "../pasta"),
        })
            await Assert.ThrowsAsync<ArgumentException>(() => AskAsync(refused, finishFirst: true));
        Assert.Null((await AskAsync(new(Names: []), finishFirst: true)).RequestJson);

        // Asked at the same moment, only one is taken: two would start from the same transcript, and the last to finish would undo the other.
        await AskAsync(null, finishFirst: true);
        await using (var db = sandbox.Factory.CreateDbContext()) await db.Jobs.ExecuteUpdateAsync(set => set.SetProperty(job => job.Status, JobStatus.Completed));
        var together = Enumerable.Range(0, 4).Select(at => Task.Run(() => AskAsync(new(Names: [$"n{at}"])))).ToArray();
        await Assert.ThrowsAsync<TranscriptionBusyException>(() => Task.WhenAll(together));
        Assert.Single(together, task => task.IsCompletedSuccessfully);
        var old = new TranscriptRevision { Id = Guid.NewGuid(), ProjectId = project.Id };
        await using (var db = sandbox.Factory.CreateDbContext())
        {
            db.Add(old);
            await db.SaveChangesAsync();
            Assert.Contains("mudou depois deste pedido", (await Assert.ThrowsAsync<InvalidOperationException>(() =>
                runner.SelectionAsync(db, project, new(Retake: new(old.Id, "medium", [new(0, 5)])), default))).Message);
        }

        async Task<Job> AskAsync(TranscribeRequest? request, bool finishFirst = false)
        {
            await using var db = sandbox.Factory.CreateDbContext();
            if (finishFirst) await db.Jobs.ExecuteUpdateAsync(set => set.SetProperty(job => job.Status, JobStatus.Completed));
            return (await requests.RequestAsync(project.Id, request, default)).Job;
        }

        async Task<(string?, bool)> HeardAsync(Job job)
        {
            await using var db = sandbox.Factory.CreateDbContext();
            var whisper = await runner.SelectionAsync(db, project, TranscriptionOrder.Of(job), default);
            return (whisper.Names is { Count: > 0 } names ? string.Join(", ", names) : whisper.Hint, whisper.Recording);
        }
    }
}

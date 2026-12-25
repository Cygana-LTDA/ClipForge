using System.Text.Json;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Core.Editing;
using Microsoft.EntityFrameworkCore;

namespace ClipForge.Api.Tests;

/// <summary>What a sequence review declares to the machine queue (docs/index.html#agendador-regras).</summary>
public sealed class SequenceReviewMemoryTests
{
    private static readonly TimeSpan Wait = TimeSpan.FromSeconds(20);

    // The peak of FFmpeg with the arguments of this code, 25/12/2026 (scheduler/job-resources.json).
    [Theory]
    [InlineData(1920, 1080, 4, false, 509)]
    [InlineData(1920, 1080, 12, false, 1056)]
    [InlineData(1920, 1080, 50, false, 3554)]
    [InlineData(1920, 1080, 12, true, 1656)]
    [InlineData(3840, 2160, 4, false, 798)]
    [InlineData(3840, 2160, 24, false, 3717)]
    [InlineData(3840, 2160, 12, true, 3218)]
    [InlineData(3840, 2160, 12, false, 3172, "hevc")]      // 10 bits
    public void The_declaration_covers_what_was_measured_without_asking_for_much_more(int width, int height, int cuts, bool moving, double measured,
        string codec = "h264") =>
        Assert.InRange(SequenceReviewMemory.MiB(Sequence(cuts, moving), Asked("export", cuts * 20), width, height, codec)!.Value, measured * 1.05, measured * 1.35);

    [Fact]
    public void Only_what_the_window_shows_counts_and_an_image_of_a_long_sequence_is_light()
    {
        var document = Sequence(50, false);
        double Of(string mode, long end, params long[] frames) => SequenceReviewMemory.MiB(document, Asked(mode, end, frames), 1920, 1080, "h264")!.Value;
        Assert.InRange(Of("frame", 1, 510), 300, 450);
        Assert.Equal(Of("frame", 1, 510), Of("board", 1000, 510, 710, 910));        // one image at a time
        Assert.InRange(Of("segment", 90), 500, 900);
        var covered = document with { Broll = new(1, [new(Guid.NewGuid(), 0, 1000, new("filme", new(new string('e', 64), "mp4", 10, 3840, 2160, 40), null!))]) };
        Assert.True(SequenceReviewMemory.MiB(covered, Asked("frame", 1, 510), 1920, 1080, "h264") > Of("frame", 1, 510) + 140);
    }

    [Theory]
    [InlineData("audio", 1920)]
    [InlineData("perception", 1920)]
    [InlineData("export", 0)]
    public void What_was_not_measured_keeps_the_row_of_the_kind(string mode, int width) =>
        Assert.Null(SequenceReviewMemory.MiB(Sequence(4, false), Asked(mode, 80), width, 1080, "h264"));

    [Fact]
    public async Task The_queue_reads_the_sequence_and_the_size_of_the_original()
    {
        using var animation = new AnimationSandbox();
        await using var db = animation.Factory.CreateDbContext();
        await db.Database.OpenConnectionAsync();
        await db.Database.ExecuteSqlRawAsync("PRAGMA foreign_keys = OFF");          // the sequence itself does not matter here
        var document = Sequence(12, false);
        var project = new Project { Id = Guid.NewGuid(), Width = 3840, Height = 2160, VideoCodec = "hevc" };
        var job = Job.Create(JobKinds.SequenceReview, project.Id);
        var row = new EditingSequenceRevision { Id = Guid.NewGuid(), SequenceId = document.SequenceId, RequestId = Guid.NewGuid(), Number = 1,
            DocumentJson = JsonSerializer.Serialize(document, new JsonSerializerOptions(JsonSerializerDefaults.Web)) };
        db.AddRange(project, row, new SequenceReviewWork { Job = job, JobId = job.Id, RevisionId = row.Id, RequestId = Guid.NewGuid(),
            SpecJson = SequenceReviewJson.Write(Asked("export", 240)) });
        await db.SaveChangesAsync();

        Assert.Equal(SequenceReviewMemory.MiB(document, Asked("export", 240), 3840, 2160, "hevc"), (await JobTurn.ReadAsync(db, job, null, default)).RamMiB);
        row.DocumentJson = "{";
        await db.SaveChangesAsync();
        var unread = await JobTurn.ReadAsync(db, job, null, default);
        Assert.Null(unread.RamMiB);
        Assert.NotNull(unread.EstimateS);               // the time does not depend on the sequence
    }

    [Theory]
    [InlineData(7480d, 7480)]
    [InlineData(null, 1830)]
    public async Task The_ticket_carries_the_memory_of_the_job_and_the_rest_of_the_row(double? asked, double declared)
    {
        using var sandbox = new SchedulerSandbox();
        var gate = new HeavyWorkGate(1, sandbox.Create(table: SchedulerSandbox.RealTable()));
        using var lease = await gate.AcquireAsync(JobKinds.SequenceReview, default, "revisão", new JobTurn(RamMiB: asked)).WaitAsync(Wait);
        var need = Assert.Single(sandbox.ReadSidecars()).GetProperty("need");
        Assert.Equal((declared, 32, 1), (need.GetProperty("ramMiB").GetDouble(), need.GetProperty("cpuPercent").GetDouble(), need.GetProperty("cpuSlots").GetInt32()));
    }

    private static SequenceReviewSpec Asked(string mode, long end, params long[] frames) => new(mode, 0, end, frames, null, null, null);

    /// <summary>Cuts of twenty frames, one after the other.</summary>
    private static SequenceDocument Sequence(int cuts, bool moving)
    {
        var source = new SequenceSource(Guid.NewGuid(), "fonte.mp4", new string('a', 64), 0, 60_000_000, [new(0, "video", new(1, 15_360), 0, 921_600, null)]);
        var inputs = Enumerable.Range(0, cuts).Select(index =>
            new SequenceSegmentInput(Guid.NewGuid(), null, null, "Corte", index, index + 2 / 3m, null, [])).ToArray();
        var document = SequenceProjection.Build(Guid.NewGuid(), "Teste", source, inputs);
        if (!moving) return document;
        var finish = new TimedFinish<VideoFinish>(new(Blur: 4, Framing: new([new(0, .5, .5)])));
        return document with { Assembly = new(document.DurationFrames, SequenceAssembler.DefaultTracks,
            document.Segments.Select((segment, index) => new AssemblySegment(inputs[index], segment.StartFrame, null, null, false, VideoFinish: finish)).ToArray()) };
    }
}

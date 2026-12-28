using System.Text.Json;
using ClipForge.Api.Models;
using ClipForge.Api.Services;
using ClipForge.Api.Services.Editing;
using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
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
        Assert.InRange(InOneRun(Sequence(cuts, moving), cuts * 20, width, height, codec), measured * 1.05, measured * 1.35);

    /// <summary>The same cuts with a grade that stands still or moves, 26/12/2026.</summary>
    [Theory]
    [InlineData(1920, 1080, 4, false, 564)]
    [InlineData(1920, 1080, 12, false, 1174)]
    [InlineData(3840, 2160, 12, false, 2827)]
    [InlineData(3840, 2160, 12, false, 3948, "hevc")]
    [InlineData(1920, 1080, 12, true, 2213)]
    [InlineData(3840, 2160, 4, true, 2216)]
    [InlineData(3840, 2160, 12, true, 6233)]
    [InlineData(3840, 2160, 12, true, 7038, "hevc")]
    public void The_colour_of_a_segment_is_covered_too(int width, int height, int cuts, bool animated, double measured, string codec = "h264")
    {
        var graded = Sequence(cuts, false, grade: Grade(animated));
        Assert.InRange(InOneRun(graded, cuts * 20, width, height, codec), measured * 1.05, measured * 1.35);
        // An image draws one frame, which waits for no other.
        Assert.Equal(SequenceReviewMemory.MiB(Sequence(cuts, false, grade: Grade(false)), Asked("frame", 1, 0), width, height, codec), SequenceReviewMemory.MiB(graded, Asked("frame", 1, 0), width, height, codec));
    }

    /// <summary>The same cuts as they are drawn since 28/12/2026, a few at a time: the peak of the two programs that draw and of the one that encodes.</summary>
    [Theory]
    [InlineData(1920, 1080, 50, false, 1186)]
    [InlineData(1920, 1080, 200, false, 1207)]
    [InlineData(3840, 2160, 12, false, 955)]
    [InlineData(3840, 2160, 12, true, 1677)]
    public void A_movie_in_stretches_asks_for_the_two_that_are_open(int width, int height, int cuts, bool animated, double measured)
    {
        var document = animated ? Sequence(cuts, false, grade: Grade(true)) : Sequence(cuts, false);
        foreach (var mode in new[] { "export", "qc" })
            Assert.InRange(SequenceReviewMemory.MiB(document, Asked(mode, cuts * 20), width, height, "h264")!.Value, measured * 1.05, measured * 1.4);
    }

    /// <summary>The same with a mask of each kind, 26/12/2026: one cut and six in 1080p, and one in 4K.</summary>
    [Theory]
    [InlineData("window", 455, 1428, 866)]
    [InlineData("moving", 575, 2084, 1344)]
    [InlineData("range", 755, 3253, 1264)]
    [InlineData("person", 582, 2039, 1352)]
    [InlineData("skin", 918, 4079, 1868)]
    public void The_mask_of_a_layer_is_covered_too(string mask, double one, double six, double large)
    {
        foreach (var (cuts, height, measured) in new[] { (1, 1080, one), (6, 1080, six), (1, 2160, large) })
        {
            var document = Sequence(cuts, false, grade: Masked(mask));
            Assert.InRange(InOneRun(document, cuts * 20, height * 16 / 9, height), measured * 1.02, measured * 1.35);
            // Drawn in stretches it is never less than what the cuts of two neighbours took: the first one, and what each of the other five added to it.
            var stretches = SequenceReviewRenderer.Stretches(document, 0, cuts * 20, (height * 16 / 9, height, "h264"));
            var open = stretches.Count == 1 ? cuts : stretches.Zip(stretches.Skip(1)).Max(pair => pair.Second.To - pair.First.From) / 20;
            var least = (stretches.Count == 1 ? measured : one + (open - 1) * (six - one) / 5) * 1.02;
            // The network that cuts the person out takes its own memory first.
            if (mask is "person" or "skin") least = Math.Max(least, 2714);
            Assert.InRange(SequenceReviewMemory.MiB(document, Asked("export", cuts * 20), height * 16 / 9, height, "h264")!.Value, least, Math.Max(measured * 1.35, least));
        }
        double Seconds(GradeDocument grade) => SequenceReviewEstimate.Seconds(Asked("export", 80), Sequence(4, false, grade: grade));
        Assert.True(Seconds(Masked(mask)) > Seconds(Grade(false)));
        // A range with nothing to clean is in the table of the layer.
        Assert.Equal(Seconds(Grade(false)), Seconds(Grade(false) is var plain ? plain with { Layers = [plain.Layers[0] with { Mask = new([new("faixa", "range")]) }] } : plain));
        Assert.Equal(2714, SequenceReviewMemory.MiB(Sequence(1, false), Asked(SequenceMaskReview.PersonMode, 20), 1920, 1080, "h264"));
    }

    /// <summary>The render reads a silent Log recording in BT.709 because of a technical table that comes after the masked layer, and the picture of the mask reads the same.</summary>
    [Fact]
    public void The_mask_of_a_layer_before_a_technical_table_reads_the_recording_as_the_render_does()
    {
        var mask = new GradeMask([new("faixa", "range", Values: new Dictionary<string, double> { ["hueStart"] = 20, ["hueEnd"] = 80, ["blur"] = .002 })]);
        var grade = new GradeDocument(1, 1, [Grade(false).Layers[0] with { Mask = mask }, new("camera", "lut", Options: new Dictionary<string, string> { ["role"] = "technical", ["expects"] = "v-log" })]);
        var graph = new List<string>();
        new SequenceRenderPlan(Sequence(1, false), new Dictionary<Guid, EditDocument>()) { Recording = (1920, 1080), Color = new(null, null) { Silent = true } }
            .Grades.MaskOnly(graph, "in", grade, GradeSteps.Before(grade, grade.Layers[0].Id), mask, 0, [], _ => 1, null);
        Assert.Contains(graph, line => line.Contains("scale=flags=bicubic:in_color_matrix=bt709"));
    }

    /// <summary>The sequence counts 30 frames a second, and the network looks at every one the recording has.</summary>
    [Fact]
    public void The_cut_out_of_a_faster_recording_takes_longer()
    {
        double Extra(string mode, SequenceDocument? document, double fps) => SequenceReviewEstimate.Seconds(Asked(mode, 80), document, fps: fps) - SequenceReviewEstimate.Seconds(Asked(mode, 80), document);
        Assert.Equal(8, Extra(SequenceMaskReview.PersonMode, null, 60), 6);
        Assert.Equal(8, Extra("export", Sequence(4, false, grade: Masked("person")), 60), 6);
        Assert.Equal(0, Extra("export", Sequence(4, false, grade: Masked("window")), 60));
        Assert.Equal(0, Extra(SequenceMaskReview.PersonMode, null, 0));
    }

    private static GradeDocument Masked(string mask)
    {
        var moving = new GradeMaskPart("janela", "ellipse", Keys: new Dictionary<string, FinishKey[]> { ["x"] = [new(0, .3), new(19, .7)] });
        var range = new GradeMaskPart("faixa", "range", Values: new Dictionary<string, double> { ["hueStart"] = 20, ["hueEnd"] = 80, ["clean"] = 30, ["blur"] = .002 });
        var person = new GradeMaskPart("pessoa", "person");
        GradeMaskPart[] parts = mask switch
        {
            "window" => [moving with { Keys = null }], "moving" => [moving], "range" => [range], "person" => [person],
            _ => [range, person with { Combine = "intersect" }, moving with { Combine = "intersect" }]
        };
        return Grade(false) is var grade ? grade with { Layers = [grade.Layers[0] with { Mask = new(parts) }] } : grade;
    }

    [Fact]
    public void A_grade_takes_longer_and_the_light_video_of_the_preview_does_not_have_it()
    {
        double Of(SequenceDocument? document, string mode) => SequenceReviewEstimate.Seconds(Asked(mode, 80), document);
        var (still, moving) = (Sequence(4, false, grade: Grade(false)), Sequence(4, false, grade: Grade(true)));
        Assert.Equal(Of(null, "export"), Of(Sequence(4, false), "export"));
        Assert.True(Of(moving, "export") > Of(still, "export") && Of(still, "export") > Of(null, "export"));
        Assert.Equal(Of(null, "color-source"), Of(moving, "color-source"));
        Assert.Equal(Of(null, "audio"), Of(moving, "audio"));
        foreach (var (width, height, codec, measured) in new[] { (1920, 1080, "h264", 167), (3840, 2160, "h264", 248), (3840, 2160, "hevc", 352) })
            Assert.InRange(SequenceReviewMemory.MiB(moving, Asked("color-source", 80), width, height, codec)!.Value, measured * 1.05, measured * 1.35);
    }

    /// <summary>Cuts of twenty frames with the halation, and with the grain too, 26/12/2026.</summary>
    [Theory]
    [InlineData(1920, 1080, 4, 968)]
    [InlineData(1920, 1080, 12, 2149)]
    [InlineData(3840, 2160, 4, 2332)]
    [InlineData(3840, 2160, 12, 5754)]
    public void The_halation_and_the_grain_are_covered_too(int width, int height, int cuts, double measured)
    {
        var film = Sequence(cuts, false, grade: new(1, 1, [], new(), new()));
        Assert.InRange(InOneRun(film, cuts * 20, width, height), measured * 1.05, measured * 1.35);
        double Seconds(GradeDocument? grade, double megapixels) => SequenceReviewEstimate.Seconds(Asked("export", cuts * 20), Sequence(cuts, false, grade: grade), megapixels);
        var colours = Grade(false);
        Assert.True(Seconds(null, 2) < Seconds(new(1, 1, [], Grain: new()), 2) && Seconds(colours, 2) < Seconds(colours with { Halation = new() }, 2));
        Assert.True(Seconds(colours with { Halation = new() }, 2) < Seconds(colours with { Halation = new() }, 8));
        Assert.Equal(Seconds(colours, 2), Seconds(colours, 8));
    }

    private static GradeDocument Grade(bool animated) => new(1, 1, [animated
        ? new("base", "adjust", Keys: new Dictionary<string, FinishKey[]> { ["exposure"] = [new(0, 0), new(19, .5)] })
        : new("base", "adjust", Values: new Dictionary<string, double> { ["exposure"] = .5 })]);

    /// <summary>Twelve cuts of twenty frames, eleven of them with a transition of four that holds a frame of the one before.</summary>
    [Theory]
    [InlineData(false, 5077)]
    [InlineData(true, 6473)]
    public void The_frames_that_transitions_hold_are_covered_too(bool moving, double measured) =>
        Assert.InRange(InOneRun(Sequence(12, moving, new("slide-left", 4)), 240, 3840, 2160, "hevc"), measured * 1.05, measured * 1.45);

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

    /// <summary>A long horizontal export draws 900 frames at a time, and its QC the whole movie, a few cuts at a time.</summary>
    [Fact]
    public void An_export_in_pieces_asks_for_its_heaviest_piece_and_the_check_for_its_heaviest_stretches()
    {
        var lying = Lying();
        double Of(SequenceDocument document, string mode, long end) => SequenceReviewMemory.MiB(document, Asked(mode, end), 1920, 1080, "h264")!.Value;
        Assert.Equal(Of(lying, "export", 900), Of(lying, "export", 2000));
        Assert.Equal(Of(lying with { Format = null }, "export", 2000), Of(lying, "qc", 2000));
        // In one run the whole would weigh twice a piece. Divided, it asks for what a piece asks, or less.
        Assert.True(InOneRun(lying, 2000, 1920, 1080) > InOneRun(lying, 900, 1920, 1080) * 1.9);
        Assert.InRange(Of(lying, "qc", 2000), 1000, Of(lying, "export", 2000));
        // The first piece has 45 cuts, and the last ones are what weighs here.
        var broll = Enumerable.Range(0, 10).Select(index => new SequenceBrollPlacement(Guid.NewGuid(), 1000 + index, 1100, new("filme", new(new string('e', 64), "mp4", 10, 1920, 1080, 40), null!)));
        var covered = lying with { Broll = new(1, [.. broll]) };
        Assert.True(SequenceReviewMemory.InOneRun(covered, 900, 1800, 1920, 1080, "h264") > SequenceReviewMemory.InOneRun(lying, 900, 1800, 1920, 1080, "h264") + 600);
        Assert.True(Of(covered, "export", 2000) > Of(lying, "export", 2000) + 300);
    }

    [Fact]
    public void A_transition_across_the_joint_counts_the_cut_it_holds()
    {
        // The second cut starts at 890 and is still coming in where the second piece starts, at 900.
        double Of(int transition)
        {
            var document = Lying();
            var finish = new TimedFinish<VideoFinish>(new(Transition: new("dissolve", transition)));
            document = document with { Segments = [.. document.Segments.Where(segment => segment.StartFrame >= 880).Select((segment, index) => index == 0
                ? segment with { StartFrame = 0, EndFrame = 890 } : segment with { StartFrame = segment.StartFrame - 10, EndFrame = segment.EndFrame - 10 })] };
            return SequenceReviewMemory.Declared(SequenceReviewMemory.InOneRun(document with { Assembly = new(document.DurationFrames, SequenceAssembler.DefaultTracks,
                document.Segments.Select(segment => new AssemblySegment(new(segment.Id, null, null, "Corte", 0, 1, null, []), segment.StartFrame, null, null, false,
                    VideoFinish: segment.StartFrame == 890 ? finish : null)).ToArray()) }, 900, 1800, 1920, 1080, "h264"));
        }
        Assert.InRange(Of(20) - Of(10), 70, 90);
    }

    /// <summary>With one input for both, FFmpeg kept every frame of the segment until it was drawn: 300 frames of 4K in 10 bits took gigabytes.</summary>
    [Fact]
    public void The_frame_a_transition_holds_is_read_apart_from_the_segment_it_belongs_to()
    {
        SequenceDocument Document(FinishTransition? transition)
        {
            var source = Sequence(1, false).Source;
            AssemblySegment Cut(int id, decimal from, decimal to, long at) => SequenceAssembler.FromCut(new(new Guid(id, 0, 0, new byte[8]), null, null, $"T{id}", from, to, null, []), at, false, false);
            var assembly = new SequenceAssembly(330, SequenceAssembler.DefaultTracks, [Cut(1, 10, 20, 0), Cut(2, 40, 41, 300) with { VideoFinish = new(new(Transition: transition)) }]);
            return SequenceAssembler.Project(SequenceProjection.Build(Guid.NewGuid(), "Teste", source, []), "Teste", assembly);
        }
        string[] Opened(FinishTransition? transition, long from, bool nearWindow)
        {
            var (arguments, graph) = new SequenceRenderPlan(Document(transition), new Dictionary<Guid, EditDocument>()).Compile("fonte.mp4", Asked("segment", 330) with { StartFrame = from },
                "", video: true, audio: false, measure: false, image: false, wave: false, nearWindow: nearWindow);
            var places = arguments.Zip(arguments.Skip(1)).Where(pair => pair.First == "-ss").Select(pair => pair.Second).ToArray();
            Assert.All(places.Index(), input => Assert.Equal(2, graph.Split($"[{input.Index}:0]").Length));      // each input is read once
            return places;
        }
        var dissolve = new FinishTransition("dissolve", 15);
        Assert.Equal(["8", "38"], Opened(null, 0, false));
        Assert.Equal(["8", "17.966667", "38"], Opened(dissolve, 0, false));
        Assert.Equal(["13", "17.966667", "38"], Opened(dissolve, 150, true));
        Assert.Equal(["17.966667", "38.166667"], Opened(dissolve, 305, true));
        double Of(FinishTransition? transition, long from) => SequenceReviewMemory.MiB(Document(transition), Asked("segment", 330) with { StartFrame = from }, 1920, 1080, "h264")!.Value;
        Assert.InRange(Of(dissolve, 0) - Of(null, 0), 70, 90);
        Assert.InRange(Of(dissolve, 305) - Of(null, 305), 70, 90);
        Assert.Equal(Of(null, 315), Of(dissolve, 315));
    }

    /// <summary>Each cut opens the original by itself and reads its whole index, even only for the sound: 60 cuts of one of 20 minutes took 397 MiB.</summary>
    [Theory]
    [InlineData(120, 120)]
    [InlineData(1200, 397)]
    public void The_sound_of_a_long_export_is_counted_when_it_weighs_more_than_the_picture(int seconds, double measured)
    {
        var document = Lying();
        document = document with { Source = document.Source with { DurationMicroseconds = seconds * 1_000_000L }, Segments = [.. document.Segments.Take(60)
            .Select((segment, index) => segment with { StartFrame = index * 600, EndFrame = (index + 1) * 600 })] };
        var declared = SequenceReviewMemory.MiB(document, Asked("export", 36_000), 1920, 1080, "h264")!.Value;
        var small = SequenceReviewMemory.MiB(document, Asked("export", 900), 1920, 1080, "h264")!.Value;
        Assert.True(declared >= measured * 1.05);
        Assert.Equal(seconds == 1200, declared > small);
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

        var read = await JobTestSupport.TurnAsync(db, job);
        Assert.Equal((SequenceReviewMemory.MiB(document, Asked("export", 240), 3840, 2160, "hevc"), "sequence-export"), (read.RamMiB, read.MemoryLabel));
        row.DocumentJson = "{";
        await db.SaveChangesAsync();
        var unread = await JobTestSupport.TurnAsync(db, job);
        Assert.Null(unread.RamMiB);
        Assert.NotNull(unread.EstimateS);               // a time is still given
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

    /// <summary>What is declared for the whole drawn by one FFmpeg, as the peaks of 25 and 26/12/2026 were measured. A heavy one is divided today.</summary>
    private static double InOneRun(SequenceDocument document, long end, int width, int height, string codec = "h264") =>
        SequenceReviewMemory.Declared(SequenceReviewMemory.InOneRun(document, 0, end, width, height, codec));

    private static SequenceReviewSpec Asked(string mode, long end, params long[] frames) => new(mode, 0, end, frames, null, null, null);

    /// <summary>One hundred cuts of exactly twenty frames in the horizontal, so 45 of them fill a piece.</summary>
    private static SequenceDocument Lying()
    {
        var document = Sequence(100, false);
        return document with { Format = "horizontal", Segments = [.. document.Segments.Select((segment, index) => segment with { StartFrame = index * 20, EndFrame = (index + 1) * 20 })] };
    }

    /// <summary>Cuts of twenty frames, one after the other.</summary>
    private static SequenceDocument Sequence(int cuts, bool moving, FinishTransition? transition = null, GradeDocument? grade = null)
    {
        var source = new SequenceSource(Guid.NewGuid(), "fonte.mp4", new string('a', 64), 0, 60_000_000, [new(0, "video", new(1, 15_360), 0, 921_600, null)]);
        var inputs = Enumerable.Range(0, cuts).Select(index =>
            new SequenceSegmentInput(Guid.NewGuid(), null, null, "Corte", index, index + 2 / 3m, null, [])).ToArray();
        var document = SequenceProjection.Build(Guid.NewGuid(), "Teste", source, inputs);
        if (!moving && transition is null && grade is null) return document;
        var finish = new TimedFinish<VideoFinish>(new(Blur: moving ? 4 : 0, Framing: moving ? new([new(0, .5, .5)]) : null, Transition: transition, Grade: grade));
        return document with { Assembly = new(document.DurationFrames, SequenceAssembler.DefaultTracks,
            document.Segments.Select((segment, index) => new AssemblySegment(inputs[index], segment.StartFrame, null, null, false, VideoFinish: finish)).ToArray()) };
    }
}

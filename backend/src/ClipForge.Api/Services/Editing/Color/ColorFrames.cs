using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing.Color;

/// <summary>What is read from a recording by FFmpeg and ffprobe for its colour: the marks of the file, a frame of a segment with or without a grade, its light video and the frames of
/// a measure (docs/index.html#cor-previa). The render of the sequence does not pass by here.</summary>
internal sealed class ColorFrames(SequenceReviewRenderer renderer)
{
    /// <summary>The marks of the original, of its first frame and of the camera, by ffprobe.</summary>
    internal async Task<GradeSource> ReadColorAsync(string source, CancellationToken ct)
    {
        // HEVC may bring the light levels only with the frames, so the first one is read too.
        var probe = await renderer.Runner.RunAsync("ffprobe", ["-v", "error", "-protocol_whitelist", "file", "-select_streams", "V:0",
            "-read_intervals", "%+#1", "-show_entries", "stream=color_transfer,color_primaries,color_space,color_range,pix_fmt,bits_per_raw_sample:stream_tags:stream_side_data:format_tags:frame=pict_type:frame_side_data",
            "-of", "json", source], ct, timeout: TimeSpan.FromSeconds(30));
        return ReadColor(probe.StandardOutput);
    }

    /// <summary>True when the file has no matrix to say.</summary>
    internal async Task<bool> IsSilentAsync(string source, CancellationToken ct) => SourceColor.Read((await renderer.Runner.RunAsync("ffprobe", ["-v", "error", "-protocol_whitelist", "file",
        "-select_streams", "V:0", "-show_entries", "stream=color_range,color_space,pix_fmt", "-of", "json", source], ct, timeout: TimeSpan.FromSeconds(30))).StandardOutput).Silent;

    /// <summary>The Core reads the text; only the range that the render uses is known here.</summary>
    internal static GradeSource ReadColor(string json) => GradeSourceReader.Read(json, SequenceReviewRenderer.IsFullRange(json));

    /// <summary>One frame of the original as a segment shows it, before the crop and the fit, with a grade or without any.</summary>
    /// <param name="looks">Drawn one over the other: the one of the segment and the one of the sequence. With nothing in them, the colours of the original stay.</param>
    internal async Task<byte[]> ColorFrameAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, IReadOnlyList<SequenceColorLook> looks, string source, string work, CancellationToken ct)
    {
        const string output = "cor.png";
        List<GradeFile> tables = [.. looks.SelectMany(look => look.Tables.Concat(look.After))];
        var log = tables.Any(table => SequenceGrades.FromLog(table.Grade)) && await IsSilentAsync(source, ct);
        // Sixteen bits until the end: a conversion stretches the ten of the recording, and through eight the steps would show in a sky. The picture without
        // the grade goes the same way, so that it and its table give the one with the grade.
        var (arguments, graph) = plan.Compile(source, spec, output, video: true, audio: false, measure: false, image: true, wave: false,
            ["-map", "[still]", "-c:v", "png", "-threads:v", "1", "-frames:v", "1", "-update", "1", output], sourceVideo: true, nearWindow: true, pixels: "yuv420p16le");
        // Made smaller before the table, as the browser does with the picture it receives. With a halo it is made smaller at the end: a small lamp loses its light
        // when it shrinks, and the glow here has to be the one of the video. It also goes through the eight bits and the halved chroma of the video, which show on the
        // hard edge of a lamp.
        var drawn = new List<string> { graph };
        if (looks.All(look => look.Halation is null)) drawn.Add($"[video]{SequenceColorPreview.Fit},{GradeGraph.ThroughTables(tables, log)},{SequenceColorPreview.Unmarked}[still]");
        else
        {
            var line = $"[video]{GradeGraph.ThroughTables([], log)}";
            foreach (var look in looks)
            {
                line += GradeGraph.Lookups(look.Tables);
                if (look.Halation is not { } halation) continue;
                var name = $"h{drawn.Count}";
                drawn.Add($"{line}[corrected{name}]");
                drawn.AddRange(SequenceEffects.Halo(halation, $"corrected{name}", $"halo{name}", name, tables));
                line = $"[halo{name}]null{GradeGraph.Lookups(look.After)}";
            }
            drawn.Add($"{line},{SequenceColorPreview.Marked},{SequenceColorPreview.Fit},{GradeGraph.Rgb},{SequenceColorPreview.Unmarked}[still]");
        }
        await File.WriteAllTextAsync(Path.Combine(work, "sequence.ffgraph"), string.Join(";\n", drawn), ct);
        await renderer.RunGradedAsync(plan, tables, arguments, work, TimeSpan.FromMinutes(1), ct);
        return await File.ReadAllBytesAsync(Path.Combine(work, output), ct);
    }

    /// <summary>A light video of the original as a segment shows it, without colour, text or sound, for the browser to colour.</summary>
    internal async Task<(string Name, string Type)> ColorSourceAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, string source, string work, Func<double, Task> progress, CancellationToken ct)
    {
        const string name = SequenceColorPreview.SourceFile;
        // From one matrix to another FFmpeg passes by RGB on its own, in eight bits and with the colour of the nearest sample: a third of the picture was off by
        // more than two levels. In BT.709 already, there is nothing to convert, and going to RGB and back would only lose.
        var ordinary = (await ReadColorAsync(source, ct)).Matrix == "bt709";
        var (arguments, graph) = plan.Compile(source, spec, name, video: true, audio: false, measure: false, image: false, wave: false,
            ["-map", "[light]", "-c:v", "libx264", "-threads:v", "2", "-preset", "veryfast", "-crf", "20", "-g", $"{SequenceColorPreview.KeyframeInterval}",
                "-fps_mode", "passthrough", "-movflags", "+faststart", name], sourceVideo: true, nearWindow: true, pixels: ordinary ? "yuv420p" : "yuv420p16le");
        await File.WriteAllTextAsync(Path.Combine(work, "sequence.ffgraph"), $"{graph};\n[video]{SequenceColorPreview.Fit},{(ordinary ? "" : GradeGraph.Rgb + ",")}{SequenceColorPreview.Marked}[light]", ct);
        await renderer.DrawAsync(arguments, spec.EndFrame - spec.StartFrame, progress, work, TimeSpan.FromMinutes(10), ct);
        if (await renderer.ProbeAsync(work, name, ct) is not [{ Kind: "video", Codec: "h264" } video] || video.Frames != spec.EndFrame - spec.StartFrame)
            throw new InvalidDataException("O vídeo leve do trecho não cobre os quadros solicitados.");
        return (name, "video/mp4");
    }

    /// <summary>One frame of the original with something drawn on it at its whole size, and then made to fit the screen.</summary>
    private async Task<byte[]> DrawnFrameAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, string source, string work, List<GradeFile> files, Func<DecodedPicture, string> draw, string finish, CancellationToken ct)
    {
        const string output = "cor.png";
        var (arguments, graph) = plan.Compile(source, spec, output, video: true, audio: false, measure: false, image: true, wave: false,
            ["-map", "[still]", "-c:v", "png", "-threads:v", "1", "-frames:v", "1", "-update", "1", output], sourceVideo: true, nearWindow: true, pixels: "", draw: draw);
        await File.WriteAllTextAsync(Path.Combine(work, "sequence.ffgraph"), $"{graph};\n[video]{SequenceColorPreview.Fit},{finish}[still]", ct);
        await renderer.RunGradedAsync(plan, files, arguments, work, TimeSpan.FromMinutes(1), ct);
        return await File.ReadAllBytesAsync(Path.Combine(work, output), ct);
    }

    /// <summary>The frame that <see cref="ColorFrameAsync"/> gives, for a grade with masks. The places are places of the recording, so the colour comes before the size of the screen, as in the render.</summary>
    /// <param name="passes">Each grade with its clock: the one of the segment and, when there is one, the one of the sequence.</param>
    internal Task<byte[]> MaskedFrameAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, IReadOnlyList<(GradeDocument Grade, long Clock)> passes, string source, string work, CancellationToken ct)
    {
        var files = new List<GradeFile>();
        return DrawnFrameAsync(plan, spec, source, work, files, picture => plan.Grades.Graded(picture.Graph, 0, picture.Label, passes, 1, files, picture.Open, picture.Person), $"{GradeGraph.Rgb},{SequenceColorPreview.Unmarked}", ct);
    }

    /// <summary>The mask of a layer in one frame: black where it does nothing and white where it does everything.</summary>
    internal Task<byte[]> MaskFrameAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, GradeDocument whole, GradeDocument before, GradeMask mask, long clock, string source, string work, CancellationToken ct)
    {
        var files = new List<GradeFile>();
        return DrawnFrameAsync(plan, spec, source, work, files, picture => plan.Grades.MaskOnly(picture.Graph, picture.Label, whole, before, mask, clock, files, picture.Open, picture.Person),
            "format=gray,setparams=color_primaries=unknown:color_trc=unknown", ct);
    }

    /// <summary>Cuts the person out of a segment, whatever its saved grade is: the one that is being chosen may be the first to ask.</summary>
    internal async Task<SequencePersonReport> CutPersonAsync(SequenceRenderPlan plan, SequenceReviewSpec spec, string source, string folder, string work, Func<double, Task> progress, CancellationToken ct)
    {
        var item = plan.Tracks(spec.TrackId, spec.ItemId).SelectMany(track => track.Items).Single();
        var stream = plan.Document.Source.Streams.Single(one => one.Index == item.Source!.StreamIndex);
        var cut = await renderer.CutPeopleAsync(plan, one => one.People!.Files(stream, item.Source!, spec.StartFrame - item.Start, spec.EndFrame - item.Start), source, folder, work, make: true, progress, ct);
        return new(SequenceMaskReview.PersonSchema, 1, item.SegmentId, item.Id, spec.StartFrame, spec.EndFrame, PersonCut.BlockSeconds, [.. cut.People!.Blocks.Keys.Order().Select(cut.People.Key)]);
    }

    /// <summary>The frames of <see cref="SequenceRenderPlan.Sampling"/>, in one run. Whoever calls empties the folder.</summary>
    internal async Task<IReadOnlyDictionary<(long Frame, int Side), ColorPicture>> SampleAsync(SequenceRenderPlan plan, SequenceItem item, SequenceSegment segment,
        IReadOnlyCollection<(long Frame, int Side)> picks, bool log, bool old, string source, string work, CancellationToken ct)
    {
        await renderer.Runner.RunAsync("ffmpeg", plan.Sampling(source, item, segment, picks, log, old), ct, work, TimeSpan.FromMinutes(3));
        var found = new Dictionary<(long, int), ColorPicture>();
        foreach (var (frame, side) in picks)
            found[(frame, side)] = ColorPicture.Read(await File.ReadAllBytesAsync(Path.Combine(work, SequenceRenderPlan.PictureName(side, $"{frame}")), ct));
        return found;
    }
}

using ClipForge.Api.Services.Editing.Color;
using ClipForge.Core.Color;
using ClipForge.Core.Editing;

namespace ClipForge.Api.Services.Editing;

/// <summary>What a plan knows of the colour of its recording, and the frames of it that a measure reads. <see cref="GradeGraph"/> is who draws.</summary>
internal sealed partial record SequenceRenderPlan
{
    /// <summary>Read by <see cref="SequenceReviewRenderer.ReadRangeAsync"/> when a segment has a grade. <see cref="Compile"/> refuses to draw one without it.</summary>
    internal SourceColor? Color { get; init; }
    /// <summary>Where the still tables of the project are kept. Null, as in the previews of what was not saved, keeps none.</summary>
    internal string? GradeCache { get; init; }

    /// <summary>The imported tables that the grades of the document name, by SHA-256. A missing one refuses the plan: never a video without its colour.</summary>
    internal IReadOnlyDictionary<string, CubeLut>? Luts { get; init; }
    /// <summary>How the pictures of this document leave their tables.</summary>
    internal SourceColor? Marks => Color is null ? null : Color with { Converted = Converting ?? (Document.Assembly?.Segments ?? []).Any(segment => SequenceGrades.Converts(segment.VideoFinish?.Settings.Grade)) };

    /// <summary>The size of the picture that a segment decodes, turned as the file asks. Read only when some mask is drawn: its places are places of the recording.</summary>
    internal (int Width, int Height)? Recording { get; init; }

    /// <summary>Some segment draws a mask.</summary>
    internal bool HasMasks => SequenceGrades.Of(Document).Any(grade => GradeSteps.HasPlaces(grade));

    /// <summary>Said by who draws a grade that is not in the document yet: some segment converts the recording. Null reads the document.</summary>
    internal bool? Converting { get; init; }

    /// <summary>A grade of this document reads the original in another matrix than FFmpeg would.</summary>
    internal bool ReadsLog => Color is { Silent: true } && SequenceGrades.Of(Document).Any(SequenceGrades.FromLog);

    /// <summary>Shared by the copies made with «with»: they draw the same grades.</summary>
    internal GradeMemory Measured { get; } = new();
    /// <summary>Who draws the grades of this plan.</summary>
    internal GradeGraph Grades => new(new(Marks, Color is { Silent: true }, Luts, Recording, Measured));

    /// <summary>Read by <see cref="SequenceReviewRenderer.CutPeopleAsync"/> when a mask uses the person.</summary>
    internal PersonCut? People { get; init; }
    /// <summary>Where a picture of the composition looks for a cut-out that is ready. Null when <see cref="People"/> is read before the plan is drawn.</summary>
    internal string? PeopleFolder { get; init; }

    internal bool NeedsPeople => SequenceGrades.Of(Document).Any(grade => GradeSteps.HasPlaces(grade) && GradeMasks.NeedsPerson(grade));

    /// <summary>Two frames closer than this are read in one go; farther, each has its own place to start in the file. A camera has a key frame about every second.</summary>
    private const int NearFrames = 24;

    /// <summary>One run of FFmpeg for frames spread over a piece of the original, before the crop and the fit, as <see cref="SequenceColorPreview"/> shows them. The clock is the one of
    /// <see cref="Compile"/>, which reads everything from the first frame to the last: minutes in a long piece.</summary>
    /// <param name="picks">Frames counted from the start of the segment, and the longest side of each.</param>
    /// <param name="log">The recording is Log and does not say its matrix.</param>
    /// <param name="old">With the old controls of brightness, contrast and saturation of the segment.</param>
    internal IReadOnlyList<string> Sampling(string source, SequenceItem item, SequenceSegment segment, IReadOnlyCollection<(long Frame, int Side)> picks, bool log, bool old)
    {
        Sources.KeptSource.Require(Kept, segment.SourceStartSeconds, segment.SourceEndSeconds);
        var range = item.Source!;
        var stream = Document.Source.Streams.Single(entry => entry.Index == range.StreamIndex);
        var groups = new List<List<(long Frame, int Side)>>();
        foreach (var pick in picks.Distinct().Order())
        {
            if (groups.Count == 0 || pick.Frame - groups[^1][^1].Frame > NearFrames) groups.Add([]);
            groups[^1].Add(pick);
        }
        var (inputs, outputs) = (new List<string>(), new List<string>());
        for (var k = 0; k < groups.Count; k++)
        {
            var (first, last) = (groups[k][0].Frame, groups[k][^1].Frame);
            // A little before the frame, for a file of variable rate to have the one that is still on the screen.
            inputs.AddRange(["-threads", groups.Count == 1 ? "0" : "2", "-protocol_whitelist", "file", "-noaccurate_seek",
                "-ss", Num(Math.Max(0, segment.SourceStartSeconds + first / (decimal)Fps - .3m)), "-i", source]);
            var sides = groups[k].GroupBy(pick => pick.Side).ToArray();
            var graph = $"[{k}:{stream.Index}]settb={stream.TimeBase.Numerator}/{stream.TimeBase.Denominator},trim=end_pts={range.EndPts},setpts=PTS-({range.StartPts})," +
                $"fps=fps={Fps}:start_time=0:round=up,tpad=start={item.Start - segment.StartFrame}:start_mode=clone:stop={item.End - item.Start}:stop_mode=clone," +
                $"trim=start_frame={first}:end_frame={last + 1},{SquarePixels}setsar=1{(old ? ToneAt(segment, first, last + 1) : "")},settb=1/{Fps},split={sides.Length}{string.Concat(sides.Select((_, s) => $"[s{s}]"))}";
            var files = new List<string>();
            for (var s = 0; s < sides.Length; s++)
            {
                graph += $";[s{s}]select='{string.Join('+', sides[s].Select(pick => $"eq(pts,{pick.Frame})"))}',format=yuv420p16le," +
                    $"scale=w='min({sides[s].Key},iw)':h='min({sides[s].Key},ih)':force_original_aspect_ratio=decrease:force_divisible_by=2:flags=area," +
                    $"scale=flags=bicubic{(log ? GradeGraph.LogMatrix : "")},format=gbrp16le[p{k}x{s}]";
                files.AddRange(["-map", $"[p{k}x{s}]", "-fps_mode", "passthrough", "-c:v", "ppm", "-pix_fmt", "rgb48be", "-threads:v", "1",
                    "-f", "image2", "-frame_pts", "1", PictureName(sides[s].Key, "%d")]);
            }
            // A graph for each place: in a single one, FFmpeg 9 keeps decoding every input until all of them are ready (60 s against 2 in a minute of 4K).
            outputs.AddRange(["-filter_complex", graph, .. files]);
        }
        return ["-hide_banner", "-nostdin", "-loglevel", "error", "-nostats", "-xerror", "-n", "-copyts", "-filter_complex_threads", "2", .. inputs, .. outputs];
    }

    internal static string PictureName(int side, string frame) => $"cor-{side}-{frame}.ppm";

    /// <summary>The old controls of brightness, contrast and saturation, for a segment that has them instead of a grade.</summary>
    internal string ToneAt(SequenceSegment segment, long from, long to) =>
        Document.Assembly?.Segments.SingleOrDefault(entry => entry.Input.Id == segment.Id)?.VideoFinish is { } finish ? Tone(finish, from, to) : "";

    /// <summary>What the horizontal does to a picture whose pixels are not square; part of the identity of a frame that is kept.</summary>
    internal string Shape => SquarePixels;

    /// <summary>Which filmed item says the grain of each stretch of the window: the one on the highest track, because only one grain is drawn over all of them.</summary>
    /// <param name="tracks">From the bottom to the top.</param>
    private static List<(SequenceItem Item, long From, long To)> Uppermost(IReadOnlyList<SequenceTrack> tracks, SequenceReviewSpec spec)
    {
        var free = new List<(long From, long To)> { (spec.StartFrame, spec.EndFrame) };
        var shown = new List<(SequenceItem Item, long From, long To)>();
        foreach (var track in tracks.Reverse())
        {
            var items = track.Items.Where(item => item.Start < spec.EndFrame && item.End > spec.StartFrame && item.Source is not null).ToArray();
            foreach (var item in items)
                shown.AddRange(free.Select(gap => (item, From: Math.Max(item.Start, gap.From), To: Math.Min(item.End, gap.To))).Where(part => part.From < part.To));
            foreach (var item in items)
                free = [.. free.SelectMany(gap => new[] { (gap.From, To: Math.Min(gap.To, item.Start)), (From: Math.Max(gap.From, item.End), gap.To) }).Where(gap => gap.From < gap.To)];
        }
        return shown;
    }
}
